# -*- coding: utf-8 -*-
"""상폐사 원문 수집을 나눠 받는다 — 재측정에 필요한 2009-04 이후 접수분만. main 체크아웃에서: python dart_shard.py 3/10
하루 한도(2만 건 안팎)를 실서비스와 나눠 쓰므로 조각마다 상한을 둔다."""
import os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import pandas as pd, dart_hist as D
i, k = map(int, sys.argv[1].split("/")); os.makedirs(D.DOCS, exist_ok=True)
d = pd.read_parquet(os.path.join(D.OUT, "delisted_index.parquet")); h = pd.read_parquet(os.path.join(D.OUT, "delisted_parsed.parquet"), columns=["rcept_no"])
d = d[(d.corp_cls == "E") & (d.rcept_dt >= "20090401") & (d.rcept_dt < "20170101") & d.report_nm.str.contains("사업보고서|반기보고서|분기보고서") & ~d.report_nm.str.contains("첨부|정정") & ~d.rcept_no.isin(h.rcept_no)]
d = d.drop_duplicates("rcept_no").sort_values("rcept_no"); print("필요한 전체", len(d), flush=True)
D._parse(d.iloc[i::k].head(1300), os.path.join(D.OUT, f"shard_{i}.parquet"), "dart_hist_shard.json", 5 * 3600)
