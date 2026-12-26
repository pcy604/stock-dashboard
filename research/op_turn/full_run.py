# -*- coding: utf-8 -*-
"""한 번 돌려 전체 성적과 연도별 조각을 같이 남긴다(2026-12-26 — 한국은 두 번 돌려 하루가 더 걸렸다). 패널은 고치지 않고 그대로 쓴다.
main 체크아웃에서: python full_run.py US 0/19 out.jsonl [개수]      목록 = 장부(tried)에 있던 조합 전부
python full_run.py KR 0/19 out.jsonl 0 pairs                    목록 = 팩터 1개(모든 구간) × 신호 1개(2026-12-26 — 한 개도 재지 않은 것을 뒤늦게 알았다)
python full_run.py KR 0/3 out.jsonl 0 holes                     목록 = 팩터 1개·2개 가운데 결과 파일에 없는 칸(2026-12-26 — PBR 자본잠식 · 미국 PER 적자 구간이 통째로 빠져 있었다)
python full_run.py KR 0/19 out.jsonl 0 @목록.txt                목록 = 파일에 적힌 uid. 주가표는 연구실 전용(ui_quant._lab — 하한가 체결 포함)"""
import json, os, sys, time
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd
START, END = {"KR": "2004-08-16", "US": "2014-03-01"}, "2026-12-07"
PLAN = {"KR": "p3", "US": "p4"}
def pairs(E, m, base):
    fs = ["debt", "dist_hi:52", "ma_gap:20", "ma_gap:5", "ma_x:10-40", "macd_hist", "ni_yoy", "oi_g", "op_yoy", "opm", "pbr", "per", "psr", "ret:13", "rev_qoq", "rev_yoy", "roe", "rs", "rs_chg:13", "rsi:14", "vol:26", "vol_x:4"]
    U = [f"{PLAN[m]}|3|{m}|{f}:{i}~{d[0]}" for f in fs for i in range(len(E.bins_of(f, PLAN[m]))) for d in E.DIGITAL]
    for u in U: assert len(E.spec_of(u, base)["filters"]) >= 2 and E._uid_meta(u)["필터"], u
    return U
def holes(E, m, base):
    import itertools
    d = pd.read_parquet(f"results/lab_real/{m}.parquet", columns=["uid"])["uid"]; p = PLAN[m]; key = lambda u: frozenset(u.split("|")[-1].split("+"))
    H = {key(u) for u in d if u.split("|")[1] in ("1b", "2a")}; order = {}                  # 두 팩터를 적는 순서 = 있던 칸과 같게
    for u in d:
        if u.split("|")[1] == "2a": q = tuple(x.rpartition(":")[0] for x in u.split("|")[-1].split("+")); order[frozenset(q)] = q
    fs = sorted({f for q in order.values() for f in q}); B = {f: [f"{f}:{i}" for i in range(len(E.bins_of(f, p)))] for f in fs}
    U = [f"{p}|1b|{m}|{a}" for f in fs for a in B[f] if frozenset([a]) not in H]
    U += [f"{p}|2a|{m}|{a}+{b}" for q in itertools.combinations(fs, 2) for x, y in [order[frozenset(q)]] for a in B[x] for b in B[y] if frozenset((a, b)) not in H]
    for u in U: assert len(E.spec_of(u, base)["filters"]) >= 1, u
    return U
def main(m, shard, out, limit=0, what="tried"):
    import exhaustive_search as E, exhaustive_years as Y
    i, k = map(int, shard.split("/")); base = E.base_spec(m, start=START[m], end=END); UQ = E._uq()[0]; P = UQ._lab(m); b0 = f"p3|0|{m}|base"
    U = pairs(E, m, base) if what == "pairs" else holes(E, m, base) if what == "holes" else [l.strip() for l in open(what[1:], encoding="utf-8")] if what[0] == "@" else sorted({u for u in (json.loads(l)["uid"] for l in open(f"results/exhaustive/tried.{m}.jsonl", encoding="utf-8")) if E.spec_of(u, base)}); mine = [b0] + [u for u in U[i::k] if u != b0]; mine = mine[:limit] if limit else mine
    keep = {}; raw = UQ.run_raw
    def spy(*a, **w): keep["r"] = raw(*a, **w); return keep["r"]          # evaluate 가 돌린 그 결과에서 조각을 뜬다 — 두 번 돌리지 않는다
    UQ.run_raw = spy; t = time.time(); bad = []
    with open(out, "w", encoding="utf-8") as f:
        for j, u in enumerate(mine):
            keep.clear()
            try:
                o = dict(uid=u, **{a: b for a, b in E.evaluate(m, u, E.spec_of(u, base), P).items() if a not in ("이름", "uid")})
                if o.get("CAGR") is not None:
                    r = keep["r"]; q, e = r["trades"], r["equity"]; s = Y.slices(e, q.loc[q["구분"] == "매도", "날짜"] if len(q) else []); ys = sorted(s)
                    A = {c: pd.DataFrame([[s[y][x] for y in ys]]).to_numpy() for x, c in enumerate(Y.COLS)}; c, d, _ = Y.period(A, ys, ys[0], ys[-1], (e.index[-1] - e.index[0]).days)
                    if abs(c[0] - o["CAGR"]) > .03 or abs(d[0] - o["MDD"]) > .03: bad.append((u, float(c[0]), o["CAGR"], float(d[0]), o["MDD"]))
                    o["y"] = {str(y): s[y] for y in ys}
                    if u == b0:
                        bm = r["bench"].dropna().reindex(e.index).ffill().bfill(); D = e.index
                        o["meta"] = dict(years=ys, bench={str(y): v[:4] for y, v in Y.slices(bm).items()}, base={str(y): str((D[D.year < y][-1:].append(D[:1]))[0])[:10] for y in ys}, last={str(y): str(D[D.year == y][-1])[:10] for y in ys})
            except Exception as x: o = dict(uid=u, err=f"{type(x).__name__}: {x}"[:120]); bad.append((u, o["err"]))
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
            if j % 200 == 0: f.flush(); print(j, len(mine), round(time.time() - t), "이상", len(bad), flush=True)
    print(json.dumps(dict(market=m, shard=shard, total=len(U), done=len(mine), bad=len(bad), ex=bad[:5], sec=round(time.time() - t)), ensure_ascii=False), flush=True)
    if bad: sys.exit(1)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0, *sys.argv[5:6])
