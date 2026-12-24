# -*- coding: utf-8 -*-
"""재측정 결과(remeasure_<시장>.jsonl.gz) → 1차 판정. 기준은 finalists.py 와 같다. python verdict.py KR <파일>"""
import gzip, json, sys
import numpy as np, pandas as pd
CUT = {"KR": (("2010-05", "2017-05"), ("2017-06", "2026-12")), "US": (("2014-03", "2019-12"), ("2020-01", "2026-12"))}
def curve(r): return pd.Series(np.array([x or 0 for x in r["m"]], float) / 1e4, index=pd.period_range(r["m_from"], periods=len(r["m"]), freq="M"))
def cagr(x): return ((1 + x).prod() ** (12 / len(x)) - 1) * 100 if len(x) else np.nan
def load(p): return {r["uid"]: r for r in map(json.loads, gzip.open(p, "rt", encoding="utf-8"))}
def swap(u):                                                     # 조건 한 칸 이웃
    p = u.split("|"); b, *t = p[3].split("~"); fs = b.split("+")
    for i, x in enumerate(fs):
        a, _, k = x.rpartition(":")
        if k.isdigit():
            for d in (-1, 1): yield "|".join(p[:3] + ["~".join(["+".join(fs[:i] + [f"{a}:{int(k) + d}"] + fs[i + 1:])] + t)])
def judge(m, D, bench):
    B = D[f"p3|0|{m}|base"]; ok = [r for r in D.values() if not r.get("err") and (r.get("매도") or 0) >= 100 and r.get("CAGR") is not None]; out = []
    for r in ok:
        c = curve(r); r["a"] = r["CAGR"] >= B["CAGR"] - 3 and r["MDD"] >= B["MDD"] + 5; r["d"] = all(cagr(c[a:b]) > cagr(bench[a:b]) for a, b in CUT[m]); r["bm"] = r["CAGR"] > (r.get("BM_CAGR") or 0)
        q = [D[u]["Calmar"] for u in swap(r["uid"]) if u in D and D[u].get("Calmar") is not None]; r["nb"] = q; r["c"] = len(q) >= 2 and float(np.median(q)) >= (r["Calmar"] or 0) / 2
        if r["a"] and r["d"] and r["bm"]: out.append(r)
    return B, ok, sorted(out, key=lambda r: -r["Calmar"])
if __name__ == "__main__":
    m, p = sys.argv[1:3]; D = load(p); px = pd.read_parquet(sys.argv[3])[sys.argv[4]].dropna(); px.index = pd.to_datetime(px.index); b = px.resample("ME").last().pct_change().dropna(); b.index = b.index.to_period("M")
    B, ok, W = judge(m, D, b); print(m, "전체", len(D), "오류", sum(bool(r.get("err")) for r in D.values()), "유효", len(ok), "v1.9", B["CAGR"], B["MDD"], "지수", B["BM_CAGR"]); print("지수 초과", sum(r["bm"] for r in ok), "a", sum(r["a"] for r in ok), "d", sum(r["d"] for r in ok), "a·d", len(W), "이웃까지", sum(r["c"] for r in W))
    for r in [r for r in W if r["c"]][:25]: print(r["uid"], r["CAGR"], r["MDD"], r["Calmar"], int(r["매도"]), [round(x, 2) for x in r["nb"]])
