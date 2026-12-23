# -*- coding: utf-8 -*-
"""사전등록 2-B — CPI+금리 신호: 안 본 구간(v1.9 2006-05~2010-04)과 JKP 한국 팩터."""
import os, numpy as np, pandas as pd
import data as D, controls as K, blend as B
F = D.fred(); Y = (F["CPIAUCSL"].dropna().pct_change(12, fill_method=None) * 100).dropna(); A = D.avail(Y, 1); y = F["DGS10"].dropna()
def sig(ix, lag=1):
    z = lambda s: D.on(ix, s.dropna().astype(float)); s6 = A.shift(6); y6 = y.shift(130); c = z((A > s6)[s6.notna()]); r = z((y > y6)[y6.notna()].astype(float).shift(lag)); return c, r, c * r
def main():
    o = dict(v19={}, jkp={})
    for k in ("본형", "간이형"):
        x = B.load("KR", k); on = sig(x.index)[2].fillna(0)
        for nm, t in (("안 본 구간", x[:"2010-04-30"]), ("전체", x)):
            s = on.reindex(t.index); h = s.shift(1).fillna(0); d = K.evaluate(t, t * 0, 1 - .5 * s.values, .003, 52)
            o["v19"][f"{k}|{nm}"] = dict(on=float(t[h == 1].mean() * 5200), off=float(t[h == 0].mean() * 5200), n_on=int(h.sum()), n=len(t), bh=d["bh"], st=d["st"], const=d["const"], p=d["p"], ok=bool(t[h == 1].mean() < t[h == 0].mean() and d["st"]["Calmar"] > d["const"]["Calmar"]))
    j = pd.read_csv(os.path.join(D.CACHE, "jkp_kor.zip"), parse_dates=["date"]); N = ["ivol_capm_252d", "be_me", "ni_me", "sale_gr1"]; R = j[j.name.isin(N)].pivot(index="date", columns="name", values="ret")[N]; c, r, z = sig(R.index)
    for lab, g in (("CPI+금리", z), ("금리만", r)):
        for nm, a, b in (("안 본 구간", None, "2009-12-31"), ("이후", "2010-01-01", None), ("전체", None, None)):
            q = R[a:b].assign(평균=R[a:b].dropna(thresh=3).mean(axis=1)); h = g.shift(1).reindex(q.index); e = {}
            for n in q: v = q[n].dropna(); hh = h.reindex(v.index); u, w = v[hh == 1], v[hh == 0]; e[n] = dict(on=float(u.mean() * 1200), off=float(w.mean() * 1200), n_on=len(u), n_off=len(w), t=float((u.mean() - w.mean()) / np.sqrt(u.var() / len(u) + w.var() / len(w))))
            o["jkp"][f"{lab}|{nm}"] = dict(f=e, ok=bool(sum(e[n]["on"] > e[n]["off"] for n in N) >= 3 and e["평균"]["t"] >= 2))
    o["jkp_mean"] = {n: float(R[n].mean() * 1200) for n in N}; D.dump("signal2", o); return o
if __name__ == "__main__":
    o = main(); f = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'; print("팩터 평균", o["jkp_mean"])
    for k, d in o["v19"].items(): print(k, "통과" if d["ok"] else "탈락", "켜짐", round(d["on"], 1), "꺼짐", round(d["off"], 1), d["n_on"], "/", d["n"], f(d["bh"]), "→", f(d["st"]), "고정", f(d["const"]), "p", round(d["p"], 3))
    for k, d in o["jkp"].items(): print(k, "통과" if d["ok"] else "탈락", {n: (round(e["on"], 1), round(e["off"], 1), "t", round(e["t"], 1), e["n_on"]) for n, e in d["f"].items()})
