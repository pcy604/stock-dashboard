# -*- coding: utf-8 -*-
"""탐색(사전등록 밖) — 공개된 전술배분 전략을 원 규칙 그대로 재현해 '발표 후' 성적을 떼어 보고, v1.9 에 (가) 필터 (나) 섞기로 써 본다."""
import os, numpy as np, pandas as pd
import data as D, controls as K
import warnings; warnings.filterwarnings("ignore")
T = ["SPY", "IWM", "EFA", "EEM", "VNQ", "DBC", "IEF", "TLT", "TIP", "AGG", "LQD", "SHY", "GLD", "QQQ", "VGK", "EWJ", "HYG", "AQMIX", "DBMF", "WTMF", "PQTAX", "KRW"]
D.SYM.update({t: t for t in T if t not in D.SYM}); D.SYM["KRW"] = "KRW=X"

def px():
    o = {}
    for t in T:
        try: o[t] = D.yahoo(t).adj
        except Exception as e: print("받지 못함", t, repr(e)[:80])
    p = pd.DataFrame(o); cal = D.yahoo("SPY").index
    return p.reindex(p.index.union(cal)).ffill(limit=5).reindex(cal)

def monthly(P):
    M = P.groupby(P.index.to_period("M")).last(); last = P.index.to_series().groupby(P.index.to_period("M")).last(); M.index = last.values
    return M[:-1] if M.index[-1].day < 27 else M        # 끝나지 않은 달은 신호로 쓰지 않는다

def weights(P):
    M = monthly(P); R = lambda k: M / M.shift(k) - 1
    u = (R(1) + R(3) + R(6) + R(12)) / 4; w = (12 * R(1) + 4 * R(3) + 2 * R(6) + R(12)) / 4; sma = M > M.rolling(10).mean(); W = {k: {} for k in ("HAA", "VAA-G4", "DAA-G12", "GTAA5", "영구포트폴리오", "60/40", "SPY")}
    cash = (1 + D.cash_daily(P.index)).cumprod().reindex(M.index); cu = sum(cash / cash.shift(k) - 1 for k in (1, 3, 6, 12)) / 4
    for t in M.index:
        a, b, m = u.loc[t], w.loc[t], M.loc[t]
        O = ["SPY", "IWM", "EFA", "EEM", "VNQ", "DBC", "IEF", "TLT"]
        if a[O + ["TIP"]].notna().all():
            df = "IEF" if a["IEF"] > cu[t] else "CASH"; x = {}
            if a["TIP"] > 0:
                for s in a[O].nlargest(4).index: s = s if a[s] > 0 else df; x[s] = x.get(s, 0) + .25
            else: x = {df: 1.}
            W["HAA"][t] = x
        O = ["SPY", "EFA", "EEM", "AGG"]
        if b[O + ["LQD", "IEF", "SHY"]].notna().all(): W["VAA-G4"][t] = {(b[O].idxmax() if (b[O] > 0).all() else b[["LQD", "IEF", "SHY"]].idxmax()): 1.}
        O = ["SPY", "IWM", "QQQ", "VGK", "EWJ", "EEM", "VNQ", "DBC", "GLD", "TLT", "HYG", "LQD"]
        if b[O + ["AGG", "IEF", "SHY"]].notna().all():
            c = .5 * int((b[["EEM", "AGG"]] <= 0).sum()); x = {s: (1 - c) / 6 for s in b[O].nlargest(6).index} if c < 1 else {}
            if c: s = b[["SHY", "IEF", "LQD"]].idxmax(); x[s] = x.get(s, 0) + c
            W["DAA-G12"][t] = x
        O = ["SPY", "EFA", "IEF", "DBC", "VNQ"]
        if M[O].loc[:t].tail(10).notna().all().all() and len(M.loc[:t]) > 10: x = {s: .2 for s in O if sma.loc[t, s]}; x["CASH"] = 1 - sum(x.values()); W["GTAA5"][t] = x
        if m[["SPY", "TLT", "GLD"]].notna().all(): W["영구포트폴리오"][t] = {"SPY": .25, "TLT": .25, "GLD": .25, "CASH": .25}
        if m[["SPY", "AGG"]].notna().all(): W["60/40"][t] = {"SPY": .6, "AGG": .4}
        W["SPY"][t] = {"SPY": 1.}
    return W

def curve(P, w, cost=.001):
    r = P.pct_change(fill_method=None); r["CASH"] = D.cash_daily(P.index); w = pd.DataFrame(w).T.fillna(0.).sort_index(); out = {}; cur = None; ch = w.shift(0)
    tgt = {P.index[P.index.get_loc(t) + 1]: w.loc[t] for t in w.index if P.index.get_loc(t) + 1 < len(P.index)}   # 월말 신호 → 다음 거래일 종가 체결
    for t in P.index[P.index >= min(tgt)]:
        g = 0.
        if cur is not None: q = cur * (1 + r.loc[t, cur.index].fillna(0)); g = q.sum() - 1; cur = q / q.sum()
        if t in tgt: g -= cost * (0 if cur is None else (tgt[t] - cur).abs().sum()); cur = tgt[t].copy()
        out[t] = g
    return pd.Series(out).iloc[1:]

