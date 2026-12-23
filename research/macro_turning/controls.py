# -*- coding: utf-8 -*-
"""비중 규칙 공통 채점기: 다음 봉 체결 · 비용 · 고정 비중 대조군 · 원형 이동 가짜 신호."""
import numpy as np, pandas as pd


def stats(r, per):
    r = np.asarray(r, float); eq = np.cumprod(1 + r)
    cagr = eq[-1] ** (per / len(r)) - 1
    pk = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    mdd = (eq / pk - 1).min(); sd = r.std()
    return dict(CAGR=cagr * 100, MDD=mdd * 100, Calmar=cagr / -mdd if mdd < 0 else np.nan, Sharpe=r.mean() / sd * np.sqrt(per) if sd else np.nan)


def apply(r, cash, expo, cost):
    """expo: 그 봉 종가로 정한 노출. 다음 봉 수익부터 적용(첫 봉은 전량 보유로 시작)."""
    e = np.concatenate([[1.0], expo[:-1]])
    return e * r + (1 - e) * cash - np.abs(np.diff(np.concatenate([[1.0], e]))) * cost


def placebo(r, cash, expo, cost, per, n=1000, seed=7, chunk=100):
    """노출 계열을 통째로 무작위 이동 — 켜짐 비율·지속기간은 같고 '언제'만 다르다. Calmar·CAGR·MDD 분포."""
    rng = np.random.default_rng(seed); T = len(r); sh = rng.integers(int(T * .02) + 1, T - int(T * .02), n); out = []
    ix = np.arange(T)
    for a in range(0, n, chunk):
        E = expo[(ix[None, :] - sh[a:a + chunk, None]) % T]
        e = np.concatenate([np.ones((len(E), 1)), E[:, :-1]], axis=1)
        x = e * r + (1 - e) * cash - np.abs(np.diff(e, axis=1, prepend=1.0)) * cost
        eq = np.cumprod(1 + x, axis=1); mdd = (eq / np.maximum(1.0, np.maximum.accumulate(eq, axis=1)) - 1).min(axis=1)
        cg = eq[:, -1] ** (per / T) - 1
        out.append(np.stack([cg, mdd, cg / -mdd], 1))
    return np.concatenate(out)


def evaluate(r, cash, expo, cost=0.001, per=252, cuts=None, n=1000):
    """합격 기준 1·3·4·5 를 한 번에. cuts = 하위 구간 경계(날짜) 또는 None(3등분)."""
    ix = r.index; R, C, E = r.values, cash.values, np.asarray(expo, float)
    x = apply(R, C, E, cost); bh, st = stats(R, per), stats(x, per)
    lag = np.concatenate([[1.0], E[:-1]]); m = lag.mean(); cst = stats(m * R + (1 - m) * C, per)
    edges = [ix[0]] + (list(cuts) if cuts is not None else [ix[len(ix) // 3], ix[2 * len(ix) // 3]]) + [ix[-1] + pd.Timedelta(days=1)]
    sub = []
    for a, b in zip(edges[:-1], edges[1:]):
        k = (ix >= a) & (ix < b)
        if k.sum() < per: sub.append(None); continue
        s, h = stats(x[k], per), stats(R[k], per); sub.append(dict(a=a, b=b, st=s, bh=h, ok=bool(s["MDD"] > h["MDD"] and s["Calmar"] >= h["Calmar"])))
    d = dict(n=len(R), start=ix[0], bh=bh, st=st, const=cst, expo=m * 100, switches=int((np.abs(np.diff(lag)) > .02).sum()),
             dCAGR=st["CAGR"] - bh["CAGR"], dMDD=st["MDD"] - bh["MDD"], sub=sub)
    val = [s for s in sub if s]
    d["g1"] = d["dCAGR"] >= -3 and d["dMDD"] >= 5
    d["g3"] = bool(val) and sum(s["ok"] for s in val) >= int(np.ceil(len(val) * 2 / 3))
    d["g4"] = st["CAGR"] > cst["CAGR"] and st["MDD"] > cst["MDD"]
    if n:
        pl = placebo(R, C, E, cost, per, n)
        d["p"] = float((1 + (pl[:, 2] >= st["Calmar"]).sum()) / (n + 1)); d["pl_med"] = dict(CAGR=np.median(pl[:, 0]) * 100, MDD=np.median(pl[:, 1]) * 100, Calmar=np.median(pl[:, 2]))
        d["g5"] = d["p"] <= .05
    return d


def bh_fdr(p, q=.10):
    p = np.asarray(p, float); o = np.argsort(p); k = np.where(p[o] <= q * np.arange(1, len(p) + 1) / len(p))[0]
    ok = np.zeros(len(p), bool)
    if len(k): ok[o[:k[-1] + 1]] = True
    return ok


def nw_t(x, lag):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x)
    if n < 10: return np.nan
    e = x - x.mean(); v = (e @ e) / n
    for l in range(1, min(lag, n - 1) + 1): v += 2 * (1 - l / (lag + 1)) * (e[l:] @ e[:-l]) / n
    return x.mean() / np.sqrt(v / n) if v > 0 else np.nan
