# -*- coding: utf-8 -*-
"""사전등록 2-A — v1.9 + 다른 자산 섞기 (세후 · 재조정 주기 · 2008 포함)."""
import os, numpy as np, pandas as pd
import data as D, controls as K, public as P
S0 = 1e8                                            # 원금 1억원

def load(m, kind="본형"):
    e = pd.read_parquet(os.path.join(D.CACHE, "v19_KR_2006.parquet"))[kind] if m == "KR" else pd.read_parquet(os.path.join(D.CACHE, "v19_US.parquet"))["원본"]
    e = e.dropna(); e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4); x = e.pct_change().dropna(); return x.iloc[np.flatnonzero(x.values != 0)[0]:]

def assets(ix, kr):
    """원화 환산 총수익(배당 15% 원천징수 뒤)과 주간 수익. 한국은 목요일 미국 종가까지만."""
    c = ix - pd.Timedelta(days=int(kr)); at = lambda q: pd.Series(q.dropna().reindex(q.dropna().index.union(c)).ffill().reindex(c).values, ix); net = {}
    for t in ("SPY", "AGG", "GLD"):
        y = D.yahoo(t); a, p = y.adj.pct_change(), y.close.pct_change(); net[t] = (1 + p + .85 * (a - p)).cumprod()
    fx = at(D.yahoo("KRW").adj)                        # 과세는 원화 기준. 미국 v1.9 도 한국 거주자로 보고 원화 손익으로 센다
    r = {t: (at(v) * fx).pct_change().fillna(0) for t, v in net.items()}
    px = P.px(); h = (1 + P.curve(px, P.weights(px)["HAA"])).cumprod(); r["HAA"] = (at(h) * fx).pct_change()
    return dict(S=r["SPY"], B=.6 * r["SPY"] + .4 * r["AGG"], G=r["GLD"], SG=.5 * r["SPY"] + .5 * r["GLD"], HAA=r["HAA"], CASH=pd.Series(.02 / 52, ix)), fx.pct_change().fillna(0)

def sim(x, a, w, reb, tax="직접", us=False, hair=0.):
    """v 전략 가치, b 자산 가치, c 자산 취득가. 세금은 연말에 재산에서 비례해 낸다. 마지막에 청산."""
    ix = x.index; X = x.values; A = a.values - hair / 52; yr, q = ix.year.values, ix.quarter.values; n = len(X); v, b = S0 * (1 - w), S0 * w; c = b; v0 = v; gain = 0.; T = 0.; out = np.empty(n)
    def due(g, vg):
        if tax is None: return 0.
        t = .22 * max(g + (vg if us else 0) - 2.5e6, 0) if tax == "직접" else g * .154
        return t + (.22 * max(vg - 2.5e6, 0) if us and tax != "직접" else 0)
    for i in range(n):
        v *= 1 + X[i]; b *= 1 + A[i]; last = i == n - 1; ye = last or yr[i + 1] != yr[i]; do = w > 0 and (reb == "주" or (reb == "분기" and (ye or q[i + 1] != q[i])) or (reb == "연" and ye))
        if do and not last:
            d = w * (v + b) - b
            if d < 0: g = -d / b * (b - c); c *= 1 + d / b; gain += g if tax == "직접" else max(g, 0)
            else: c += d
            cost = abs(d) * .0045; b += d; v -= d + cost; v0 -= d
        if last and w > 0: gain += (b - c) if tax == "직접" else max(b - c, 0); b -= b * .0015
        if ye: t = due(gain, v - v0); k = t / (v + b); T += t; c *= 1 - k if w > 0 else 1; v *= 1 - k; b *= 1 - k; v0 = v; gain = 0.
        out[i] = v + b
    r = pd.Series(np.diff(np.concatenate([[S0], out])) / np.concatenate([[S0], out[:-1]]), ix); r.attrs["tax"] = T; return r

st = lambda r: {k: float(v) for k, v in K.stats(np.asarray(r), 52).items()}
def boot(X, Y, n=2000, L=52, seed=11):
    g = np.random.default_rng(seed); m = len(X); k = int(np.ceil(m / L)); s = g.integers(0, m, (n, k)); i = ((s[:, :, None] + np.arange(L)) % m).reshape(n, -1)[:, :m]
    def cal(z): e = np.cumprod(1 + z[i], 1); return (e[:, -1] ** (52 / m) - 1) / -(e / np.maximum(1, np.maximum.accumulate(e, 1)) - 1).min(1)
    return float((cal(Y) > cal(X)).mean())

