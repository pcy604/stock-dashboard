# -*- coding: utf-8 -*-
"""진단(등록 밖) — v1.9 의 '영업전환' 효과가 재무 자료 생존 편향인가. 상폐 종목의 재무 채움률과, 재무가 있는 종목만으로 돌린 간이형."""
import os, copy, sys, numpy as np, pandas as pd
import data as D, controls as K, overlay as O
def main():
    pd.merge_asof = O._asof
    import live_v18_test as V8, live_v19_test as V9, quant_engine as Q
    P, df = V9.load(os.path.join(D.PANEL, "quant_panel_KR.parquet")); px = {k: V8.index_w(k) for k in ("KOSPI", "KOSDAQ")}; blk = Q.market_block(P, P.sym_market, px, 5); o = {}
    end = df.groupby("sym").date.max(); dead = set(end[end < df.date.max() - pd.Timedelta(weeks=8)].index); x = df[df.marcap >= 1e11].copy(); x["dead"] = x.sym.isin(dead); x["cov"] = x.op_yoy.notna(); x["yr"] = x.date.dt.year; x = x[x.yr >= 2006]
    g = x.groupby(["yr", "dead"]); o["cov"] = {f"{y}|{'상폐' if d else '생존'}": dict(cov=float(v["cov"].mean()), turn=float(v.op_turn.mean()), syms=int(v.sym.nunique())) for (y, d), v in g}
    cov = P.get("op_yoy").notna(); nm = np.array(P.syms); dd = np.isin(nm, list(dead)); E = {}
    def run(name, start, drop=False, block=None):
        s = copy.deepcopy(V8.LIVE); s.update(max_pos=10, entry=O.S2, start=start, market="KR")
        if drop: s["filters"] = [f for f in s["filters"] if f["field"] != "op_turn"]
        r = Q.run(P, s, bench_px=px["KOSPI"], entry_block=blk if block is None else blk | block); e = r["equity"].dropna(); T = r["trades"]; E[name] = K.stats(e.pct_change().dropna().values, 52) | dict(trades=len(T), cols=list(T.columns)); return r
    C = cov.values if hasattr(cov, "values") else cov
    r = run("v1.9", "2010-05-03"); run("v1.9·생존종목만", "2010-05-03", block=np.broadcast_to(dd, C.shape)); run("간이형", "2010-05-03", True); run("간이형·재무 있는 종목만", "2010-05-03", True, ~C); run("간이형·재무 없는 종목만", "2010-05-03", True, C); run("간이형·생존종목만", "2010-05-03", True, np.broadcast_to(dd, C.shape))
    T = r["trades"]; c = [k for k in T.columns if k in ("sym", "종목코드", "코드", "티커")]; o["bought_dead"] = float(T[c[0]].isin(dead).mean()) if c else None; o["runs"] = E; D.dump("survivor", o)
    for k, v in E.items(): print(k, f'{v["CAGR"]:.1f}/{v["MDD"]:.0f}', v["trades"])
    print("상폐 종목 매매 비율", o["bought_dead"], T.columns.tolist())
    t = pd.DataFrame(o["cov"]).T; print(t.round(3).to_string())
main()
