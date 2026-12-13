# -*- coding: utf-8 -*-
"""Step 3 비중 설계 — 현금 40% 문제 (2026-12-14, 차니: "최대 100% ~ 최소 30% 로 유연하게, 주별 매수 % 도 최적값")

진단(같은 날): 새 전략 평균 주식 비중 60.7% = ① 첫 매수 한 칸의 50%(불타기 못 하면 5% 에 머묾, 보유 시 종목당 7.8%)
  ② 빈 칸(평균 8종목, 10칸 꽉 찬 주 53%) ③ 약세 게이트(의도된 방어).
축(한국 새 전략 매수 = 변동성 ≤ p60 & 매출 YoY ≥ 20, 매도 M1 고점−20%+10주선 · M2 고점−15%+10주선 둘 다):
  · 첫 매수·불타기: 0.5 + [+10% 25%, +20% 25%](현행) · 0.5 + [+5% 25%, +10% 25%] · 0.75 + [+10% 25%] · 1.0(불타기 없음)
  · 종목 수: 7 · 10 · 12 · 15
  · 주당 신규 매수 수(max_new): 제한 없음 · 1 · 2 · 3   → 주당 매수 % ≈ max_new × 첫 매수 ÷ 종목 수
  · 남는 현금(엔진 밖 사후 계산, 주별): 그대로(0%) · 연 2.5% 이자 · 전부 지수 대기 · 주식 30% 바닥까지만 지수(나머지 이자)
    지수 = 코스피(UQ._index), 대기분 변동 때 편도 0.1% 비용.
판정: M1·M2 중앙값으로 v1.9(현금 0% 기준 14.68% / −30.94%) 및 출발점(현행 사이징) 대비 CAGR·MDD.
출력: results/step3_sizing_KR.json · .csv
"""
import copy
import itertools
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step3_search as S3  # noqa: E402

UQ, ROOT = S3.UQ, S3.ROOT
M = "KR"
SIZING = {
    "0.5+[10,20]": dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
    "0.5+[5,10]": dict(init=0.5, pyramid=[[5, 0.25], [10, 0.25]]),
    "0.75+[10]": dict(init=0.75, pyramid=[[10, 0.25]]),
    "1.0": dict(init=1.0, pyramid=[]),
}
NPOS = [7, 10, 12, 15]
NEW = [None, 1, 2, 3]
EXITS = {
    "M1": dict(stop=0, trail=[[0, 20]], cooldown=2, min_hold=0, signals=[dict(type="ma_break", n=10)]),
    "M2": dict(stop=0, trail=[[0, 15]], cooldown=2, min_hold=0, signals=[dict(type="ma_break", n=10)]),
}
CASH = ["현금0%", "이자2.5%", "전부지수", "바닥30%"]
RF = 0.025


def stats(eq):
    eq = eq.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    mdd = (eq / eq.cummax() - 1).min()
    r = eq.pct_change().dropna()
    return dict(CAGR=round(cagr * 100, 2), MDD=round(mdd * 100, 2), Calmar=round(cagr / abs(mdd), 3) if mdd < 0 else None,
                Sharpe=round(r.mean() / r.std() * np.sqrt(52), 3) if r.std() > 0 else None)


def with_cash(eq, ex, idx, mode):
    """엔진 자본곡선(현금 0% 수익) 위에 남는 현금의 수익을 얹는다. 주 t 의 현금 비중 = 1 − ex(t−1)."""
    r = eq.pct_change().fillna(0)
    e = ex.shift(1).fillna(0).clip(0, 1)
    c = 1 - e
    ri = idx.reindex(eq.index).ffill().pct_change().fillna(0)
    rf = (1 + RF) ** (1 / 52) - 1
    if mode == "현금0%":
        return eq
    if mode == "이자2.5%":
        add = c * rf
    elif mode == "전부지수":
        k = c
        add = k * ri - k.diff().abs().fillna(0) * 0.001
    else:  # 바닥30%
        k = (0.30 - e).clip(lower=0)
        add = k * ri + (c - k) * rf - k.diff().abs().fillna(0) * 0.001
    return (1 + r + add).cumprod() * eq.iloc[0]