def main():
    o = {}
    for nm, m, kind in (("한국 본형", "KR", "본형"), ("한국 간이형", "KR", "간이형"), ("미국", "US", "")):
        x = load(m, kind); us = m == "US"; A, fx = assets(x.index, not us)
        if us: x = (1 + x) * (1 + fx) - 1
        base = {t: sim(x, x * 0, 0., "분기", t, us) for t in ("직접", "ETF", None)}; q = dict(start=str(x.index[0].date()), base=st(base["직접"]), base_pre=st(base[None]), A={}, own={k: st(a.dropna()) for k, a in A.items() if k != "CASH"}, corr={k: float(x.corr(a)) for k, a in A.items() if k != "CASH"})
        cash = {w: sim(x, A["CASH"], w, "분기", None if not us else "직접", us) for w in (.2, .3, .5)}; q["cash30"] = st(cash[.3])
        for k in ("S", "B", "G", "SG", "HAA"):
            a = A[k]; full = a.notna().all() or k != "HAA"; xx = x if k != "HAA" else x[a.notna()]; aa = a.reindex(xx.index).fillna(0); b0 = base["직접"] if k != "HAA" else sim(xx, xx * 0, 0., "분기", "직접", us); B = st(b0); y = sim(xx, aa, .3, "분기", "직접", us); Y = st(y); C = st(cash[.3]) if k != "HAA" else st(sim(xx, A["CASH"][xx.index], .3, "분기", None if not us else "직접", us))
            ok1 = lambda s: bool(s["CAGR"] >= B["CAGR"] - 3 and s["MDD"] >= B["MDD"] + 5); nb = {f"{int(w*100)}% {rb}": st(sim(xx, aa, w, rb, "직접", us)) for w, rb in ((.2, "분기"), (.5, "분기"), (.3, "주"), (.3, "연"))}; hc = st(sim(xx, aa, .3, "분기", "직접", us, .05)); th = []
            for t in np.array_split(np.arange(len(xx)), 3): u, z = st(b0.iloc[t]), st(y.iloc[t]); th.append(dict(a=str(xx.index[t[0]].date()), base=u, mix=z, ok=bool(z["MDD"] > u["MDD"] and z["Calmar"] >= u["Calmar"])))
            cr = [float((1 + z["2007-11":"2009-03"]).prod() - 1) * 100 for z in (b0, y)] if not us else None; pb = boot(b0.values, y.values)
            c = [ok1(Y), Y["CAGR"] > C["CAGR"] and Y["Calmar"] > C["Calmar"], sum(t["ok"] for t in th) >= 2, ok1(hc), (cr[1] >= cr[0]) if cr else None, sum(ok1(z) for z in nb.values()) >= 3, pb >= .9]
            q["A"][k] = dict(mix=Y, pre=st(sim(xx, aa, .3, "분기", None, us)), etf=st(sim(xx, aa, .3, "분기", "ETF", us)), base=B, cash=C, hair=hc, nb=nb, thirds=th, crisis=cr, boot=pb, tax=float(y.attrs["tax"]), c=[None if z is None else bool(z) for z in c], ok=bool(all(z for z in c if z is not None)), since2010=[st(z["2010-05":]) for z in (b0, y)], y2026h2=[float((1 + z["2026-07":]).prod() - 1) * 100 for z in (b0, y)])
        q["exposure"] = None if us else pd.read_parquet(os.path.join(D.CACHE, "v19_KR_2006.parquet"))[kind + "_노출"].groupby(lambda t: t.year).mean().round(2).to_dict(); o[nm] = q
    D.dump("blend", o); return o

if __name__ == "__main__":
    f = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'
    for m, q in main().items():
        print("==", m, q["start"], "세후", f(q["base"]), "세전", f(q["base_pre"]), "현금30", f(q["cash30"]), "단독", {k: f(v) for k, v in q["own"].items()}, "상관", {k: round(v, 2) for k, v in q["corr"].items()}, "\n노출", q["exposure"])
        for k, d in q["A"].items(): print(f'{k:4}', "합격" if d["ok"] else "탈락", d["c"], "원본", f(d["base"]), "섞기", f(d["mix"]), "세전", f(d["pre"]), "국내ETF", f(d["etf"]), "-5%p", f(d["hair"]), "이웃", {a: f(b) for a, b in d["nb"].items()}, "위기", d["crisis"] and [round(z) for z in d["crisis"]], "재표집", round(d["boot"], 2), "세금만원", round(d["tax"] / 1e4), "26H2", [round(z, 1) for z in d["y2026h2"]], "\n     ", [(t["a"], f(t["base"]), f(t["mix"]), t["ok"]) for t in d["thirds"]])
