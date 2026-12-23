# -*- coding: utf-8 -*-
"""R1 금리 사건 — 이후 3·6·12개월 S&P500 총수익과 최대 하락을 '아무 달에나 산 경우'와 비교."""
import numpy as np, pandas as pd
import data as D, controls as K
import warnings; warnings.filterwarnings("ignore")
F = D.fred(); c, r = D.spx_long(); EQ = (1 + r).cumprod(); IX = EQ.index

# FOMC 결정일(1994~) — 월간 FEDFUNDS 로 대조한다
FOMC = {"첫 인상": ["1994-02-04", "1999-06-30", "2004-06-30", "2015-12-16", "2022-03-16"],
        "마지막 인상": ["1995-02-01", "2000-05-16", "2006-06-29", "2018-12-19", "2023-07-26"],
        "첫 인하": ["1995-07-06", "1998-09-29", "2001-01-03", "2007-09-18", "2019-07-31", "2024-09-18"]}


def fwd(d):
    i = IX.searchsorted(pd.Timestamp(d)); o = {}
    for m, n in ((3, 63), (6, 126), (12, 252)):
        if i + n < len(IX): x = EQ.iloc[i:i + n + 1] / EQ.iloc[i]; o[f"r{m}"] = (x.iloc[-1] - 1) * 100; o[f"dd{m}"] = (x.min() - 1) * 100
    return o


def pack(days, rng=np.random.default_rng(3)):
    f = [fwd(d) for d in days]; o = dict(n=len(days), dates=list(days))
    for k in ("r3", "r6", "r12", "dd12"):
        v = [x[k] for x in f if k in x]
        if v:
            o[k] = np.mean(v); o[k + "_n"] = len(v); o[k + "_med"] = np.median(v); o[k + "_neg"] = np.mean(np.array(v) < 0) * 100
            # 같은 개수를 무작위 날짜에서 뽑았을 때 이보다 나쁜(낮은) 비율
            b = BASE[k]; s = rng.choice(b, (4000, len(v))).mean(1); o[k + "_pct"] = (s < np.mean(v)).mean() * 100
    return o


ME = [d for d in pd.Series(IX, IX).resample("ME").last()]; _b = [fwd(d) for d in ME]; BASE = {k: np.array([x[k] for x in _b if k in x]) for k in ("r3", "r6", "r12", "dd12")}


def cycles():
    """FEDFUNDS 월간 지그재그(1.0%p) → 저점 다음 달 = 첫 인상, 고점 달 = 마지막 인상. 첫 인하 = 고점 뒤 0.2%p 이상 낮아진 첫 달. 날짜는 '알 수 있는' 다음 달 초."""
    s = F["FEDFUNDS"]; s = s[s.index >= "1954-07-01"]; ev = {"첫 인상": [], "마지막 인상": [], "첫 인하": []}; up, hi, lo = True, (s.index[0], s.iloc[0]), None
    for d, v in s.items():
        if up:
            if v >= hi[1]: hi = (d, v)
            elif v <= hi[1] - 1.0:
                a = s[(s.index > hi[0]) & (s <= hi[1] - .2)].index[0]; ev["마지막 인상"].append(hi[0] + pd.offsets.MonthEnd(1)); ev["첫 인하"].append(a + pd.offsets.MonthEnd(1)); up, lo = False, (d, v)
        else:
            if v <= lo[1]: lo = (d, v)
            elif v >= lo[1] + 1.0: ev["첫 인상"].append(s[(s.index > lo[0]) & (s >= lo[1] + .1)].index[0] + pd.offsets.MonthEnd(1)); up, hi = True, (d, v)
    return ev


