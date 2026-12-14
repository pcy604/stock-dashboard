# -*- coding: utf-8 -*-
"""Step 3 불타기 방식 비교 — 현행 vs 리버모어식 (2026-12-14, 차니: "리버모어 전략이랑 좀 다른데 최선인가?")

현행: 첫 매수 한 칸의 50% → 진입가 대비 +10%·+20% 에 25%씩(고정 % 상승이 조건).
리버모어(How to Trade in Stocks 의 요지): 작은 시험 매수(약 1/5) → **맞았다는 확인이 나올 때마다** 같은 몫을 더함,
  기준은 진입가가 아니라 직전 매수가·새 고점(피벗) 돌파, 이기는 종목이 결국 가장 큰 비중이 된다.
엔진 옵션: on=gain(진입가 대비) · last(직전 매수가 대비 계단) · nh(그 주가 52주 신고가일 때만) · ma(n주선 위일 때만)
           cap = 불타기로 도달할 수 있는 종목 비중 상한(없으면 한 칸 = 1/종목 수).
고정: 한국 새 전략 매수(변동성 ≤ p60 & 매출 YoY ≥ 20) · 10종목 · 매도 M1(고점−20%+10주선)·M2(고점−15%+10주선) 중앙 ·
      주당 신규 매수 제한 없음 / 2종목 둘 다 · 비용 편도 0.5% · 남는 현금 0%(엔진) 와 연 2.5% 이자(사후) 둘 다.
출력: results/step3_pyramid_KR.json · .csv
"""
import copy
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step3_search as S3  # noqa: E402
import step3_sizing as SZ  # noqa: E402

UQ, ROOT = S3.UQ, S3.ROOT
M = "KR"
VAR = {
    "현행: 50% → +10·+20%에 25%씩": dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]], on="gain"),
    "이른 현행: 50% → +5·+10%에 25%씩": dict(init=0.5, pyramid=[[5, 0.25], [10, 0.25]], on="gain"),
    "불타기 없음: 100%": dict(init=1.0, pyramid=[], on="gain"),
    "오닐식 역피라미드: 50% → +2.5% 30% → +5% 20%": dict(init=0.5, pyramid=[[2.5, 0.3], [5, 0.2]], on="gain"),
    "리버모어A: 20% → 직전 매수가 +5%마다 20%": dict(init=0.2, pyramid=[[5, 0.2]] * 4, on="last"),
    "리버모어B: 20% → 직전 매수가 +10%마다 20%": dict(init=0.2, pyramid=[[10, 0.2]] * 4, on="last"),
    "리버모어C: 25% → 신고가 주 & +5·10·15%에 25%": dict(init=0.25, pyramid=[[5, 0.25], [10, 0.25], [15, 0.25]], on="nh"),
    "리버모어D(큰 몫): 20% → 직전+10%마다 20%, 상한 20%": dict(init=0.2, pyramid=[[10, 0.2]] * 4, on="last", cap=0.2),
    "리버모어E(큰 몫): 25% → 신고가 & +5·10·15%, 상한 20%": dict(init=0.25, pyramid=[[5, 0.25], [10, 0.25], [15, 0.25]], on="nh", cap=0.2),
    "추세확인형: 50% → 10주선 위 & +10·+20%": dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]], on="ma", ma=10),
}


def main():
    t0 = time.time()
    P = UQ._panel(M)
    idx = UQ._index("KOSPI")
    base = UQ._fill(UQ.PRESETS[S3.V19], M)
    base = dict(base, start="2017-06-01", end="2026-12-31", cost=S3.COST[M])
    liq = [f for f in base["filters"] if f["field"] == "marcap"]
    buy = liq + [dict(field="vol:26", op="pct<=", value=0.6), dict(field="rev_yoy", op=">=", value=20)]
    rows = []
    for vn, ent in VAR.items():
        for mn in (None, 2):
            per0, per1, exs, sells, adds, tops = [], [], [], [], [], []
            for en, ex in SZ.EXITS.items():
                e = dict(copy.deepcopy(base["entry"]), cap=None, ma=10)
                e.update(copy.deepcopy(ent))
                spec = dict(copy.deepcopy(base), filters=copy.deepcopy(buy), logic="", exit=copy.deepcopy(ex), entry=e, max_pos=10, max_new=mn)
                r = UQ.run_raw(M, spec, P)
                per0.append(SZ.stats(r["equity"]))
                per1.append(SZ.stats(SZ.with_cash(r["equity"], r["exposure"], idx, "이자2.5%")))
                exs.append(float(r["exposure"].mean()))
                t = r["trades"]
                sells.append(int((t["구분"] == "매도").sum()))
                adds.append(int((t["구분"] == "불타기").sum()))
                s = t[t["구분"] == "매도"].copy()
                s["w"] = pd.to_numeric(s["금액비중"], errors="coerce")
                tops.append(float(s["w"].quantile(0.9)) * 100 if len(s) else float("nan"))
            d0, d1 = pd.DataFrame(per0), pd.DataFrame(per1)
            rows.append(dict(variant=vn, max_new=mn or 0, avg_stock_pct=round(100 * sum(exs) / len(exs), 1),
                             CAGR=round(d0.CAGR.median(), 2), MDD=round(d0.MDD.median(), 2), Calmar=round(d0.Calmar.median(), 3),
                             CAGR_mmf=round(d1.CAGR.median(), 2), MDD_mmf=round(d1.MDD.median(), 2), Calmar_mmf=round(d1.Calmar.median(), 3),
                             sells=int(sum(sells) / len(sells)), adds=int(sum(adds) / len(adds)),
                             sell_weight_p90=round(sum(tops) / len(tops), 1),
                             M1=f"{per0[0]['CAGR']}/{per0[0]['MDD']}", M2=f"{per0[1]['CAGR']}/{per0[1]['MDD']}"))
            print(vn, mn, rows[-1]["CAGR"], rows[-1]["MDD"], rows[-1]["Calmar"], rows[-1]["avg_stock_pct"], round(time.time() - t0), flush=True)
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(ROOT, "results", "step3_pyramid_KR.csv"), index=False)
    with open(os.path.join(ROOT, "results", "step3_pyramid_KR.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(rows=rows, n_runs=len(rows) * len(SZ.EXITS), sec=round(time.time() - t0)), fh, ensure_ascii=False, indent=1, default=float)
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
