# -*- coding: utf-8 -*-
"""R3 크로스 · R4 매물대(지수) · R5 전문가 기법 — 신호 정의와 전수 채점.
신호 함수는 날짜별 '위험(True=줄인다)' 또는 노출(0~1)을 돌려준다. 값이 없는 구간은 NaN → 채점 창에서 뺀다."""
import sys, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
import data as D, controls as K
sys.path.insert(0, D.ROOT)
import warnings; warnings.filterwarnings("ignore")

F = D.fred(); SH = D.shiller()
CUT_US = [pd.Timestamp("1980-01-01"), pd.Timestamp("2000-01-01")]
ASSETS = ["SPXL", "NDX", "RUT", "SOX", "KOSPI", "KOSDAQ", "BTC"]


def flag(cond, ok): return cond.astype(float).where(ok)


def ma(c, n): m = c.rolling(n).mean(); return flag(c < m, m.notna())
def cross(c, a, b): x, y = c.rolling(a).mean(), c.rolling(b).mean(); return flag(x < y, y.notna())
def mclose(c): m = c.groupby(c.index.to_period("M")).tail(1); return m if (c.index[-1] + pd.offsets.BDay(1)).month != c.index[-1].month else m.iloc[:-1]
def faber(c, n): m = mclose(c); a = m.rolling(n).mean(); return D.on(c.index, flag(m < a, a.notna()).dropna())
def tsmom(c, n, us):
    m = mclose(c); cash = (F["DTB3"] / 100 * n / 12) if us else F["DTB3"] * 0
    x = m / m.shift(n) - 1; h = D.on(m.index, cash); return D.on(c.index, flag(x < h, x.notna()).dropna())
def voltgt(c, t): v = c.pct_change().rolling(20).std() * np.sqrt(252); return 1 - (t / 100 / v).clip(upper=1)


def macro(ix, s, f): return D.on(ix, f(s).dropna())
def vixterm(ix, x): r = (F["VIXCLS"] / F["VXVCLS"]).dropna(); return D.on(ix, (r > x).astype(float))
def credit(ix, x, w): d = F["BAA10Y"].dropna(); d = d - d.shift(w * 5); return D.on(ix, flag(d >= x, d.notna()).dropna())
def nfci(ix, x): s = D.avail(F["NFCI"], days=7); return D.on(ix, (s > x).astype(float))
def netliq(ix, w):
    r = F["RRPONTSYD"]; x = F["WALCL"].dropna(); t = F["WTREGEN"].reindex(x.index).ffill(); rr = (r.reindex(x.index.union(r.index)).ffill().reindex(x.index)).fillna(0) * 1000
    n = x - t - rr; d = n - n.shift(w); return D.on(ix, D.avail(flag(d < 0, d.notna()).dropna(), days=2))
def m2real(ix, x): y = (F["M2SL"].pct_change(12, fill_method=None) - F["CPIAUCSL"].pct_change(12, fill_method=None)) * 100; return D.on(ix, D.avail(flag(y < x, y.notna()).dropna(), 1))
def sahm(ix, x): u = F["UNRATE"].dropna(); a = u.rolling(3).mean(); s = a - a.shift(1).rolling(12).min(); return D.on(ix, D.avail(flag(s >= x, s.notna()).dropna(), 1))
def _curve():
    s = F["T10Y3M"].dropna(); o = (F["DGS10"] - F["DTB3"]).dropna(); return pd.concat([o[o.index < s.index[0]], s])
def curve(ix, x): return D.on(ix, (_curve() < x).astype(float))
def resteep(ix, m):
    s = _curve().rolling(5).mean(); inv = (s < 0).astype(float).rolling(m * 21).sum() >= 21; return D.on(ix, flag((s > 0) & inv, s.rolling(m * 21).count() >= m * 21).dropna())
