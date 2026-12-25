# -*- coding: utf-8 -*-
"""가격·거래량만 쓰는 전 조합을 고친 기준으로 한 번 잰다(2026-12-24 차니: 모든 전략에 결론을). 재무 수리와 무관해 다시 잴 필요가 없다.
수리: 펀드·리츠·스팩 행 제거 · 주간 −35% 이하 폭락 주는 시·고·저가를 종가로(손절가 체결 불가).
main 체크아웃에서: python remeasure.py KR 0/14 out.jsonl [개수]      목록은 장부(tried)에 있던 조합 전부"""
import hashlib, json, os, re, sys, time
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import pandas as pd
PRICE = {"marcap", "rs", "ma_gap", "dist_hi", "ma_x", "macd_hist", "ret", "rs_chg", "rsi", "vol", "vol_x", "nh"}
REV = {"psr", "opm", "gpm", "rev_yoy", "rev_qoq", "rev_acc"}
FUND = r"(?<!메)(?<!블)리츠|유전$|패러랠|베트남개발|니켈\d호|맥쿼리인프라|발해인프라|스팩\d|투융자"
START, END = {"KR": "2004-08-16", "US": "2014-03-01"}, "2026-12-07"
def repair(m):
    p = f"results/quant_panel_{m}.parquet"; sha = hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]; d = pd.read_parquet(p); n0 = len(d)
    if m == "KR": d = d[~d["name"].astype(str).str.contains(FUND, regex=True)]
    d = d.sort_values(["sym", "date"]).reset_index(drop=True); c = d["close"] / d.groupby("sym")["close"].shift(1) - 1 <= -.35
    for k in ("open", "high", "low"): d[k] = d[k].where(~(c & (d[k] > 0)), d["close"])
    d.to_parquet(p, index=False); print(m, "패널", sha, "뺀 행", n0 - len(d), "폭락 주", int(c.sum()), flush=True); return sha
def main(m, shard, out, limit=0, kind="price"):
    i, k = map(int, shard.split("/")); real = kind == "real"; sha = "얼린 판" if real or kind == "fund" else repair(m)
    if real: import fills; fills.patch(".")
    import exhaustive_search as E
    base = E.base_spec(m, start=START[m], end=END); U = []
    for l in open(f"results/exhaustive/tried.{m}.jsonl", encoding="utf-8"):
        u = json.loads(l)["uid"]; s = E.spec_of(u, base)
        if not s: continue
        F = {f["field"].split(":")[0] for f in s["filters"]}; k0 = "price" if F <= PRICE else "rev" if F & REV else "norev"
        if real or k0 == kind or (kind == "fund" and k0 != "price"): U.append(u)
    U = sorted(set(U)); tot = len(U); mine = [f"p3|0|{m}|base"] + [u for u in U[i::k] if u != f"p3|0|{m}|base"]; mine = mine[:limit] if limit else mine
    P = E._uq()[0]._panel(m)
    if real: fills.attach(P, "fills_KR.parquet")
    t = time.time(); bad = 0
    with open(out, "w", encoding="utf-8") as f:
        for j, u in enumerate(mine):
            try: r = dict(uid=u, **{a: b for a, b in E.evaluate(m, u, E.spec_of(u, base), P).items() if a != "이름"})
            except Exception as x: bad += 1; r = dict(uid=u, err=f"{type(x).__name__}: {x}"[:120])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            if j % 200 == 0: f.flush(); print(j, len(mine), round(time.time() - t), flush=True)
    print(json.dumps(dict(market=m, shard=shard, total=tot, done=len(mine), err=bad, panel=sha, sec=round(time.time() - t))), flush=True)
    if bad > len(mine) * .02: sys.exit(1)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0, sys.argv[5] if len(sys.argv) > 5 else "price")
