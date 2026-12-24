# -*- coding: utf-8 -*-
"""H2 — 공시 뒤 초과수익: 상태별 · RS≥80 안 · 시기별."""
import json
from common import *
X = KR(); P = X.P; q = FD.quarters(); C = P.get("close").values; cl = pd.DataFrame(C).ffill(limit=13).values; mc, rs = P.get("marcap").values, P.get("rs").values; dv = P.dates.values.astype("datetime64[ns]"); pos = {s: i for i, s in enumerate(P.syms)}
i = np.searchsorted(dv, q.known.values.astype("datetime64[ns]"), side="left"); j = q.sym.map(pos).fillna(-1).astype(int).values; k = (i < len(dv) - 1) & (j >= 0) & (q["cov"].values == 1); q, i, j = q[k].reset_index(drop=True), i[k], j[k]; age = (dv[i] - q.known.values.astype("datetime64[ns]")) / np.timedelta64(1, "D"); M = FD.matrix(P, ["cov"])["cov"]; U = (mc >= 1e11) & (M == 1); q["rs"], q["mc"] = rs[i, j], mc[i, j]; q["d"] = P.dates[i]
for h in (4, 13, 26, 52):
    F = np.full_like(cl, np.nan); F[:-h] = cl[h:] / cl[:-h] - 1; F = np.where(U, np.clip(F, -1, 5), np.nan); q[f"x{h}"] = (F - np.nanmean(F, 1, keepdims=True))[i, j]
q = q[(age <= 7) & (q.mc >= 1e11)]; N = {1: "전환", 2: "이익 +50%↑", 3: "이익 0~50%", 4: "이익 감소", 5: "적자 전환", 6: "적자 지속"}; o = {}
def nw(x, L=4): x = np.asarray(x); e = x - x.mean(); v = (e @ e + 2 * sum((1 - l / (L + 1)) * (e[l:] @ e[:-l]) for l in range(1, L + 1))) / len(x); return float(x.mean() / np.sqrt(v / len(x)))
def test(d, h, a=lambda z: z.state == 1, b=lambda z: z.state != 1):
    d = d.dropna(subset=[f"x{h}"]); m = d.d.dt.to_period("M"); u, w = d[a(d)].groupby(m)[f"x{h}"].agg(["mean", "size"]), d[b(d)].groupby(m)[f"x{h}"].mean(); z = u.join(w.rename("o")).dropna(); z = z[z["size"] >= 3]; y = (z["mean"] - z.o) * 100; return dict(diff=float(y.mean()), wdiff=float(np.average(y, weights=np.sqrt(z["size"]))), t=nw(y.values) if len(y) > 8 else None, months=len(y), n=int(a(d).sum()))
for nm, a, b in (("안 본 2001~2009", "2001", "2009-12"), ("2010~2017-05", "2010", "2017-05"), ("2017-06~", "2017-06", "2026-12")):
    d = q[(q.d >= a) & (q.d <= pd.Timestamp(b) + pd.offsets.MonthEnd(0))]; L = d[d.rs >= 80]; o[nm] = dict(state={g: {N[s]: dict(x13=float(z.x13.mean() * 100), med=float(z.x13.median() * 100), hit50=float((z.x13 > .5).mean() * 100), n=len(z)) for s, z in dd.groupby("state")} for g, dd in (("전체", d), ("RS80+", L))}, rs80={h: test(L, h) for h in (4, 13, 26, 52)}, all={h: test(d, h) for h in (4, 13, 26, 52)}, vs50=test(L, 13, b=lambda z: z.state == 2), low=test(d[d.rs < 80], 13))
A, B = o["2017-06~"]["rs80"][13], o["안 본 2001~2009"]["rs80"][13]; o["ok"] = bool(A["t"] >= 2 and B["diff"] > 0); json.dump(o, open(f"{OUT}/forward.json", "w"), ensure_ascii=False, indent=1)
g = lambda d: f'{d["diff"]:+.1f}%p t{d["t"] or 0:.1f} n{d["n"]}/{d["months"]}달'
for nm, v in o.items():
    if nm == "ok": print("H2", v); continue
    print("==", nm); print(" RS80+ 전환−나머지", {h: g(x) for h, x in v["rs80"].items()}); print(" 전체", {h: g(x) for h, x in v["all"].items()}, "| 이익+50% 대비", g(v["vs50"]), "| RS80미만", g(v["low"]))
    for z in v["state"]: print("  ", z, {s: f'{x["x13"]:+.1f} 중앙{x["med"]:+.1f} 대박{x["hit50"]:.0f}% n{x["n"]}' for s, x in v["state"][z].items()})