def cfnai(ix, x): s = F["CFNAI"].rolling(3).mean().dropna(); return D.on(ix, D.avail((s < x).astype(float), 2))
def claims(ix, x): a = F["ICSA"].rolling(4).mean(); r = (a / a.rolling(52).min() - 1) * 100; return D.on(ix, D.avail(flag(r >= x, r.notna()).dropna(), days=7))
def gtt(c, n): u = F["UNRATE"].dropna(); a = u.rolling(n).mean(); s = D.on(c.index, D.avail(flag(u > a, a.notna()).dropna(), 1)); return (s * ma(c, 200))
def fedtight(ix, x): d = F["FEDFUNDS"].diff(6).dropna(); return D.on(ix, D.avail((d >= x).astype(float), 1))
def y10(ix, x): s = F["DGS10"].dropna(); d = s - s.shift(126); return D.on(ix, flag(d >= x, d.notna()).dropna())
def _cape(): return SH["PE10"].replace(0, np.nan).dropna()
def cape(ix, x): s = _cape(); p = s.expanding(240).rank(pct=True) * 100; return D.on(ix, D.avail(flag(p >= x, p.notna()).dropna(), 1))
def erp(ix, x):
    s = 100 / _cape(); y = F["DGS10"].resample("MS").mean(); inf = F["CPIAUCSL"].pct_change(12, fill_method=None) * 100; e = (s - (y - inf)).dropna()
    p = e.expanding(120).rank(pct=True) * 100; return D.on(ix, D.avail(flag(p <= x, p.notna()).dropna(), 1))
def season(ix, c):
    import macro_season as S; h = S.history(F["FEDFUNDS"], F["INDPRO"], F["UNRATE"], F["CPIAUCSL"], c); return D.on(ix, h["phase"].isin(["RFIN", "RERN"]).astype(float))


def distday(o, k):
    """오닐: 25거래일 안 분산일(−0.2%↓ & 거래량 증가) k회 → 축소. 저점 뒤 4일째부터 +1.7% & 거래량 증가 → 복귀."""
    c, v = o.close.values, o.volume.fillna(0).values; r = np.zeros(len(c)); r[1:] = c[1:] / c[:-1] - 1
    dd = np.zeros(len(c), bool); dd[1:] = (r[1:] <= -.002) & (v[1:] > v[:-1]); out = np.zeros(len(c)); risk, last_reset, lo, day = False, 0, 0., 0
    for i in range(1, len(c)):
        if not risk:
            if dd[max(last_reset, i - 24):i + 1].sum() >= k: risk, lo, day = True, c[i], 0
        else:
            if c[i] < lo: lo, day = c[i], 0
            else: day += 1
            if day >= 4 and r[i] >= .017 and v[i] > v[i - 1]: risk, last_reset = False, i + 1
        out[i] = risk
    ok = pd.Series(v, index=o.index).rolling(25).min() > 0
    if (v[-2520:] > 0).mean() < .9: return pd.Series(np.nan, index=o.index)      # 거래량 없는 지수(SOX) — 채점하지 않는다
    return pd.Series(out, index=o.index).where(ok.cummax())


def value_area(o, W, bins=50, share=.70):
    """직전 W일(당일 제외) 거래량을 고가~저가에 고르게 뿌린 히스토그램의 70% 구간."""
    h, l, c, v = (o[k].values.astype(float) for k in ("high", "low", "close", "volume")); v = np.nan_to_num(v)
    h = np.where((h >= c) & np.isfinite(h), h, c); l = np.where((l <= c) & (l > 0), l, c); n = len(c); lo_, hi_ = np.full(n, np.nan), np.full(n, np.nan)
    for i in range(W, n):
        a, b, w = l[i - W:i], h[i - W:i], v[i - W:i]
        if (w > 0).sum() < W * .8: continue
        e = np.linspace(a.min(), b.max(), bins + 1); st = e[1] - e[0]
        if st <= 0: continue
        p = (np.clip((e[None, 1:] - a[:, None]), 0, None).clip(max=(b - a)[:, None]) - np.clip((e[None, :-1] - a[:, None]), 0, None).clip(max=(b - a)[:, None]))
        rg = (b - a); flat = rg < 1e-9; q = np.divide(p, rg[:, None], out=np.zeros_like(p), where=~flat[:, None])
        if flat.any(): q[flat, np.clip(((a[flat] - e[0]) / st).astype(int), 0, bins - 1)] = 1
        H = (q * w[:, None]).sum(0); i0 = i1 = int(H.argmax()); s, T = H[i0], H.sum() * share
        while s < T:
            L_, R_ = H[i0 - 1] if i0 > 0 else -1, H[i1 + 1] if i1 < bins - 1 else -1
            if R_ >= L_: i1 += 1; s += R_
            else: i0 -= 1; s += L_
        lo_[i], hi_[i] = e[i0], e[i1 + 1]
    return pd.Series(lo_, o.index), pd.Series(hi_, o.index)


