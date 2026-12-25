# -*- coding: utf-8 -*-
"""실전 시범 주문 봇 — 사람 손 없이 live/plan_latest.json + 원장 규칙대로 토스에 주문 (v1.7 한국 단독, 2026-11-04)

  python live/bot.py              모의: 낼 주문만 계산해 보고(원장·계좌 변화 0)
  python live/bot.py --send       + 텔레그램 보고
실전 주문은 live/switch.json 의 "live": true **그리고** 환경변수 LIVE_TRADING=ON 둘 다일 때만 나간다.

왜 노트북(또는 고정 IP 서버)에서만 도는가: 토스 Open API 는 허용 IP 에서만 응답한다(broker_toss.py 주석).

실행 시각(2026-11-09 개정 — 백테스트처럼 '시가'에 산다):
  작업 스케줄러가 평일 00:40·01:10·08:40·09:10(노트북 현지 시각) 깨운다 → 한국에선 08:40·09:10, 폴란드(겨울)에선 00:40·01:10 이 KST 08:40·09:10.
  ① 08:31~08:58 KST '시가 단일가' 창: 매도 = 시장가, 매수 = 전날 종가 +10% 지정가 → 둘 다 09:00 시가 한 가격으로 체결(백테스트 '다음 주 시가 체결'과 같음).
     매수를 지정가로 두는 이유: 시장가 매수는 증권사가 상한가(+30%) 기준으로 현금을 묶어 소액 계좌에선 거부될 수 있고, +10% 넘는 갭은 쫓지 않는다.
  ② 09:05~15:10 KST 정규장 창: 지난 실행의 체결 확인 + 시가 창에서 거부·누락된 주문만 시장가로 다시(clientOrderId 로 이중 주문 없음).
  그 밖의 시각은 기록만 남기고 끝(--force 로 무시).
순서:
  ① 대조   토스 국내 보유 ↔ 원장. 원장 종목 수량이 다르면 = 규칙 밖 거래 → live/violations.jsonl·경보·이번 실행 중단
  ② 손절   전날 종가 ≤ 손절선(보유 중 최고 종가 −20%, 올라가기만) → 전량 시장가 매도
  ③ 불타기 전날 종가 ≥ 첫 매수가 +10% · 소속 시장(코스피/코스닥) 주봉 5주선 위 · 아직 안 했으면 → 목표 비중 40% 만큼 정수 주
  ④ 신규   이번 주 계획표의 매수(작성 7일 이내, 원장에 없음, 손절 후 2주 냉각 아님) → 정수 주 시장가
  같은 주문은 clientOrderId(계획일·종목·행동)로 두 번 나가지 않는다.
"""
import argparse, json, math, os, sys, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
LIVE = ROOT / "live"
sys.path.append(str(LIVE))
import v19_pause as PAUSE  # noqa: E402  (신규·추가 매수 일시 중지 — live/v19_pause.json)
LEDGER, PLAN, SWITCH = LIVE / "ledger.json", LIVE / "plan_latest.json", LIVE / "switch.json"
TRADES, VIOL = LIVE / "trades.jsonl", LIVE / "violations.jsonl"
XFER = LIVE / "transfer_in.json"   # v1.10(2026-11-30): 타사 이관 입고 종목 — 신규 기준 재심사 불합격 → 들어오는 대로 매도(차니 결정)
M = "KR"                                                # v1.7 한국 단독
SLOTS, FIRST, STOP, CAP = 10, 0.50, 0.20, 0.35          # v1.9(2026-11-08): 보유 10 · 첫 50% · 1회 주문 상한 = 슬리브 35%
ADD_STEPS = ((0.10, 0.25), (0.20, 0.25))                # v1.9: 첫 매수가 +10%·+20%에 목표의 25%씩(각 1회)
TRIM_CAP = 0.30   # v1.8(2026-11-07): 종목 비중이 30%×1.05 를 넘으면 30% 까지 덜어낸다(주 1회) — 계획표 표시만 되던 구멍. 목표 20% 까지 덜기는 검증 불합격
COOL_DAYS = 14
KST = timezone(timedelta(hours=9))
PRE_LIMIT = 0.10                                        # 시가 단일가 매수 지정가 = 전날 종가 +10% (2026-11-09)


