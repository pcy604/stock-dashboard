# -*- coding: utf-8 -*-
"""탐색(등록 밖) — 공시 뒤 n주 이내에만 산다: 기간·시장·종목 10% 무작위 제외로 확인."""
import sys, json
from common import *
m = sys.argv[1]; o = {}; W = (4, 6, 8, 10, 13)
if m == "KR": X = KR(); M = FD.matrix(X.P, ["turn"]); T, age = np.nan_to_num(M["turn"]), M["age"]; S = {"2017-06~": ("2017-06-01", None), "2010-05~2017-05": ("2010-05-03", "2017-05-29")}
else:
    X = US(); T = np.nan_to_num(X.orig.values); h = np.zeros(T.shape, bool)      # 새 공시 = 재무 값이 바뀐 주
    for c in ("op_yoy", "oi_g", "rev_yoy", "psr"):
        if c == "psr": continue
        v = np.nan_to_num(X.P.get(c).values, nan=-9e9); h[1:] |= v[1:] != v[:-1]
    age = np.zeros(T.shape, "float32"); a = np.full(T.shape[1], 99.)
    for t in range(len(T)): a = np.where(h[t], 0, a + 1); age[t] = a
    S = {"2015~": ("2015-01-05", None)}
n = len(X.P.syms); rng = np.random.default_rng(5); B = [np.broadcast_to(rng.random(n) < .1, T.shape) for _ in range(40)]
for s, (a, b) in S.items():
    g = lambda F, bl=None: st(run(X, F, a, bl, True)["equity"][:b]); o[s] = dict(base=g(T), **{f"{w}주": g(np.where(age <= w, T, 0)) for w in W}); F8 = np.where(age <= 8, T, 0); p = [(g(T, x), g(F8, x)) for x in B]; o[s]["짝비교"] = dict(win_cagr=float(np.mean([y["CAGR"] > x["CAGR"] for x, y in p])), win_calmar=float(np.mean([y["Calmar"] > x["Calmar"] for x, y in p])), med=[float(np.median([z[i]["CAGR"] for z in p])) for i in (0, 1)], mdd=[float(np.median([z[i]["MDD"] for z in p])) for i in (0, 1)])
json.dump(o, open(f"{OUT}/fresh_{m}.json", "w"), ensure_ascii=False, indent=1)
for s, v in o.items(): print(m, s, {k: (f(x) if "CAGR" in x else {a: np.round(b, 2).tolist() for a, b in x.items()}) for k, x in v.items()})