def band(c, lo, hi):
    """상단 돌파 → 보유, 하단 이탈 → 현금, 사이면 그대로(처음엔 보유)."""
    s = pd.Series(np.where(c > hi, 0., np.where(c < lo, 1., np.nan)), c.index); return s.ffill().fillna(0).where(lo.notna().cummax())
def vprof(o, W): lo, hi = value_area(o, W); return band(o.close, lo, hi)
def donch(c, W): return band(c, c.shift(1).rolling(W).min() * (1 + 1e-12), c.shift(1).rolling(W).max() * (1 - 1e-12))
def ndxlead(ix, x):
    """S&P500 신고가인데 나스닥이 52주 고점 x% 아래 → 축소, 나스닥이 자기 고점 2% 안으로 오면 복귀."""
    s = D.spx_long()[0]; n = D.yahoo("NDX").close.reindex(s.index); g = n / n.rolling(252).max() - 1; hi = s >= s.rolling(252).max()
    z = pd.Series(np.where(hi & (g <= -x / 100), 1., np.where(g >= -.02, 0., np.nan)), s.index).ffill().fillna(0).where(g.notna()); return D.on(ix, z.dropna())
def krw(ix, n): s = F["DEXKOUS"].dropna(); return D.on(ix, D.avail(ma(s, n).dropna(), days=1))
def export(ix, x): y = F["XTEXVA01KRM667S"].pct_change(12, fill_method=None) * 100; return D.on(ix, D.avail((y.dropna() < x).astype(float), 1))


