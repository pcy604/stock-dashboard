# -*- coding: utf-8 -*-
"""R6 국면별 주도주 — 국면 8칸(금리×신용×추세)에서 팩터·업종의 초과수익이 다른가, 되풀이되나, 돈이 되나."""
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
import data as D, controls as K, panel as P
import warnings; warnings.filterwarnings("ignore")
F = D.fred(); FLIP = {"저변동성", "소형", "단기반전", "저PBR", "저PER"}


def regime(wk, us):
    """wk = 금요일. 그 주 금요일 종가까지 아는 값(한국은 미국 자료를 하루 늦게). 0~7 = 금리상승·신용악화·추세위 비트."""
    ix = wk - pd.Timedelta(days=0 if us else 1); g = lambda s: D.on(ix, s.dropna() - s.dropna().shift(130)); c = D.spx_long()[0] if us else D.yahoo("KOSPI").close; m = c.rolling(200).mean(); t = D.on(wk, (c > m).astype(float).where(m.notna()).dropna())
    y, b = g(F["DGS10"]).values, g(F["BAA10Y"]).values; L = pd.Series((y > 0) * 4 + (b > 0) * 2 + (t.values > 0) * 1, wk).astype(float); L[~np.isfinite(y) | ~np.isfinite(b) | t.isna().values] = np.nan; return L


NAME = {i: f"금리{'↑' if i & 4 else '↓'}·신용{'악화' if i & 2 else '개선'}·추세{'위' if i & 1 else '아래'}" for i in range(8)}


def factors(m):
    feed = P.FEED[m]; dt, st, M = P.load(m, ("close", "high", "marcap", *feed)); c, mc = M["close"], M["marcap"]; r = P.rets(c); U = np.isfinite(c) & (mc >= P.FLOOR[m]) & np.isfinite(P.lag(c, 52))
    pos = lambda a: np.where(a > 0, a, np.nan); S = {"RS": P.rs(c, U), "저변동성": pd.DataFrame(r).rolling(52, min_periods=40).std().values, "소형": mc, "신고가근접": P.hi52(c, M["high"]), "단기반전": c / P.lag(c, 4) - 1, "저PBR": pos(M["pbr"]), "저PER": pos(M["per"]), "매출성장": M["rev_yoy"], "이익개선": M["oi_g"], "ROE": M["roe"]}
    raw = {"저PBR": M["pbr"], "저PER": M["per"]}; yr = dt.year; out, cov = {}, {}
    for k, s in S.items():
        q = P.rank(-s if k in FLIP else s, U); sel = (q > .8); hv = np.isfinite(raw.get(k, s)) & U; cv = pd.Series(hv.sum(1) / np.maximum(U.sum(1), 1)).groupby(yr).mean(); good = cv.index[(cv >= .5)]; cov[k] = int(good.min()) if len(good) else None
        w = np.zeros(c.shape, bool); u = np.zeros(c.shape, bool); hold = hu = None
        for t in range(len(dt)):                                                  # t 주 신호 → t+1 주 종가 체결 → t+2 주 수익부터, 4주 리밸런스
            if t >= 2 and (t - 2) % 4 == 0: hold, hu = sel[t - 2], U[t - 2]
            if hold is not None: w[t], u[t] = hold, hu
        g = lambda W: np.nanmean(np.where(W, r, np.nan), axis=1); x = pd.Series(g(w) - g(u), dt + pd.Timedelta(days=4)) * 100; x[(w.sum(1) < 10) | ~np.isin(yr, good)] = np.nan; out[k] = x
    return pd.DataFrame(out), cov


def etf():
    f = lambda n: D.yahoo(n).adj.resample("W-FRI").last().pct_change() * 100; s = f("SPY"); d = {k: f(k) - s for k in D.SECT}; d["성장−가치"] = f("IWF") - f("IWD"); d["소형−대형"] = f("IWM") - s; x = pd.DataFrame(d); return x[(x.index <= pd.Timestamp(D.END)) & x[D.SECT].notna().all(axis=1)]


def fstat(X, L, k=8, mn=60):
    """열마다 국면 간 F. X 결측은 열별로 뺀다."""
    o = []
    for x in X.T:
        ok = np.isfinite(x); a, l = x[ok], L[ok]; n = np.bincount(l, minlength=k); s = np.bincount(l, a, k); g = n >= mn
        if g.sum() < 2: o.append(np.nan); continue
        u = g[l]; a, l = a[u], l[u]; mu = s[g] / n[g]; b = (n[g] * (mu - a.mean()) ** 2).sum() / (g.sum() - 1); w = ((a ** 2).sum() - (n[g] * mu ** 2).sum()) / (len(a) - g.sum()); o.append(b / w)
    return np.array(o)


def episodes(L): return np.cumsum(np.r_[True, L[1:] != L[:-1]])


def repeat(X, L, dm, k=8):
    """같은 국면의 홀수 번째·짝수 번째 에피소드에서 팩터 순위가 닮았나(국면별 스피어만의 주수 가중 평균)."""
    ep = episodes(L); no = np.zeros(len(L), int)
    for g in range(k):
        e = np.unique(ep[L == g]); no[L == g] = np.searchsorted(e, ep[L == g]) % 2
    Z = X - np.nanmean(X, 0) if dm else X; a = []
    for g in range(k):
        p, q = Z[(L == g) & (no == 0)], Z[(L == g) & (no == 1)]
        if min(len(p), len(q)) < 30: continue
        A, B = np.nanmean(p, 0), np.nanmean(q, 0); ok = np.isfinite(A) & np.isfinite(B)
        if ok.sum() >= 5: a.append((np.corrcoef(A[ok].argsort().argsort(), B[ok].argsort().argsort())[0, 1], len(p) + len(q)))
    return np.average([x[0] for x in a], weights=[x[1] for x in a]) if a else np.nan


