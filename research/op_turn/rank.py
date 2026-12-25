# -*- coding: utf-8 -*-
"""거르지 않은 순위표: 기간별 CAGR·MDD(월말 기준)와 이웃 값을 참고 열로. python rank.py <결과.gz> <지수.parquet>"""
import sys
from strategy_verdict import *
P = {"전체": ("2004-09", "2026-12"), "10~": ("2010-05", "2026-12"), "17~": ("2017-06", "2026-12"), "20~": ("2020-01", "2026-12")}
def st(x): e = np.r_[1, np.cumprod(1 + x)]; return (e[-1] ** (12 / len(x)) - 1) * 100, ((e / np.maximum.accumulate(e) - 1).min()) * 100
def per(c): return {k: st(c.reindex(pd.period_range(a, b, freq="M")).fillna(0).values) for k, (a, b) in P.items()}
def frame(D):
    R = []
    for u, r in D.items():
        if r.get("CAGR") is None: continue
        q = per(curve(r)); n = [D[v]["CAGR"] for v in swap(u) if v in D and D[v].get("CAGR") is not None]; R.append(dict(u=u, c=r["CAGR"], m=r["MDD"], sh=r["Sharpe"], win=r["승률"], n=r["매도"] or 0, nb=np.median(n) if len(n) >= 2 else np.nan, **{f"{a}{k}": v[i] for k, v in q.items() for i, a in enumerate("cm")}))
    return pd.DataFrame(R)
if __name__ == "__main__":
    D = load(sys.argv[1]); px = pd.read_parquet(sys.argv[2])["KOSPI"].dropna(); px.index = pd.to_datetime(px.index); b = px.resample("ME").last().pct_change().dropna(); b.index = b.index.to_period("M"); A = frame(D); A.to_pickle(sys.argv[3]); pd.set_option("display.width", 260, "display.max_colwidth", 95)
    print("코스피", {k: tuple(round(x, 1) for x in v) for k, v in per(b).items()}); print("칸", len(D), "오류", sum(bool(r.get("err")) for r in D.values()), {k: int((A.c >= k).sum()) for k in (10, 15, 20, 25)}); B = A[A.u.str.contains("base")].iloc[0]; T = A[A.n >= 100]; T = T.assign(k=T.c / -T.m)
    print("v1.9보다 둘 다 좋음(매도30+)", int(((A.n >= 30) & (A.c > B.c) & (A.m > B.m)).sum()), "코스피보다 둘 다", int(((A.n >= 30) & (A.c > per(b)["전체"][0]) & (A.m > -54.5)).sum())); show = ["u", "c", "m", "sh", "n", "nb", "c10~", "m10~", "c17~", "m17~", "c20~", "m20~"]
    print(A[A.u.str.contains("base")][show].round(1).to_string())
    for t, x in (("수익률순", T.sort_values("c", ascending=False)), ("수익÷낙폭순", T.sort_values("k", ascending=False)), ("2010~ 수익률순", T.sort_values("c10~", ascending=False)), ("15%+ & 낙폭35이내", T[(T.c >= 15) & (T.m >= -35)].sort_values("c", ascending=False))): print(t, len(x)); print(x[show].head(16).round(1).to_string())
