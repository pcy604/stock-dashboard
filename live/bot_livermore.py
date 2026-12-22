# -*- coding: utf-8 -*-
"""리버모어 랩 주문 봇 (live/PREREG_2027-01_livermore.md · 2026-12-14 차니 "리버모어도 자동매매까지")

같은 토스 계좌를 v1.9 랩(live/bot.py)과 나눠 쓴다. 이 랩의 몫은 **자기 원장**(live/ledger_livermore.json)으로만 판단한다.
  · 현금: min(이 랩 원장 현금, 토스 주문 가능 현금)  · 대조: 토스 수량 − v1.9 원장 수량 = 이 랩 몫이어야 한다
  · 실행: live/bot.py 가 끝난 뒤 같은 프로세스에서 이어서 부른다(run_live_bot.bat 은 건드리지 않는다 — 실행 중 bat 을
    git pull 이 고치면 cmd 가 엉뚱한 줄을 읽는다).
실주문 조건: live/switch.json 의 "livermore": true **그리고** 환경변수 LIVE_TRADING=ON. 아니면 모의.

순서(매 실행): ① 지난 주문 체결 반영 ② 대조(불일치면 중단) ③ 손절(전날 종가 ≤ 최고 종가 × 0.85) ④ 계획표 매도(10주선)
            ⑤ 불타기 — 전날 정규장 종가가 52주 최고 종가 & 첫 매수가 +5/+10/+15% → 랩 자산 5%씩(주 1번, 종목 20% 이하,
               소속 지수 5주선 위) ⑥ 계획표 신규(랩 자산 5%, 빈 칸, 냉각 아님). 같은 주문은 cid 로 한 번만.

초기화(노트북에서 한 번):  python live/bot_livermore.py --init 3000000      # 랩 원금(원) — 원장을 새로 만든다
입금 추가:                 python live/bot_livermore.py --deposit 500000
실전 켜기:                 python live/bot_livermore.py --live on          # switch.json 에 livermore:true
"""
import argparse
import json
import math
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "live"))
import bot as B  # noqa: E402  (v1.9 봇의 시세·토스·체결 해석 도우미를 그대로 쓴다)

LIVE = ROOT / "live"
LEDGER, PLAN, SWITCH = LIVE / "ledger_livermore.json", LIVE / "plan_livermore.json", LIVE / "switch.json"
TRADES = LIVE / "trades_livermore.jsonl"
V19 = LIVE / "ledger.json"
STOP, CAP, ONCE_CAP, COOL_DAYS = 0.15, 0.20, 0.25, 14
ADD_STEPS, ADD_W = (0.05, 0.10, 0.15), 0.05     # live/plan_livermore.RULE 과 같아야 한다(테스트가 본다)
HIGH_DAYS, HIGH_MIN = 252, 60
KST = B.KST


def is_live():
    return B._load(SWITCH, {}).get("livermore") is True and os.environ.get("LIVE_TRADING", "").upper() == "ON"


def new_ledger(capital, day=None):
    day = day or str(datetime.now(KST).date())
    return dict(lab="livermore", rule="live/PREREG_2027-01_livermore.md", start=day, cash_krw=float(capital),
                positions={}, deposits=[[day, float(capital)]], cooldown={}, done_ids=[], pending={})


def other_qty():
    """v1.9 원장 수량(같은 계좌의 다른 랩 몫)."""
    L = B._load(V19, {}) or {}
    return {s: int(p.get("shares", 0)) for s, p in ((L.get("KR") or {}).get("positions") or {}).items()}


def reconcile(pos, hold, other):
    t = {h["sym"]: int(float(h.get("qty") or 0)) for h in hold if (h.get("market") or "").upper() == "KR"}
    return [dict(sym=s, ledger=p["shares"], toss_minus_v19=t.get(s, 0) - other.get(s, 0))
            for s, p in pos.items() if t.get(s, 0) - other.get(s, 0) != int(p["shares"])]


