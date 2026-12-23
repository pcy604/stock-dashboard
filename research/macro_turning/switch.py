# -*- coding: utf-8 -*-
"""탐색(사전등록 밖) — 한국 '금리 방향' 단서: ① 주도 팩터 고르기의 이웃값 ② v1.9 축소 ③ v1.9 ↔ 방어·가치 바구니 교체(대조 = 같은 비율 고정 혼합)."""
import os, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
import data as D, controls as K, panel as P, leadership as LD, overlay as OV
import warnings; warnings.filterwarnings("ignore")
F = LD.F; G = {"26주": 130, "13주": 65, "39주": 195, "52주": 260}


def up(wk, n, us=False): y = F["DGS10"].dropna(); d = (y - y.shift(n)).dropna(); return D.on(wk - pd.Timedelta(days=0 if us else 1), d).gt(0).astype(float).values


def picks(_=None):
    X = pd.read_parquet(os.path.join(D.CACHE, "lead_KR.parquet")); V = X.values; o = {}
    for g, n in G.items():
        l = np.r_[0, up(X.index, n)[:-1]].astype(int)
        for top in (2, 3, 4): 
            a, b = LD.pick(V, l, 2, top), LD.pick(V, l, 2, top, cond=False); m = min(len(a), len(b)); d = a[-m:] - b[-m:]; h = m // 2; rng = np.random.default_rng(5); T = len(l); pl = [LD.pick(V, np.roll(l, s), 2, top).mean() for s in rng.integers(26, T - 26, 300)]
            o[f"{g}·상위{top}"] = dict(gain=d.mean() * 52, t=K.nw_t(d, 13), first=d[:h].mean() * 52, second=d[h:].mean() * 52, p=(1 + sum(x >= a.mean() for x in pl)) / 301)
    return o


def basket(kind):
    dt, st, M = P.load("KR", ("close", "marcap", "pbr")); c = M["close"]; r = P.rets(c); U = np.isfinite(c) & (M["marcap"] >= 1e11) & np.isfinite(P.lag(c, 52)); q = {"저PBR": P.rank(-np.where(M["pbr"] > 0, M["pbr"], np.nan), U), "저변동성": P.rank(-pd.DataFrame(r).rolling(52, min_periods=40).std().values, U)}
    s = P.rank(q["저PBR"] + q["저변동성"], U) if kind == "합성" else q[kind]; sel = s > .8; out = np.full(len(dt), np.nan); prev = None
    for t in range(2, len(dt)):
        c0 = 0.
        if (t - 2) % 4 == 0 and sel[t - 2].sum() >= 10: w = sel[t - 2] / sel[t - 2].sum(); c0 = .003 * (np.abs(w - prev).sum() / 2 if prev is not None else 0) * 2; prev = w
        if prev is not None: ok = (prev > 0) & np.isfinite(r[t]); out[t] = r[t][ok].mean() - c0 if ok.any() else 0
    return kind, pd.Series(out, dt + pd.Timedelta(days=4))


