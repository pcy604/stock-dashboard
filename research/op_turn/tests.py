# -*- coding: utf-8 -*-
"""H3·H4·H5·H6 — 상위 종목 제거 · 지연 · 정의 이웃 · 상폐 재무 지우기."""
import json
from common import *
X = KR(); V = ["turn", "opm1", "opm3", "loss1", "niturn", "ttm", "qoq", "or10", "cov"]; M = FD.matrix(X.P, V); o = dict(panel=run(X), panel_10_17=None); r = run(X, M["turn"], full=True); o["base"] = B = st(r["equity"]); a, b = np.nan_to_num(M["turn"]), np.nan_to_num(X.orig.values); k = X.P.dates >= "2017-06-01"; o["agree"] = dict(both=int(((a == 1) & (b == 1))[k].sum()), new=int(((a == 1) & (b != 1))[k].sum()), lost=int(((a != 1) & (b == 1))[k].sum()))
T = r["trades"]; s = T[T["구분"].isin(["매도", "덜기"])].copy(); s["pnl"] = s["금액비중"] * s["수익률"] / (100 + s["수익률"]); g = s.groupby("코드").pnl.sum().sort_values(ascending=False); o["top"] = [(T[T["코드"] == c]["종목"].iloc[-1], round(float(v), 1)) for c, v in g.head(10).items()]; o["pnl_sum"] = float(g.sum()); n = np.array(X.P.syms); bl = lambda c: np.broadcast_to(np.isin(n, list(c)), M["turn"].shape)
o["drop"] = {i: run(X, M["turn"], block=bl(g.index[:i])) for i in (1, 3, 5, 10, 20)}; o["bench"] = st(X.bench[X.bench.index >= "2017-06-01"]); o["delay"] = {w: run(X, FD.matrix(X.P, ["turn"], w)["turn"]) for w in (1, 2, 4, 8)}
o["nb"] = {v: run(X, M[v]) for v in V[1:-1]} | {"공시8주": run(X, np.where(M["age"] <= 8, M["turn"], 0))}; o["cov_only"] = run(X, M["cov"]); o["off"] = run(X, "off"); d = M["turn"].copy(); d[:, X.dead] = 0; o["mask"] = run(X, d)
S = "2010-05-03"; z = {}
for nm, F in (("원래", M["turn"]), ("이웃 opm3", M["opm3"]), ("or10", M["or10"]), ("재무 있는 전체", M["cov"])): z[nm] = {p: st(run(X, F, S, full=True)["equity"][a:b]) for p, a, b in (("2010-05~2017-05", "2010-05", "2017-05"),)}
o["early"] = z; o["early_2006"] = run(X, M["turn"], "2004-05-03", full=True)["equity"].pipe(lambda e: {p: st(e[a:b]) for p, a, b in (("2004-05~2010-04", "2004-05", "2010-04"),)}); T.to_parquet(os.path.join(FD.CACHE, "trades17.parquet"))
o["ok"] = dict(H3=o["drop"][10]["CAGR"] > o["bench"]["CAGR"], H4=o["delay"][2]["CAGR"] >= .7 * B["CAGR"], H5=sum(v["Calmar"] >= .5 * B["Calmar"] for v in o["nb"].values()) >= 5, H6=abs(o["mask"]["CAGR"] - B["CAGR"]) <= 2)
json.dump(o, open(f"{OUT}/tests.json", "w"), ensure_ascii=False, indent=1, default=lambda v: v.item())
print("패널", f(o["panel"]), "새 원장", f(B), o["agree"], "코스피", f(o["bench"])); print("상위", o["top"], round(o["pnl_sum"], 1))
for k in ("drop", "delay", "nb"): print(k, {a: f(b) for a, b in o[k].items()})
print("재무있음만", f(o["cov_only"]), "조건없음", f(o["off"]), "상폐재무 지움", f(o["mask"])); print({a: {p: f(v) for p, v in b.items()} for a, b in z.items()}, {p: f(v) for p, v in o["early_2006"].items()}); print(o["ok"])