def specs(a, c, o, us):
    ix = c.index; kr = a in ("KOSPI", "KOSDAQ")
    S = {"ma200": ({200: lambda: ma(c, 200)}, {n: (lambda n=n: ma(c, n)) for n in (150, 175, 225, 250)}),
         "faber": ({10: lambda: faber(c, 10)}, {n: (lambda n=n: faber(c, n)) for n in (8, 9, 11, 12)}),
         "cross": ({"50/200": lambda: cross(c, 50, 200)}, {f"{x}/{y}": (lambda x=x, y=y: cross(c, x, y)) for x in (20, 50, 100) for y in (100, 150, 200, 250) if x < y and (x, y) != (50, 200)}),
         "cross_kr": ({"5/20": lambda: cross(c, 5, 20)}, {f"{x}/{y}": (lambda x=x, y=y: cross(c, x, y)) for x, y in ((5, 60), (20, 60), (20, 120))}),
         "tsmom": ({12: lambda: tsmom(c, 12, us)}, {n: (lambda n=n: tsmom(c, n, us)) for n in (6, 9, 10, 11)}),
         "voltarget": ({15: lambda: voltgt(c, 15)}, {n: (lambda n=n: voltgt(c, n)) for n in (10, 12, 18, 20)}),
         "vix_term": ({1.0: lambda: vixterm(ix, 1.)}, {n: (lambda n=n: vixterm(ix, n)) for n in (.95, .98, 1.05)}),
         "credit": ({"0.30/13w": lambda: credit(ix, .3, 13)}, {f"{x}/{w}w": (lambda x=x, w=w: credit(ix, x, w)) for x, w in ((.2, 13), (.4, 13), (.3, 8), (.3, 26))}),
         "nfci": ({0: lambda: nfci(ix, 0)}, {n: (lambda n=n: nfci(ix, n)) for n in (-.2, .2)}),
         "netliq": ({13: lambda: netliq(ix, 13)}, {n: (lambda n=n: netliq(ix, n)) for n in (8, 26)}),
         "m2real": ({0: lambda: m2real(ix, 0)}, {n: (lambda n=n: m2real(ix, n)) for n in (1, 2)}),
         "sahm": ({.5: lambda: sahm(ix, .5)}, {n: (lambda n=n: sahm(ix, n)) for n in (.4, .6)}),
         "curve": ({0: lambda: curve(ix, 0)}, {n: (lambda n=n: curve(ix, n)) for n in (-.25, .25)}),
         "resteep": ({12: lambda: resteep(ix, 12)}, {n: (lambda n=n: resteep(ix, n)) for n in (6, 18)}),
         "cfnai": ({-.7: lambda: cfnai(ix, -.7)}, {n: (lambda n=n: cfnai(ix, n)) for n in (-.5, -.9)}),
         "claims": ({15: lambda: claims(ix, 15)}, {n: (lambda n=n: claims(ix, n)) for n in (10, 20)}),
         "gtt": ({12: lambda: gtt(c, 12)}, {n: (lambda n=n: gtt(c, n)) for n in (10, 15)}),
         "fed_tight": ({.5: lambda: fedtight(ix, .5)}, {n: (lambda n=n: fedtight(ix, n)) for n in (.25, 1.)}),
         "y10_surge": ({1.: lambda: y10(ix, 1.)}, {n: (lambda n=n: y10(ix, n)) for n in (.75, 1.25)}),
         "cape": ({90: lambda: cape(ix, 90)}, {n: (lambda n=n: cape(ix, n)) for n in (80, 95)}),
         "erp": ({10: lambda: erp(ix, 10)}, {n: (lambda n=n: erp(ix, n)) for n in (5, 20)}),
         "season": ({"v2": lambda: season(ix, D.spx_long()[0])}, {}),
         "distday": ({5: lambda: distday(o, 5)}, {n: (lambda n=n: distday(o, n)) for n in (4, 6)}),
         "vprofile": ({252: lambda: vprof(o, 252)}, {n: (lambda n=n: vprof(o, n)) for n in (126, 504)}),
         "donch": ({252: lambda: donch(c, 252)}, {n: (lambda n=n: donch(c, n)) for n in (126, 504)}),
         "ndx_lead": ({5: lambda: ndxlead(ix, 5)}, {n: (lambda n=n: ndxlead(ix, n)) for n in (3, 7, 10)})}
    if kr:
        S["krw"] = ({200: lambda: krw(ix, 200)}, {n: (lambda n=n: krw(ix, n)) for n in (150, 250)})
        S["export"] = ({0: lambda: export(ix, 0)}, {n: (lambda n=n: export(ix, n)) for n in (-5, 5)})
        lag = {"vix_term", "credit", "nfci", "netliq", "m2real", "sahm", "curve", "resteep", "cfnai", "claims", "fed_tight", "y10_surge", "cape", "erp", "season", "ndx_lead"}
        for k in lag:                                   # 한국 마감 때 미국 당일 값은 아직 없다 → 하루 더 민다
            S[k] = tuple({p: (lambda f=f: f().shift(1)) for p, f in g.items()} for g in S[k])
    return S


def load(a):
    if a == "SPXL":
        c, r = D.spx_long(); o = D.yahoo("SPX"); o = o[o.volume > 0]; return c, r, o.reindex(c.index[c.index >= o.index[0]]).dropna(subset=["close"])
    o = D.yahoo(a); c = o.close; return c, c.pct_change().dropna(), o


