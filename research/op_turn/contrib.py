from common import *
def contrib(X, r):
    P = X.P; C = P.get("close"); T = r["trades"].copy(); T["d"] = pd.to_datetime(T["날짜"]); G = dict(list(T.groupby("d"))); cash, u, last, E, c = 1., {}, {}, 1., {}; W = []
    for d in P.dates[P.dates >= T.d.min()]:
        row = C.loc[d]; E0 = E; v0 = {k: n * last.get(k, 0) for k, n in u.items()}; fl = {}
        for t in (G[d].itertuples() if d in G else []):
            k = t.코드
            if t.구분 in ("매도", "덜기"): n = u.get(k, 0) if t.구분 == "매도" else min(t.금액비중 / 100 * E0 / t.가격, u.get(k, 0)); m = n * t.가격 * .997; u[k] = u.get(k, 0) - n
            else: a = t.금액비중 / 100 * E0; m = -a * 1.003; u[k] = u.get(k, 0) + a / t.가격
            cash += m; fl[k] = fl.get(k, 0) + m
        u = {k: n for k, n in u.items() if n > 1e-12 or k in fl}
        for k in u: last[k] = row[k] if np.isfinite(row[k]) else last.get(k, 0)
        E = cash + sum(n * last[k] for k, n in u.items())
        for k in set(v0) | set(fl): c[k] = c.get(k, 0) + (u.get(k, 0) * last.get(k, 0) - v0.get(k, 0) + fl.get(k, 0)) / E0
        W.append(E / E0 - 1)
    return pd.Series(c).sort_values(ascending=False), sum(W)
