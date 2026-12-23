# -*- coding: utf-8 -*-
"""사전등록 2 — v1.9 한국 2006-05~ 본형·간이형(영업전환 조건 제외) 주간 곡선."""
import os, copy, numpy as np, pandas as pd
import data as D, overlay as O
def main():
    pd.merge_asof = O._asof
    import live_v18_test as V8, live_v19_test as V9, quant_engine as Q
    P, _ = V9.load(os.path.join(D.PANEL, "quant_panel_KR.parquet")); px = {k: V8.index_w(k) for k in ("KOSPI", "KOSDAQ")}; blk = Q.market_block(P, P.sym_market, px, 5); E = {}
    for nm in ("본형", "간이형"):
        s = copy.deepcopy(V8.LIVE); s.update(max_pos=10, entry=O.S2, start="2006-05-01", market="KR")
        if nm == "간이형": s["filters"] = [f for f in s["filters"] if f["field"] != "op_turn"]
        r = Q.run(P, s, bench_px=px["KOSPI"], entry_block=blk); E[nm] = r["equity"]; E[nm + "_노출"] = r["exposure"]
    pd.DataFrame(E).to_parquet(os.path.join(D.CACHE, "v19_KR_2006.parquet"))
main()