def main():
    with ProcessPoolExecutor(4) as ex: a = ex.submit(picks); B = dict(ex.map(basket, ("저PBR", "저변동성", "합성"))); pk = a.result()
    O = dict(picks=pk, cut={}, swap={}); E = pd.read_parquet(os.path.join(D.CACHE, "v19_KR.parquet"))["원본"]; e = E.copy(); e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4); q = lambda s, b=None: K.stats((s[:b] if b else s).pct_change().dropna().values, 52)
    O["ref"] = {"2010-05~2026-11-23": q(e, "2026-11-27"), "2017-06~2026-11-23": q(e["2017-06-01":], "2026-11-27"), "2010-05~끝": q(e)}
    r = e.pct_change().dropna(); r = r.iloc[np.flatnonzero(r.values != 0)[0]:]; zero = r * 0
    for g, n in G.items():
        for lv in (.5, 0.): O["cut"][f"{g}|{int(lv * 100)}"] = K.evaluate(r, zero, 1 - up(r.index, n) * (1 - lv), .003, 52)
    for k, b in B.items():
        b = b.reindex(r.index).fillna(0)
        for g, n in G.items():
            z = up(r.index, n); w = np.r_[0, z[:-1]]; f = lambda w: (1 - w) * r.values + w * b.values - np.abs(np.diff(np.r_[0, w])) * .006; x = f(w); m = w.mean(); s = K.stats(x, 52); mix = K.stats((1 - m) * r.values + m * b.values, 52)      # 교체 = 양쪽 매매 0.6%
            rng = np.random.default_rng(9); T = len(r); pl = np.array([(lambda v: (v["Calmar"], v["CAGR"]))(K.stats(f(np.roll(w, h)), 52)) for h in rng.integers(26, T - 26, 1000)]); h = T // 2
            O["swap"][f"{k}|{g}"] = dict(st=s, mix=mix, bask=K.stats(b.values, 52), share=m * 100, switches=int(np.abs(np.diff(w)).sum()), p=(1 + (pl[:, 0] >= s["Calmar"]).sum()) / 1001, p_cagr=(1 + (pl[:, 1] >= s["CAGR"]).sum()) / 1001, half=[[K.stats(y[a:c], 52)["CAGR"] for y in (x, r.values)] for a, c in ((0, h), (h, T))])
    z = up(r.index, 130); w = np.r_[0, z[:-1]]; d = [(r.values[w == i].mean() * 5200, r.values[w == i]) for i in (0, 1)]; diff = d[0][0] - d[1][0]; rng = np.random.default_rng(3); pl = [r.values[np.roll(w, h) == 0].mean() * 5200 - r.values[np.roll(w, h) == 1].mean() * 5200 for h in rng.integers(26, len(r) - 26, 2000)]
    O["rate_gap"] = dict(down=d[0][0], up=d[1][0], diff=diff, p=(1 + sum(x >= diff for x in pl)) / 2001, by_year={int(y): (g[w[r.index.year == y] == 0].sum() * 100, g[w[r.index.year == y] == 1].sum() * 100) for y, g in r.groupby(r.index.year)})
    # 시장 폭(한국 40주선 위 비율 < 40%) 을 v1.9 에
    d = pd.read_parquet(os.path.join(D.PANEL, "quant_panel_KR.parquet"), columns=["sym", "date", "close", "marcap"]); d["date"] = pd.to_datetime(d.date); c = d.pivot_table(index="date", columns="sym", values="close"); mc = d.pivot_table(index="date", columns="sym", values="marcap"); a = c.rolling(40, min_periods=40).mean(); ok = a.notna() & (mc >= 1e11); br = ((c > a) & ok).sum(axis=1) / ok.sum(axis=1).replace(0, np.nan) * 100; br.index += pd.Timedelta(days=4)
    O["breadth"] = {f"v1.9|{t}|{int(l * 100)}": K.evaluate(r, zero, 1 - (br.reindex(r.index) < t).astype(float).values * (1 - l), .003, 52) for t in (30, 40, 50) for l in (.5, 0.)}
    D.dump("switch", O); return O


if __name__ == "__main__":
    O = main(); s = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}/{d["Calmar"]:.2f}'
    print({k: s(v) for k, v in O["ref"].items()}); print({k: tuple(round(float(x), 2) for x in v.values()) for k, v in O["picks"].items()})
    for g in ("cut", "breadth"):
        for k, d in O[g].items(): print(g, k, s(d["bh"]), "→", s(d["st"]), "고정", s(d["const"]), "p=%.3f" % d["p"], "".join("O" if d[x] else "x" for x in ("g1", "g3", "g4", "g5")))
    for k, d in O["swap"].items(): print(k, s(d["st"]), "혼합", s(d["mix"]), "바구니", s(d["bask"]), "전환", d["switches"], "p=%.3f cagr p=%.3f" % (d["p"], d["p_cagr"]), [[round(float(x), 1) for x in h] for h in d["half"]])
    print({k: v for k, v in O["rate_gap"].items() if k != "by_year"}); print({y: (round(float(a)), round(float(b))) for y, (a, b) in O["rate_gap"]["by_year"].items()})