def equity(L, closes):
    return L["cash_krw"] + sum(p["shares"] * closes.get(s, (p.get("last_px", p["avg"]),))[0] for s, p in L["positions"].items())


def _daily_px(sym, mkt=None):
    """Yahoo 2년 일봉 [(날짜, 정규장 종가)] — 분할만 조정된 값."""
    import requests
    for t in {"KR": (".KS",), "KQ": (".KQ",)}.get(mkt, (".KS", ".KQ")):
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}{t}",
                         params=dict(range="2y", interval="1d"), headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code == 200:
            rows = B._yahoo_rows(r.json())
            if rows:
                return rows
    return []


def prior_high(sym, asof, mkt=None):
    """판정일(asof) **앞** 251거래일의 최고 종가. 못 받거나 60거래일 미만·끊긴 자료면 None — 모르면 불타기하지 않는다."""
    try:
        day = date.fromisoformat(str(asof)[:10])
        rows = [x for x in _daily_px(sym, mkt) if x[0] < day][-(HIGH_DAYS - 1):]
        if len(rows) < HIGH_MIN - 1 or (day - rows[-1][0]).days > 14:
            return None
        return max(c for _, c in rows)
    except Exception as e:
        print(f"  [시세] {sym} 1년 종가 실패 — {type(e).__name__}")
        return None


def add_step(p, c):
    """가격 조건을 넘은 다음 불타기 단계(1~3) 또는 0. 신고가·지수·주 1번 조건은 decide 가 본다."""
    k = int(p.get("adds", 0))
    return k + 1 if k < len(ADD_STEPS) and c >= p["first_px"] * (1 + ADD_STEPS[k]) else 0