def _load(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def _append(p, row):
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def is_live():
    return _load(SWITCH, {}).get("live") is True and os.environ.get("LIVE_TRADING", "").upper() == "ON"


def board():
    """코드 → 'KR'(코스피) | 'KQ'(코스닥). plan.py 와 같은 data/krx_listing_last.csv"""
    try:
        import pandas as pd
        d = pd.read_csv(ROOT / "data" / "krx_listing_last.csv", dtype={"Code": str}, usecols=["Code", "MarketId"])
        return {c.zfill(6): ("KQ" if mi == "KSQ" else "KR") for c, mi in zip(d.Code, d.MarketId)}
    except Exception:
        return {}


# ── 시세 ───────────────────────────────────────────────────────────────
def _naver_rows(xml: str):
    """fchart.stock.naver.com 일봉 XML → [(date, close)] — <item data="YYYYMMDD|시|고|저|종|거래량" />"""
    import re
    out = []
    for d, c in re.findall(r'data="(\d{8})\|[^|]*\|[^|]*\|[^|]*\|([0-9.]+)\|', xml or ""):
        out.append((date(int(d[:4]), int(d[4:6]), int(d[6:])), float(c)))
    return out


def _naver_close(sym, today):
    """네이버 일봉 — 마지막 예비. 2026-09-14 부터 시간외(~20시) 가격이 섞인다(pick_close)."""
    import requests
    r = requests.get("https://fchart.stock.naver.com/sise.nhn",
                     params=dict(symbol=sym, timeframe="day", count=30, requestType=0),
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    rows = [x for x in _naver_rows(r.text) if x[0] < today and x[1] > 0]
    return (rows[-1][1], str(rows[-1][0])) if rows else None


def _krx_closes():
    """거래소 공식 정규장(15:30) 종가 — data/krx_listing_last.csv(매 거래일 아침 갱신). 반환 ({코드: 종가}, 기준일)."""
    try:
        import pandas as pd
        f = ROOT / "data" / "krx_listing_last.csv"
        d = pd.read_csv(f, dtype={"Code": str}, usecols=["Code", "Close"])
        asof = date.fromisoformat(Path(str(f) + ".asof").read_text(encoding="utf-8").strip()[:10])
        return {c.zfill(6): float(v) for c, v in zip(d.Code, d.Close) if v > 0}, asof
    except Exception:
        return {}, None


def _yahoo_rows(j):
    """Yahoo 차트 JSON → [(date, close)] — 정규장 종가, 배당 미조정."""
    r = j["chart"]["result"][0]
    return [(datetime.fromtimestamp(t, KST).date(), float(c))
            for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c]


def _yahoo_close(sym, today, mkt=None):
    import requests
    for t in {"KR": (".KS",), "KQ": (".KQ",)}.get(mkt, (".KS", ".KQ")):
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}{t}",
                         params=dict(range="1mo", interval="1d"), headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code != 200:
            continue
        rows = [x for x in _yahoo_rows(r.json()) if x[0] < today]
        if rows:
            return rows[-1][1], str(rows[-1][0])
    return None


def pick_close(krx, yahoo, naver):
    """(종가, 날짜) 후보에서 하나 — 가장 최근 날짜, 같은 날짜면 거래소 → Yahoo → 네이버.

    2026-12-22 외부 감사 — 거래소 애프터마켓(2026-09-14 개장) 뒤 네이버 일봉 종가에는 20시까지의 가격이 들어온다.
    백테스트·계획표는 정규장(15:30) 종가라 봇만 다른 값으로 손절·불타기를 정하고 있었다
    (세종텔레콤 12-21 정규장 9,780 · 네이버 10,430 → 조건 미달인 불타기가 나갔다)."""
    have = [(v[1], -i, v) for i, v in enumerate((krx, yahoo, naver)) if v]
    return max(have, key=lambda x: x[:2])[2] if have else None


def last_closes(syms):
    """확정된 마지막 **정규장** 종가(오늘 진행 중 봉 제외, KST). 고르는 순서는 pick_close.
    못 받으면 그 종목은 빠진다 — 있는 척하지 않는다."""
    out = {}
    if not syms:
        return out
    today = datetime.now(KST).date()
    kc, kd = _krx_closes()
    mk = board()
    for s in syms:
        krx = (kc[s], str(kd)) if s in kc and kd and kd < today else None
        got = []
        for fn in (lambda: _yahoo_close(s, today, mk.get(s)), lambda: _naver_close(s, today)):
            try:
                got.append(fn())
            except Exception:
                got.append(None)
        v = pick_close(krx, *got)
        if v:
            out[s] = v
            if v == got[1] and v not in (krx, got[0]):
                print(f"  [시세] {s} 정규장 종가를 못 받아 네이버 값 사용(시간외 가격일 수 있음) {v[1]} {v[0]:,.0f}")
    return out


# ── 판단 (순수 함수 · 테스트 대상) ─────────────────────────────────────
def other_lab():
    """2026-12-14 — 같은 토스 계좌를 쓰는 리버모어 랩(live/ledger_livermore.json)의 몫: (종목→수량, 현금).
    원장이 없으면 ({}, 0) → 이 봇은 예전과 똑같이 돈다."""
    L = _load(LIVE / "ledger_livermore.json", None) or {}
    return ({s: int(p.get("shares", 0)) for s, p in (L.get("positions") or {}).items()}, float(L.get("cash_krw") or 0))


def reconcile(ledger_pos, toss_hold, other=None):
    """원장 종목만 비교한다. 원장에 없는 토스 국내 종목(시스템 밖 기존 보유)은 '레거시'로 보고만.
    other = 다른 랩(리버모어) 수량 — 토스 수량에서 빼고 비교한다(같은 종목을 두 랩이 들 수 있다)."""
    other = other or {}
    t = {h["sym"]: float(h["qty"]) - other.get(h["sym"], 0) for h in toss_hold if (h.get("market") or "").upper() == "KR"}
    t = {k: v for k, v in t.items() if v > 0 or k in ledger_pos}
    diff = [dict(sym=s, ledger=p["shares"], toss=t.get(s, 0)) for s, p in ledger_pos.items() if int(t.get(s, 0)) != int(p["shares"])]
    return diff, sorted(s for s in t if s not in ledger_pos)


def transfer_sells(toss_hold, ledger_pos, xfer, day, other=None):
    """v1.10(2026-11-30 차니) — 미래에셋에서 이관해 온 종목(live/transfer_in.json 'sell' 목록)을 토스에 들어온 수량 그대로 판다.
    목록에 **이름이 적힌 종목만**, 원장에 없는 것만(원장 종목은 원래 규칙대로). 이관이 매달 나눠 들어와도
    cid 에 날짜를 넣어 그날 들어온 분을 판다. 매도 대금은 원장 현금 + 입금(deposits)으로 잡혀 다음 매수 재원이 된다."""
    allow = (xfer or {}).get("sell") or {}
    out = []
    for h in toss_hold or []:
        sym = str(h.get("sym"))
        if (h.get("market") or "").upper() != "KR" or sym not in allow or sym in ledger_pos:
            continue
        q = int(float(h.get("qty") or 0)) - int((other or {}).get(sym, 0))      # 리버모어 랩 몫은 팔지 않는다
        if q >= 1:
            out.append(dict(sym=sym, name=h.get("name") or allow[sym], side="SELL", quantity=q, px=float(h.get("last_price") or 0),
                            xfer=True, why="이관 종목 정리: 신규 기준 재심사 불합격(흑자전환·이익가속 아님) — CHANGES v1.10",
                            cid=f"{day}-{sym}-XFER"))
    return out


def _same_week(d1, d2) -> bool:
    """2026-11-12 — 같은 ISO 주인가. 11-12 09:10·09:11 연속 실행이 메가터치 1차·2차 불타기를 1분 간격으로 샀다.
    백테스트(quant_engine)는 주봉 하나에 불타기 1단계뿐 → 실전도 주 1단계로 맞춘다."""
    try:
        a = d1 if isinstance(d1, date) else date.fromisoformat(str(d1)[:10])
        b = d2 if isinstance(d2, date) else date.fromisoformat(str(d2)[:10])
        return a.isocalendar()[:2] == b.isocalendar()[:2]
    except Exception:
        return False


def _adds(p) -> int:
    """불타기 몇 차까지 했나 — v1.8 이전 원장('added' 참/거짓)도 읽는다."""
    return int(p.get("adds", 1 if p.get("added") else 0))


def gate_ok(plan, sym, bmap):
    ix = (plan.get("index") or {}).get(bmap.get(sym, "KR")) or {}
    return bool(ix.get("ok", False))


def decide(L, plan, closes, bmap, today=None):
    """원장·계획표·전날 종가 → 주문 목록. 원장은 바꾸지 않는다."""
    today = today or datetime.now(KST).date()
    S, P = L[M], (plan.get("sleeves") or {}).get(M) or {}
    done, pend = set(L.get("done_ids", [])), set(L.get("pending", {}))
    equity = S["cash_krw"] + sum(p["shares"] * closes.get(s, (p["last_px"],))[0] for s, p in S["positions"].items())
    target = equity / SLOTS
    orders, notes = [], []

    made = plan.get("made")
    fresh = bool(made) and (today - date.fromisoformat(made)) <= timedelta(days=7)
    rs_out = {x["sym"]: x.get("rs") for x in (P.get("exits") or [])} if fresh else {}
    for sym, p in S["positions"].items():
        if sym not in closes:
            notes.append(f"{p.get('name', sym)} 종가 못 받음 — 손절·불타기 판정 보류"); continue
        c, d = closes[sym]
        peak = max(p.get("peak", p["avg"]), c)
        stop = max(p.get("stop", p["avg"] * (1 - STOP)), peak * (1 - STOP))
        if c <= stop:
            orders.append(dict(sym=sym, name=p.get("name"), side="SELL", quantity=int(p["shares"]), px=c,
                               why=f"손절: {d} 종가 {c:,.0f} ≤ 손절선 {stop:,.0f}(최고 {peak:,.0f})", cid=f"{d}-{sym}-STOP"))
        elif sym in rs_out:                                      # v1.9 주도주 탈락(계획표 RS < 70) → 전량 매도
            orders.append(dict(sym=sym, name=p.get("name"), side="SELL", quantity=int(p["shares"]), px=c,
                               why=f"주도주 탈락: RS {rs_out[sym]} < 70 (계획표 {plan.get('made')})", cid=f"{plan.get('made')}-{sym}-RSOUT"))
        elif equity > 0 and p["shares"] * c / equity > TRIM_CAP * 1.05:
            q = math.floor((p["shares"] * c - TRIM_CAP * equity) / c)
            if 1 <= q < p["shares"]:
                yw = date.fromisoformat(d).isocalendar()
                orders.append(dict(sym=sym, name=p.get("name"), side="SELL", quantity=q, px=c, trim=True,
                                   why=f"상한 덜기: 비중 {p['shares'] * c / equity * 100:.0f}% > {TRIM_CAP * 100:.0f}% → {TRIM_CAP * 100:.0f}%",
                                   cid=f"{yw[0]}W{yw[1]:02d}-{sym}-TRIM"))
        elif (_adds(p) < len(ADD_STEPS) and c >= p["first_px"] * (1 + ADD_STEPS[_adds(p)][0])
              and _same_week(p.get("last_add"), today)):
            notes.append(f"{p.get('name', sym)} 불타기 {_adds(p) + 1}차 조건 충족 — 이번 주 이미 불타기({p['last_add']}) → 다음 주"
                         " (백테스트 엔진과 같게 주 1단계)")
        elif _adds(p) < len(ADD_STEPS) and c >= p["first_px"] * (1 + ADD_STEPS[_adds(p)][0]):
            at, f = ADD_STEPS[_adds(p)]
            q = math.floor(min(target * f, TRIM_CAP * equity - p["shares"] * c) / c)   # 불타기로 상한 30% 를 넘지 않게
            if not gate_ok(plan, sym, bmap):
                notes.append(f"{p.get('name', sym)} 불타기 조건 충족 — 소속 시장 5주선 아래라 보류")
            elif q < 1:
                notes.append(f"{p.get('name', sym)} 불타기 배정 {target * f:,.0f}원 < 1주 {c:,.0f}원")
            else:
                orders.append(dict(sym=sym, name=p.get("name"), side="BUY", quantity=q, px=c,
                                   why=f"불타기 {_adds(p) + 1}차: 종가 {c:,.0f} ≥ 첫 매수가 +{at * 100:.0f}% {p['first_px'] * (1 + at):,.0f}",
                                   cid=f"{sym}-{p['opened']}-ADD{_adds(p) + 1}"))

    free = SLOTS - len(S["positions"]) + sum(1 for s_ in S["positions"] if s_ in rs_out)
    if not fresh:
        notes.append(f"계획표 {made} — 7일 지나 신규 매수 없음(토요일 새 계획 대기)")
    else:
        for b in P.get("buys") or []:
            if free <= 0:
                break
            sym = b["sym"]
            if sym in S["positions"]:
                continue
            cd = (L.get("cooldown") or {}).get(sym)
            if cd and (today - date.fromisoformat(cd)).days < COOL_DAYS:
                notes.append(f"{b.get('name', sym)} 손절 후 2주 냉각 중"); continue
            if not gate_ok(plan, sym, bmap):
                notes.append(f"{b.get('name', sym)} 소속 시장 5주선 아래 — 신규 중지"); continue
            px = closes.get(sym, (b["ref_px"],))[0]
            q = math.floor(target * FIRST / px)
            if q < 1:
                notes.append(f"{b.get('name', sym)} 1주 {px:,.0f}원 > 배정 {target * FIRST:,.0f}원"); continue
            orders.append(dict(sym=sym, name=b.get("name"), side="BUY", quantity=q, px=px,
                               why=f"신규: {b.get('why', '')} RS{b.get('rs')}", cid=f"{made}-{sym}-BUY"))
            free -= 1

    return [o for o in orders if o["cid"] not in done and o["cid"] not in pend], notes, dict(equity_krw=round(equity), target_krw=round(target))


def guard(orders, L, plan, eq, cash_krw=None, xfer_syms=()):
    """코드가 강제하는 안전장치. 걸린 주문은 빼고 이유를 남긴다."""
    ok, why = [], []
    allow = {b["sym"] for b in ((plan.get("sleeves") or {}).get(M) or {}).get("buys", [])} | set(L[M]["positions"])
    xfer_syms = set(xfer_syms)
    cap = eq["equity_krw"] * CAP
    left = (cash_krw if cash_krw is not None else L[M]["cash_krw"]) * 0.995          # 시장가 슬리피지·수수료 여유 0.5%
    for o in orders:
        if o["sym"] not in allow and not (o.get("xfer") and o["side"] == "SELL" and o["sym"] in xfer_syms):
            why.append(f"{o['sym']} 계획표·원장에 없는 종목"); continue
        if o["side"] == "BUY":
            amt = o["quantity"] * o.get("lim", o["px"])          # 시가 창 지정가 매수는 지정가만큼 현금이 묶인다
            if amt > cap:
                why.append(f"{o['sym']} 1회 주문 {amt:,.0f}원 > 상한 {cap:,.0f}원"); continue
            if amt > left and "lim" in o and math.floor(left / o["lim"]) >= 1:   # 지정가 여유분 때문이면 수량만 줄인다
                o["quantity"] = math.floor(left / o["lim"]); amt = o["quantity"] * o["lim"]
            if amt > left:
                why.append(f"{o['sym']} 현금 부족({left:,.0f}원)"); continue
            left -= amt
        ok.append(o)
    return [o for o in ok if o["side"] == "SELL"] + [o for o in ok if o["side"] == "BUY"], why   # 매도 먼저


# ── 체결 반영 ──────────────────────────────────────────────────────────
def _fill(res):
    """주문 상세 응답에서 체결 수량·평균가.
    2026-11-11: 공식 스펙상 체결은 result.execution{filledQuantity, averageFilledPrice, commission} 안에 있다.
    예전엔 최상위만 읽어 체결을 영영 못 알아봤다(11-09 주문이 '대기'로 남은 원인) → execution 먼저."""
    res = dict(res or {})
    ex = res.get("execution")
    if isinstance(ex, dict):
        res = {**res, **{k: v for k, v in ex.items() if v not in (None, "")}}

    def n(*ks):
        for k in ks:
            try:
                v = res.get(k)
                if v not in (None, ""):
                    return float(v)
            except (TypeError, ValueError, AttributeError):
                pass
        return None
    q = n("filledQuantity", "executedQuantity", "executionQuantity")
    px = n("averageFilledPrice", "averageExecutedPrice", "executionPrice", "avgPrice")
    return q, px, n("commission", "fee") or 0.0


def apply_fill(L, o, q, px, fee, day):
    S = L[M]; P = S["positions"]
    if o["side"] == "BUY":
        p = P.get(o["sym"])
        if p:                                                    # 불타기
            tot = p["shares"] + q
            p.update(avg=(p["avg"] * p["shares"] + px * q) / tot, shares=tot)
            if not o.get("more"):                                # 같은 주문의 나머지 체결은 단계를 또 올리지 않는다
                p.update(adds=_adds(p) + 1, added=True, last_add=day)
        else:
            P[o["sym"]] = dict(name=o.get("name") or o["sym"], shares=q, avg=px, first_px=px, peak=px, stop=px * (1 - STOP),
                               added=False, adds=0, last_px=px, opened=day)
        S["cash_krw"] -= q * px + fee
    elif o.get("xfer"):                                        # v1.10 이관 종목 매도 — 원장 밖에서 들어온 자산이 현금으로 편입
        net = q * px - fee
        S["cash_krw"] += net
        S.setdefault("deposits", []).append([day, round(net)])  # 성과 계산에서 '입금'으로 — 수익으로 잡히지 않게
    elif q < P[o["sym"]]["shares"]:                             # 상한 덜기 또는 일부 체결 — 남은 수량은 원장에 남긴다(손절선·고점은 그대로)
        P[o["sym"]]["shares"] -= q
        S["cash_krw"] += q * px - fee
    else:
        P.pop(o["sym"])
        S["cash_krw"] += q * px - fee
        L.setdefault("cooldown", {})[o["sym"]] = day
    _append(TRADES, dict(day=day, sym=o["sym"], name=o.get("name"), side=o["side"], qty=q, px=px, fee=fee, why=o["why"], cid=o["cid"]))


def mark_peaks(L, closes):
    for s, p in L[M]["positions"].items():
        if s in closes:
            c = closes[s][0]
            p["last_px"], p["peak"] = c, max(p.get("peak", c), c)
            p["stop"] = max(p.get("stop", p["avg"] * (1 - STOP)), p["peak"] * (1 - STOP))
    # last_px 가 **언제 시세인지** 원장에 남긴다 (2026-12-07). 오늘 날짜가 아니라 `closes` 가
    #   실제로 받아 온 일봉 날짜다(last_closes 는 진행 중 봉을 뺀다 — 월요일엔 금요일 종가).
    #   이게 없으면 평가액 스냅샷(nav_hist)이 옛 시세로 찍혀 YTD 가 틀린다 —
    #   tools/publish_live.record_nav 가 이 날짜를 보고 너무 오래된 스냅샷은 버린다.
    ds = sorted(str(v[1])[:10] for v in closes.values() if len(v) > 1 and v[1])
    if ds:
        L["px_day"] = ds[-1]


# ── 실행 ───────────────────────────────────────────────────────────────
def _keys():
    D = ROOT / "data"
    rd = lambda env, f: os.environ.get(env, "").strip() or ((D / f).read_text(encoding="utf-8").strip() if (D / f).exists() else "")
    return rd("TOSS_CLIENT_ID", ".toss_client_id"), rd("TOSS_CLIENT_SECRET", ".toss_client_secret")


def take_fill(L, c_id, res, day, apply=None):
    """주문 상세 응답 → 새로 체결된 만큼만 원장에 반영. (이번에 반영한 수량, 단가, 다 끝났나) 를 돌려준다.

    2026-12-25 점검: 예전엔 한 주라도 체결되면 주문이 끝난 것으로 보고 대기에서 지웠다.
      매도 10주 중 4주 → 원장에서 종목이 통째로 사라져 남은 6주는 손절 대상에서 빠졌다(대조도 못 잡는다).
      매수 5주 중 3주 → 나머지가 체결되면 원장 ≠ 토스가 되어 손절까지 멈췄다.
    그래서 반영한 누적치(got)를 대기 칸에 적고, 다 찰 때까지 대기로 둔다."""
    pd_ = L["pending"][c_id]
    o = pd_["o"]
    q, px, fee = _fill(res)
    got = pd_.get("got") or [0.0, 0.0, 0.0]                       # 수량 · 금액 · 수수료 누적
    if not (q and px):
        return 0, None, False
    dq = q - got[0]
    if dq > 0:
        dpx = (q * px - got[1]) / dq
        (apply or apply_fill)(L, dict(o, more=True) if got[0] else o, dq, dpx, fee - got[2], day)
        pd_["got"] = [q, q * px, fee]
        px = dpx
    full = q >= float(o["quantity"])
    if full:
        L["done_ids"].append(c_id); L["pending"].pop(c_id)
    return max(dq, 0), px, full


def settle_pending(L, T, acct, day, msg, apply=None):
    """지난 실행의 주문 체결을 원장에 먼저 반영한다. 반영한 건수를 돌려준다.

    2026-11-12 감사: 예전엔 원장↔토스 대조가 이 확인보다 앞에 있었다 → 08:40 시가 주문이 09:00 체결되면
    09:10 실행에서 토스 수량 > 원장 수량(pending)으로 '불일치 → 중단'이 되고, 체결 반영 코드에 영영 닿지 못했다.
    2026-12-25: 한 주문의 조회 실패가 다른 종목의 손절까지 막지 않게 주문마다 따로 본다.
    """
    n = 0
    for c_id, pd_ in list(L["pending"].items()):
        o = pd_["o"]
        who = f"{o['side']} {o.get('name')}"
        try:
            q, px, full = take_fill(L, c_id, T.order(acct, pd_["orderId"]), day, apply)
        except Exception as e:
            msg.append(f"  ⛔ 지난 주문 확인 실패: {who} ({pd_.get('at')}) — {type(e).__name__}: {str(e)[:80]}")
            continue
        if q:
            n += 1
            msg.append(f"  ✅ 지난 주문 체결: {who} {q:.0f}주 @ {px:,.0f}" + ("" if full else f" (주문 {o['quantity']}주 중 일부)"))
        if not full and pd_.get("at") != day:               # DAY 주문은 그날 끝나면 소멸 — 묶어 두지 않고 다음 판단으로
            L["pending"].pop(c_id)
            if pd_.get("got") and o["side"] == "BUY":       # 일부라도 샀으면 같은 매수를 또 내지 않는다. 덜 팔린 매도는 다시 판단
                L["done_ids"].append(c_id)
            msg.append(f"  ⌛ 지난 주문 {'나머지 ' if pd_.get('got') else ''}미체결 소멸: {who} ({pd_['at']}) — 오늘 다시 판단")
    return n


def settle_other_lab(T, acct, day, msg):
    """대조 전에 리버모어 랩의 지난 체결도 그 원장에 반영한다(두 랩이 같은 종목을 들면 그 몫을 알아야 대조가 맞는다)."""
    f = LIVE / "ledger_livermore.json"
    L2 = _load(f, None)
    if not (L2 or {}).get("pending") or _load(SWITCH, {}).get("livermore") is not True:
        return 0
    import bot_livermore as LV
    L2.setdefault("done_ids", [])
    n = settle_pending(L2, T, acct, day, msg, apply=LV.apply_fill)
    f.write_text(json.dumps(L2, ensure_ascii=False, indent=1), encoding="utf-8")
    return n


def _kst_day(at, default):
    """주문 시각(시간대 표기 포함) → 한국 날짜. 못 읽으면 default."""
    try:
        t = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        return str((t.astimezone(KST) if t.tzinfo else t).date())
    except ValueError:
        return default


def find_sent(T, acct, o, known, day):
    """주문을 보냈는데 응답을 못 받았을 때 — 토스 주문 목록에서 그 주문을 찾는다. 없으면 None."""
    from executor.broker_toss import list_orders
    for st, kw in (("OPEN", {}), ("CLOSED", dict(frm=day, to=day))):
        for x in list_orders(T, acct, st, symbol=o["sym"], **kw):
            if (x.get("orderId") and x["orderId"] not in known and str(x.get("symbol")) == o["sym"]
                    and x.get("side") == o["side"] and float(x.get("quantity") or 0) == float(o["quantity"])
                    and _kst_day(x.get("orderedAt"), day) == day
                    and "REJECT" not in str(x.get("status")).upper()):
                return x["orderId"]
    return None


def send_order(T, acct, o, L, day):
    """주문 하나를 보낸다. (응답, 실패 문구) — 거절이 아니라 '응답 없음'이면 접수됐는지 확인한 뒤 답한다."""
    import requests
    kw = dict(order_type="LIMIT", price=o["lim"]) if "lim" in o else {}
    try:
        return T.place(acct, symbol=o["sym"], side=o["side"], client_order_id=o["cid"], quantity=o["quantity"], **kw), ""
    except Exception as e:
        if not isinstance(e, requests.exceptions.RequestException) and "HTTP 5" not in str(e):
            return None, f"실패 {str(e)[:300]}"                   # 증권사가 거절 — 접수되지 않았다
        err = type(e).__name__
    try:
        time.sleep(3)
        oid = find_sent(T, acct, o, {p.get("orderId") for p in L["pending"].values()}, day)
        return (dict(orderId=oid), "") if oid else (None, f"응답 없음({err}) — 토스 주문 목록에는 없음")
    except Exception as e2:
        return None, f"응답 없음({err}) — 접수 여부 확인 실패({type(e2).__name__}). 토스 앱에서 확인"


def wait_fill(T, acct, L, o, oid, day, apply=None, tries=10):
    """정규장 시장가 — 체결을 30초까지 기다리며 원장에 반영하고 결과 문구를 돌려준다. 조회가 실패해도 죽지 않는다(대기로 남아 다음 실행이 확인)."""
    tot, last, err = 0, None, ""
    for _ in range(tries):
        time.sleep(3)
        try:
            q, px, full = take_fill(L, o["cid"], T.order(acct, oid), day, apply)
        except Exception as e:
            err = f" · 조회 실패 {type(e).__name__}"; continue
        if q:
            tot, last = tot + q, px
        if full:
            return f" ✅ {tot:.0f}주 @ {last:,.0f}"
    return (f" ⏳ {tot:.0f}주만 체결 — 나머지는" if tot else " ⏳ 미체결 —") + f" 다음 실행에서 확인{err}"


def run(send=False, phase="reg"):
    live = is_live()
    L = _load(LEDGER, None); plan = _load(PLAN, {})
    L.setdefault("done_ids", []); L.setdefault("pending", {})
    day = str(datetime.now(KST).date())
    msg = [("🔴 실전" if live else "🧪 모의") + f" 주문 봇 {day} · 🇰🇷 · " + ("시가 단일가 창" if phase == "pre" else "정규장")]
    cid, sec = _keys()
    T = acct = cash = None
    legacy, hold = [], []
    xfer = _load(XFER, {})
    xsyms = set((xfer.get("sell") or {}).keys())
    o_qty, o_cash = other_lab()
    if cid and sec:
        from executor.broker_toss import TossTrader, TossError
        try:
            T = TossTrader(cid, sec, live=live)
            accts = T.accounts()
            acct = (accts[0] or {}).get("accountSeq") if accts else None
            hold = T.holdings(acct)
            if live and L["pending"] and settle_pending(L, T, acct, day, msg):
                _save(L)                                         # 체결 반영은 대조 결과와 무관하게 남긴다
                hold = T.holdings(acct)
            if live and settle_other_lab(T, acct, day, msg):
                o_qty, o_cash = other_lab()
                hold = T.holdings(acct)
            diff, legacy = reconcile(L[M]["positions"], hold, o_qty)
            cash = T.cash(acct).get("KRW")
            if cash is not None and o_cash:                      # 리버모어 랩 현금은 이 랩이 쓰지 않는다
                cash = max(0.0, float(cash) - o_cash)
            _toss_snapshot(L, T, acct, hold, cash, day)
            other = [s for s in legacy if s not in xsyms]
            if other:
                msg.append(f"  · 시스템 밖 국내 보유(건드리지 않음): {', '.join(other[:8])}")
            if diff:
                for d_ in diff:
                    _append(VIOL, dict(day=day, **d_, note="원장과 토스 수량 불일치 — 사람이 직접 매매했거나 미반영 체결"))
                msg.append("  ⛔ 원장 ≠ 토스 → 이번 실행 중단: " + "; ".join(f"{d_['sym']} 원장 {d_['ledger']} / 토스 {d_['toss']}" for d_ in diff))
                return _done(msg, send, L, save=False)
        except Exception as e:                                   # TossError 외 네트워크 예외도 — 죽지 말고 보고하고 끝낸다
            msg.append(f"  ⛔ 토스 연결 실패 — {type(e).__name__}: {str(e)[:160]}")
            if live:
                return _done(msg, send, L, save=False)
            T = None
    elif live:
        msg.append("  ⛔ 토스 키 없음 — 실전 불가"); return _done(msg, send, L, save=False)
    else:
        msg.append("  · 토스 키 없음 — 원장만으로 모의 계산")

    bmap = board()
    buys = [b["sym"] for b in ((plan.get("sleeves") or {}).get(M) or {}).get("buys", [])]
    closes = last_closes(sorted(set(L[M]["positions"]) | set(buys)))
    orders, notes, eq = decide(L, plan, closes, bmap)
    pause = PAUSE.why()                                          # 매도는 그대로 두고 매수만 뺀다
    orders, dropped = PAUSE.drop_buys(orders, pause)
    if pause:
        notes.append(f"⏸ 신규·추가 매수 중지: {pause}" + (f" — 뺀 매수 {', '.join(dropped)}" if dropped else ""))
    orders += [o for o in transfer_sells(hold, L[M]["positions"], xfer, day, o_qty)
               if o["cid"] not in set(L["done_ids"]) and o["cid"] not in L["pending"]]
    if phase == "pre":
        for o in orders:
            if o["side"] == "BUY":
                o["lim"] = limit_px(o["px"])
    orders, blocked = guard(orders, L, plan, eq, cash, xsyms)
    if T is not None:                                            # 2026-11-11 이중 주문 차단 — clientOrderId 는 10분만 막는다
        held = set(legacy) | set(L[M]["positions"])
        open_syms = {str(x.get("symbol")) for x in (L.get("toss") or {}).get("open_orders", [])}
        keep = []
        for o in orders:
            if o["side"] == "BUY" and o["sym"] in open_syms:
                blocked.append(f"{o['sym']} 토스에 진행 중 주문 있음 — 이중 주문 방지"); continue
            if o["side"] == "BUY" and "-BUY" in o["cid"] and o["sym"] in held:
                blocked.append(f"{o['sym']} 이미 토스에 보유 — 신규 매수 생략(원장 반영 먼저)"); continue
            keep.append(o)
        orders = keep
    if live:
        mark_peaks(L, closes)
    for n_ in notes + [f"차단: {w}" for w in blocked]:
        msg.append(f"  ※ {n_}")
    if not orders:
        msg.append("  주문 없음")
    for o in orders:
        line = f"  {'🔵 매도' if o['side'] == 'SELL' else '🔴 매수'} {o.get('name') or o['sym']}({o['sym']}) {o['quantity']}주 ≈ {o['quantity'] * o['px']:,.0f}원 — {o['why']}"
        if phase == "pre":
            line += f" · 시가 체결({'지정가 ≤ ' + format(o['lim'], ',') + '원' if 'lim' in o else '시장가'})"
        if T is None:
            msg.append(line + " (모의)"); continue
        r, bad = send_order(T, acct, o, L, day)
        if r is None:
            msg.append(line + f" ⛔ {bad}"); continue
        if not live:
            msg.append(line + " (모의 — 보낼 요청 생성만)"); continue
        oid = r.get("orderId")
        L["pending"][o["cid"]] = dict(orderId=oid, o=o, at=day)
        _save(L)                                                  # 2026-11-11: 주문 직후 바로 저장 — 중간에 죽어도 다음 실행이 같은 주문을 또 내지 않게
        if phase == "pre":                                        # 09:00 시가에 체결 — 09:10 실행이 확인
            msg.append(line + " ⏳ 시가 체결 대기"); continue
        line += wait_fill(T, acct, L, o, oid, day)                # 시장가라 대개 바로 체결
        _save(L)
        msg.append(line)
    msg.append(f"  슬리브 자산 ≈ {eq['equity_krw']:,}원 · 종목당 목표 {eq['target_krw']:,}원")
    if T is not None and live and orders:                        # 2026-11-12: 스냅샷이 주문 '전' 것이라 메가터치 6 vs 5 오경보
        try:
            time.sleep(2)
            _toss_snapshot(L, T, acct, T.holdings(acct), T.cash(acct).get("KRW"), day)
        except Exception as e:
            msg.append(f"  · 주문 뒤 토스 스냅샷 실패 — {type(e).__name__}")
    return _done(msg, send, L, save=live)


def _save(L):
    LEDGER.write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding="utf-8")
    # 2026-11-30 — 원장은 공개 저장소에서 뺐다(현금·입금·수수료). 대신 **금액 없는 공개본**을
    #   같이 다시 쓴다. 이게 화면·SNS 연재가 읽는 파일이다. 실패해도 매매는 멈추지 않는다.
    try:
        import sys as _s
        _s.path.insert(0, str(LIVE.parent / "tools"))
        import publish_live as _pub
        _pub.main([])
    except Exception as _e:
        print(f"  ⚠️ 공개본 생성 실패(매매에는 영향 없음): {type(_e).__name__}: {_e}")


