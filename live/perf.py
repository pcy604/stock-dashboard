# -*- coding: utf-8 -*-
"""실전 원장 성과 — 원화 TSR·MDD vs 같은 날 같은 돈을 KODEX 200 에 넣은 가상 계좌.

입력은 봇이 남기는 것만 쓴다(사람이 따로 적지 않는다):
  - live/ledger.json  : 입금 [날짜, 원]
  - live/trades.jsonl : 체결 {day, sym, side, qty, px, fee}
  - 일봉 종가          : 보유했던 종목 + 069500(KODEX 200)

수익률은 '시간가중(TWR)' — 입금 시점·크기와 무관하게 운용 실력만 잰다(GIPS 표준).
손익(원)은 평가액 − 누적 입금. 연환산은 기록이 1년 넘을 때만 낸다(짧은 기간 연환산은 숫자 장난).

quantstats 를 쓰지 않는 이유: 배포 앱은 메모리 상한(약 1GB)에 이미 두 번 걸렸다. quantstats 는
matplotlib·seaborn·yfinance 를 함께 끌고 온다. 여기서 쓰는 지표 5개는 정의가 단순해 직접 계산하고,
tests/test_live_perf.py 에서 손으로 푼 정답과 맞춘다.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

LIVE = Path(__file__).resolve().parent
BENCH = "069500"   # KODEX 200


def load(sleeve: str = "KR"):
    L = json.loads((LIVE / "ledger.json").read_text(encoding="utf-8"))
    dep = [(str(d)[:10], float(a)) for d, a in L.get(sleeve, {}).get("deposits", [])]
    tr = []
    p = LIVE / "trades.jsonl"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                tr.append(json.loads(line))
    return dep, tr


def syms_needed(trades) -> list[str]:
    return sorted({t["sym"] for t in trades})


def unbought(trades) -> list[str]:
    """산 기록보다 많이 판 종목 — 체결 기록이 처음부터 다 있지 않다는 뜻이다(이관 입고·기록 시작 전 매수)."""
    held, bad = {}, []
    for t in sorted(trades, key=lambda t: str(t["day"])):
        q = float(t["qty"])
        held[t["sym"]] = held.get(t["sym"], 0.0) + (q if t["side"] == "BUY" else -q)
        if held[t["sym"]] < -1e-9 and t["sym"] not in bad:
            bad.append(t["sym"])
    return bad


def nav_summary(hist, deposits, bench: pd.Series) -> dict:
    """평가액 스냅샷(원장 nav_hist) 기준 수익률·낙폭과 같은 기간 KODEX 200. 낙폭은 **기록이 있는 날만** 본다."""
    tr = nav_index(hist, deposits)
    if len(tr) < 2:
        return {}
    b = bench.dropna()
    at = lambda d: b[b.index <= pd.Timestamp(d)]       # noqa: E731
    b0, b1 = at(tr[0][0]), at(tr[-1][0])
    if b0.empty or b1.empty or (pd.Timestamp(tr[-1][0]) - b1.index[-1]).days > 0:
        return {}                                      # 지수가 같은 날까지 없으면 비교하지 않는다
    me = pd.Series([v for _, v in tr], index=pd.to_datetime([d for d, _ in tr]))
    out = dict(start=tr[0][0], end=tr[-1][0], points=len(tr), twr=float(me.iloc[-1] - 1),
               bench_twr=float(b1.iloc[-1] / b0.iloc[-1] - 1), mdd=mdd(me))
    out["excess"] = out["twr"] - out["bench_twr"]
    return out


def build(deposits, trades, px: pd.DataFrame, bench: pd.Series) -> pd.DataFrame:
    """일별 평가액. px: 날짜 × 종목 종가, bench: 069500 종가(같은 날짜 축).

    가정: 입금·체결은 그날 장중에 일어나고 평가는 그날 종가. 지수 계좌는 입금일 종가로 산다(소수 단위).
    """
    if not deposits:
        return pd.DataFrame()
    bad = unbought(trades)
    if bad:      # 2026-12-27 — 이관 매도가 '음수 보유'로 잡혀 −29.8% 라는 틀린 수익률이 나왔다. 틀린 숫자 대신 멈춘다.
        raise ValueError(f"매수 기록 없는 매도 {len(bad)}종 — 체결 기록만으로 수익률을 낼 수 없음(평가액 기록 nav_summary 를 쓸 것)")
    start = min(d for d, _ in deposits)
    idx = bench.index[bench.index >= pd.Timestamp(start)]
    px = px.reindex(idx).ffill()
    bench = bench.reindex(idx).ffill()
    dep_by = {}
    for d, a in deposits:
        dep_by[pd.Timestamp(d)] = dep_by.get(pd.Timestamp(d), 0.0) + a
    tr_by: dict = {}
    for t in trades:
        tr_by.setdefault(pd.Timestamp(t["day"]), []).append(t)

    def _snap(dt):   # 휴장일 입금·체결은 다음 거래일로
        j = idx.searchsorted(dt)
        return idx[min(j, len(idx) - 1)]
    dep_d, tr_d = {}, {}
    for k, v in dep_by.items():
        dep_d[_snap(k)] = dep_d.get(_snap(k), 0.0) + v
    for k, v in tr_by.items():
        tr_d.setdefault(_snap(k), []).extend(v)

    cash, sh, units, invested = 0.0, {}, 0.0, 0.0
    rows = []
    for dt in idx:
        f = dep_d.get(dt, 0.0)
        cash += f
        invested += f
        if f:
            units += f / bench[dt]
        for t in tr_d.get(dt, []):
            q, p, fee = float(t["qty"]), float(t["px"]), float(t.get("fee") or 0)
            if t["side"] == "BUY":
                sh[t["sym"]] = sh.get(t["sym"], 0.0) + q
                cash -= q * p + fee
            else:
                sh[t["sym"]] = sh.get(t["sym"], 0.0) - q
                cash += q * p - fee
        stock = 0.0
        for s, q in sh.items():
            if q:
                c = px[s][dt] if s in px.columns else np.nan
                if np.isnan(c):   # 가격을 못 받은 날은 마지막 체결가로(있는 척 0 으로 두지 않는다)
                    c = next((float(t["px"]) for t in reversed(trades) if t["sym"] == s and pd.Timestamp(t["day"]) <= dt), 0.0)
                stock += q * c
        rows.append(dict(date=dt, flow=f, invested=invested, cash=cash, stock=stock,
                         nav=cash + stock, bench_nav=units * bench[dt]))
    return pd.DataFrame(rows).set_index("date")


def twr_index(nav: pd.Series, flow: pd.Series) -> pd.Series:
    """시간가중 수익 지수(시작 1). 그날 입금은 장 시작 전에 들어왔다고 본다."""
    out, lvl, prev = [], 1.0, None
    for v, f in zip(nav.values, flow.values):
        base = (prev or 0.0) + f
        if prev is not None and base > 0:
            lvl *= v / base
        out.append(lvl)
        prev = v
    return pd.Series(out, index=nav.index)


def mdd(idx: pd.Series) -> float:
    if idx.empty:
        return 0.0
    return float((idx / idx.cummax() - 1).min())


def summary(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}, pd.Series(dtype=float), pd.Series(dtype=float)
    me =twr_index(df["nav"], df["flow"])
    bm = twr_index(df["bench_nav"], df["flow"])
    days = (df.index[-1] - df.index[0]).days
    out = dict(
        start=str(df.index[0].date()), end=str(df.index[-1].date()), days=days,
        invested=float(df["invested"].iloc[-1]), nav=float(df["nav"].iloc[-1]),
        bench_nav=float(df["bench_nav"].iloc[-1]),
        pnl=float(df["nav"].iloc[-1] - df["invested"].iloc[-1]),
        bench_pnl=float(df["bench_nav"].iloc[-1] - df["invested"].iloc[-1]),
        twr=float(me.iloc[-1] - 1), bench_twr=float(bm.iloc[-1] - 1),
        mdd=mdd(me), bench_mdd=mdd(bm),
        cash_share=float(df["cash"].iloc[-1] / df["nav"].iloc[-1]) if df["nav"].iloc[-1] else 1.0,
    )
    out["excess"] = out["twr"] - out["bench_twr"]
    if days >= 365:
        y = days / 365.25
        out["cagr"] = (1 + out["twr"]) ** (1 / y) - 1
        out["bench_cagr"] = (1 + out["bench_twr"]) ** (1 / y) - 1
    return out, me, bm


# ── 올해 수익률(YTD) ────────────────────────────────────────────────────────
# 왜 따로 있나 (2026-12-07 차니 — "마지막 페이지에 우리 원칙이랑 포트폴리오 YTD 수익률")
#   위의 build()/summary() 는 일봉을 전부 받아 하루씩 다시 굴린다(종목 수 × 거래일). 쇼츠·공개본은
#   주 1회 숫자 하나면 된다. 그래서 봇이 주마다 남기는 **평가액 스냅샷**(ledger.nav_hist)만으로
#   같은 시간가중 방식(twr_index 와 같은 식)으로 지수를 만든다.
#   ⚠️ YTD 는 '작년 마지막 스냅샷'이 있어야 성립한다. 그래서 기록은 **올해가 끝나기 전에** 시작한다
#      — 2027-01-01 에 만들기 시작하면 2027 YTD 의 기준점이 영영 없다.
def nav_index(hist: list, deposits: list | None = None) -> list:
    """평가액 스냅샷 → 시간가중 수익 지수 `[[날짜, 지수]]`. 시작 1.0, **금액은 돌려주지 않는다.**

    hist     : [[YYYY-MM-DD, 평가액], ...]  (비공개 원장의 nav_hist)
    deposits : [[YYYY-MM-DD, 입금액], ...]  — 두 스냅샷 사이의 입금은 수익이 아니다(빼고 잰다)
    """
    by = {}
    for d, v in (hist or []):
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if v > 0:
            by[str(d)[:10]] = v            # 같은 날 두 번 찍혔으면 나중 것
    days = sorted(by)
    deps = sorted((str(d)[:10], float(a)) for d, a in (deposits or []))
    out, lvl, prev = [], 1.0, None
    for i, d in enumerate(days):
        f = 0.0 if i == 0 else sum(a for dd, a in deps if days[i - 1] < dd <= d)
        base = (prev or 0.0) + f
        if prev is not None and base > 0:
            lvl *= by[d] / base
        out.append([d, round(lvl, 6)])
        prev = by[d]
    return out


def ytd(track: list, year: int | None = None) -> dict:
    """지수 → 올해 수익률 %. 기준점은 **작년 마지막 스냅샷**.

    작년 기록이 없으면 올해 첫 스냅샷을 기준으로 삼고 `basis='since'` 를 달아 둔다 —
    그건 'YTD' 가 아니라 '기록 시작 이후'다. 화면·쇼츠는 그 꼬리표대로 문구를 바꾼다.
    못 내면 {} (없는 데이터를 있는 척하지 않는다).
    """
    pts = [(d, v) for d, v in (track or []) if d]
    if len(pts) < 2:
        return {}
    import datetime as _dt
    year = int(year or _dt.date.today().year)
    cut = f'{year}-01-01'
    prior = [p for p in pts if p[0] < cut]
    this = [p for p in pts if p[0] >= cut]
    if not this:
        return {}
    base, basis = (prior[-1], 'ytd') if prior else (this[0], 'since')
    if basis == 'since' and len(this) < 2:
        return {}
    last = this[-1]
    if not base[1]:
        return {}
    return dict(pct=round((last[1] / base[1] - 1) * 100, 2), basis=basis,
                base_date=base[0], asof=last[0], points=len(this) + (1 if prior else 0))