def decide(L, plan, closes, today=None, bmap=None, highs=None):
    """원장·계획표·전날 종가 → 주문 목록(원장 안 바꿈). bmap = 종목→시장(KR·KQ), highs = 종목→판정일 앞 1년 최고 종가."""
    today = today or datetime.now(KST).date()
    done, pend = set(L.get("done_ids", [])), set(L.get("pending", {}))
    E = equity(L, closes)
    orders, notes = [], []
    made = plan.get("made")
    fresh = bool(made) and (today - date.fromisoformat(made)) <= timedelta(days=7)
    ex = {x["sym"]: x for x in (plan.get("exits") or [])} if fresh else {}
    for s, p in L["positions"].items():
        if s not in closes:
            notes.append(f"{p.get('name', s)} 종가 못 받음 — 손절 판정 보류"); continue
        c, d = closes[s]
        peak = max(p.get("peak", p["avg"]), c)
        stop = max(p.get("stop", p["first_px"] * (1 - STOP)), peak * (1 - STOP))
        if c <= stop:
            orders.append(dict(sym=s, name=p.get("name"), side="SELL", quantity=int(p["shares"]), px=c,
                               why=f"손절: {d} 종가 {c:,.0f} ≤ 최고 {peak:,.0f} × 0.85 = {stop:,.0f}", cid=f"LV-{d}-{s}-STOP"))
        elif s in ex:
            orders.append(dict(sym=s, name=p.get("name"), side="SELL", quantity=int(p["shares"]), px=c,
                               why=ex[s]["why"], cid=f"LV-{made}-{s}-MA10"))
        elif fresh and add_step(p, c):
            # 2026-12-22 차니 — 첫 진입은 주봉(계획표), 불타기는 매일 전날 정규장 종가. v1.9 봇과 같은 리듬.
            k, nm = add_step(p, c), p.get("name", s)
            hi = (highs or {}).get(s)
            if B._same_week(p.get("last_add"), today):
                notes.append(f"{nm} 불타기 {k}차 — 이번 주 이미 불타기({p['last_add']}) → 다음 주"); continue
            if not B.gate_ok(plan, s, bmap or {}):
                notes.append(f"{nm} 불타기 {k}차 — 소속 시장 5주선 아래라 보류"); continue
            if hi is None:
                notes.append(f"{nm} 불타기 {k}차 — 1년 종가를 못 받아 보류"); continue
            if c < hi:
                notes.append(f"{nm} 불타기 {k}차 — 종가 {c:,.0f} < 52주 최고 종가 {hi:,.0f}"); continue
            q = math.floor(min(ADD_W * E, CAP * E - p["shares"] * c) / c)
            if q < 1:
                notes.append(f"{nm} 불타기 {k}차 — 1주 {c:,.0f}원 > 배정/상한 여유"); continue
            orders.append(dict(sym=s, name=p.get("name"), side="BUY", quantity=q, px=c,
                               why=f"불타기 {k}차: {d} 종가 {c:,.0f} = 52주 최고 종가 & 첫 매수가 +{ADD_STEPS[k - 1] * 100:.0f}% 이상",
                               cid=f"LV-{s}-{p['opened']}-ADD{k}"))
    if not fresh:
        notes.append(f"계획표 {made} — 7일 지나 신규·불타기·10주선 매도 없음(손절만)")
    else:
        free = 10 - len(L["positions"]) + len([s for s in L["positions"] if s in ex])
        for b in plan.get("buys") or []:
            s = b["sym"]
            if free <= 0:
                break
            if s in L["positions"]:
                continue
            cd = (L.get("cooldown") or {}).get(s)
            if cd and (today - date.fromisoformat(cd)).days < COOL_DAYS:
                notes.append(f"{b.get('name', s)} 매도 후 14일 냉각 중"); continue
            px = closes.get(s, (b["ref_px"],))[0]
            q = math.floor(b["w"] * E / px)
            if q < 1:
                notes.append(f"{b.get('name', s)} 1주 {px:,.0f}원 > 배정 {b['w'] * E:,.0f}원"); continue
            orders.append(dict(sym=s, name=b.get("name"), side="BUY", quantity=q, px=px, why=f"신규: {b.get('why', '')}",
                               cid=f"LV-{made}-{s}-BUY"))
            free -= 1
    return [o for o in orders if o["cid"] not in done and o["cid"] not in pend], notes, round(E)


def guard(orders, L, plan, E, toss_cash=None):
    ok, why = [], []
    allow = {b["sym"] for b in (plan.get("buys") or [])} | set(L["positions"])
    left = min(L["cash_krw"], toss_cash if toss_cash is not None else L["cash_krw"]) * 0.995
    for o in orders:
        if o["sym"] not in allow:
            why.append(f"{o['sym']} 계획표·원장에 없는 종목"); continue
        if o["side"] == "BUY":
            amt = o["quantity"] * o.get("lim", o["px"])
            if amt > ONCE_CAP * E:
                why.append(f"{o['sym']} 1회 주문 {amt:,.0f}원 > 랩 자산 25%"); continue
            if amt > left and "lim" in o and math.floor(left / o["lim"]) >= 1:
                o["quantity"] = math.floor(left / o["lim"]); amt = o["quantity"] * o["lim"]
            if amt > left:
                why.append(f"{o['sym']} 랩 현금 부족({left:,.0f}원)"); continue
            left -= amt
        ok.append(o)
    return [o for o in ok if o["side"] == "SELL"] + [o for o in ok if o["side"] == "BUY"], why


def apply_fill(L, o, q, px, fee, day):
    P = L["positions"]
    if o["side"] == "BUY":
        p = P.get(o["sym"])
        if p:
            tot = p["shares"] + q
            p.update(avg=(p["avg"] * p["shares"] + px * q) / tot, shares=tot, adds=int(p.get("adds", 0)) + 1, last_add=day)
        else:
            P[o["sym"]] = dict(name=o.get("name") or o["sym"], shares=q, avg=px, first_px=px, peak=px, stop=px * (1 - STOP),
                               adds=0, last_px=px, opened=day)
        L["cash_krw"] -= q * px + fee
    else:
        P.pop(o["sym"], None)
        L["cash_krw"] += q * px - fee
        L.setdefault("cooldown", {})[o["sym"]] = day
    B._append(TRADES, dict(day=day, lab="livermore", sym=o["sym"], name=o.get("name"), side=o["side"], qty=q, px=px, fee=fee,
                           why=o["why"], cid=o["cid"]))


