# -*- coding: utf-8 -*-
"""등록 밖 보강 — 상폐 재무가 들어온 2017-06 이후만으로: 섞기(세후) · 영업전환 효과 · 신호."""
import copy, os, numpy as np, pandas as pd
import data as D, controls as K, overlay as O, blend as B, signal2 as S
def main():
    x = B.load("KR"); x = x["2017-06":]; A, _ = B.assets(x.index, True); b = B.sim(x, x * 0, 0., "분기", "직접"); o = dict(base=B.st(b), mix={}, y={}); yr = lambda r: {int(t): round(float((1 + r[str(t)]).prod() - 1) * 100, 1) for t in sorted(set(r.index.year))}; o["y"]["원본"] = yr(b)
    for k in ("S", "B", "G", "SG", "HAA", "CASH"):
        m = {w: B.sim(x, A[k].fillna(0), w, "분기", None if k == "CASH" else "직접") for w in (.2, .3, .5)}; h = B.sim(x, A[k].fillna(0), .3, "분기", "직접", False, .05); o["mix"][k] = dict(w={int(w * 100): B.st(v) for w, v in m.items()}, hair=B.st(h), boot=B.boot(b.values, m[.3].values)); o["y"][k] = yr(m[.3])
    s = S.sig(x.index)[2].fillna(0); h = s.shift(1).fillna(0); d = K.evaluate(x, x * 0, 1 - .5 * s.values, .003, 52); o["signal"] = dict(on=float(x[h == 1].mean() * 5200), off=float(x[h == 0].mean() * 5200), st=d["st"], const=d["const"], p=d["p"])
    c, r, z = S.sig(pd.DatetimeIndex([pd.Timestamp("2026-12-23")])); o["log"] = dict(date="2026-12-23", cpi=float(S.A.iloc[-1]), cpi_6m=float(S.A.shift(6).iloc[-1]), y10=float(S.y.iloc[-1]), y10_26w=float(S.y.shift(130).iloc[-1]), y10_date=str(S.y.index[-1].date()), signal=float(z.iloc[0]))
    pd.merge_asof = O._asof
    import live_v18_test as V8, live_v19_test as V9, quant_engine as Q
    P, _ = V9.load(os.path.join(D.PANEL, "quant_panel_KR.parquet")); px = {k: V8.index_w(k) for k in ("KOSPI", "KOSDAQ")}; blk = Q.market_block(P, P.sym_market, px, 5); C = P.get("op_yoy").notna(); C = getattr(C, "values", C); o["turn"] = {}
    for nm, drop, bl in (("v1.9", False, blk), ("영업전환 뺌", True, blk), ("영업전환 뺌·재무 있는 종목", True, blk | ~C)):
        q = copy.deepcopy(V8.LIVE); q.update(max_pos=10, entry=O.S2, start="2017-06-01", market="KR"); q["filters"] = [f for f in q["filters"] if not (drop and f["field"] == "op_turn")]; o["turn"][nm] = B.st(Q.run(P, q, bench_px=px["KOSPI"], entry_block=bl)["equity"].dropna().pct_change().dropna())
    D.dump("blend_2017", o); return o
o = main(); f = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'
print("원본", f(o["base"]), {k: ({w: f(v) for w, v in d["w"].items()}, "-5%p", f(d["hair"]), round(d["boot"], 2)) for k, d in o["mix"].items()})
for k, v in o["y"].items(): print(k, v)
print("신호", {k: (f(v) if isinstance(v, dict) else round(v, 2)) for k, v in o["signal"].items()}, o["log"]); print({k: f(v) for k, v in o["turn"].items()})
