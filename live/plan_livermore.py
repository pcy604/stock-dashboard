# -*- coding: utf-8 -*-
"""리버모어 랩 — 주간 계획표 (live/PREREG_2027-01_livermore.md, 2026-12-14 차니: 12/15 시작 · 봇 자동매매)

판정: 금요일 종가(results/perf_latest.json 의 date) · 체결: 다음 거래일 시가(live/bot_livermore.py).
입력: 주간 패널(Release quant-panel, 수정주가 주봉 — 날짜 = **그 주 월요일**, 값 = 그 주 금요일 종가) + perf_latest(패널에 그 주가 아직 없을 때만)
      + 지수 일봉(live/plan._index_px) + 원장 live/ledger_livermore.json(있으면 — 보유 종목의 매도·불타기 판정).
출력: live/plan_livermore.json · live/plan_livermore.md — **금액·수량 없음**(비중 % 와 종목만 → 공개 저장소에 커밋해도 된다).
      수량은 봇이 체결 직전 그 랩 자산으로 계산한다.

규칙(사전 등록):
  매수 후보 = 시총 1,000억+ & 26주 변동성 모수 하위 60% & 매출 YoY ≥ 20%, RS 순, 빈 칸만, 주당 신규 2종목,
             소속 시장 지수(코스피/코스닥) 주봉 종가 > 5주선 일 때만, 판 뒤 14일 냉각.
  첫 매수 = 랩 자산 5% · 불타기 = 그 주 **종가**가 52주 최고 종가 & 진입가 대비 +5/+10/+15% → 5%씩(주 1단계, 종목 상한 20%)
  매도 = 10주선 하향 돌파(금요일 종가) → 다음 거래일 시가 · 손절(최고 종가 −15%)은 봇이 매일 본다.
"""
import argparse
import json
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
LIVE = os.path.join(ROOT, "live")
OUT_J, OUT_M = os.path.join(LIVE, "plan_livermore.json"), os.path.join(LIVE, "plan_livermore.md")
if os.environ.get("LV_LOCAL"):          # 서버: 원장을 아는 계획표는 로컬(비커밋)에 — 봇이 이것을 먼저 읽는다
    OUT_J, OUT_M = os.path.join(LIVE, "plan_livermore_local.json"), os.path.join(LIVE, "plan_livermore_local.md")
LEDGER = os.path.join(LIVE, "ledger_livermore.json")
PANEL_URL = "https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/quant_panel_KR.parquet"
RULE = dict(slots=10, max_new=2, first_w=0.05, add_w=0.05, add_steps=[0.05, 0.10, 0.15], cap=0.20, stop=0.15,
            ma_exit_weeks=10, vol_weeks=26, vol_pct=0.60, rev_yoy=20.0, min_mc=1e11, ix_weeks=5, cool_days=14)
KST = timezone(timedelta(hours=9))


def _panel():
    p = os.path.join(ROOT, "results", "quant_panel_KR.parquet")
    if not os.path.exists(p) or (datetime.now().timestamp() - os.path.getmtime(p)) > 6 * 86400:
        import requests
        r = requests.get(PANEL_URL, timeout=120)
        r.raise_for_status()
        open(p, "wb").write(r.content)
    return pd.read_parquet(p, columns=["date", "sym", "name", "close", "marcap", "rev_yoy", "market"])


def _ledger():
    try:
        return json.load(open(LEDGER, encoding="utf-8"))
    except Exception:
        return {}


def _perf():
    return json.load(open(os.path.join(ROOT, "results", "perf_latest.json"), encoding="utf-8"))


def _v19():
    """v1.9 계획표 모듈 — 지수 원천(_index_px)과 '끝난 주' 경계(last_week·weekly_close)를 같이 쓴다."""
    import importlib.util
    _sp = importlib.util.spec_from_file_location("_v19plan", os.path.join(ROOT, "live", "plan.py"))
    _m = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_m)
    return _m


