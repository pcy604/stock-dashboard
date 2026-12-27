# -*- coding: utf-8 -*-
"""저장된 한국 전략 전부를 배당 포함으로 다시 잰다(2026-12-27 차니 "배당 포함하자"). 저장값을 만든 full_run 을 그대로 쓰고 주가표·체결표·비교 지수만 바꾼다.
python full.py 표폴더 조각 결과 [개수]"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "op_turn"), os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd, full_run as F, exhaustive_search as E, lab_real as L
d, sh, out = sys.argv[1:4]; UQ = E._uq()[0]; T = pd.read_parquet(f"{d}/kospi_tr.parquet")["KOSPITR"]; T.index.name = None
a = UQ.Q.Panel.attach_fills; UQ.Q.Panel.attach_fills = lambda self, src: a(self, f"{d}/lab_fills_KR_TR.parquet")
o = UQ.Q.Panel.from_parquet; UQ.Q.Panel.from_parquet = classmethod(lambda c, s, *x, **w: o(f"{d}/lab_panel_KR_TR.parquet", *x, **w))
ix = UQ._index; UQ._index = lambda n: T if n == "KOSPITR" else ix(n); UQ._BM = dict(UQ._BM, KR="KOSPITR")
U = sorted(set(L.read("KR").uid) | {"p3|0|KR|base"}); print("전체", len(U), flush=True); p = out + ".txt"; open(p, "w", encoding="utf-8").write("\n".join(U))
F.main("KR", sh, out, int(sys.argv[4]) if len(sys.argv) > 4 else 0, "@" + p)
