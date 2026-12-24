# -*- coding: utf-8 -*-
import copy, os, numpy as np, pandas as pd
import fund as FD
import data as D, controls as K, overlay as O
pd.merge_asof = O._asof
import live_v18_test as V8, live_v19_test as V9, quant_engine as Q
OUT = FD.OUT
class KR:
    def __init__(s):
        s.P, df = V9.load(os.path.join(D.PANEL, "quant_panel_KR.parquet")); s.px = {k: V8.index_w(k) for k in ("KOSPI", "KOSDAQ")}; s.blk = Q.market_block(s.P, s.P.sym_market, s.px, 5); s.bench = s.px["KOSPI"]; s.floor, s.m = 1e11, "KR"; e = df.groupby("sym").date.max(); s.dead = np.isin(np.array(s.P.syms), list(e[e < df.date.max() - pd.Timedelta(weeks=8)].index)); s.orig = s.P.get("op_turn").copy()
class US:
    def __init__(s):
        d = pd.read_parquet(os.path.join(D.PANEL, "quant_panel_US.parquet")); d["date"] = pd.to_datetime(d.date); sm = d[["sym", "date"]].assign(market="US"); s.P = Q.Panel(d.drop(columns=["market"])); s.P.sym_market = sm; s.px = {"US": V8.index_w("SPX")}; s.blk = Q.market_block(s.P, sm, s.px, 5); s.bench = s.px["US"]; s.floor, s.m = 3e8, "US"; s.orig = s.P.get("op_turn").copy()
def run(X, flag=None, start="2017-06-01", block=None, full=False):
    """flag: 조건 행렬(None 이면 패널 값, 'off' 면 조건 제거)."""
    s = copy.deepcopy(V8.LIVE); s.update(max_pos=10, entry=O.S2, start=start, market=X.m); s["filters"][0]["value"] = X.floor
    if isinstance(flag, str): s["filters"] = [f for f in s["filters"] if f["field"] != "op_turn"]
    else: X.P._base["op_turn"] = X.orig if flag is None else pd.DataFrame(np.nan_to_num(np.asarray(flag, "float32")), index=X.P.dates, columns=X.P.syms); X.P._m.pop("op_turn", None)
    r = Q.run(X.P, s, bench_px=X.bench, entry_block=X.blk if block is None else X.blk | block); return r if full else st(r["equity"])
def st(e): e = e.dropna(); return {k: float(v) for k, v in K.stats(e.pct_change().dropna().values, 52).items()}
f = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}({d["Calmar"]:.2f})'
