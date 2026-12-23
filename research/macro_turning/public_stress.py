# -*- coding: utf-8 -*-
"""탐색 — v1.9 70% + S&P500 30%: S&P 수익을 깎아도 남는가 · 나쁜 구간에서 함께 빠지는가."""
import os, numpy as np, pandas as pd
import data as D, controls as K
s = lambda r: {k: float(v) for k, v in K.stats(np.asarray(r), 52).items()}; f = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'; o = {}
D.SYM["KRW"] = "KRW=X"
for m in ("KR", "US"):
    e = pd.read_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet"))["원본"]; e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4); x = e.pct_change().dropna(); x = x.iloc[np.flatnonzero(x.values != 0)[0]:]
    c = x.index - pd.Timedelta(days=int(m == "KR")); at = lambda q: pd.Series(q.reindex(q.index.union(c)).ffill().reindex(c).values, x.index); l = at(D.yahoo("SPY").adj) * (at(D.yahoo("KRW").adj) if m == "KR" else 1); a = l.pct_change(); g = a.notna(); X, A = x[g], a[g]; q = {}
    for h in (0, 5, 10, 15): q[f"S&P 연 -{h}%p"] = s(.7 * X + .3 * (A - h / 5200) - .00006)
    eq = (1 + X).cumprod(); dd = eq / eq.cummax() - 1; b = dd.idxmin(); t = eq[:b].idxmax(); q["최대낙폭구간"] = dict(a=str(t.date()), b=str(b.date()), v19=float(eq[b] / eq[t] - 1) * 100, spy=float((1 + A[t:b].iloc[1:]).prod() - 1) * 100)
    w = {}
    for n, i, j in (("2011", "2011-07-29", "2011-09-30"), ("2018말", "2018-09-28", "2018-12-28"), ("2020-03", "2020-02-14", "2020-03-20"), ("2022", "2022-01-07", "2022-10-14"), ("2026-10~12", "2026-10-09", "2026-12-18")):
        if pd.Timestamp(i) > X.index[0]: w[n] = [float((1 + v[i:j].iloc[1:]).prod() - 1) * 100 for v in (X, A)]
    q["동반하락"] = w; o[m] = q; print(m, {k: f(v) for k, v in q.items() if "CAGR" in v}, q["최대낙폭구간"], {k: [round(z) for z in v] for k, v in w.items()})
D.dump("public_stress", o)
