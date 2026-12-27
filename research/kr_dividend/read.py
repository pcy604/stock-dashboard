"""stored.py 결과 → 전략마다 시작 해부터의 성적과 같은 기간 지수. python read.py 결과파일... → DataFrame(출력 = 저장값과 비교)"""
import gzip, json, sys; sys.path[:0] = ["research", "."]
import numpy as np, pandas as pd, exhaustive_years as Y, lab_real as L, lab_start as LS
def load(ps):
    R, B, er = [], None, 0
    for p in ps:
        for l in (gzip.open if p.endswith("gz") else open)(p, "rt", encoding="utf-8"):
            r = json.loads(l); B = r.get("b") or B
            if "err" in r: er += 1
            else: R.append(r)
    J = json.load(open("results/lab_real/KR.json")); ys = J["years"]; A = {c: np.zeros((len(R), len(ys))) for c in Y.COLS}
    for i, r in enumerate(R):
        for a, v in r["y"].items():
            for k, c in enumerate(Y.COLS): A[c][i, ys.index(int(a))] = v[k]
    BA = {c: np.array([[B[str(a)][k] for a in ys]]) for k, c in enumerate(Y.COLS[:4])}; BA["n"] = np.zeros((1, len(ys)))
    t = L.read("KR").drop_duplicates("uid").set_index("uid").reindex([r["u"] for r in R]).reset_index(); y0 = t.y0.to_numpy(int); D = t[["uid", "y0", "CAGR", "MDD", "매도", "BM_CAGR", "BM_MDD"]].copy()
    for s in np.unique(y0):
        i = np.flatnonzero(y0 == s); dy = Y.span_days(J, int(s), ys[-1]); c, d, n = Y.period({k: v[i] for k, v in A.items()}, ys, int(s), ys[-1], dy); e, g, _ = Y.period(BA, ys, int(s), ys[-1], dy)
        for k, v in dict(c=c, d=d, n=n, bc=np.full(len(i), e[0]), bd=np.full(len(i), g[0])).items(): D.loc[i, k] = v
    return D, er
if __name__ == "__main__":
    D, er = load(sys.argv[1:]); print("줄", len(D), "오류", er, "중복", int(D.uid.duplicated().sum()))
    k = D["매도"] >= 30; a = k & (D.CAGR > D.BM_CAGR); b = (D.n >= 30) & (D.c > D.bc)
    print("저장값과의 차이", (D.c - D.CAGR).describe().round(3).to_dict()); print("수익률이 지수보다 높음", int(a.sum()), "→", int(b.sum())); print("우수(낙폭도)", int((a & (D.MDD > D.BM_MDD)).sum()), "→", int((b & (D.d > D.bd)).sum()))
