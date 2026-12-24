# -*- coding: utf-8 -*-
"""상폐사 재무를 더한 한국 패널을 만들어 얼린다(main 체크아웃에서). 순서: merge → (kr_fund_unified · quant_panel KR) → freeze"""
import os, subprocess, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "tools"]
import pandas as pd
B = "data/kr_bulk/"
if sys.argv[1] == "merge":
    a = [pd.read_parquet(B + f).astype(str) for f in ("dart_hist_parsed.parquet", "dart_hist_delisted_parsed.parquet", "delisted_shards.parquet")]; print("행", [len(x) for x in a])
    d = pd.concat(a, ignore_index=True).drop_duplicates("rcept_no"); assert len(a[2]) > 9000, "상폐사 조각이 덜 모였다"; d.to_parquet(B + "dart_hist_parsed.parquet", index=False); print("합침", len(d), d.stock_code.nunique(), "종목")
else:
    import remeasure, panel_audit as A
    remeasure.repair("KR"); d = pd.read_parquet("results/quant_panel_KR.parquet"); R = A.audit(d, "KR"); [print(*r) for r in R]
    d["date"] = pd.to_datetime(d.date); e = d.groupby("sym").date.max(); dead = set(e[e < d.date.max() - pd.Timedelta(weeks=8)].index); x = d[(d.marcap >= 1e11) & d.sym.isin(dead) & d.date.between("2010", "2016-12-31")]; c = x[["per", "opm", "rev_yoy"]].notna().any(axis=1).mean() * 100; print("상폐사 2010~16 재무", round(c), "%")
    bad = [r for r in R if r[0] == "🔴" and "상폐사 재무" not in r[1]]; assert not bad and c >= 50, f"검수 불통과 {bad} {c:.0f}%"
