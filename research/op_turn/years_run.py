# -*- coding: utf-8 -*-
"""전 조합의 연도별 조각(연구실 기간 필터용) — 현실 체결 기준. 이미 잰 결과와 CAGR·MDD 가 같아야 통과한다.
main 체크아웃에서: python years_run.py KR 0/19 prev.jsonl.gz out.jsonl [개수]"""
import gzip, json, os, sys, time
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd
START, END = {"KR": "2004-08-16", "US": "2014-03-01"}, "2026-12-07"
def main(m, shard, prev, out, limit=0):
    i, k = map(int, shard.split("/")); b0 = f"p3|0|{m}|base"
    if m == "KR": import fills; fills.patch(".")
    import exhaustive_search as E, exhaustive_years as Y
    led = {r["uid"]: r for r in map(json.loads, gzip.open(prev, "rt", encoding="utf-8")) if r.get("CAGR") is not None and ((r.get("매도") or 0) >= E.MIN_SELL or r["uid"] == b0)}
    U = sorted(led); mine = [b0] + [u for u in U[i::k] if u != b0]; mine = mine[:limit] if limit else mine
    base = E.base_spec(m, start=START[m], end=END); UQ = E._uq()[0]; P = UQ._panel(m)
    if m == "KR": fills.attach(P, "fills_KR.parquet")
    t = time.time(); bad = []
    with open(out, "w", encoding="utf-8") as f:
        for j, u in enumerate(mine):
            r = UQ.run_raw(m, E.spec_of(u, base), P); q = r["trades"]; e = r["equity"]
            s = Y.slices(e, q.loc[q["구분"] == "매도", "날짜"] if len(q) else []); ys = sorted(s)
            A = {c: pd.DataFrame([[s[y][x] for y in ys]]).to_numpy() for x, c in enumerate(Y.COLS)}
            c, d, _ = Y.period(A, ys, ys[0], ys[-1], (e.index[-1] - e.index[0]).days)
            if abs(c[0] - led[u]["CAGR"]) > .03 or abs(d[0] - led[u]["MDD"]) > .03: bad.append((u, round(float(c[0]), 2), led[u]["CAGR"], round(float(d[0]), 2), led[u]["MDD"]))
            o = dict(uid=u, y={str(y): s[y] for y in ys})
            if u == b0:
                bm = r["bench"].dropna().reindex(e.index).ffill().bfill(); D = e.index
                o["meta"] = dict(years=ys, bench={str(y): v[:4] for y, v in Y.slices(bm).items()}, base={str(y): str((D[D.year < y][-1:].append(D[:1]))[0])[:10] for y in ys}, last={str(y): str(D[D.year == y][-1])[:10] for y in ys})
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
            if j % 200 == 0: f.flush(); print(j, len(mine), round(time.time() - t), "다름", len(bad), flush=True)
    print(json.dumps(dict(shard=shard, total=len(U), done=len(mine), bad=len(bad), ex=bad[:5]), ensure_ascii=False), flush=True)
    if bad: sys.exit(1)
if __name__ == "__main__": main(*sys.argv[1:5], int(sys.argv[5]) if len(sys.argv) > 5 else 0)
