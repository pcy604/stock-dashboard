# -*- coding: utf-8 -*-
"""백분율 조건의 순위를 '시장 전체'에서 매겨 저장 전략을 다시 잰다(2026-12-28 차니 승인 — 화면 설명과 계산을 맞춘다).
전에는 다른 조건(PER·신호 등)을 먼저 통과한 종목 안에서 순위를 매겼다. 순위의 모수를 시가총액 하한 조건 하나로 고정한다(quant_engine 의 pct_base).
값이 바뀔 수 있는 전략(백분율 조건과 그 밖의 조건을 같이 쓴 것)만 잰다. main 체크아웃에서: python run.py KR|US 조각 결과 [개수]"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "op_turn"), os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd, full_run as F, exhaustive_search as E, lab_real as L
m, sh, out = sys.argv[1:4]; UQ = E._uq()[0]
spec = E.spec_of
def fixed(uid, base):
    s = spec(uid, base)
    if s and any(f["op"] in UQ.Q.PCT_OPS for f in s["filters"]):
        assert s["filters"][0]["field"] == "marcap" and sum(f["field"] == "marcap" for f in s["filters"]) == 1, uid
        s["pct_base"] = [0]
    return s
def mixed(uid):
    p = [f["op"] in UQ.Q.PCT_OPS for f in spec(uid, B)["filters"][1:]]; return any(p) and not all(p)
B = E.base_spec(m, start=F.START[m], end=F.END); E.spec_of = spec if os.environ.get("OLD") else fixed
U = sorted(u for u in L.read(m).uid if u != f"p3|0|{m}|base" and mixed(u)); print("대상", len(U), flush=True)
p = out + ".txt"; open(p, "w", encoding="utf-8").write("\n".join(U)); F.main(m, sh, out, int(sys.argv[4]) if len(sys.argv) > 4 else 0, "@" + p)