def gate(now=None):
    """소속 지수 주봉 종가 vs 5주선 — 끝난 주(금 15:30 KST 지남)까지만."""
    # 2026-12-20 — v1.9 계획표(live/plan._index_px)와 같은 원천: **더 최신인 지수 일봉**. trade_idx 만 읽다가
    #   research-ratchet 12-19 실패로 12-11 주봉에 멈춰 '코스피 5주선 아래'로 제주항공·코스맥스를 건너뛰었다.
    _m = _v19()
    ix = _m._index_px()
    out = {}
    for b, k in (("KR", "KOSPI"), ("KQ", "KOSDAQ")):
        w = _m.weekly_close(ix[k].dropna(), now)
        last, ma = float(w.iloc[-1]), float(w.tail(RULE["ix_weeks"]).mean())
        why = _m.kr_unconfirmed(ix, k, now) or _m.kr_split(ix, k, last, ma)      # 그 주 종가를 확인 못 했으면 사지 않는다
        out[b] = dict(index=k, close=round(last, 2), ma5w=round(ma, 2), ok=last > ma and not why, asof=str(w.index[-1].date()),
                      **({"why": why} if why else {}))
    return out


def build(now=None):
    """now = KST 시각(시간대 없이, 기본 지금). 판정은 **끝난 주 중 가장 최근 주**의 종가로만 한다."""
    now = pd.Timestamp(now) if now is not None else pd.Timestamp(datetime.now(KST).replace(tzinfo=None))
    pf = _perf()
    kr = {s["sym"]: s for s in pf["stocks"] if s.get("market") == "KR"}
    fri = _v19().last_week(now)
    label = fri - pd.Timedelta(days=4)                # 패널 라벨 = 그 주 월요일(research/quant_panel.kr)
    # 2026-12-22 — 전에는 라벨을 '다음 월요일'로 잘못 알고 perf 종가를 새 줄로 붙였다: 토요일에도 같은 주가 두 줄이 돼
    #   10주선 하향 돌파(직전 주 대비)가 거의 안 잡혔고, 평일에는 진행 중인 주로 판정했다.
    d = _panel()
    d = d[d.date <= label]
    C = d.pivot(index="date", columns="sym", values="close").sort_index()
    pd_ = pd.Timestamp(pf["date"])
    in_week = label <= pd_ <= fri + pd.Timedelta(days=2)
    pick = lambda k: pd.Series({s: v.get(k) for s, v in kr.items()}).reindex(C.columns)
    if label in C.index:
        mc = d[d.date == label].set_index("sym").marcap.reindex(C.columns).where(C.columns.isin(list(kr))).astype(float)
    elif in_week:                                     # 패널이 아직 그 주를 안 담았으면 perf_latest(그 주 종가)로 채운다
        C.loc[label] = pick("curr_price").astype(float).values
        mc = pick("marcap").astype(float)
    else:
        raise RuntimeError(f"{fri.date()} 주봉 종가가 없다 — 패널 {C.index.max().date()} · perf {pf['date']}. 다른 주로 판정하지 않는다")
    asof = str(min(pd_, fri).date()) if in_week else str(fri.date())
    nm = d.groupby("sym").name.last()
    mk = d.groupby("sym").market.last()
    rv = d.pivot(index="date", columns="sym", values="rev_yoy").ffill().iloc[-1]
    c = C.iloc[-1]
    # 2026-12-22 차니 — 신고가 = 주봉 **종가**가 최근 52주 최고 종가(백테스트 quant_engine 'nh:52' 와 같은 식). 전에는 주중 고가로 봤다.
    y = C.tail(52)
    nh = (c >= y.max()) & (y.count() >= 26)
    vol = np.log(C / C.shift(1)).rolling(RULE["vol_weeks"], min_periods=20).std().iloc[-1]
    elig = (mc >= RULE["min_mc"]) & c.notna() & vol.notna()
    r = lambda n: C.iloc[-1] / C.iloc[-1 - n] - 1
    pr = lambda x: x[elig].rank(pct=True)
    rs = (0.4 * pr(r(13)) + 0.2 * (pr(r(26)) + pr(r(39)) + pr(r(52)))) * 99
    vq = vol[elig].rank(pct=True)
    ma = C.rolling(RULE["ma_exit_weeks"], min_periods=8).mean()
    g = gate(now)
    brd = {s: ("KQ" if str(mk.get(s, "")).upper().startswith("KOSDAQ") else "KR") for s in C.columns}

    L = _ledger()
    pos = (L.get("positions") or {})
    today = now.date()
    cool = {s for s, dd in (L.get("cooldown") or {}).items() if (today - date.fromisoformat(dd)).days < RULE["cool_days"]}

    exits, adds = [], []
    for s, p in pos.items():
        if s not in C.columns or not np.isfinite(c.get(s, np.nan)):
            continue
        m_now, m_prev, c_prev = ma[s].iloc[-1], ma[s].iloc[-2], C[s].iloc[-2]
        if np.isfinite(m_now) and c[s] < m_now and np.isfinite(m_prev) and c_prev >= m_prev:
            exits.append(dict(sym=s, name=p.get("name") or nm.get(s), close=float(c[s]), ma10w=round(float(m_now), 1),
                              why=f"10주선 하향 돌파: {asof} 종가 {c[s]:,.0f} < 10주선 {m_now:,.0f}"))
            continue
        k = int(p.get("adds", 0))
        if k < len(RULE["add_steps"]) and bool(nh.get(s)) and c[s] >= p["first_px"] * (1 + RULE["add_steps"][k]) and g[brd[s]]["ok"]:
            adds.append(dict(sym=s, name=p.get("name") or nm.get(s), step=k + 1, w=RULE["add_w"], close=float(c[s]),
                             why=f"불타기 {k + 1}차: 주봉 종가 52주 신고가 & 진입가 대비 +{RULE['add_steps'][k] * 100:.0f}% 이상"))

    free = RULE["slots"] - len(pos) + len(exits)
    cand = [s for s in vq.index if vq[s] <= RULE["vol_pct"] and np.isfinite(rv.get(s, np.nan)) and rv[s] >= RULE["rev_yoy"]]
    cand = sorted(cand, key=lambda s: (-rs[s], s))   # 12-20 동점은 종목코드 순
    buys, skipped = [], []
    for s in cand:
        if len(buys) >= min(RULE["max_new"], max(free, 0)):
            break
        why = None
        if s in pos:
            continue
        if s in cool:
            why = "손절·매도 후 14일 냉각"
        elif not g[brd[s]]["ok"]:
            why = f"{g[brd[s]]['index']} 지수 확인 못 함 — 신규 보류" if g[brd[s]].get("why") else f"{g[brd[s]]['index']} 5주선 아래 — 신규 중지"
        if why:
            if len(skipped) < 8:
                skipped.append(dict(sym=s, name=nm.get(s), rs=round(float(rs[s]), 1), why=why))
            continue
        buys.append(dict(sym=s, name=nm.get(s), board=brd[s], rs=round(float(rs[s]), 1), vol_pct=round(float(vq[s]) * 100),
                         rev_yoy=round(float(rv[s]), 1), ref_px=float(c[s]), w=RULE["first_w"],
                         why=f"변동성 하위 {vq[s] * 100:.0f}% · 매출 YoY {rv[s]:+.0f}% · RS {rs[s]:.1f}"))
    return dict(made=str(today), asof=asof, rule=RULE, index=g, exits=exits, adds=adds, buys=buys, skipped=skipped,
                n_cand=len(cand), held=sorted(pos), note="수량·금액 없음 — 봇이 체결 직전 랩 자산 × 비중으로 계산")


