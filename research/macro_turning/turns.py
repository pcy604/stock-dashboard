# -*- coding: utf-8 -*-
"""R0 변곡점 연표 · R2 선후관계."""
import numpy as np, pandas as pd
from scipy.stats import binomtest
import data as D
import warnings; warnings.filterwarnings("ignore")

IDX = ["SPX", "NDX", "RUT", "SOX", "KOSPI", "KOSDAQ", "BTC"]


def zigzag(c, th):
    """[(고점일, 저점일|None)] — 고점에서 th 하락해야 고점 확정, 저점에서 th 상승해야 저점 확정."""
    out, hi, lo, up = [], (c.index[0], c.iloc[0]), None, True
    for d, v in c.items():
        if up:
            if v >= hi[1]: hi = (d, v)
            elif v <= hi[1] * (1 - th): up, lo = False, (d, v)
        else:
            if v <= lo[1]: lo = (d, v)
            elif v >= lo[1] * (1 + th):
                out.append((hi[0], lo[0], lo[1] / hi[1] - 1)); up, hi = True, (d, v)
    if not up: out.append((hi[0], None, c.loc[hi[0]:].min() / hi[1] - 1))
    return out


def ath_corr(c, th):
    """사상최고가 대비 th 이상 조정 한 덩어리(전고점 회복까지) — 고점일·저점일·낙폭."""
    m = c.cummax(); dd = c / m - 1; ev = []
    g = (c >= m).cumsum()
    for _, x in dd.groupby(g):
        if x.min() <= -th:
            ev.append((x.index[0], x.idxmin(), x.min(), len(ev)))
    return [(a, b, d) for a, b, d, _ in ev]


