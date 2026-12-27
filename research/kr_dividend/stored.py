# -*- coding: utf-8 -*-
"""저장된 한국 전략 중 지수보다 GAP%p 안쪽까지 온 것을 배당 포함 표로 다시 잰다(표지 숫자 확정용). GAP 밖은 배당을 받아도 못 넘는다 — 표본으로 확인.
python stored.py 표폴더 조각 결과 [cut] ; 환경변수 GAP=5, TAG=2f 면 그 갈래만, PLAIN=1 이면 배당 없는 표로(저장값 재현 확인), FAR=1 이면 GAP 밖에서만 뽑는다"""
import json, os, sys, time
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rule_grid"), os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd, exhaustive_search as E, exhaustive_years as Y, lab_real as L
d, sh, out = sys.argv[1:4]; cut = int(sys.argv[4]) if len(sys.argv) > 4 else None; GAP = float(os.environ.get("GAP", 5)); UQ = E._uq()[0]
t = L.read("KR"); t = t[t.uid.str.split("|").str[1] == os.environ["TAG"]] if os.environ.get("TAG") else t; near = t.CAGR > t.BM_CAGR - GAP; t = t[(t["매도"].fillna(0) >= 15) & (~near if os.environ.get("FAR") else near)].sample(frac=1, random_state=1227); i, k = map(int, sh.split("/"))
print("다시 잴 전략", len(t), flush=True); W = t.uid.tolist()[i::k][:cut]
if not os.environ.get("PLAIN"):
    T = pd.read_parquet(f"{d}/kospi_tr.parquet")["KOSPITR"]; T.index.name = None; a = UQ.Q.Panel.attach_fills; UQ.Q.Panel.attach_fills = lambda self, src: a(self, f"{d}/lab_fills_KR_TR.parquet")
    ix = UQ._index; UQ._index = lambda n: T if n == "KOSPITR" else ix(n); UQ._BM = dict(UQ._BM, KR="KOSPITR")
o = UQ.Q.Panel.from_parquet; UQ.Q.Panel.from_parquet = classmethod(lambda c, s, *x, **w: o(f"{d}/lab_panel_KR{'' if os.environ.get('PLAIN') else '_TR'}.parquet", *x, **w))
P = UQ._lab("KR"); b = E.base_spec("KR", start="2004-08-16", end="2026-12-07"); bad = 0; T0 = time.time()
with open(out, "w", encoding="utf-8") as f:
    for j, u in enumerate(W):
        try:
            R = UQ.run_raw("KR", E.spec_of(u, b), P); e, q = R["equity"], R["trades"]; q = q[q["구분"] == "매도"] if len(q) else q
            s = Y.slices(e, q["날짜"] if len(q) else []); B = Y.slices(R["bench"].dropna().reindex(e.index).ffill().bfill()) if j == 0 else None
            f.write(json.dumps(dict(u=u, y={str(a): v for a, v in s.items()}, **({"b": {str(a): v[:4] for a, v in B.items()}} if B else {})), ensure_ascii=False) + "\n")
        except Exception as x: bad += 1; f.write(json.dumps(dict(u=u, err=f"{type(x).__name__}: {x}"[:150]), ensure_ascii=False) + "\n")
print(json.dumps(dict(shard=sh, done=len(W), bad=bad, sec=round(time.time() - T0)))); sys.exit(1 if bad else 0)
