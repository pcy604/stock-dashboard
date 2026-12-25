# -*- coding: utf-8 -*-
"""상위 전략이 몇 종목·한 칸 덕분인지 본다(탈락 기준이 아니라 참고 값). 현실 체결가. 측정용 체크아웃에서: python family.py <fills> <out.json> <uid;uid…>"""
import json, os, sys, types
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import fills; fills.patch(".")
import exhaustive_search as E, numpy as np, pandas as pd
UQ, _ = E._uq(); Q = UQ.Q; assert "fills" in open(Q.__file__).read() and os.path.realpath(Q.__file__).startswith(os.path.realpath(".")), Q.__file__
from contrib import contrib
SG = ["016710", "003100", "004690", "017390", "004360", "032190", "003380", "030210"]   # 2023-04-24 하한가 8종목
P = UQ._panel("KR"); fills.attach(P, sys.argv[1]); b = E.base_spec("KR", start="2004-08-16", end="2026-12-07"); blk0 = Q.market_block(P, P.sym_market, {k: UQ._index(k) for k in ("KOSPI", "KOSDAQ")}, 5); X = types.SimpleNamespace(P=P, bench=UQ._index("KOSPI"), blk=blk0); n = np.array(P.syms); R = []
def go(u, drop=()):
    s = E.spec_of(u, b); ma = int(s["exposure"].get("ma") or 5); blk = blk0 if ma == 5 else Q.market_block(P, P.sym_market, {k: UQ._index(k) for k in ("KOSPI", "KOSDAQ")}, ma); s["exposure"]["index"] = ""; return Q.run(P, s, bench_px=X.bench, entry_block=blk | np.broadcast_to(np.isin(n, list(drop)), (len(P.dates), len(n))))
def st(e): e = e.dropna(); w = e.pct_change().dropna(); return [round((e.iloc[-1] / e.iloc[0]) ** (52 / len(w)) * 100 - 100, 1), round((e / e.cummax() - 1).min() * 100, 1)]
for a in sys.argv[3].split(";"):
    u, _, only = a.partition("@"); q = go(u); led = E.evaluate("KR", u, E.spec_of(u, b), P); z = dict(uid=u, base=st(q["equity"]), ledger=[led["CAGR"], led["MDD"]])
    if not only: g, _ = contrib(X, q); z.update(top=[[P.names.get(k, k), round(float(v), 2)] for k, v in g.iloc[:5].items()], drop3=st(go(u, g.index[:3])["equity"]), drop10=st(go(u, g.index[:10])["equity"]), noSG=st(go(u, SG)["equity"]))
    R.append(z); print(json.dumps(z, ensure_ascii=False), flush=True)
json.dump(R, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
