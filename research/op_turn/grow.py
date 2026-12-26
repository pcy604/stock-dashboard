# -*- coding: utf-8 -*-
"""팩터를 하나씩 늘린다(2026-12-26 차니 승인) — 같은 기간의 지수보다 연 수익률이 높고 매도 30건 이상인 조합 **전부**에 남은 팩터의 모든 구간을 붙인다.
python grow.py US 2 out.txt [추가 결과.jsonl ...]     2 = 두 개짜리에서 세 개짜리 목록 (이미 잰 것은 뺀다)"""
import gzip, json, sys
import pandas as pd
import fair
from fair import Y, fair as F
PLAN = {"KR": "p3", "US": "p4"}; TAG = {3: "2b", 4: "2d", 5: "2e", 6: "2f"}
def body(u): return u.split("|")[-1].split("+")
def rows(m, extra, J):
    tags = ["0", "1b", "2a", "2b", "2d", "2e", "2f"]; d = pd.read_parquet(f"results/lab_real/{m}.parquet"); d = d[d.uid.str.split("|").str[1].isin(tags)]; R = [d]
    for f in extra:
        q = []
        for r in map(json.loads, (gzip.open if f.endswith("gz") else open)(f, "rt", encoding="utf-8")):
            if r["uid"].split("|")[1] in tags and r.get("y"): q.append(dict(uid=r["uid"], CAGR=r["CAGR"], MDD=r["MDD"], 매도=r["매도"], **{f"{c}{y}": r["y"][str(y)][i] for i, c in enumerate(Y.COLS) for y in J["years"]}))
        R.append(pd.DataFrame(q))
    d = F(m, pd.concat(R).drop_duplicates("uid", keep="last"), J); d["n"] = d.uid.map(lambda u: len(body(u))); return d[d.uid.str.split("|").str[1] != "0"]
def grow(m, n, d):
    B = sorted({x for u in d.uid[d.n <= 2] for x in body(u)}); done = {frozenset(body(u)) for u in d.uid[d.n == n + 1]}
    src = d[(d.n == n) & (d["매도"].fillna(0) >= 30) & (d.fC > d.bC)]; out = set()
    for u in src.uid:
        p = body(u); fs = {x.rpartition(":")[0] for x in p}; out |= {frozenset(p + [x]) for x in B if x.rpartition(":")[0] not in fs}
    new = out - done; print(m, f"{n}개 가운데 같은 기간 지수보다 높은 것", src.uid.map(lambda u: frozenset(body(u))).nunique(), f"→ {n + 1}개", len(out), "새로 잴 것", len(new)); return sorted(f"{PLAN[m]}|{TAG[n + 1]}|{m}|" + "+".join(sorted(s, key=lambda x: x.rpartition(':')[0])) for s in new)
if __name__ == "__main__":
    m, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; J = json.load(open(f"results/lab_real/{m}.json")); L = grow(m, n, rows(m, sys.argv[4:], J)); open(out, "w", encoding="utf-8").write("\n".join(L))
