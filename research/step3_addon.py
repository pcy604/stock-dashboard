# -*- coding: utf-8 -*-
"""Step 3 추가 — 대가 빈칸 얹기: 돌파 직전 자리 · 이익 가속 · 거래량 확인 (2026-12-14, 차니 요청)

출발 = 한국 Step 3 1위 매수(변동성 ≤ p60 & 매출 YoY ≥ 20). 한 점에서만 재지 않으려고 매도 3종에서 같이 잰다:
  M1 고점 −20% + 10주선 이탈(1위) · M2 고점 −15% + 10주선 · M3 고점 −20% + 20주선.
얹는 조건(각각 여러 값 — 곡선의 모양을 본다):
  A 52주 고점 근처  dist_hi:52 ≥ −5/−10/−15/−20/−25 %   ·  A* 52주 신고가 주(nh:52 = 1)
  B 이익 가속       acc = 1 · 영업익 YoY ≥ p70/p80/p90 · 매출 QoQ > 0 · 이익 개선폭 ≥ p70/p80
  C 거래량 확인     vol_x:20 ≥ 1.2/1.5/2.0 (그 주 거래량 ÷ 20주 평균)
  조합: 각 계열 대표값(A −15 · B acc · C 1.5)과 그 이웃끼리 A+B · A+C · B+C · A+B+C
판정: 매도 3종 **중앙값**이 출발점(같은 매도 3종 중앙값)과 v1.9 를 CAGR·MDD 둘 다 이기는가 +
      계열 안 이웃 값들도 같은 쪽인가(고원). 비용 편도 0.5%. 전 기간·전 종목.
출력: results/step3_addon_KR.json · results/step3_addon_KR.csv
"""
import copy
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
EXITS = {
    "M1 고점-20%+10주선": dict(stop=0, trail=[[0, 20]], cooldown=2, min_hold=0, signals=[dict(type="ma_break", n=10)]),
    "M2 고점-15%+10주선": dict(stop=0, trail=[[0, 15]], cooldown=2, min_hold=0, signals=[dict(type="ma_break", n=10)]),
    "M3 고점-20%+20주선": dict(stop=0, trail=[[0, 20]], cooldown=2, min_hold=0, signals=[dict(type="ma_break", n=20)]),
}
ADD = {
    "A": [(f"52주고점 −{x}% 이내", [dict(field="dist_hi:52", op=">=", value=-x)]) for x in (5, 10, 15, 20, 25)]
         + [("52주 신고가 주", [dict(field="nh:52", op="==", value=1)])],
    "B": [("이익가속(acc)", [dict(field="acc", op="==", value=1)])]
         + [(f"영업익YoY≥p{int(q * 100)}", [dict(field="op_yoy", op="pct>=", value=q)]) for q in (0.7, 0.8, 0.9)]
         + [("매출QoQ>0", [dict(field="rev_qoq", op=">", value=0)])]
         + [(f"이익개선폭≥p{int(q * 100)}", [dict(field="oi_g", op="pct>=", value=q)]) for q in (0.7, 0.8)],
    "C": [(f"거래량≥{x}배", [dict(field="vol_x:20", op=">=", value=x)]) for x in (1.2, 1.5, 2.0)],
}


def main():
    t0 = time.time()
    P = UQ._panel(M)
    base = UQ._fill(UQ.PRESETS[S3.V19], M)
    base = dict(base, start="2017-06-01", end="2026-12-31", cost=S3.COST[M])
    liq = [f for f in base["filters"] if f["field"] == "marcap"]
    core = [dict(field="vol:26", op="pct<=", value=0.6), dict(field="rev_yoy", op=">=", value=20)]
    rows = []

    def run(fam, name, extra):
        res = []
        for en, ex in EXITS.items():
            s = dict(copy.deepcopy(base), filters=liq + copy.deepcopy(core) + copy.deepcopy(extra), logic="", exit=copy.deepcopy(ex))
            st = UQ.run_raw(M, s, P)["stats"]
            g = lambda k: float(st[k]) if st.get(k) is not None and st[k] == st[k] else np.nan
            res.append(dict(exit=en, CAGR=g("CAGR"), MDD=g("MDD"), Calmar=g("Calmar"), Sharpe=g("Sharpe"),
                            sells=int(st.get("매도건수") or 0)))
        d = pd.DataFrame(res)
        row = dict(family=fam, name=name, CAGR=round(d.CAGR.median(), 2), MDD=round(d.MDD.median(), 2),
                   Calmar=round(d.Calmar.median(), 3), Sharpe=round(d.Sharpe.median(), 3), sells=int(d.sells.median()),
                   **{f"{r['exit'][:2]}_CAGR": round(r["CAGR"], 2) for r in res},
                   **{f"{r['exit'][:2]}_MDD": round(r["MDD"], 2) for r in res})
        rows.append(row)
        print(fam, name, row["CAGR"], row["MDD"], row["Calmar"], round(time.time() - t0), flush=True)
        return row

    v19 = UQ.run_raw(M, copy.deepcopy(base), P)["stats"]
    V = dict(CAGR=round(float(v19["CAGR"]), 2), MDD=round(float(v19["MDD"]), 2), Calmar=round(float(v19["Calmar"]), 3))
    O = run("출발", "새 전략(추가 없음)", [])
    for fam, opts in ADD.items():
        for name, ex in opts:
            run(fam, name, ex)
    pick = {k: dict(ADD[k])[n] for k, n in (("A", "52주고점 −15% 이내"), ("B", "이익가속(acc)"), ("C", "거래량≥1.5배"))}
    nb = {"A": ["52주고점 −10% 이내", "52주고점 −20% 이내"], "B": ["영업익YoY≥p80"], "C": ["거래량≥1.2배", "거래량≥2.0배"]}
    combos = [("A", "B"), ("A", "C"), ("B", "C"), ("A", "B", "C")]
    for cb in combos:
        run("+".join(cb), " + ".join(n for k in cb for n, e in ADD[k] if e == pick[k]), [f for k in cb for f in pick[k]])
        for k in cb:                                     # 이웃: 한 계열만 이웃 값으로 바꿔서
            for alt in nb[k]:
                ex = [f for kk in cb for f in (dict(ADD[k])[alt] if kk == k else pick[kk])]
                run("+".join(cb) + " 이웃", " + ".join(alt if kk == k else [n for n, e in ADD[kk] if e == pick[kk]][0] for kk in cb), ex)
    T = pd.DataFrame(rows)
    T["beats_origin"] = (T.CAGR > O["CAGR"]) & (T.MDD > O["MDD"])
    T["beats_v19"] = (T.CAGR > V["CAGR"]) & (T.MDD > V["MDD"])
    T.to_csv(os.path.join(ROOT, "results", "step3_addon_KR.csv"), index=False)
    out = dict(v19=V, origin=O, rows=T.to_dict("records"), n_runs=len(T) * len(EXITS) + 1, sec=round(time.time() - t0))
    with open(os.path.join(ROOT, "results", "step3_addon_KR.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=float)
    print("done", out["n_runs"], out["sec"], flush=True)


if __name__ == "__main__":
    main()