def render(P):
    L = [f"# 리버모어 랩 계획표 — 판정 {P['asof']} 종가 · 작성 {P['made']}", ""]
    for b, x in P["index"].items():
        L.append(f"- {x['index']} {x['close']:,} {'>' if x['ok'] else '<'} 5주선 {x['ma5w']:,} → {'신규 가능' if x['ok'] else '⚠️ 지수 확인 못 함(' + x['why'] + ') — 신규 보류' if x.get('why') else '신규 중지'}")
    L += ["", f"## 매도 ({len(P['exits'])})"] + [f"- {e['name']}({e['sym']}) — {e['why']}" for e in P["exits"]]
    L += ["", f"## 불타기 ({len(P['adds'])})"] + [f"- {a['name']}({a['sym']}) +{a['w'] * 100:.0f}% — {a['why']}" for a in P["adds"]]
    L += ["", f"## 신규 매수 ({len(P['buys'])}, 후보 {P['n_cand']})"] + [f"- {b['name']}({b['sym']}) 랩 자산 {b['w'] * 100:.0f}% — {b['why']}" for b in P["buys"]]
    if P["skipped"]:
        L += ["", "## 건너뜀"] + [f"- {s['name']}({s['sym']}) RS {s['rs']} — {s['why']}" for s in P["skipped"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(); ap.add_argument("--send", action="store_true"); a = ap.parse_args()
    P = build()
    json.dump(P, open(OUT_J, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    txt = render(P)
    open(OUT_M, "w", encoding="utf-8").write(txt)
    print(txt)
    if a.send and os.environ.get("TELEGRAM_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        import telegram_notifier as Tn
        Tn.send_message(os.environ["TELEGRAM_TOKEN"], os.environ["TELEGRAM_CHAT_ID"], "🔥 " + txt[:3500])
