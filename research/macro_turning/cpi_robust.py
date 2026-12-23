# -*- coding: utf-8 -*-
"""탐색(사전등록 밖) — '미국 CPI 오름 + 미 10년물 오름' 비중 축소의 이웃값·비중·연도별 확인."""
import os, numpy as np, pandas as pd
import data as D, controls as K
import warnings; warnings.filterwarnings("ignore")

def main():
    F = D.fred(); Y = (F["CPIAUCSL"].dropna().pct_change(12, fill_method=None) * 100).dropna(); A = D.avail(Y, 1); y = F["DGS10"].dropna(); o = {}
    for m in ("KR", "US"):
        e = pd.read_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet"))["원본"]; e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4)
        x = e.pct_change().dropna(); x = x.iloc[np.flatnonzero(x.values != 0)[0]:]; ix = x.index; lag = 1 if m == "KR" else 0
        cu = lambda k: D.on(ix, ((A - A.shift(k)) > 0)[(A.shift(k)).notna()].astype(float)); ru = lambda w: D.on(ix, ((y - y.shift(w * 5)) > 0)[y.shift(w * 5).notna()].astype(float).shift(lag).dropna())
        q = {}
        for k in (3, 6, 9, 12):
            for w in (13, 26, 39, 52): q[f"CPI{k}개월·금리{w}주"] = K.evaluate(x, x * 0, 1 - .5 * (cu(k) * ru(w)).fillna(0).values, .003, 52)
        z = (cu(6) * ru(26)).fillna(0)
        for lv in (.7, .5, 0): q[f"비중{lv}"] = K.evaluate(x, x * 0, 1 - (1 - lv) * z.values, .003, 52)
        q["금리만"] = K.evaluate(x, x * 0, 1 - .5 * ru(26).fillna(0).values, .003, 52); q["CPI만"] = K.evaluate(x, x * 0, 1 - .5 * cu(6).fillna(0).values, .003, 52)
        r = pd.Series(K.apply(x.values, x.values * 0, 1 - .5 * z.values, .003), ix); yr = {int(t): [round(((1 + s[s.index.year == t]).prod() - 1) * 100, 1) for s in (x, r)] + [round(float(z[ix.year == t].mean()), 2)] for t in sorted(set(ix.year))}
        held = z.shift(1).fillna(0); g = lambda t: float(x[held == t].mean() * 5200)
        o[m] = dict(grid=q, years=yr, on=g(1), off=g(0), weeks=int((held == 1).sum()), spells=int(((held == 1) & (held.shift(1) == 0)).sum()), now=float(z.iloc[-1]))
    D.dump("cpi_robust", o); return o

if __name__ == "__main__":
    s = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'
    for m, v in main().items():
        print("==", m, {k: v[k] for k in ("on", "off", "weeks", "spells", "now")})
        for k, d in v["grid"].items(): print(f'{k:18} {s(d["bh"])} → {s(d["st"])} 고정 {s(d["const"])} p={d["p"]:.3f}', "".join("O" if d[g] else "x" for g in ("g1", "g3", "g4", "g5")))
        print(v["years"])
