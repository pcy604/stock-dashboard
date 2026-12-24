# -*- coding: utf-8 -*-
"""재무 통합 원장을 다시 만들어(파싱 진행분 반영) 분기 상태표를 만든다. 등록: research/op_turn_prereg_2026-12-24.md"""
import os, sys, json, numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.join(ROOT, "research"), os.path.join(ROOT, "tools"), os.path.join(ROOT, "research", "macro_turning")]
BULK = os.environ["KR_BULK"]; OUT = os.path.join(ROOT, "results", "op_turn"); CACHE = BULK
import kr_fund_unified as U, quant_panel as QP
from tools.kr_filing_dates import known as _known

def quarters():
    fp = os.path.join(CACHE, "quarters.parquet")
    if os.path.exists(fp): return pd.read_parquet(fp)
    import kr_fund_guard; kr_fund_guard.scrub_and_log = lambda x: kr_fund_guard.scrub(x)[0] if isinstance(kr_fund_guard.scrub(x), tuple) else kr_fund_guard.scrub(x)   # 저장소 파일에 기록하지 않게
    multi, hist, cur = U.load_multi(f"{BULK}/multi_acnt.parquet"), U.load_hist(f"{BULK}/dart_hist_parsed.parquet"), U.load_cur(); q, info = U.build(multi, hist, cur)
    # 원천이 겹치는 칸에서 영업이익 부호가 다른 비율(정정 반영 여부의 대용)
    a = cur[["sym", "year", "q", "op_income"]].merge(multi[["sym", "year", "q", "op_income"]], on=["sym", "year", "q"], suffixes=("", "_m")).dropna(); info["sign_flip"] = float((np.sign(a.op_income) != np.sign(a.op_income_m)).mean()); info["sign_n"] = len(a)
    q["sym"] = q.sym.astype(str).str.zfill(6); k0 = pd.to_datetime(q["known"]); k1, r1 = _known(q.sym, q.year, q.q); k1 = pd.Series(pd.to_datetime(k1), index=q.index); r1 = pd.Series(np.asarray(r1, bool), index=q.index)
    q["known"] = k1.where(r1, k0.where(k0.notna(), k1)); q["real"] = r1 | k0.notna(); q = QP.kr_quarterize(q); g = q.groupby("sym"); o, r, n = q.op_income, q.revenue, q.net_income; o4, r4, n4 = g.op_income.shift(4), g.revenue.shift(4), g.net_income.shift(4)
    t = g.op_income.transform(lambda s: s.rolling(4, min_periods=4).sum()); q["_t"] = t; t4 = q.groupby("sym")._t.shift(4); b = lambda x: x.astype("int8"); turn = (o > 0) & (o4 <= 0)
    q["turn"] = b(turn); q["cov"] = b(o.notna() & o4.notna()); q["opm1"] = b(turn & (o / r >= .01)); q["opm3"] = b(turn & (o / r >= .03)); q["loss1"] = b(turn & (o4 / r4 <= -.01)); q["niturn"] = b((n > 0) & (n4 <= 0)); q["ttm"] = b((t > 0) & (t4 <= 0)); q["qoq"] = b((o > 0) & (g.op_income.shift(1) <= 0))
    q["oig"] = QP.kr_oi_g(q); q["or10"] = b(turn | (q.oig >= 10))
    yo = o / o4 - 1; q["state"] = np.select([q["cov"] == 0, turn, (o > 0) & (o4 > 0) & (yo >= .5), (o > 0) & (o4 > 0) & (yo >= 0), (o > 0) & (o4 > 0), (o <= 0) & (o4 > 0)], [0, 1, 2, 3, 4, 5], 6)
    q = q[q._orig & q.known.notna()].sort_values(["known", "pi"], kind="stable"); q[["sym", "known", "pi", "real", "cov", "turn", "opm1", "opm3", "loss1", "niturn", "ttm", "qoq", "or10", "state"]].to_parquet(fp); info["real_by_year"] = q.groupby("year").real.mean().round(2).to_dict(); info["rows_by_year"] = {str(k): int(v) for k, v in q.groupby("year").size().items()}
    json.dump(info, open(f"{OUT}/fund_info.json", "w"), ensure_ascii=False, indent=1, default=str); return q

def matrix(P, cols, delay=0):
    """주(월요일 라벨)×종목 행렬. 그 주 라벨(월요일) 이전에 알려진 것만 — 패널과 같은 규칙. delay = 늦추는 주 수."""
    q = quarters(); q = q.assign(known=q.known + pd.Timedelta(weeks=delay)).sort_values("known", kind="stable"); D = pd.DatetimeIndex(P.dates); M = {c: np.full((len(D), len(P.syms)), np.nan, "float32") for c in cols + ["age"]}; pos = {s: i for i, s in enumerate(P.syms)}; stale = np.timedelta64(QP.STALE_DAYS, "D"); dv = D.values.astype("datetime64[ns]")
    for s, x in q.groupby("sym", sort=False):
        j = pos.get(s)
        if j is None: continue
        k = x.known.values.astype("datetime64[ns]"); i = np.searchsorted(k, dv, side="right") - 1; ok = i >= 0; ok[ok] &= (dv[ok] - k[i[ok]]) <= stale
        for c in cols: M[c][ok, j] = x[c].values[i[ok]]
        M["age"][ok, j] = (dv[ok] - k[i[ok]]) / np.timedelta64(7, "D")
    return M

if __name__ == "__main__":
    q = quarters(); i = json.load(open(f"{OUT}/fund_info.json")); print({k: i[k] for k in ("rows", "syms", "years", "by_src", "sign_flip", "sign_n")}); print(i["rows_by_year"], i["real_by_year"]); print(q.groupby(q.known.dt.year)[["turn", "cov"]].mean().round(3).T.to_string())
