# -*- coding: utf-8 -*-
"""R7 지수 관문을 통과한 신호 5개를 v1.9 주간 곡선에 얹는다 + 국면별 v1.9 성적 + 미국 144곡선 + 과적합(DSR·PBO)."""
import os, sys, json, copy, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
import data as D, controls as K, rules as R, leadership as LD
sys.path.insert(0, D.ROOT); sys.path.insert(0, os.path.join(D.ROOT, "research"))
import warnings; warnings.filterwarnings("ignore")
S2 = dict(init=.5, pyramid=[[10, .25], [20, .25]]); SIG = ["ma200", "gtt", "faber", "cross", "claims"]; COST = .003


def signals(wk, us):
    """금요일 종가까지 아는 값. 가격 규칙은 그 시장 지수(코스피/S&P500), 고용 지표는 미국 것(한국은 하루 늦게)."""
    c = D.spx_long()[0] if us else D.yahoo("KOSPI").close; ix = c.index; lagd = lambda z: z if us else z.shift(1)
    Z = {"ma200": R.ma(c, 200), "gtt": R.gtt(c, 12), "faber": R.faber(c, 10), "cross": R.cross(c, 50, 200), "claims": lagd(R.claims(ix, 15))}
    b = R.F["BAA10Y"].dropna(); g = pd.Series(np.where((D.on(ix, (b - b.shift(130)).dropna()) > 0) | (D.on(ix, D.avail(R.F["FEDFUNDS"].diff(6).dropna(), 1)) < 0), 0., 1.), ix); Z["regime_accel(반대=축소)"] = lagd(g)
    return {k: D.on(wk, z.dropna()).fillna(0) for k, z in Z.items()}


def _asof(l, r, left_on, right_on, **k):
    """pandas 3 는 날짜 해상도(ns/us)가 다르면 거부한다 — 맞춘 뒤 원래 함수로. 저장소 코드는 고치지 않는다."""
    return _MA(l.assign(**{left_on: l[left_on].astype("datetime64[ns]")}), r.assign(**{right_on: r[right_on].astype("datetime64[ns]")}), left_on=left_on, right_on=right_on, **k)


_MA = pd.merge_asof


def curve(m):
    pd.merge_asof = _asof
    import live_v18_test as V8, quant_engine as Q
    if m == "KR":
        import live_v19_test as V9; P, _ = V9.load(os.path.join(D.PANEL, "quant_panel_KR.parquet")); px = {k: V8.index_w(k) for k in ("KOSPI", "KOSDAQ")}; bench = px["KOSPI"]; st, floor = "2010-05-03", 1e11
    else:
        d = pd.read_parquet(os.path.join(D.PANEL, "quant_panel_US.parquet")); d["date"] = pd.to_datetime(d.date); sm = d[["sym", "date"]].assign(market="US"); P = Q.Panel(d.drop(columns=["market"])); P.sym_market = sm; px = {"US": V8.index_w("SPX")}; bench = px["US"]; st, floor = "2014-03-03", 3e8
    blk = Q.market_block(P, P.sym_market, px, 5); s = copy.deepcopy(V8.LIVE); s.update(max_pos=10, entry=S2, start=st, market=m); s["filters"][0]["value"] = floor
    base = Q.run(P, s, bench_px=bench, entry_block=blk)["equity"]; wk = pd.DatetimeIndex(P.dates) + pd.Timedelta(days=4); Z = signals(wk, m == "US"); E = {"원본": base}
    for k in SIG: E["신규중지·" + k] = Q.run(P, s, bench_px=bench, entry_block=blk | (Z[k].values > 0)[:, None])["equity"]
    pd.DataFrame(E).to_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet")); return m


def judge(m, start=None):
    E = pd.read_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet")); E.index = pd.DatetimeIndex(E.index) + pd.Timedelta(days=4)
    if start: E = E[E.index >= start]
    r = E["원본"].pct_change().dropna(); first = np.flatnonzero(r.values != 0)[0]; r = r.iloc[first:]; us = m == "US"; Z = signals(r.index, us)
    t = R.F["DTB3"].dropna(); cash = (D.on(r.index, t) / 100 / 52).shift(1).fillna(0) if us else r * 0; o = dict(start=r.index[0], end=r.index[-1], weeks=len(r), base=K.stats(r.values, 52), rules={}, block={})
    for k, z in Z.items():
        for lv in (.7, .5, 0.): d = K.evaluate(r, cash, (1 - z * (1 - lv)).values, COST, 52); d["pass"] = bool(d["g1"] and d["g3"] and d["g4"] and d["g5"]); o["rules"][f"{k}|{int(lv * 100)}"] = d
    for c in E.columns[1:]:
        x = E[c].pct_change().reindex(r.index).fillna(0); s = K.stats(x.values, 52); o["block"][c] = dict(st=s, dCAGR=s["CAGR"] - o["base"]["CAGR"], dMDD=s["MDD"] - o["base"]["MDD"])
    L = LD.regime(r.index, us).shift(1); b = (D.spx_long()[0] if us else D.yahoo("KOSPI").close); b = D.on(r.index, b).pct_change().fillna(0); T = {}
    for i in range(8):
        k = (L == i).values
        if k.sum(): T[LD.NAME[i]] = dict(weeks=int(k.sum()), ann=r[k].mean() * 5200, ex=(r - b)[k].mean() * 5200, t=K.nw_t((r - b)[k].values, 8)) if k.sum() >= 60 else dict(weeks=int(k.sum()))
    for nm, bt, on, off in (("금리", 4, "상승", "하락"), ("신용", 2, "악화", "개선"), ("추세", 1, "위", "아래")):
        for w, l in ((1, on), (0, off)): k = L.notna().values & (((L.fillna(0).astype(int) & bt) > 0).values == bool(w)); T[f"{nm} {l}"] = dict(weeks=int(k.sum()), ann=r[k].mean() * 5200, ex=(r - b)[k].mean() * 5200, t=K.nw_t((r - b)[k].values, 8))
    o["regime"] = T; return o


