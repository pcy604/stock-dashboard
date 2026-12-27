# -*- coding: utf-8 -*-
"""rule_grid 를 배당 포함 표로 돌린다: 주가표·하한가 체결표·비교 지수를 함께 바꾼다. 5주선 판단 지수는 그대로(가격 지수). python run.py 표폴더 조각 결과 조합수"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rule_grid"), os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd, rule_grid as R, exhaustive_search as E
d, sh, out, N = sys.argv[1:5]; UQ = E._uq()[0]; T = pd.read_parquet(f"{d}/kospi_tr.parquet")["KOSPITR"]; T.index.name = None
a = UQ.Q.Panel.attach_fills; UQ.Q.Panel.attach_fills = lambda self, src: a(self, f"{d}/lab_fills_KR_TR.parquet")
ix = UQ._index; UQ._index = lambda n: T if n == "KOSPITR" else ix(n); UQ._BM = dict(UQ._BM, KR="KOSPITR")
R.main("KR", sh, out, int(N), f"{d}/lab_panel_KR_TR.parquet")
