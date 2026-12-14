# -*- coding: utf-8 -*-
"""리버모어E 고원 격자 (2026-12-14) — 1위(25% 시험 → 신고가 주 & +5·10·15% 에 25%, 종목 상한 20%, 주당 신규 2)가
뾰족한 점인지: 첫 매수 {20,25,33%} × 상한 {15,20,25%} × 단계 {3·6·9, 5·10·15, 10·20·30%} × 주당 신규 {1,2,3} = 81 × 매도 2종.
비교: 현행 사이징(22.69% / −26.30%, 매도 2종 중앙) 과 v1.9(14.68% / −30.94%). 출력 results/step3_pyramid_grid_KR.json·csv"""
import copy, itertools, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step3_search as S3, step3_sizing as SZ  # noqa: E402
UQ, ROOT = S3.UQ, S3.ROOT

def main():
    t0 = time.time(); P = UQ._panel("KR")
    base = UQ._fill(UQ.PRESETS[S3.V19], "KR"); base = dict(base, start="2017-06-01", end="2026-12-31", cost=S3.COST["KR"])
    liq = [f for f in base["filters"] if f["field"] == "marcap"]
    buy = liq + [dict(field="vol:26", op="pct<=", value=0.6), dict(field="rev_yoy", op=">=", value=20)]
    rows = []
    for init, cap, steps, mn in itertools.product((0.2, 0.25, 0.33), (0.15, 0.2, 0.25), ((3, 6, 9), (5, 10, 15), (10, 20, 30)), (1, 2, 3)):
        per = []
        for ex in SZ.EXITS.values():
            e = dict(copy.deepcopy(base["entry"]), init=init, pyramid=[[s, round((1 - init) / 3, 4)] for s in steps], on="nh", cap=cap)
            r = UQ.run_raw("KR", dict(copy.deepcopy(base), filters=copy.deepcopy(buy), logic="", exit=copy.deepcopy(ex), entry=e, max_pos=10, max_new=mn), P)
            per.append(SZ.stats(r["equity"]))
        d = pd.DataFrame(per)
        rows.append(dict(init=init, cap=cap, steps="·".join(map(str, steps)), max_new=mn, CAGR=round(d.CAGR.median(), 2), MDD=round(d.MDD.median(), 2), Calmar=round(d.Calmar.median(), 3)))
    T = pd.DataFrame(rows)
    T["beats_now"] = (T.CAGR > 22.69) & (T.MDD > -26.30); T["beats_v19"] = (T.CAGR > 14.68) & (T.MDD > -30.94)
    T.to_csv(os.path.join(ROOT, "results", "step3_pyramid_grid_KR.csv"), index=False)
    out = dict(n=len(T), beat_now=round(T.beats_now.mean(), 3), beat_v19=round(T.beats_v19.mean(), 3),
               median=dict(CAGR=T.CAGR.median(), MDD=T.MDD.median(), Calmar=T.Calmar.median()), p10_calmar=T.Calmar.quantile(.1),
               by={c: T.groupby(c)[["CAGR", "MDD", "Calmar", "beats_now"]].median().round(3).reset_index().to_dict("records") for c in ("init", "cap", "steps", "max_new")},
               sec=round(time.time() - t0))
    json.dump(out, open(os.path.join(ROOT, "results", "step3_pyramid_grid_KR.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
    print(json.dumps({k: out[k] for k in ("n", "beat_now", "beat_v19", "median", "p10_calmar", "sec")}, ensure_ascii=False, default=float))
    for c, v in out["by"].items(): print(c); print(pd.DataFrame(v).to_string(index=False))

if __name__ == "__main__":
    main()
