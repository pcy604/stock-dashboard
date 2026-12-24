# -*- coding: utf-8 -*-
"""H3 정정 — 종목별 기여를 '주간 손익 ÷ 직전 자산'으로 세고(합 = 전략 주간수익의 합) 상위 종목을 막아 다시 돌린다."""
import json
from common import *
def contrib(X, r):
    P = X.P; C = P.get("close"); T = r["trades"].copy(); T["d"] = pd.to_datetime(T["날짜"]); G = dict(list(T.groupby("d"))); cash, u, last, E, c = 1., {}, {}, 1., {}; W = []
    for d in P.dates[P.dates >= T.d.min()]:
        row = C.loc[d]; E0 = E; v0 = {k: n * last.get(k, 0) for k, n in u.items()}; fl = {}
        for t in (G[d].itertuples() if d in G else []):
            k = t.코드
            if t.구분 in ("매도", "덜기"): n = u.get(k, 0) if t.구분 == "매도" else min(t.금액비중 / 100 * E0 / t.가격, u.get(k, 0)); m = n * t.가격 * .997; u[k] = u.get(k, 0) - n
            else: a = t.금액비중 / 100 * E0; m = -a * 1.003; u[k] = u.get(k, 0) + a / t.가격
            cash += m; fl[k] = fl.get(k, 0) + m
        u = {k: n for k, n in u.items() if n > 1e-12 or k in fl}
        for k in u: last[k] = row[k] if np.isfinite(row[k]) else last.get(k, 0)
        E = cash + sum(n * last[k] for k, n in u.items())
        for k in set(v0) | set(fl): c[k] = c.get(k, 0) + (u.get(k, 0) * last.get(k, 0) - v0.get(k, 0) + fl.get(k, 0)) / E0
        W.append(E / E0 - 1)
    return pd.Series(c).sort_values(ascending=False), sum(W)
X = KR(); M = FD.matrix(X.P, ["turn", "or10"]); n = np.array(X.P.syms); o = {}
for nm, F in (("v1.9", M["turn"]), ("v2.0안", M["or10"])):
    r = run(X, F, full=True); g, tot = contrib(X, r); o[nm] = dict(sum=float(g.sum()), weekly=float(tot), syms=len(g), pos=int((g > 0).sum()), top=[(X.P.names.get(k, k), round(float(v) * 100, 1)) for k, v in g.head(10).items()], share={i: float(g.head(i).sum() / g.sum()) for i in (3, 5, 10)}, drop={i: run(X, F, block=np.broadcast_to(np.isin(n, list(g.index[:i])), F.shape)) for i in (1, 3, 5, 10)}, drop_losers={i: run(X, F, block=np.broadcast_to(np.isin(n, list(g.index[-i:])), F.shape)) for i in (3, 10)})
o["bench"] = st(X.bench[X.bench.index >= "2017-06-01"]); o["H3"] = o["v1.9"]["drop"][10]["CAGR"] > o["bench"]["CAGR"]; json.dump(o, open(f"{OUT}/concentration.json", "w"), ensure_ascii=False, indent=1, default=str)
for k in ("v1.9", "v2.0안"): d = o[k]; print(k, "합", round(d["sum"], 3), "검산", round(d["weekly"], 3), d["syms"], d["pos"], d["top"], {a: round(b, 2) for a, b in d["share"].items()}, "상위 제거", {a: f(b) for a, b in d["drop"].items()}, "하위 제거", {a: f(b) for a, b in d["drop_losers"].items()})
print("H3", o["H3"])