def _toss_snapshot(L, T, acct, hold, cash, day):
    """2026-11-11 — 토스에서 본 그대로를 원장 'toss' 칸에 남긴다(보유·현금·진행 중 주문·최근 30일 거래내역).
    2026-11-30 — 원장은 이제 **공개 저장소에 커밋하지 않는다**(현금·입금·수수료 = 계좌 규모).
    보관은 Supabase(`python tools/state_store.py push`), 공개는 금액 없는 `live/public_perf.json`.
    실패해도 봇은 계속."""
    from executor.broker_toss import list_orders, list_transactions
    snap = dict(at=datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), cash_krw=cash,
                holdings=[{k: h.get(k) for k in ("sym", "name", "qty", "avg_cost", "last_price", "pnl_pct")}
                          for h in hold if (h.get("market") or "").upper() == "KR"])
    try:
        snap["open_orders"] = [{k: x.get(k) for k in ("orderId", "symbol", "side", "orderType", "price", "quantity", "status", "orderedAt")}
                               for x in list_orders(T, acct, "OPEN")]
    except Exception as e:
        snap["open_orders"], snap["open_orders_err"] = [], f"{type(e).__name__}: {str(e)[:120]}"
    try:
        d0 = date.fromisoformat(day)
        tx = list_transactions(T, acct, str(d0 - timedelta(days=30)), str(d0 + timedelta(days=5)))
        snap["tx"] = [{k: x.get(k) for k in ("transactionTime", "transactionType", "symbol", "quantity", "filledPrice",
                                              "amount", "commission", "tax", "settled", "settlementDate", "isCancellation")}
                      for x in tx if (x.get("marketCountry") or "KR") == "KR"]
    except Exception as e:
        snap["tx"], snap["tx_err"] = [], f"{type(e).__name__}: {str(e)[:120]}"
    L["toss"] = snap
    try:                                                          # 대조에서 멈추는 실행(save=False)도 이 칸만은 남긴다
        disk = _load(LEDGER, {})
        if disk:
            disk["toss"] = snap
            _save(disk)
    except Exception:
        pass