PUB = {"HAA": "2023-03-01", "VAA-G4": "2017-08-01", "DAA-G12": "2018-08-01", "GTAA5": "2007-03-01", "영구포트폴리오": None, "60/40": None, "SPY": None}

def main():
    P = px(); W = weights(P); C = {k: curve(P, w) for k, w in W.items()}; o = dict(start={t: str(P[t].first_valid_index())[:10] for t in P}, public={}, tip_now=None)
    s = lambda r: {k: float(v) for k, v in K.stats(r.values, 252).items()}
    for k, c in C.items():
        d = dict(all=s(c), start=str(c.index[0].date()), since2023=s(c["2023-03-01":]), since2018=s(c["2018-08-01":]), y2022=float((1 + c["2022"]).prod() - 1) * 100, h2_2026=float((1 + c["2026-07":]).prod() - 1) * 100, last=str(list(W[k].items())[-1]))
        if PUB[k]:
            q = C["SPY"].index; pub = PUB[k]; d["pre"] = s(c[:pub]) if len(c[:pub]) > 252 else None; d["post"] = s(c[pub:]); d["post_6040"] = s(C["60/40"][max(pub, str(c.index[0].date())):]); d["post_spy"] = s(C["SPY"][max(pub, str(c.index[0].date())):])
        o["public"][k] = d
    M = monthly(P); u = sum(M / M.shift(k) - 1 for k in (1, 3, 6, 12)) / 4; tip = (u["TIP"] <= 0).astype(float).where(u["TIP"].notna()).dropna(); o["tip"] = {str(k.date()): float(v) for k, v in tip[-12:].items()}
    fx = P["KRW"].ffill(); L = {k: (1 + c).cumprod() for k, c in C.items()} | {k: P[k] for k in ("AQMIX", "DBMF", "GLD", "TLT", "IEF", "SHY")}
    for m in ("KR", "US"):
        e = pd.read_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet"))["원본"]; e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4); x = e.pct_change().dropna(); x = x.iloc[np.flatnonzero(x.values != 0)[0]:]; ix = x.index; cut = ix - pd.Timedelta(days=1) if m == "KR" else ix
        on = lambda q: pd.Series(q.dropna().reindex(q.dropna().index.union(cut)).ffill().reindex(cut).values, ix); z = on(tip.shift(0)).fillna(0)
        q = dict(filter=K.evaluate(x, x * 0, 1 - .5 * z.values, .003, 52), mix={}); f = on(fx) if m == "KR" else pd.Series(1., ix); cs = on((1 + D.cash_daily(P.index)).cumprod())
        for k, l in list(L.items()) + [("현금(달러)", (1 + D.cash_daily(P.index)).cumprod()), ("현금(원, 0%)", None)]:
            if l is None: a = x * 0
            else: l = on(l); a = (l * f).pct_change().where(l.notna() & l.shift(1).notna())
            g = a.notna(); g.iloc[0] = False; X, B = x[g], a[g]; st = lambda v: {kk: float(vv) for kk, vv in K.stats(v.values, 52).items()}
            q["mix"][k] = dict(start=str(X.index[0].date()), base=st(X), own=st(B), corr=float(X.corr(B)) if B.std() else None, dn=float(X[X < X.quantile(.1)].corr(B[X < X.quantile(.1)])) if B.std() else None, cash30=st(.7 * X), **{f"m{int(h*100)}": st((1 - h) * X + h * B - .0002 * h) for h in (.2, .3, .5)})
        o[m] = q
    D.dump("public", o); return o

if __name__ == "__main__":
    o = main(); s = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}/{d["Sharpe"]:.2f}' if d else "-"
    print(o["start"]); print("TIP 꺼짐(1=위험회피)", o["tip"])
    for k, d in o["public"].items(): print(f'{k:9}', d["start"], "전체", s(d["all"]), "| 발표전", s(d.get("pre")), "발표후", s(d.get("post")), "같은기간 60/40", s(d.get("post_6040")), "SPY", s(d.get("post_spy")), "| 2018-08~", s(d["since2018"]), "2023-03~", s(d["since2023"]), "2022", round(d["y2022"], 1), "26H2", round(d["h2_2026"], 1), d["last"][-110:])
    for m in ("KR", "US"):
        d = o[m]["filter"]; print("==", m, "TIP 필터", s(d["bh"]), "→", s(d["st"]), "고정", s(d["const"]), "p", round(d["p"], 3), [d[g] for g in ("g1", "g3", "g4", "g5")])
        for k, v in o[m]["mix"].items(): print(f'{k:10} {v["start"]} 원본 {s(v["base"])} 단독 {s(v["own"])} 상관 {v["corr"] or 0:.2f} | 20% {s(v["m20"])} 30% {s(v["m30"])} 50% {s(v["m50"])} | 현금30 {s(v["cash30"])}')
