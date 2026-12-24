# -*- coding: utf-8 -*-
"""H1·H7 — 가짜 문. python placebo.py KR|US 시작 횟수"""
import sys, json, numpy as np
from common import *
def episodes(T, pool):
    out = []
    for j in np.flatnonzero((T == 1).any(0)):
        z = np.flatnonzero(np.diff(np.concatenate([[0], (T[:, j] == 1).astype(int), [0]])))
        for a, b in zip(z[::2], z[1::2]):
            k = np.flatnonzero(pool[a:b, j])
            if len(k): out.append((a + k[0], b))
    return out
def main(m, start, n):
    X = KR() if m == "KR" else US(); P = X.P; T = np.nan_to_num(X.orig.values); cov = P.get("op_yoy").notna().values | (P.get("oi_g").notna().values)
    pool = (P.get("marcap").values >= X.floor) & (P.get("rs").values >= 80); cand = pool & cov & (T == 0); E = [e for e in episodes(T, pool) if P.dates[e[1] - 1] >= pd.Timestamp(start)]; C = {t: np.flatnonzero(cand[t]) for t in {e[0] for e in E}}
    real = run(X, None, start); rng = np.random.default_rng(3); R = []
    for i in range(n):
        F = np.zeros_like(T)
        for a, b in E:
            if len(C[a]): F[a:b, rng.choice(C[a])] = 1
        R.append(run(X, F, start))
    c, k = np.array([r["CAGR"] for r in R]), np.array([r["Calmar"] for r in R]); o = dict(market=m, start=start, n=n, episodes=len(E), real=real, cagr_pct=[float(np.percentile(c, q)) for q in (5, 25, 50, 75, 95, 99, 100)], p_cagr=float((1 + (c >= real["CAGR"]).sum()) / (n + 1)), p_calmar=float((1 + (k >= real["Calmar"]).sum()) / (n + 1)), mdd_med=float(np.median([r["MDD"] for r in R])), all=[round(float(v), 2) for v in c])
    o["ok"] = o["p_cagr"] <= .05 and o["p_calmar"] <= .05; json.dump(o, open(f"{OUT}/placebo_{m}_{start[:4]}.json", "w"), ensure_ascii=False); print(m, start, "에피소드", len(E), "실제", f(real), "가짜 5·25·50·75·95·99·최대", [round(v, 1) for v in o["cagr_pct"]], "MDD중앙", round(o["mdd_med"]), "p", round(o["p_cagr"], 3), round(o["p_calmar"], 3), "통과" if o["ok"] else "탈락", flush=True)
main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
