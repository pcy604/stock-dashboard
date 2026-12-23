# -*- coding: utf-8 -*-
"""탐색 — v1.9 섞기 결과 검산: 주간 날짜 정렬 · 하락장 상관 · 구간별 · 시작일별 · 환율 몫."""
import os, numpy as np, pandas as pd
import data as D, controls as K, public as P
import warnings; warnings.filterwarnings("ignore")

def main():
    p = P.px(); W = P.weights(p); L = {k: (1 + P.curve(p, W[k])).cumprod() for k in ("HAA", "60/40", "SPY", "영구포트폴리오")} | {"GLD": p["GLD"]}; o = {}; s = lambda r: {k: float(v) for k, v in K.stats(r.values, 52).items()}
    for m, idx in (("KR", "KOSPI"), ("US", "SPX")):
        e = pd.read_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet"))["원본"]; raw = str(e.index[-1]); e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4); x = e.pct_change().dropna(); x = x.iloc[np.flatnonzero(x.values != 0)[0]:]; ix = x.index
        k = D.yahoo(idx).close; at = lambda q, c: pd.Series(q.dropna().reindex(q.dropna().index.union(c)).ffill().reindex(c).values, ix); kr = at(k, ix).pct_change()
        q = dict(raw_last=raw, wd=int(ix[-1].dayofweek), zero=float((x == 0).mean()), lag={j: float(x.corr(kr.shift(j))) for j in (-2, -1, 0, 1, 2)}, mix={})
        cut = ix - pd.Timedelta(days=1) if m == "KR" else ix; fx = at(p["KRW"].ffill(), cut) if m == "KR" else pd.Series(1., ix)
        spy = at(p["SPY"], cut).pct_change(); q["spy_lag"] = {j: float(x.corr(spy.shift(j))) for j in (-1, 0, 1)}; q["idx_spy"] = {j: float(kr.corr(spy.shift(j))) for j in (-1, 0, 1)}
        for nm, l in L.items():
            u = at(l, cut).pct_change(); a = (1 + u) * (1 + fx.pct_change()) - 1; g = a.notna(); X, A, U = x[g], a[g], u[g]; h = .3; mx = (1 - h) * X + h * A - .0002 * h
            c4 = lambda r: (1 + r).rolling(13).apply(np.prod, raw=True) - 1
            T = np.array_split(np.arange(len(X)), 3); q["mix"][nm] = dict(corr=float(X.corr(A)), corr13=float(c4(X).corr(c4(A))), hedged=s((1 - h) * X + h * U - .0002 * h), full=s(mx), base=s(X), cash=s((1 - h) * X),
                thirds=[(str(X.index[t[0]].date()), s(X.iloc[t]), s(mx.iloc[t]), s((1 - h) * X.iloc[t])) for t in T], since2017=(s(X["2017-06":]), s(mx["2017-06":])), h2=[float(((1 + r["2026-07":]).prod() - 1) * 100) for r in (X, mx)], y2022=[float(((1 + r["2022"]).prod() - 1) * 100) for r in (X, mx)])
            # 같은 비중으로 v1.9 를 지수로 바꾼 대조: 분산 효과가 v1.9 고유인지
        o[m] = q
    D.dump("public_check", o); return o

if __name__ == "__main__":
    f = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}/{d["Sharpe"]:.2f}'
    for m, q in main().items():
        print("==", m, q["raw_last"], "요일", q["wd"], "수익0주", round(q["zero"], 2), "지수시차", {k: round(v, 2) for k, v in q["lag"].items()}, "SPY시차", {k: round(v, 2) for k, v in q["spy_lag"].items()}, "지수-SPY", {k: round(v, 2) for k, v in q["idx_spy"].items()})
        for k, d in q["mix"].items(): print(k, "상관", round(d["corr"], 2), "13주", round(d["corr13"], 2), "원본", f(d["base"]), "30%", f(d["full"]), "환헤지", f(d["hedged"]), "현금", f(d["cash"]), "\n   ", [(a, f(b), f(c), f(e)) for a, b, c, e in d["thirds"]], "2017~", [f(z) for z in d["since2017"]], "2022", [round(z, 1) for z in d["y2022"]], "26H2", [round(z, 1) for z in d["h2"]])
