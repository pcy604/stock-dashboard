# -*- coding: utf-8 -*-
"""운용 규칙 528가지 × 무작위 팩터 조합(2026-12-27 차니: 규칙도 유기적으로 바꿔야 믿을 수 있다). 목적 = 어떤 규칙 축이 '조합 전체'에 영향을 주나.
main 체크아웃에서: python rule_grid.py US 0/76 out.jsonl [조합 수=200] [주가표=파일]
시작 해는 손으로 적지 않고 주가표에서 잰다: 그 팩터 값이 있는 종목이 매매 대상의 10%(그해 평균)를 넘고 그 뒤로 줄곧 넘은 첫 해."""
import copy, itertools, json, os, random, sys, time
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import numpy as np, pandas as pd
START = {"KR": "2004-08-16", "US": "2010-01-04"}; END = "2026-12-07"
AX = dict(trail=(0, 15, 20, 30), out=("없음", "RS70", "조건"), idx=(0, 5, 40), buy=("나눠", "한번"), n=(10, 20), reb=(1, 4), cap=(.1, .3))
RULES = [dict(zip(AX, x)) for x in itertools.product(*AX.values()) if not (x[0] == 0 and x[1] == "없음")]
def more():
    """2차(12-27): 1차에 빠졌던 것 — 교체(리밸런싱 날에만 조건을 다시 보고 벗어난 종목을 판다) · 정한 기간만 보유 · 분기 편입. 새로 재는 규칙만."""
    g = lambda **a: [dict(zip(a, x)) for x in itertools.product(*a.values())]; c = dict(idx=(0, 5), buy=("나눠", "한번"), n=(10, 20))
    return g(trail=(0, 20, 30), out=("교체",), **c, reb=(4, 13, 26), cap=(.1,)) + g(trail=(0, 30), out=("없음",), **c, reb=(1, 4), cap=(.1,), hold=(13, 26, 52)) + g(trail=(20, 30), out=("없음",), **c, reb=(13,), cap=(.1,))
if os.environ.get("SET") == "2": RULES = more()
if os.environ.get("SET") == "3":      # 종목이 넘칠 때 고르는 순서: RS 높은 순(지금) · 시총 큰 순 · 작은 순
    RULES = [dict(trail=30, out=o, idx=i, buy="나눠", n=20, reb=4, cap=.1, rank=k) for o, i in (("없음", 5), ("교체", 5)) for k in ("RS", "큰", "작은")]
if os.environ.get("RULES"): RULES = json.load(open(os.environ["RULES"], encoding="utf-8"))     # 전체 측정: 대표 규칙 목록
INV = {">=": "<", "<": ">=", "<=": ">", ">": "<=", "==": "!="}
ORD = {"큰": ("marcap", True), "작은": ("marcap", False), "PER": ("per", False), "PBR": ("pbr", False), "ROE": ("roe", True), "신고가": ("dist_hi:52", True), "RS낮은": ("rs", False)}
def key(r): return ",".join(f"{k}={v}" for k, v in r.items())
def apply(s, r):
    s = copy.deepcopy(s); f = [x for x in s["filters"] if x["field"] != "marcap"]
    s["exit"] = dict(s["exit"], trail=[[0, r["trail"]]] if r["trail"] else [], signals=[] if r["out"] == "없음" else [dict(type="field", field="rs", op="<", value=70)] if r["out"] == "RS70" else [dict(type="field", field=x["field"], op=INV[x["op"]], value=x["value"]) if x["op"] in INV else dict(type="field", field=x["field"], op="NOT_PCT", pop=x["op"], value=x["value"], base=[z for z in s["filters"] if z["op"] in INV]) for x in f])
    if r["out"] == "교체": s["exit"]["sig_every"] = "rebalance"
    if r.get("rank", "RS") != "RS": s["rank"] = dict(zip(("field", "desc"), ORD[r["rank"]]))
    if r.get("hold"): s["exit"]["max_hold"] = r["hold"]
    s["exposure"] = dict(s["exposure"], ma=r["idx"]) if r["idx"] else dict(index="", base=1.0, below=1.0)
    if r["buy"] == "한번": s["entry"] = dict(init=1.0, pyramid=[])
    s.update(max_pos=r["n"], rebalance=r["reb"], max_w=r["cap"]); return s