def _done(msg, send, L, save):
    if save:
        _save(L)
    text = "\n".join(msg)
    print(text)
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if send and not (tok and chat):
        try:
            import config as C                                   # 노트북: data/.telegram_token
            tok, chat = tok or C.TELEGRAM_TOKEN, chat or C.TELEGRAM_CHAT_ID
        except Exception:
            pass
    if send and tok and chat:
        import telegram_notifier as Tn
        Tn.send_message(tok, chat, text)
    return text


def kr_phase(now=None):
    """'pre' = 평일 08:31~08:58 KST 시가 단일가 접수(09:00 시가 한 가격 체결) · 'reg' = 09:05~15:10 정규장 · None = 그 밖.
    공휴일은 가격 자료·토스가 걸러낸다."""
    now = now or datetime.now(KST)
    if now.weekday() >= 5:
        return None
    hm = (now.hour, now.minute)
    if (8, 31) <= hm <= (8, 58):
        return "pre"
    if (9, 5) <= hm <= (15, 10):
        return "reg"
    return None


def in_kr_session(now=None) -> bool:
    return kr_phase(now) is not None


def tick(px: float) -> int:
    """KRX 호가 단위(코스피·코스닥 공통, 2023-01-25~)."""
    for lim, t in ((2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500)):
        if px < lim:
            return t
    return 1000


def limit_px(prev_close: float, up: float = PRE_LIMIT) -> int:
    """전날 종가 +up 을 호가 단위로 내림 — 상한가(+30%) 안이라 항상 유효."""
    x = prev_close * (1 + up)
    t = tick(x)
    return int(math.floor(x / t) * t)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(); ap.add_argument("--send", action="store_true"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    ph = kr_phase()
    if not a.force and not ph:
        print(f"장 밖 {datetime.now(KST):%Y-%m-%d %H:%M} KST — 건너뜀(노트북은 살아 있음)")
        sys.exit(0)
    run(a.send, phase=ph or "reg")
    # 2026-12-14 — 리버모어 랩(같은 계좌, 자기 원장)을 이어서. 실패해도 v1.9 결과엔 영향 없음.
    try:
        import bot_livermore as _LV
        _LV.run(a.send, phase=ph or "reg")
    except Exception as _e:
        print(f"⚠️ 리버모어 랩 실행 실패(v1.9 에는 영향 없음): {type(_e).__name__}: {_e}")
