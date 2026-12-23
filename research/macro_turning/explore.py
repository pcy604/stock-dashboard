# -*- coding: utf-8 -*-
"""탐색(사전등록 밖) — ① 발표 뒤 성적 ② 매물대에서 거래량의 몫(거래량을 1로 바꾼 가짜 매물대) ③ GEM·60/40 ④ 한국 시장 폭."""
import os, numpy as np, pandas as pd
import data as D, controls as K, rules as R
import warnings; warnings.filterwarnings("ignore")
PUB = {"ma200": "2007-01-01", "faber": "2007-01-01", "cross": "1992-12-01", "tsmom": "2012-05-01", "gtt": "2016-01-01", "claims": "2009-01-01", "vprofile": "1986-01-01", "donch": "1970-01-01"}

def main():
    out = {}; c, r, o = R.load("SPXL"); cash = D.cash_daily(r.index); P = {}
    for k, d0 in PUB.items():
        z = pd.read_parquet(os.path.join(D.CACHE, f"sig_{k}.parquet")).z; q = {}
        for nm, a, b in (("발표 전", None, d0), ("발표 후", d0, None), ("2010~", "2010-01-01", None)):
            rr = r[(r.index >= (a or z.index[0])) & (r.index < (b or "2100"))]
            if len(rr) < 500: continue
            x = K.apply(rr.values, cash.reindex(rr.index).values, 1 - z.reindex(rr.index).ffill().fillna(0).values, .001); m = 1 - z.reindex(rr.index).mean()
            q[nm] = dict(start=rr.index[0], st=K.stats(x, 252), bh=K.stats(rr.values, 252), const=K.stats(m * rr.values + (1 - m) * cash.reindex(rr.index).values, 252))
        P[k] = dict(pub=d0, **{"res": q})
    out["post_pub"] = P
    V = {}
    for a in ("SPXL", "NDX", "RUT", "KOSPI", "KOSDAQ", "BTC"):
        c, r, o = R.load(a); us = a not in ("KOSPI", "KOSDAQ"); per = 365 if a == "BTC" else 252; cs = D.cash_daily(r.index) if us else r * 0
        o1 = o.copy(); o1["volume"] = np.where(o.volume.fillna(0) > 0, 1., 0.); z1, z2, z3 = R.vprof(o, 252), R.vprof(o1, 252), R.donch(c, 252); st = z1.first_valid_index(); rr = r[r.index >= st]
        f = lambda z: K.stats(K.apply(rr.values, cs.reindex(rr.index).values, 1 - z.reindex(rr.index).ffill().fillna(0).values, .001), per)
        V[a] = dict(volume=f(z1), equal=f(z2), donch=f(z3), bh=K.stats(rr.values, per))
    out["vp_control"] = V
    # GEM(안토나치): 월말, 미국 12개월 > 현금이면 미국·해외 중 강한 쪽, 아니면 채권
    p = pd.DataFrame({k: D.yahoo(k).adj for k in ("SPY", "EFA", "AGG")}).dropna(); m = p.resample("ME").last(); m = m.iloc[:-1]; ret = m.pct_change(); y = m / m.shift(12) - 1; ca = D.on(m.index, R.F["DTB3"] / 100)
    pick = pd.Series(np.where(y.SPY > ca, np.where(y.SPY >= y.EFA, "SPY", "EFA"), "AGG"), m.index)[y.SPY.notna()]; g = pd.Series([ret.loc[d, k] for d, k in pick.shift(1).dropna().items()], pick.index[1:]); sw = (pick != pick.shift(1)).shift(1).reindex(g.index).fillna(False) * .002
    out["gem"] = dict(start=g.index[0], gem=K.stats(g - sw, 12), spy=K.stats(ret.SPY.reindex(g.index), 12), b6040=K.stats((ret.SPY * .6 + ret.AGG * .4).reindex(g.index), 12))
    # 시장 폭: 한국 패널(2000~) 40주선 위 종목 비율(시총 1,000억+)
    d = pd.read_parquet(os.path.join(D.PANEL, "quant_panel_KR.parquet"), columns=["sym", "date", "close", "marcap"]); d["date"] = pd.to_datetime(d.date); w = d.pivot_table(index="date", columns="sym", values="close"); mc = d.pivot_table(index="date", columns="sym", values="marcap")
    a40 = w.rolling(40, min_periods=40).mean(); ok = a40.notna() & (mc >= 1e11); br = ((w > a40) & ok).sum(1) / ok.sum(1).replace(0, np.nan) * 100; br.index = br.index + pd.Timedelta(days=4); br = br.dropna()
    ks = D.yahoo("KOSPI").close; rr = ks.pct_change().dropna(); rr = rr[rr.index >= br.index[0]]; B = {}
    for t in (30, 40, 50, 60):
        z = D.on(rr.index, (br < t).astype(float)).fillna(0); B[t] = K.evaluate(rr, rr * 0, (1 - z).values, n=1000 if t == 40 else 0)
    out["kr_breadth"] = B; out["kr_breadth_now"] = dict(v=br.iloc[-1], d=br.index[-1])
    f26 = (ks.reindex(ks.index.union(br.index)).ffill().reindex(br.index)); f26 = (f26.shift(-26) / f26 - 1) * 100; qb = pd.cut(br, [0, 15, 30, 50, 70, 100]); out["kr_breadth_fwd26"] = {str(k): dict(n=len(v), r=v.mean(), neg=(v < 0).mean() * 100) for k, v in f26.dropna().groupby(qb.reindex(f26.dropna().index), observed=True)}
    D.dump("explore", out); return out

if __name__ == "__main__":
    o = main(); s = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}/{d["Calmar"]:.2f}'
    for k, v in o["post_pub"].items(): print(k, v["pub"][:4], {n: ("규칙 " + s(q["st"]), "보유 " + s(q["bh"]), "고정 " + s(q["const"])) for n, q in v["res"].items()})
    for k, v in o["vp_control"].items(): print(k, {n: s(x) for n, x in v.items()})
    print({k: (s(v) if isinstance(v, dict) else v) for k, v in o["gem"].items()})
    for t, d in o["kr_breadth"].items(): print("폭<", t, s(d["bh"]), s(d["st"]), s(d["const"]), d["g1"], d["g3"], d["g4"], d.get("p"))
    print(o["kr_breadth_now"], o["kr_breadth_fwd26"])