def patch(Q):
    """백분위 조건(예: 매출 증가율 상위 10%)이 깨졌는지도 살 때와 같은 모수로 본다. 값이 없어진 주는 '모른다' 이므로 팔지 않는다."""
    old = Q._exit_matrix; memo = {}
    def f(P, g):
        if g.get("type") != "field" or g.get("op") != "NOT_PCT": return old(P, g)
        k = json.dumps(g, sort_keys=True)
        if k not in memo:
            M = P.get(g["field"]); base = np.ones(M.shape, bool)
            for x in g["base"]: base &= np.asarray(Q._cond(P.get(x["field"]), x["op"], x["value"]).fillna(False), bool)
            memo.clear(); memo[k] = ~np.asarray(Q._pct_cond(M, g["pop"], g["value"], base).fillna(False), bool) & M.notna()
        return memo[k]
    Q._exit_matrix = f
def starts(P, m, fields):
    cap = np.asarray(P.get("marcap"), float); liq = cap >= {"KR": 1e11, "US": 3e8}[m]; y = pd.DatetimeIndex(P.dates).year; y0 = int(START[m][:4]); out = {}
    for f in fields:
        v = np.asarray(P.get(f), float); have = np.where(liq, np.isfinite(v), False); ys = range(y0, y.max() + 1)
        if f in ("ni_neg", "eq_neg"): z = [a for a in ys if (have & (v == 1))[y == a].any()]; out[f] = z[0] if z else 9999; continue
        s = [(a, np.nanmean(have[y == a].sum(1) / np.maximum(liq[y == a].sum(1), 1)) > .1) for a in ys]; bad = [a for a, ok in s if not ok]; out[f] = max(y0, max(bad) + 1) if bad else y0
    return out
def main(m, sh, out, N=200, panel=None, cut=None):
    import exhaustive_search as E, exhaustive_years as Y
    i, k = map(int, sh.split("/")); UQ = E._uq()[0]; patch(UQ.Q)
    if panel: o = UQ.Q.Panel.from_parquet; UQ.Q.Panel.from_parquet = classmethod(lambda c, s, *a, **w: o(panel, *a, **w))
    P = UQ._lab(m); b = E.base_spec(m, start=START[m], end=END); d = pd.read_parquet(f"results/lab_real/{m}.parquet", columns=["uid"]).uid
    U = sorted(u for u in d if u.split("|")[1] in ("1b", "2a")); U = random.Random(1227).sample(U, N) if N else U; SP = {u: E.spec_of(u, b) for u in U}
    fs = sorted({x["field"] for s in SP.values() for x in s["filters"]} - {"marcap"}); st = starts(P, m, fs)
    if i == 0: print("시작 해", {f: v for f, v in st.items() if v != int(START[m][:4])}, flush=True)
    W = [(u, r) for u in U[i::k] for r in RULES] if os.environ.get("RULES") else [(u, r) for u in U for r in RULES][i::k]; W = W[:cut] if cut else W; T = time.time(); bad = 0
    with open(out, "w", encoding="utf-8") as f:
        for j, (u, r) in enumerate(W):
            try:
                R = UQ.run_raw(m, apply(SP[u], r), P); e, q = R["equity"], R["trades"]; y0 = max([st[x["field"]] for x in SP[u]["filters"] if x["field"] != "marcap"]); q = q[q["구분"] == "매도"] if len(q) else q
                s = Y.slices(e, q["날짜"] if len(q) else []); B = Y.slices(R["bench"].dropna().reindex(e.index).ffill().bfill())
                f.write(json.dumps(dict(u=u, r=key(r), y0=y0, ex=round(float(R["exposure"].mean()), 3), y={str(a): v for a, v in s.items()}, **({"b": {str(a): v[:4] for a, v in B.items()}} if j == 0 else {})), ensure_ascii=False) + "\n")
            except Exception as x: bad += 1; f.write(json.dumps(dict(u=u, r=key(r), err=f"{type(x).__name__}: {x}"[:150]), ensure_ascii=False) + "\n")
            if j % 200 == 0: f.flush(); print(j, len(W), round(time.time() - T), "오류", bad, flush=True)
    print(json.dumps(dict(market=m, shard=sh, done=len(W), bad=bad, sec=round(time.time() - T))), flush=True); sys.exit(1 if bad else 0)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 200, sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] != "-" else None, int(sys.argv[6]) if len(sys.argv) > 6 else None)
