# -*- coding: utf-8 -*-
"""1차 통과작(이웃까지) → 상위 3종목 빼기 · 종목당 상한 10%/15%. MAIN=.. python stress.py KR <결과.gz> <지수.parquet> <열>"""
import copy, json, os, re, sys
from finalists import *
import strategy_verdict as VD, data as D0
m, p = sys.argv[1:3]; D = VD.load(p); px = pd.read_parquet(sys.argv[3])[sys.argv[4]].dropna(); px.index = pd.to_datetime(px.index); b = px.resample("ME").last().pct_change().dropna(); b.index = b.index.to_period("M"); _, _, W = VD.judge(m, D, b); W = [r for r in W if r["c"] and (len(sys.argv) < 7 or sys.argv[6] in r["uid"])]
X = KR(); P = X.P; P.univ_floor = 5e10; _g = pd.read_parquet(os.path.join(D0.PANEL, "quant_panel_KR.parquet"), columns=["sym", "date", "oi_g"]); _g["date"] = pd.to_datetime(_g.date); P._base["oi_g"] = _g.pivot(index="date", columns="sym", values="oi_g").reindex(index=P.dates, columns=P.syms).astype("float32"); P._m.clear(); fix_crash(P); n = np.array(P.syms); fund = [s for s in P.syms if re.search(FUND, str(P.names.get(s, "")))]; base = E.base_spec("KR", start="2004-08-16", end="2026-12-07"); bm = D[f"p3|0|{m}|base"]["BM_CAGR"]; out = []
def go(u, drop=(), cap=None):
    s = E.spec_of(u, base)
    if cap: s["max_w"] = cap
    return Q.run(P, s, bench_px=X.bench, entry_block=X.blk | np.broadcast_to(np.isin(n, list(fund) + list(drop)), (len(P.dates), len(n))))
for r in [D[f"p3|0|{m}|base"]] + W:
    u = r["uid"]; q = go(u); h = st(q["equity"]); print("대조", round(h["CAGR"] - r["CAGR"], 2), round(h["MDD"] - r["MDD"], 2), end=" "); g, _ = contrib(X, q); d = st(go(u, g.index[:3])["equity"]); c = {k: st(go(u, cap=k)["equity"]) for k in (.10, .15)}; z = dict(uid=u, ledger=[r["CAGR"], r["MDD"]], here=st(q["equity"]), top3=[P.names.get(k, k) for k in g.index[:3]], drop3=d, cap={str(k): v for k, v in c.items()}, ok=d["CAGR"] > bm); out.append(z)
    print("합격" if z["ok"] else "탈락", u, f(z["here"]), "3제외", f(d), "상한10", f(c[.10]), "15", f(c[.15]), z["top3"], flush=True)
json.dump(out, open(f"{OUT}/stress_{m}{sys.argv[5] if len(sys.argv) > 5 else str()}.json", "w"), ensure_ascii=False, indent=1, default=float)
