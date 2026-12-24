# -*- coding: utf-8 -*-
"""탐색(등록 밖) — 운의 크기: 종목 10%를 무작위로 못 사게 막고 100번 · 시작 주 · 칸 수. 그리고 언제 안 통했나."""
import json
from common import *
X = KR(); P = X.P; M = FD.matrix(P, ["turn", "or10", "age"][:2]); n = len(P.syms); sh = M["turn"].shape; o = {}; rng = np.random.default_rng(5); B = [np.broadcast_to(rng.random(n) < .1, sh) for _ in range(100)]; q = lambda v: [round(float(np.percentile(v, p)), 1) for p in (5, 25, 50, 75, 95)]
for nm, F in (("v1.9", M["turn"]), ("v2.0안(OR oi_g≥10)", M["or10"])):
    R = [run(X, F, block=b) for b in B]; o[nm] = dict(cagr=q([r["CAGR"] for r in R]), mdd=q([r["MDD"] for r in R]), base=run(X, F), sd=float(np.std([r["CAGR"] for r in R])))
o["start"] = {d: run(X, M["turn"], d) for d in ("2017-01-02", "2017-03-06", "2017-09-04", "2018-01-08", "2018-07-02", "2019-01-07", "2020-01-06", "2021-01-04")}
r = run(X, M["turn"], full=True); e = r["equity"].dropna(); w = e.pct_change().dropna(); b = X.bench.reindex(e.index).pct_change().fillna(0); o["year"] = {int(y): (round(float((1 + w[w.index.year == y]).prod() - 1) * 100, 1), round(float((1 + b[b.index.year == y]).prod() - 1) * 100, 1)) for y in sorted(set(w.index.year))}
T = r["trades"].reset_index(drop=True); age = FD.matrix(P, ["turn"])["age"]; pos = {s: i for i, s in enumerate(P.syms)}; dt = {d: i for i, d in enumerate(P.dates)}; sm = P.sym_market.drop_duplicates("sym", keep="last").set_index("sym").market; rows = []; op = {}
for t in T.itertuples():
    if t.구분 == "매수": op[t.코드] = t
    elif t.구분 == "매도" and t.코드 in op: z = op.pop(t.코드); d = pd.Timestamp(z.날짜); i = P.dates.searchsorted(d, side="right") - 1; rows.append(dict(sym=z.코드, d=d, out=pd.Timestamp(t.날짜), ret=t.수익률, age=float(age[max(i - 1, 0), pos[z.코드]]), mkt=str(sm.get(z.코드)), mon=d.month))
Z = pd.DataFrame(rows); s = lambda g: dict(n=len(g), mean=round(float(g.ret.mean()), 1), med=round(float(g.ret.median()), 1), win=round(float((g.ret > 0).mean() * 100)), big=int((g.ret >= 50).sum()))
o["all"] = s(Z); o["age"] = {str(k): s(g) for k, g in Z.groupby(pd.cut(Z.age, [-1, 2, 5, 8, 13, 30])) if len(g)}; o["mkt"] = {k: s(g) for k, g in Z.groupby("mkt")}; o["season"] = {k: s(g) for k, g in Z.groupby(Z.mon.map(lambda m: "4분기 발표(3~4월)" if m in (3, 4) else "1분기(5~7월)" if m in (5, 6, 7) else "2분기(8~10월)" if m in (8, 9, 10) else "3분기(11~2월)"))}
pool = (P.get("marcap").values >= 1e11) & (P.get("rs").values >= 80) & (np.nan_to_num(M["turn"]) == 1); c = pd.Series(pool.sum(1), P.dates); o["cands"] = c["2004":].groupby(lambda t: t.year).mean().round(1).to_dict(); Z["c"] = [float(c.asof(d)) for d in Z.d]; o["by_c"] = {str(k): s(g) for k, g in Z.groupby(pd.qcut(Z.c, 3))}
k = X.bench.rolling(40).mean().shift(1); up = (X.bench.shift(1) > k); Z["up"] = [bool(up.asof(d)) for d in Z.d]; o["trend"] = {("코스피 40주선 위" if k else "아래"): s(g) for k, g in Z.groupby("up")}; ps = np.sort(Z.ret.values)[::-1]; o["share"] = dict(n=len(ps), top5=float(ps[:5].sum() / ps.sum()), top10=float(ps[:10].sum() / ps.sum()))
json.dump(o, open(f"{OUT}/luck.json", "w"), ensure_ascii=False, indent=1, default=str)
for a, v in o.items(): print(a, {x: (f(y) if isinstance(y, dict) and "CAGR" in y else y) for x, y in v.items()} if isinstance(v, dict) else v)