def mark_peaks(L, closes):
    for s, p in L["positions"].items():
        if s in closes:
            c = closes[s][0]
            p["last_px"], p["peak"] = c, max(p.get("peak", c), c)
            p["stop"] = max(p.get("stop", p["first_px"] * (1 - STOP)), p["peak"] * (1 - STOP))


def _save(L):
    LEDGER.write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding="utf-8")


def run(send=False, phase="reg"):
    L = B._load(LEDGER, None)
    if not L:
        print("리버모어 랩: 원장 없음(live/ledger_livermore.json) — `python live/bot_livermore.py --init <원금>` 전까지 건너뜀")
        return ""
    live = is_live()
    plan = B._load(PLAN, {})
    loc = B._load(LIVE / "plan_livermore_local.json", {})          # 서버가 원장을 보고 만든 계획표(있고 더 최근이면 우선)
    if loc.get("made") and loc.get("made") >= (plan.get("made") or ""):
        plan = loc
    L.setdefault("done_ids", []); L.setdefault("pending", {})
    day = str(datetime.now(KST).date())
    msg = [("🔴 실전" if live else "🧪 모의") + f" 🔥리버모어 랩 {day} · " + ("시가 단일가 창" if phase == "pre" else "정규장")]
    cid, sec = B._keys()
    T = acct = cash = None
    if cid and sec:
        try:
            from executor.broker_toss import TossTrader
            T = TossTrader(cid, sec, live=live)
            accts = T.accounts()
            acct = (accts[0] or {}).get("accountSeq") if accts else None
            if live and L["pending"]:
                for c_id, pd_ in list(L["pending"].items()):
                    q, px, fee = B._fill(T.order(acct, pd_["orderId"]))
                    if q and px:
                        apply_fill(L, pd_["o"], q, px, fee, day)
                        L["done_ids"].append(c_id); L["pending"].pop(c_id)
                        msg.append(f"  ✅ 지난 주문 체결: {pd_['o']['side']} {pd_['o'].get('name')} {q:.0f}주 @ {px:,.0f}")
                    elif pd_.get("at") != day:
                        L["pending"].pop(c_id); msg.append(f"  ⌛ 지난 주문 미체결 소멸: {pd_['o'].get('name')} — 오늘 다시 판단")
                _save(L)
            hold = T.holdings(acct)
            diff = reconcile(L["positions"], hold, other_qty())
            cash = T.cash(acct).get("KRW")
            if diff:
                msg.append("  ⛔ 랩 원장 ≠ 토스(− v1.9 몫) → 이번 실행 중단: " +
                           "; ".join(f"{d_['sym']} 원장 {d_['ledger']} / 토스 몫 {d_['toss_minus_v19']}" for d_ in diff))
                return B._done(msg, send, L, save=False)
        except Exception as e:
            msg.append(f"  ⛔ 토스 연결 실패 — {type(e).__name__}: {str(e)[:160]}")
            if live:
                return B._done(msg, send, L, save=False)
            T = None
    elif live:
        msg.append("  ⛔ 토스 키 없음 — 실전 불가"); return B._done(msg, send, L, save=False)

    syms = sorted(set(L["positions"]) | {b["sym"] for b in plan.get("buys") or []})
    closes = B.last_closes(syms)
    bmap = B.board()
    highs = {s: prior_high(s, closes[s][1], bmap.get(s)) for s, p in L["positions"].items() if s in closes and add_step(p, closes[s][0])}
    orders, notes, E = decide(L, plan, closes, bmap=bmap, highs=highs)
    if phase == "pre":
        for o in orders:
            if o["side"] == "BUY":
                o["lim"] = B.limit_px(o["px"])
    orders, blocked = guard(orders, L, plan, E, cash)
    if T is not None:
        open_syms = {str(x.get("symbol")) for x in (B._load(V19, {}).get("toss") or {}).get("open_orders", [])}
        orders = [o for o in orders if not (o["side"] == "BUY" and o["sym"] in open_syms)] if open_syms else orders
    if live:
        mark_peaks(L, closes)
    for n_ in notes + [f"차단: {w}" for w in blocked]:
        msg.append(f"  ※ {n_}")
    if not orders:
        msg.append("  주문 없음")
    for o in orders:
        line = f"  {'🔵 매도' if o['side'] == 'SELL' else '🔴 매수'} {o.get('name') or o['sym']}({o['sym']}) {o['quantity']}주 — {o['why']}"
        if T is None:
            msg.append(line + " (모의)"); continue
        try:
            kw = dict(order_type="LIMIT", price=o["lim"]) if "lim" in o else {}
            r = T.place(acct, symbol=o["sym"], side=o["side"], client_order_id=o["cid"], quantity=o["quantity"], **kw)
        except Exception as e:
            msg.append(line + f" ⛔ 실패 {str(e)[:120]}"); continue
        if not live:
            msg.append(line + " (모의 — 보낼 요청 생성만)"); continue
        L["pending"][o["cid"]] = dict(orderId=r.get("orderId"), o=o, at=day)
        _save(L)
        if phase == "pre":
            msg.append(line + " ⏳ 시가 체결 대기"); continue
        for _ in range(10):
            time.sleep(3)
            q, px, fee = B._fill(T.order(acct, r.get("orderId")))
            if q and px:
                apply_fill(L, o, q, px, fee, day)
                L["done_ids"].append(o["cid"]); L["pending"].pop(o["cid"]); line += f" ✅ {q:.0f}주 @ {px:,.0f}"; break
        else:
            line += " ⏳ 미체결 — 다음 실행에서 확인"
        msg.append(line)
    msg.append(f"  랩 보유 {len(L['positions'])}종목 · 계획표 {plan.get('made')}")
    if live:
        _save(L)
    return B._done(msg, send, L, save=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--init", type=float); ap.add_argument("--deposit", type=float); ap.add_argument("--live", choices=["on", "off"])
    a = ap.parse_args()
    if a.init:
        if LEDGER.exists() and B._load(LEDGER, {}).get("positions"):
            sys.exit("⛔ 보유 종목이 있는 원장이 이미 있다 — 덮어쓰지 않는다(입금은 --deposit)")
        _save(new_ledger(a.init)); print(f"리버모어 랩 원장 생성: 원금 {a.init:,.0f}원")
    if a.deposit:
        L = B._load(LEDGER, None) or sys.exit("원장 없음 — 먼저 --init")
        L["cash_krw"] += a.deposit; L.setdefault("deposits", []).append([str(datetime.now(KST).date()), a.deposit]); _save(L)
        print(f"입금 기록: {a.deposit:,.0f}원 → 랩 현금 {L['cash_krw']:,.0f}원")
    if a.live:
        sw = B._load(SWITCH, {}) or {}; sw["livermore"] = (a.live == "on")
        SWITCH.write_text(json.dumps(sw, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"switch.json livermore = {sw['livermore']} (실주문은 LIVE_TRADING=ON 도 필요 — run_live_bot.bat 이 켠다)")
    if a.init or a.deposit or a.live:
        sys.exit(0)
    ph = B.kr_phase()
    if not a.force and not ph:
        print(f"장 밖 — 건너뜀"); sys.exit(0)
    run(a.send, phase=ph or "reg")