def pick(X, L, k=8, top=3, warm=260, mn=26, cond=True):
    """4주마다: 지금과 같은 국면의 과거 평균으로 상위 3개. 과거 표본 mn 주 미만이면 전체 평균을 쓴다."""
    T = len(X); ok = np.isfinite(X); Z = np.where(ok, X, 0); cs, cn = np.cumsum(Z, 0), np.cumsum(ok, 0); G = np.eye(k)[L]; gs = np.cumsum(Z[:, :, None] * G[:, None, :], 0) if cond else None; gn = np.cumsum(ok[:, :, None] * G[:, None, :], 0) if cond else None; out = np.full(T, np.nan)
    for t in range(warm, T - 1, 4):
        mu = np.where(cn[t] >= 104, cs[t] / np.maximum(cn[t], 1), -np.inf)
        if cond:
            n, s = gn[t, :, L[t]], gs[t, :, L[t]]; mu = np.where((n >= mn) & (cn[t] >= 104), s / np.maximum(n, 1), mu)
        i = np.argsort(-mu)[:top]; out[t + 1:t + 5] = np.nanmean(X[t + 1:t + 5][:, i], 1) if np.isfinite(mu[i]).all() else np.nan
    return out[np.isfinite(out)]


def study(name):
    us = name != "KR"; X, cov = etf() if name == "ETF" else factors(name), None
    if name != "ETF": X, cov = X
    L = regime(X.index, us).shift(1); ok = L.notna() & X.notna().any(axis=1); X, L = X[ok], L[ok].astype(int); V, l = X.values, L.values; n = np.bincount(l, minlength=8); rng = np.random.default_rng(11); T = len(l); sh = rng.integers(26, T - 26, 1000)
    res = dict(start=X.index[0], end=X.index[-1], weeks=T, cover=cov, regimes={NAME[i]: dict(weeks=int(n[i]), episodes=int(len(np.unique(episodes(l)[l == i])))) for i in range(8)}, now=NAME[int(regime(X.index, us).iloc[-1])], uncond={c: dict(ann=np.nanmean(X[c]) * 52, t=K.nw_t(X[c].values, 13), start=X[c].first_valid_index()) for c in X})
    res["map"] = {NAME[i]: {c: (dict(ann=np.nanmean(X[c].values[l == i]) * 52, t=K.nw_t(X[c].values[l == i], 8), n=int(np.isfinite(X[c].values[l == i]).sum())) if np.isfinite(X[c].values[l == i]).sum() >= 60 else None) for c in X} for i in range(8)}
    def test(l, k, full):
        f0 = fstat(V, l, k); r0, d0 = repeat(V, l, False, k), repeat(V, l, True, k); c0, u0 = pick(V, l, k).mean() * 52, pick(V, l, k, cond=False).mean() * 52; Fp, Dp, Cp = [], [], []
        for s in sh[:1000 if full else 300]: z = np.roll(l, s); Fp.append(fstat(V, z, k)); Dp.append(repeat(V, z, True, k)); Cp.append(pick(V, z, k).mean() * 52)
        pv = lambda a, x: float((1 + np.nansum(np.array(a) >= x)) / (len(a) + 1)); fp = {c: pv([q[i] for q in Fp], f0[i]) for i, c in enumerate(X)}
        return dict(F_p=fp, F_share=float(np.mean([p <= .05 for p in fp.values()])), repeat_raw=r0, repeat=d0, repeat_p=pv(Dp, d0), cond=c0, uncond=u0, gain=c0 - u0, pick_p=pv(Cp, c0), placebo_med=float(np.median(Cp)))
    res["test8"] = test(l, 8, True)
    for nm, b in (("금리", 4), ("신용", 2), ("추세", 1)): res["axis_" + nm] = test(((l & b) > 0).astype(int), 2, False); res["axis_" + nm]["diff"] = {c: dict(on=np.nanmean(X[c].values[(l & b) > 0]) * 52, off=np.nanmean(X[c].values[(l & b) == 0]) * 52) for c in X}
    X.to_parquet(f"{D.CACHE}/lead_{name}.parquet"); return name, res


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex: R = dict(ex.map(study, ("KR", "US", "ETF")))
    D.dump("leadership", R)
    for m, o in R.items():
        print("==", m, o["start"].date(), o["end"].date(), o["weeks"], "now", o["now"], o["cover"]); print({k: (v["weeks"], v["episodes"]) for k, v in o["regimes"].items()}); print(pd.DataFrame({g: {c: (round(v["ann"], 1) if v else np.nan) for c, v in d.items()} for g, d in o["map"].items()}).assign(전체=pd.Series({c: round(v["ann"], 1) for c, v in o["uncond"].items()}), t=pd.Series({c: round(v["t"], 1) for c, v in o["uncond"].items()})).to_string())
        for k in ("test8", "axis_금리", "axis_신용", "axis_추세"): t = o[k]; print(k, "F유의비율", round(t["F_share"], 2), {c: round(p, 2) for c, p in t["F_p"].items()}, "반복 %.2f(p %.2f, raw %.2f)" % (t["repeat"], t["repeat_p"], t["repeat_raw"]), "선택 %.1f vs %.1f 이득 %.1f p %.2f" % (t["cond"], t["uncond"], t["gain"], t["pick_p"]))