def main():
    res = dict(base={k: dict(mean=v.mean(), med=np.median(v), neg=(v < 0).mean() * 100, n=len(v)) for k, v in BASE.items()})
    ev = cycles(); res["machine"] = {k: pack(v) for k, v in ev.items()}; res["fomc"] = {k: pack(v) for k, v in FOMC.items()}
    ur = F["USREC"]; rec = lambda d: ur[(ur.index >= pd.Timestamp(d) - pd.offsets.MonthBegin(1)) & (ur.index <= pd.Timestamp(d) + pd.Timedelta(days=365))].max() > 0
    res["cut_recession"] = pack([d for d in ev["첫 인하"] if rec(d)]); res["cut_no_recession"] = pack([d for d in ev["첫 인하"] if not rec(d)])
    # 수익률곡선
    for nm, s in (("10Y3M", pd.concat([(F["DGS10"] - F["DTB3"]).dropna()[:"1981-12-31"], F["T10Y3M"]])), ("10Y2Y", F["T10Y2Y"])):
        s = s.dropna(); inv, un, on_, k = [], [], False, 0; run = 0; pos = 0
        for d, v in s.items():
            if v < 0: run += 1; pos = 0
            else: pos += 1; run = 0
            if not on_ and run >= 10: on_ = True; inv.append(d)
            elif on_ and pos >= 20: on_ = False; un.append(d)
        def merge(L):                                   # 1년 안 반복은 첫 번째만
            o = []
            for d in L:
                if not o or (d - o[-1]).days > 365: o.append(d)
            return o
        inv, un = merge(inv), merge(un); res[nm + "_역전"] = pack(inv); res[nm + "_해소"] = pack(un)
        pk = [z for z in __import__("turns").zigzag(c[c.index >= s.index[0]], .2)]
        res[nm + "_역전→고점"] = [dict(inv=d, next_peak=next((p[0] for p in pk if p[0] >= d - pd.Timedelta(days=30)), None), months=next(((p[0] - d).days / 30.4 for p in pk if p[0] >= d - pd.Timedelta(days=30)), None)) for d in inv]
    y = F["DGS10"].dropna(); d6 = y - y.shift(126); hot, last = [], None
    for d in d6.index[d6 >= 1.0]:
        if last is None or (d - last).days > 180: hot.append(d)
        last = d
    res["10년물 6개월 +1%p"] = pack(hot)
    # 국면 분해: 금리 수준이 아니라 '금리 방향 × 신용 방향' 별 S&P500 연율·낙폭
    b = (F["BAA10Y"].dropna()); w = EQ.resample("W-FRI").last().pct_change(); Y = D.on(w.index, y).diff(26); B = D.on(w.index, b).diff(26)
    lab = pd.DataFrame(dict(Y=np.where(Y > 0, "금리↑", "금리↓"), B=np.where(B > 0, "신용악화", "신용개선")), w.index)[B.notna() & Y.notna()].shift(1).dropna(); g = w.reindex(lab.index)
    res["quad"] = {f"{a}·{q}": dict(n=len(x), ann=x.mean() * 5200, vol=x.std() * np.sqrt(52) * 100, sharpe=x.mean() / x.std() * np.sqrt(52), t=K.nw_t(x - g.mean(), 8)) for (a, q), x in g.groupby([lab.Y, lab.B])}
    # 실질금리 5분위
    real = (y.resample("ME").mean() - (F["CPIAUCSL"].pct_change(12, fill_method=None) * 100).pipe(D.avail, 1).reindex(y.resample("ME").mean().index)).dropna()
    q = pd.qcut(real, 5, labels=False); res["real"] = {int(k): dict(lo=real[q == k].min(), hi=real[q == k].max(), **{m: np.nanmean([fwd(d).get(m, np.nan) for d in real.index[q == k]]) for m in ("r12", "dd12")}) for k in range(5)}
    res["now"] = dict(fed=F["FEDFUNDS"].tail(6).to_dict() and {str(k)[:7]: v for k, v in F["FEDFUNDS"].tail(6).items()}, y10=y.iloc[-1], y10_6m=d6.iloc[-1], curve=F["T10Y3M"].iloc[-1], curve2=F["T10Y2Y"].iloc[-1], real=real.iloc[-1], baa=b.iloc[-1], baa26=b.iloc[-1] - b.iloc[-131], asof=y.index[-1])
    D.dump("rates", res); return res


if __name__ == "__main__":
    R = main(); f = lambda o: {k: (round(float(v), 1) if isinstance(v, (float, np.floating)) else v) for k, v in o.items() if k != "dates" and not k.endswith(("_n", "_med"))}
    print("BASE", {k: f(v) for k, v in R["base"].items()})
    for g in ("machine", "fomc"):
        for k, v in R[g].items(): print(g, k, f(v), [str(d)[:7] for d in v["dates"]])
    for k in ("cut_recession", "cut_no_recession", "10Y3M_역전", "10Y3M_해소", "10Y2Y_역전", "10Y2Y_해소", "10년물 6개월 +1%p"): print(k, f(R[k]), [str(d)[:7] for d in R[k]["dates"]])
    for n in ("10Y3M", "10Y2Y"): print([(str(x["inv"])[:7], str(x["next_peak"])[:7], x["months"] and round(x["months"])) for x in R[n + "_역전→고점"]])
    print({k: f(v) for k, v in R["quad"].items()}); print({k: f(v) for k, v in R["real"].items()}); print(R["now"])