def job(args):
    a, k = args; c, r, o = load(a); us = a not in ("KOSPI", "KOSDAQ"); per = 365 if a == "BTC" else 252
    cash = D.cash_daily(r.index) if us else pd.Series(0., r.index)
    base, nb = specs(a, c, o, us)[k]; res = dict(asset=a, rule=k)
    p0, f0 = next(iter(base.items())); z0 = f0().reindex(r.index); st = z0.first_valid_index()
    if st is None or (r.index[-1] - st).days < 365 * 8: return {**res, "skip": "자료 부족"}
    rr, cc = r[r.index >= st], cash[cash.index >= st]; cuts = [x for x in CUT_US if x > st + pd.Timedelta(days=700)] if a == "SPXL" else None
    if cuts is not None and not cuts: cuts = None
    z0 = z0.reindex(rr.index).ffill().fillna(0)
    for lv, nm in ((0., "off0"), (.5, "off50")):
        expo = (1 - z0 * (1 - lv)).values; d = K.evaluate(rr, cc, expo, per=per, cuts=cuts, n=1000 if (lv == 0 or a == "SPXL") else 0)
        d["cost"] = {str(q): K.stats(K.apply(rr.values, cc.values, expo, q), per) for q in (0, .003)}
        N = []
        for p, f in nb.items():
            zz = f().reindex(rr.index); s2 = zz.first_valid_index()
            if s2 is None: continue
            x = rr[rr.index >= s2]; e = (1 - zz.reindex(x.index).ffill().fillna(0) * (1 - lv)).values
            s, b = K.stats(K.apply(x.values, cc.reindex(x.index).values, e, .001), per), K.stats(x.values, per)
            N.append(dict(par=p, CAGR=s["CAGR"], MDD=s["MDD"], dCAGR=s["CAGR"] - b["CAGR"], dMDD=s["MDD"] - b["MDD"], g1=bool(s["CAGR"] - b["CAGR"] >= -3 and s["MDD"] - b["MDD"] >= 5)))
        d["nb"] = N; d["g2"] = (sum(x["g1"] for x in N) >= len(N) / 2) if N else None
        d["par"] = p0; d["now"] = float(z0.iloc[-1]); res[nm] = d
    if a == "SPXL": z0.to_frame("z").to_parquet(os.path.join(D.CACHE, f"sig_{k}.parquet"))
    return res


def main():
    c, r, o = load("KOSPI"); names = list(specs("KOSPI", c, o, False)); jobs = [(a, k) for a in ASSETS for k in names if not (k in ("krw", "export") and a not in ("KOSPI", "KOSDAQ"))]
    jobs.sort(key=lambda j: (j[1] not in ("vprofile", "distday", "voltarget"), j[0] != "SPXL"))
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, jobs))
    ok = [x for x in R if "off0" in x and x["asset"] == "SPXL"]; ps = [(x, n) for x in ok for n in ("off0", "off50")]
    for (x, n), f in zip(ps, K.bh_fdr([x[n]["p"] for x, n in ps])): x[n]["fdr"] = bool(f)
    for x in R:
        for n in ("off0", "off50"):
            if n in x and "g5" in x[n]: d = x[n]; d["pass"] = bool(d["g1"] and d["g2"] is not False and d["g3"] and d["g4"] and d["g5"])
    D.dump("rules", R); return R


if __name__ == "__main__":
    R = main()
    for a in ASSETS:
        print("==", a)
        for x in sorted([x for x in R if x["asset"] == a and "off0" in x], key=lambda x: -x["off0"]["st"]["Calmar"]):
            for n in (("off0", "off50") if a == "SPXL" else ("off0",)):
                d = x[n]; print(f'{x["rule"]:10}{n:6}{str(d["start"])[:7]} BH {d["bh"]["CAGR"]:5.1f}/{d["bh"]["MDD"]:5.0f} → {d["st"]["CAGR"]:5.1f}/{d["st"]["MDD"]:5.0f} 고정 {d["const"]["CAGR"]:5.1f}/{d["const"]["MDD"]:5.0f} 노출{d["expo"]:4.0f} 전환{d["switches"]:4} p={d["p"]:.3f} g={"".join("O" if d[g] else ("-" if d[g] is None else "x") for g in ("g1","g2","g3","g4","g5"))} {"PASS" if d["pass"] else ""} {"FDR" if d.get("fdr") else ""} now={d["now"]:.0f}')
    print("skip", [(x["asset"], x["rule"]) for x in R if "skip" in x])