def main():
    P = {k: D.yahoo(k).close for k in IDX}
    P["SPX"] = D.spx_long()[0]
    F = D.fred(); sh = D.shiller(); cape = sh["PE10"].replace(0, np.nan).dropna()
    cpi = (F["CPIAUCSL"].pct_change(12, fill_method=None) * 100)
    ctx = dict(fed=F["FEDFUNDS"], fed6=F["FEDFUNDS"].diff(6), y10=F["DGS10"], cpi=cpi, curve=F["T10Y3M"], baa=F["BAA10Y"],
               unrate=F["UNRATE"], cape=cape)
    res = {"zigzag": {}}
    for k in IDX:
        for th in ((0.5, 0.3) if k == "BTC" else (0.2, 0.1)):
            z = zigzag(P[k], th)
            rows = []
            for a, b, dd in z:
                r = dict(peak=a, trough=b, dd=dd * 100, days=(b - a).days if b is not None else None)
                if k == "SPX" and th == 0.2:
                    for n, s in ctx.items():
                        x = s[s.index <= a].dropna()
                        r[n] = x.iloc[-1] if len(x) and (a - x.index[-1]).days < 70 else np.nan
                    ur = F["USREC"]; r["recession"] = bool(ur[(ur.index >= a - pd.Timedelta(days=180)) & (ur.index <= a + pd.Timedelta(days=540))].max() > 0)
                rows.append(r)
            res["zigzag"][f"{k}_{int(th*100)}"] = rows
    # R2a: 기준 지수의 조정마다 다른 지수의 고점·저점 순서. 조정 = 지그재그 10%(사전등록 R0) · 보조 = 사상최고가 대비 10%
    def order(anchor, others, ev):
        A = P[anchor]; ix = A.index; out = []
        for a, b, dd in ev:
            if b is None: b = A.loc[a:].idxmin()
            i, j = ix.get_loc(a), ix.get_loc(b)
            w0, w1 = ix[max(0, i - 120)], min(ix[min(len(ix) - 1, i + 120)], b)
            own = A[(A.index >= w0) & (A.index <= w1)].idxmax()           # 같은 창에서 기준 지수 자신의 최고점
            row = dict(peak=a, trough=b, dd=dd * 100, self=int((a - own).days))
            for k in others:
                s = P[k]
                if s.index[0] > w0: continue
                x = s[(s.index >= w0) & (s.index <= w1)]; y = s[(s.index >= a) & (s.index <= ix[min(len(ix) - 1, j + 120)])]
                row[k] = dict(peak=x.idxmax(), lead=int((a - x.idxmax()).days), lead2=int((own - x.idxmax()).days), tlead=int((b - y.idxmin()).days), dd=(y.min() / x.max() - 1) * 100)
            out.append(row)
        return out
    def summ(rows, k):
        o = {}
        for w, key in (("peak", "lead"), ("fair", "lead2"), ("trough", "tlead")):
            v = [r[k][key] for r in rows if k in r]; n1, n2 = sum(x > 0 for x in v), sum(x < 0 for x in v)
            o[w] = dict(n=len(v), first=n1, same=len(v) - n1 - n2, later=n2, median=float(np.median(v)) if v else np.nan, p=binomtest(n1, max(1, n1 + n2), .5, alternative="greater").pvalue)
        return o
    sp = P["SPX"][P["SPX"].index >= "1971-02-05"]
    res["lead"] = order("SPX", IDX[1:], ath_corr(sp, 0.10))                       # 전고점 회복까지 한 덩어리(보고용 표)
    zz = order("SPX", IDX[1:], zigzag(sp, 0.10))
    res["lead_summary"] = {k: summ(zz, k) for k in IDX[1:]}                       # 주 판정
    res["self_lead"] = dict(n=len(zz), first=sum(r["self"] > 0 for r in zz))        # S&P500 이 '자기보다 먼저' 꺾인 것으로 잡히는 횟수 = 방법 오류의 크기
    res["lead_summary_ath"] = {k: summ(res["lead"], k) for k in IDX[1:]}
    # 거울 검정: 기준 지수를 뒤집는다. 기준이 된 쪽이 늘 '늦게' 나오면 순서가 아니라 측정 방식의 산물이다.
    M = {}
    for k in IDX[1:]:
        th = 0.3 if k == "BTC" else 0.10
        r1 = summ(order(k, ["SPX"], ath_corr(P[k], th)), "SPX")["peak"]; r2 = res["lead_summary_ath"][k]["peak"]
        f = lambda r: r["first"] / max(1, r["first"] + r["later"])
        M[k] = dict(spx_anchor=f(r2), n1=r2["n"], other_anchor_spx_first=f(r1), n2=r1["n"], net=f(r2) - f(r1), med_other=r1["median"])
    res["mirror"] = M
    # R2b 거꾸로: S&P500 신고가인데 X 는 처져 있다
    c = P["SPX"]; c = c[c.index >= "1972-01-01"]; hi = c >= c.rolling(252).max()
    fut = pd.Series({d: c.iloc[i + 1:i + 127].min() / c.iloc[i] - 1 if i + 126 < len(c) else np.nan for i, d in enumerate(c.index)})
    f12 = c.shift(-252) / c - 1; f6 = c.shift(-126) / c - 1
    def indep(days, gap=60):
        o, last = [], -10 ** 9
        for d in days:
            i = c.index.get_loc(d)
            if i - last >= gap: o.append(d); last = i
        return o
    B = {}
    for k in ("NDX", "SOX", "RUT"):
        s = P[k].reindex(c.index).ffill(); gap = s / s.rolling(252).max() - 1
        ok = hi & gap.notna() & fut.notna()
        near = indep(c.index[ok & (gap >= -0.02)])
        for t in (3, 5, 7, 10):
            dv = indep(c.index[ok & (gap <= -t / 100)])
            q = lambda D_: dict(n=len(D_), corr10=np.mean([fut[d] <= -.10 for d in D_]) * 100 if D_ else np.nan, m6=np.mean([f6[d] for d in D_]) * 100 if D_ else np.nan,
                                m12=np.nanmean([f12[d] for d in D_]) * 100 if D_ else np.nan)
            B[f"{k}_{t}"] = dict(div=q(dv), near=q(near), dates=dv)
    al = indep(c.index[fut.notna()], 60); B["base"] = dict(n=len(al), corr10=np.mean([fut[d] <= -.10 for d in al]) * 100, m6=np.nanmean([f6[d] for d in al]) * 100, m12=np.nanmean([f12[d] for d in al]) * 100)
    res["divergence"] = B
    # R2c 상관
    C = {}
    R = pd.DataFrame({k: P[k] for k in IDX}); R = R[R.index >= "2000-10-16"]
    us = R[["SPX", "NDX", "RUT", "SOX"]].dropna(); bk = R["BTC"].dropna()
    def cc(a, b, L):
        x = pd.concat([a, b], axis=1).dropna(); a, b = x.iloc[:, 0], x.iloc[:, 1]
        return {l: a.shift(l).corr(b) for l in range(-L, L + 1)}
    for fq, rule, L in (("D", None, 5), ("W", "W-FRI", 4), ("M", "ME", 3)):
        X = {k: (P[k] if rule is None else P[k].resample(rule).last()) for k in IDX}
        rr = {k: v.dropna().pct_change().dropna() for k, v in X.items()}
        rr = {k: v[v.index >= "2000-10-16"] for k, v in rr.items()}
        C[fq] = {k: cc(rr["SPX"], rr[k], L) for k in IDX[1:]}          # +l = S&P500 이 l 봉 먼저
        C[fq + "_mat"] = pd.DataFrame(rr).corr().round(3).to_dict()
        C[fq + "_ndx"] = cc(rr["NDX"], rr["SPX"], L)
    up = (P["SPX"] > P["SPX"].rolling(200).mean())
    w = pd.DataFrame({k: P[k].resample("W-FRI").last().pct_change(fill_method=None) for k in IDX}); w = w[w.index >= "2000-10-16"]
    u = up.resample("W-FRI").last().shift(1).reindex(w.index).fillna(False).astype(bool)
    C["bull"] = w[u].corr()["SPX"].to_dict(); C["bear"] = w[~u].corr()["SPX"].to_dict()
    C["btc_by_year"] = {int(y): g["BTC"].corr(g["NDX"]) for y, g in w[w.index >= "2015-01-01"].groupby(w[w.index >= "2015-01-01"].index.year)}
    res["corr"] = C
    D.dump("turns", res); return res


if __name__ == "__main__":
    r = main(); q = lambda d: {k: round(v, 2) if isinstance(v, float) else v for k, v in d.items()}
    print("SELF", r["self_lead"])
    for k in IDX[1:]: print("  공정비교", k, q(r["lead_summary"][k]["fair"]))
    for k in []: print(k, "ZZ", q(r["lead_summary"][k]["peak"]), "ATH", q(r["lead_summary_ath"][k]["peak"]), "\n   저점", q(r["lead_summary"][k]["trough"]), "\n   거울", q(r["mirror"][k]))
