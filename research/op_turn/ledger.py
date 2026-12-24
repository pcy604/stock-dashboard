# -*- coding: utf-8 -*-
"""검산 — 거래 장부만으로 현금·보유를 다시 굴려 엔진 자산 곡선과 주별로 맞춘다."""
from common import *
def rebuild(X, r):
    P = X.P; C = P.get("close"); T = r["trades"].copy(); T["d"] = pd.to_datetime(T["날짜"]); eq = r["equity"].dropna(); cash, u, last, E, out, pnl = 1., {}, {}, 1., {}, {}; G = dict(list(T.groupby("d")))
    for d in P.dates[(P.dates >= T.d.min()) & (P.dates <= eq.index[-1])]:
        row = C.loc[d]; late = []
        for t in (G[d].itertuples() if d in G else []):
            stop = "스탑" in t.사유
            if t.구분 in ("매도", "덜기"):
                k = u.get(t.코드, 0) if t.구분 == "매도" else min(t.금액비중 / 100 * E / t.가격, u.get(t.코드, 0)); cash += k * t.가격 * .997; pnl[t.코드] = pnl.get(t.코드, 0) + k * t.가격 * .997 / E; u[t.코드] = u.get(t.코드, 0) - k
            else: a = t.금액비중 / 100 * E; cash -= a * 1.003; pnl[t.코드] = pnl.get(t.코드, 0) - a * 1.003 / E; u[t.코드] = u.get(t.코드, 0) + a / t.가격
        for c in u: last[c] = row[c] if np.isfinite(row[c]) else last.get(c, 0)
        E = cash + sum(k * last.get(c, 0) for c, k in u.items()); out[d] = E
    return pd.Series(out), cash, u, last
if __name__ == "__main__":
    X = KR(); r = run(X, FD.matrix(X.P, ["turn"])["turn"], full=True); e = r["equity"].dropna(); m, cash, u, last = rebuild(X, r); z = pd.DataFrame(dict(engine=e, mine=m)).dropna(); z["ratio"] = z.mine / z.engine; print(z.iloc[[0, 1, 2, 3, 10, 50, 100, 200, 300, 400, -1]].round(4).to_string()); g = z.ratio.pct_change().abs(); print(g.nlargest(8)); print("수익률 상관", z.engine.pct_change().corr(z.mine.pct_change()))