def main():
    t0 = time.time()
    P = UQ._panel(M)
    idx = UQ._index("KOSPI")
    base = UQ._fill(UQ.PRESETS[S3.V19], M)
    base = dict(base, start="2017-06-01", end="2026-12-31", cost=S3.COST[M])
    liq = [f for f in base["filters"] if f["field"] == "marcap"]
    buy = liq + [dict(field="vol:26", op="pct<=", value=0.6), dict(field="rev_yoy", op=">=", value=20)]
    rv = UQ.run_raw(M, copy.deepcopy(base), P)
    V = {mode: stats(with_cash(rv["equity"], rv["exposure"], idx, mode)) for mode in CASH}
    V_ex = round(float(rv["exposure"].mean()) * 100, 1)
    rows = []
    for (sz, s), npos, mn in itertools.product(SIZING.items(), NPOS, NEW):
        per = {mode: [] for mode in CASH}
        exs = []
        for en, ex in EXITS.items():
            spec = dict(copy.deepcopy(base), filters=copy.deepcopy(buy), logic="", exit=copy.deepcopy(ex),
                        entry=dict(copy.deepcopy(base["entry"]), **copy.deepcopy(s)), max_pos=npos, max_new=mn)
            r = UQ.run_raw(M, spec, P)
            exs.append(float(r["exposure"].mean()))
            for mode in CASH:
                per[mode].append(stats(with_cash(r["equity"], r["exposure"], idx, mode)))
        for mode in CASH:
            d = pd.DataFrame(per[mode])
            rows.append(dict(sizing=sz, max_pos=npos, max_new=mn if mn else 0, cash=mode,
                             week_buy_pct=round(100 * (mn or npos) * s["init"] / npos, 1),
                             avg_stock_pct=round(100 * np.mean(exs), 1),
                             CAGR=round(d.CAGR.median(), 2), MDD=round(d.MDD.median(), 2), Calmar=round(d.Calmar.median(), 3),
                             Sharpe=round(d.Sharpe.median(), 3),
                             M1_CAGR=per[mode][0]["CAGR"], M1_MDD=per[mode][0]["MDD"], M2_CAGR=per[mode][1]["CAGR"], M2_MDD=per[mode][1]["MDD"]))
        print(sz, npos, mn, rows[-4]["CAGR"], rows[-4]["MDD"], rows[-4]["avg_stock_pct"], round(time.time() - t0), flush=True)
    T = pd.DataFrame(rows)
    O = T[(T.sizing == "0.5+[10,20]") & (T.max_pos == 10) & (T.max_new == 0)].set_index("cash")
    T["beats_v19"] = T.apply(lambda r: r.CAGR > V["현금0%"]["CAGR"] and r.MDD > V["현금0%"]["MDD"], axis=1)
    T["beats_origin"] = T.apply(lambda r: r.CAGR > O.loc["현금0%", "CAGR"] and r.MDD > O.loc["현금0%", "MDD"], axis=1)
    T.to_csv(os.path.join(ROOT, "results", "step3_sizing_KR.csv"), index=False)
    out = dict(v19=V, v19_avg_stock_pct=V_ex, origin=O.reset_index().to_dict("records"), n_runs=len(T) // len(CASH) * len(EXITS) + 1,
               by_axis={c: T.groupby([c, "cash"]).agg(cagr=("CAGR", "median"), mdd=("MDD", "median"), calmar=("Calmar", "median"),
                                                     stock=("avg_stock_pct", "median"), beat=("beats_origin", "mean"))
                        .round(3).reset_index().to_dict("records") for c in ("sizing", "max_pos", "max_new")},
               top=T.sort_values("Calmar", ascending=False).head(20).to_dict("records"),
               sec=round(time.time() - t0))
    with open(os.path.join(ROOT, "results", "step3_sizing_KR.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=float)
    print("done", out["n_runs"], out["sec"], flush=True)


if __name__ == "__main__":
    main()