def us144():
    d = json.load(open(os.path.join(D.ROOT, "results/robust_rs.json"))); cv = d["curves"]; dt = pd.DatetimeIndex(d["dates"]); wk = dt + pd.Timedelta(days=(4 - dt[0].weekday()) % 7); Z = signals(wk, True); cash = (D.on(wk, R.F["DTB3"].dropna()) / 100 / 52).shift(1).fillna(0).values; o = {}
    X = [np.asarray(v["eq"] if isinstance(v, dict) else v, float) for v in (cv.values() if isinstance(cv, dict) else cv)]
    for k in SIG:
        q = []
        for e in X:
            r = pd.Series(np.r_[0, e[1:] / e[:-1] - 1], wk).fillna(0); z = K.evaluate(r, pd.Series(cash, wk), (1 - Z[k]).values, COST, 52, n=0); q.append((z["dCAGR"], z["dMDD"], z["g1"], z["g4"]))
        q = np.array(q, float); o[k] = dict(n=len(q), dCAGR=np.median(q[:, 0]), dMDD=np.median(q[:, 1]), g1=q[:, 2].mean() * 100, g4=q[:, 3].mean() * 100)
    return o


def overfit():
    import overfit as O; c, r, _ = R.load("SPXL"); cash = D.cash_daily(r.index); C, st = {}, pd.Timestamp("1972-01-01")
    for f in sorted(os.listdir(D.CACHE)):
        if not f.startswith("sig_"): continue
        z = pd.read_parquet(os.path.join(D.CACHE, f)).z
        if z.first_valid_index() > st: continue
        rr = r[r.index >= st]; x = K.apply(rr.values, cash.reindex(rr.index).values, 1 - z.reindex(rr.index).ffill().fillna(0).values, .001); C[f[4:-8]] = (1 + pd.Series(x - cash.reindex(rr.index).values, rr.index)).resample("W-FRI").prod() - 1
    M = pd.DataFrame(C); sr = O.sharpe(M.values); best = M.columns[sr.argmax()]; bh = (1 + (r - cash)[r.index >= st]).resample("W-FRI").prod() - 1
    return dict(n=M.shape[1], names=list(M), best=best, best_sr=sr.max() * 52 ** .5, bh_sr=O.sharpe(bh.values) * 52 ** .5, sr={k: v * 52 ** .5 for k, v in zip(M, sr)}, dsr=O.dsr(M[best].values, sr), pbo=O.pbo(M.values))


if __name__ == "__main__":
    if "--curves" in sys.argv:
        with ProcessPoolExecutor(2) as ex: print(list(ex.map(curve, ("KR", "US"))))
    with ProcessPoolExecutor(4) as ex: f = [ex.submit(judge, *a) for a in (("KR",), ("KR", "2017-06-05"), ("US",))]; g, h = ex.submit(us144), ex.submit(overfit); O = dict(KR=f[0].result(), KR2017=f[1].result(), US=f[2].result(), us144=g.result(), overfit=h.result())
    D.dump("overlay", O); s = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'
    for m in ("KR", "KR2017", "US"):
        o = O[m]; print("==", m, o["start"].date(), o["end"].date(), "원본", s(o["base"]))
        for k, d in o["rules"].items(): print(f'{k:26}{s(d["st"])} 고정 {s(d["const"])} 노출{d["expo"]:.0f} 전환{d["switches"]} p={d["p"]:.3f}', "".join("O" if d[x] else "x" for x in ("g1", "g3", "g4", "g5")), "PASS" if d["pass"] else "")
        print({k: s(v["st"]) for k, v in o["block"].items()}); print({k: (v["weeks"], *(round(v[q], 1) for q in ("ann", "ex", "t") if q in v)) for k, v in o["regime"].items()})
    print(O["us144"]); print(O["overfit"])
