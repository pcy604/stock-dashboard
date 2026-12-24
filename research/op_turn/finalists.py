# -*- coding: utf-8 -*-
"""상위 후보만 다시 잰다(2026-12-24 차니 결정: 전체 재측정 중단). 기준은 결과를 보기 전에 고정한다.
데이터 수리 두 가지를 측정 단계에서 적용: ① 펀드·리츠·스팩 제외 ② 주간 −35% 이하 폭락 주는 손절가가 아니라 그 주 종가에 팔린다.
합격 = 아래 전부. 하나도 없으면 '없다'가 결론이다.
  a CAGR ≥ v1.9 − 3%p 이고 MDD 가 v1.9 보다 5%p 이상 얕다   b 기여 상위 3종목을 빼도 CAGR > 지수
  c 조건을 한 칸 옮긴 이웃들의 Calmar 중앙값 ≥ 본인의 절반   d 2010-05~2017-05 · 2017-06~ 둘 다 CAGR > 지수
MAIN=<main 체크아웃> python finalists.py [후보 수=300] [정밀 시험 수=40]   (한국)"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); MAIN = os.environ["MAIN"]; sys.path[:0] = [H, os.path.join(H, "..", "macro_turning"), os.path.join(MAIN, "research"), MAIN]
from common import *
import exhaustive_search as E
from contrib import contrib
FUND = r"(?<!메)(?<!블)리츠|유전$|패러랠|베트남개발|니켈\d호|맥쿼리인프라|발해인프라|스팩\d|투융자"
CRASH = -.35
def fix_crash(P):
    c = P.get("close"); m = (c / c.shift(1) - 1 <= CRASH).values
    for k in ("open", "high", "low"): v = P._base[k]; P._base[k] = v.where(~m, c)
    P._m.clear(); return int(m.sum())
def neighbours(uid):
    p = uid.split("|"); body, *rest = p[3].split("~"); o = []; fs = body.split("+")
    for i, x in enumerate(fs):
        f_, _, b = x.rpartition(":")
        if not b.isdigit(): continue
        for d in (-1, 1):
            if 0 <= int(b) + d < len(E.bins_of(f_, p[0])): o.append("|".join(p[:3] + ["~".join(["+".join(fs[:i] + [f"{f_}:{int(b) + d}"] + fs[i + 1:])] + rest)]))
    return o
def main(N=300, K=40):
    X = KR(); P = X.P; crash = fix_crash(P); n = np.array(P.syms); fund = [s for s in P.syms if re.search(FUND, str(P.names.get(s, "")))]; shp = (len(P.dates), len(n)); B = lambda L: np.broadcast_to(np.isin(n, list(L)), shp); base = E.base_spec("KR", start="2004-08-16", end="2026-12-07")
    def go(u, drop=()): return Q.run(P, E.spec_of(u, base), bench_px=X.bench, entry_block=X.blk | B(list(fund) + list(drop)))
    seen, C = set(), []
    for l in open(os.path.join(MAIN, "results/exhaustive/cand.KR.jsonl")):
        r = json.loads(l)
        if (r.get("매도") or 0) >= 100 and r["stage"] and r.get("sig") not in seen: seen.add(r.get("sig")); C.append(r)
    pick = {}                                                    # 단계마다 고르게 — 4단계(같은 전략의 변형)가 자리를 다 차지하지 않게
    for sg in (1, 2, 3, 4):
        c = [r for r in C if r["stage"] == sg]
        for key in ("Calmar", "CAGR"):
            for r in sorted(c, key=lambda r: -(r.get(key) or 0))[:N // 8]: pick[r["uid"]] = r
    v = go("p3|0|KR|base")["equity"]; V = st(v); bm = X.bench; cg = lambda e, a, b: st(e[a:b])["CAGR"]; rows = []
    for i, (u, r) in enumerate(pick.items()):
        try: e = go(u)["equity"]
        except Exception as x: print("건너뜀", u, type(x).__name__); continue
        s = st(e); rows.append(dict(uid=u, name=r["이름"], stage=r["stage"], old=[r["CAGR"], r["MDD"]], new=s, a=s["CAGR"] >= V["CAGR"] - 3 and s["MDD"] >= V["MDD"] + 5, d=all(cg(e, a, b) > cg(bm, a, b) for a, b in (("2010-05", "2017-05"), ("2017-06", "2026-12-07")))))
        if i % 50 == 0: print(i, len(pick), flush=True)
    ok = sorted([r for r in rows if r["a"] and r["d"]], key=lambda r: -r["new"]["Calmar"]); b0 = cg(bm, "2004-08-16", "2026-12-07")
    for r in ok[:K]:
        g, _ = contrib(X, go(r["uid"])); r["top3"] = [P.names.get(k, k) for k in g.index[:3]]; t = st(go(r["uid"], g.index[:3])["equity"]); q = [st(go(u)["equity"])["Calmar"] for u in neighbours(r["uid"])]
        r.update(drop3=t, nb=[round(x, 2) for x in q], b=t["CAGR"] > b0, c=bool(q) and float(np.median(q)) >= r["new"]["Calmar"] / 2); r["pass"] = bool(r["b"] and r["c"]); print("합격" if r["pass"] else "탈락", r["name"], f(r["new"]), "3종목 제외", f(t), "이웃", r["nb"], flush=True)
    json.dump(dict(v19=V, bench=b0, crash_cells=crash, funds=len(fund), n=len(rows), tested=min(K, len(ok)), rows=rows), open(f"{OUT}/finalists_KR.json", "w"), ensure_ascii=False, indent=1, default=float); print("v1.9", f(V), "지수", round(b0, 1), "잰", len(rows), "a·d 통과", len(ok), "합격", sum(r.get("pass", False) for r in rows))
if __name__ == "__main__": main(*map(int, sys.argv[1:]))
