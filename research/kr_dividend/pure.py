# -*- coding: utf-8 -*-
"""팩터만의 성적(규칙 없이)도 배당 포함 표로 — lab_pure 를 그대로 부른다. python pure.py 표폴더 조각"""
import os, runpy, sys
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd, exhaustive_search as E
d, sh = sys.argv[1:3]; UQ = E._uq()[0]; T = pd.read_parquet(f"{d}/kospi_tr.parquet")["KOSPITR"]; T.index.name = None
a = UQ.Q.Panel.attach_fills; UQ.Q.Panel.attach_fills = lambda self, src: a(self, f"{d}/lab_fills_KR_TR.parquet")
o = UQ.Q.Panel.from_parquet; UQ.Q.Panel.from_parquet = classmethod(lambda c, s, *x, **w: o(f"{d}/lab_panel_KR_TR.parquet", *x, **w))
ix = UQ._index; UQ._index = lambda n: T if n == "KOSPITR" else ix(n); UQ._BM = dict(UQ._BM, KR="KOSPITR")
sys.argv = ["lab_pure.py", "KR", sh]; runpy.run_path("research/lab_pure.py", run_name="__main__")
