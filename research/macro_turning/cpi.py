# -*- coding: utf-8 -*-
"""탐색(사전등록 밖, 결과를 본 뒤 추가) — CPI: 2022·2026 하락의 배경, 약세장별 물가, CPI 비중 규칙."""
import os, numpy as np, pandas as pd
import data as D, controls as K, rules as R, overlay as OV
import warnings; warnings.filterwarnings("ignore")
F = D.fred(); Y = (F["CPIAUCSL"].dropna().pct_change(12, fill_method=None) * 100).dropna(); A = D.avail(Y, 1)

def sig(ix, c, us=True):
    """값은 그 달 말 + 1개월 뒤부터 안다."""
    d6 = A - A.shift(6); g = lambda s: (lambda z: z if us else z.shift(1))(D.on(ix, s.dropna().astype(float))); m = R.ma(c, 200).reindex(ix)
    fed = D.on(ix, D.avail(F["FEDFUNDS"].diff(6).dropna(), 1)); fed = fed if us else fed.shift(1); y = F["DGS10"].dropna(); y6 = D.on(ix, (y - y.shift(126)).dropna()); y6 = y6 if us else y6.shift(1)
    Z = {"CPI 4%+": g(A >= 4), "CPI 3%+ 이고 오르는 중": g((A >= 3) & (d6 > 0)), "CPI 6개월 +1%p": g(d6 >= 1), "CPI 6개월 +0.5%p": g(d6 >= .5), "CPI 6개월 +1.5%p": g(d6 >= 1.5), "CPI 3%+ 이고 연준 인상 중": g(A >= 3) * (fed > .1), "CPI 오름 + 10년물 오름": g(d6 > 0) * (y6 > 0)}
    return {**Z, **{k + " + 200일선 아래": v * m for k, v in list(Z.items())[:3] + list(Z.items())[5:]}}

def main():
    o = {}; c, r = D.spx_long(); s = D.shiller()
    o["cpi_recent"] = {str(k)[:7]: v for k, v in Y["2021-01":].items()}; o["fed"] = {str(k)[:7]: v for k, v in F["FEDFUNDS"]["2021-06":].items()}
    o["shiller_tail"] = {str(k)[:7]: dict(e=v.Earnings, p=v.SP500, pe10=v.PE10) for k, v in s["2021-10":].iterrows()}
    y = F["DGS10"].dropna(); ry = F.get("DFII10", pd.Series(dtype=float)).dropna(); b = F["BAA10Y"].dropna(); at = lambda q, d: float(q[:d].iloc[-1]) if len(q[:d]) else None
    P = {k: D.yahoo(k).close for k in ("SPX", "NDX", "RUT", "SOX", "KOSPI", "KOSDAQ", "BTC")}
    for nm, a, z in (("2022", "2022-01-03", "2022-10-12"), ("2026", "2026-06-22", "2026-12-22"), ("2026-10", "2026-10-06", "2026-12-15")):
        o[nm] = dict(px={k: (at(v, z) / at(v, a) - 1) * 100 for k, v in P.items()}, y10=(at(y, a), at(y, z)), real=(at(ry, a), at(ry, z)), baa=(at(b, a), at(b, z)), cpi=(at(Y, a), at(Y, z)), cpi_known=(at(A, a), at(A, z)), fed=(at(F["FEDFUNDS"], a), at(F["FEDFUNDS"], z)))
        o[nm]["corr_w"] = {k: float(v.resample("W-FRI").last().pct_change()[a:z].corr(y.resample("W-FRI").last().diff())) for k, v in P.items()}
    import turns as T
    o["bears"] = [dict(peak=str(p[0].date()), dd=p[4] if len(p) > 4 else None, cpi=at(A, p[0]), d6=at((A - A.shift(6)).dropna(), p[0]), after6=float(Y[p[0]:].iloc[min(6, len(Y[p[0]:]) - 1)])) for p in T.zigzag(c, .2)]
    E = {}
    for nm in ("SPXL", "NDX", "KOSPI", "KOSDAQ"):
        cc, rr, _ = R.load(nm); us = nm in ("SPXL", "NDX"); q = {}
        for k, z in sig(cc.index, cc, us).items():
            z = z.reindex(rr.index); x = rr[rr.index >= max(z.first_valid_index(), pd.Timestamp("1956-01-01"))]; z = z.reindex(x.index).fillna(0); h = D.cash_daily(x.index) if us else x * 0
            d = K.evaluate(x, h, 1 - z.values, cuts=R.CUT_US if nm == "SPXL" else None); d["now"] = float(z.iloc[-1]); d["y2022"] = [((1 + w["2022-01-03":"2022-10-12"]).prod() - 1) * 100 for w in (x, pd.Series(K.apply(x.values, h.values, 1 - z.values, .001), x.index))]; d["y2026h2"] = [((1 + w["2026-07-01":]).prod() - 1) * 100 for w in (x, pd.Series(K.apply(x.values, h.values, 1 - z.values, .001), x.index))]; q[k] = d
        E[nm] = q
    for m in ("KR", "US"):
        e = pd.read_parquet(os.path.join(D.CACHE, f"v19_{m}.parquet"))["원본"]; e.index = pd.DatetimeIndex(e.index) + pd.Timedelta(days=4); x = e.pct_change().dropna(); x = x.iloc[np.flatnonzero(x.values != 0)[0]:]; cc = c if m == "US" else P["KOSPI"]; Z = sig(cc.index, cc, m == "US")
        E["v1.9 " + m] = {k: K.evaluate(x, x * 0, 1 - .5 * D.on(x.index, z.dropna()).fillna(0).values, .003, 52) for k, z in Z.items()}; E["v1.9 " + m]["_해"] = {t: ((1 + x[t]).prod() - 1) * 100 for t in ("2021", "2022", "2023", "2024", "2025", "2026")} | {"2026H2": ((1 + x["2026-07-01":]).prod() - 1) * 100}
    o["rules"] = E; D.dump("cpi", o); return o

if __name__ == "__main__":
    o = main(); s = lambda d: f'{d["CAGR"]:.1f}/{d["MDD"]:.0f}'
    print({k: round(v, 1) for k, v in o["cpi_recent"].items()}); print(list(o["fed"].items())[-14:]); print({k: v for i, (k, v) in enumerate(o["shiller_tail"].items()) if i % 3 == 0 or i > 55})
    for k in ("2022", "2026", "2026-10"): print(k, {a: ({x: round(y, 2) for x, y in b.items()} if isinstance(b, dict) else b) for a, b in o[k].items()})
    for x in o["bears"]: print(x)
    for a, q in o["rules"].items():
        print("==", a)
        for k, d in q.items():
            if k == "_해": print({t: round(v, 1) for t, v in d.items()}); continue
            print(f'{k:36}{s(d["bh"])} → {s(d["st"])} 고정 {s(d["const"])} 노출{d["expo"]:.0f} p={d["p"]:.3f}', "".join("O" if d[g] else "x" for g in ("g1", "g3", "g4", "g5")), "지금", d.get("now"), [round(v) for v in d.get("y2022", [])], [round(v) for v in d.get("y2026h2", [])])
