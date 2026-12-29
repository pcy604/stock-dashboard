# -*- coding: utf-8 -*-
"""저장된 전략 전부를 상장 시장별로 다시 잰다(2026-12-29 차니 "한국 누르면 코스피 코스닥 나눠서 볼 수 있게 … 미국도 마찬가지").
화면의 '코스피·코스닥만' 규칙(ui_steps._brd)과 같은 계산: 그 주에 그 시장 소속인 종목만 산다 · 백분율 순위는 그 시장 안에서 · 비교 지수는 코스피/코스닥(배당 포함), 미국은 둘 다 S&P500(배당 포함).
미국 소속은 지금 상장된 거래소(data/us_exchange.csv)다. main 체크아웃에서: python run.py KR|US KOSPI|KOSDAQ|NYSE|NASDAQ 조각 결과 [개수]"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "op_turn"), os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd, full_run as F, exhaustive_search as E, lab_real as L
m, b, sh, out = sys.argv[1:5]; UQ = E._uq()[0]; spec, lab = E.spec_of, UQ._lab
def fixed(uid, base):
    s = spec(uid, base)
    if s:
        f = list(s["filters"]); assert not s.get("logic") and f[0]["field"] == "marcap", uid
        s["filters"] = f[:1] + [dict(field=f"board:{b}", op=">=", value=1)] + f[1:]
        if s.get("pct_base"): s["pct_base"] = [0, 1]
        if m == "KR": s["bench"] = b
    return s
def opened(mk):
    P = lab(mk)
    if mk == "US":
        x = pd.read_csv(os.environ.get("US_EX", "data/us_exchange.csv"), keep_default_na=False); P.sym_market = pd.DataFrame(dict(sym=x.sym, date=P.dates[0], market=x.exchange))
    return P
E.spec_of, UQ._lab = fixed, opened
U = sorted(set(L.read(m).uid) - {f"p3|0|{m}|base"}); print("대상", len(U), flush=True)
p = out + ".txt"; open(p, "w", encoding="utf-8").write("\n".join(U)); F.main(m, sh, out, int(sys.argv[5]) if len(sys.argv) > 5 else 0, "@" + p)
