# -*- coding: utf-8 -*-
"""배당을 넣은 한국 주가표·코스피(2026-12-27 차니 1순위 1번). 미국 표는 이미 배당 포함이라 한국만 만든다. python build.py krx_fund lab_panel_KR lab_fills_KR 결과폴더
방법: 그 주의 배당수익률(KRX, 직전 사업연도 주당배당금 ÷ 주가)을 1년에 고르게 나눠 매주 다시 넣은 것으로 본다. 배당락일을 모르므로 날짜는 근사이고 1년 합계가 맞는다.
배당률은 20%에서 자른다(감자·특별배당 뒤 옛 배당금 ÷ 새 주가로 1만%대가 나온다). 기록이 비면 직전 값을 26주까지 쓴다. 세금은 넣지 않는다(지수·전략 모두)."""
import sys, numpy as np, pandas as pd
fund, panel, fills, out = sys.argv[1:5]; CAP = 20.
P = pd.read_parquet(panel); P["sym"] = P["sym"].astype(str); f = pd.read_parquet(fund, columns=["date", "sym", "div"]); f["date"] = pd.to_datetime(f.date); f["wk"] = f.date - pd.to_timedelta(f.date.dt.weekday, "D")
f = f.sort_values("date").drop_duplicates(["sym", "wk"], keep="last"); wk = pd.DatetimeIndex(sorted(P.date.unique())); assert (wk.weekday == 0).all()
Y = f.pivot(index="wk", columns="sym", values="div").reindex(wk).ffill(limit=26); syms = sorted(P.sym.unique()); print("배당 자료 없는 종목", len(set(syms) - set(Y.columns)), "/", len(syms))
Y = Y.reindex(columns=syms).clip(0, CAP).astype("float64"); G = (1 + Y.fillna(0) / 100 * 7 / 365.25).cumprod(); G = G / G.iloc[-1]
def fac(d): return G.to_numpy()[wk.get_indexer(d["date"]), pd.Index(syms).get_indexer(d["sym"].astype(str))]
M = P.pivot_table(index="date", columns="sym", values="marcap", aggfunc="last").reindex(index=wk, columns=syms); K = P.market.astype(str).str.contains("KOSPI"); K = P[K].assign(o=1).pivot_table(index="date", columns="sym", values="o", aggfunc="last").reindex(index=wk, columns=syms).notna()
w = M.where(K & Y.notna()); y = (w * Y.fillna(0)).sum(axis=1) / w.sum(axis=1); g = (1 + y / 100 * 7 / 365.25).cumprod()
ix = pd.read_parquet("data/research/macro_long_px.parquet")["KOSPI"].dropna(); ix.index = pd.to_datetime(ix.index); ix = ix.resample("W-MON", label="left", closed="left").last(); T = (ix.reindex(wk) * g).dropna().rename("KOSPITR")
a = fac(P)
for c in ("open", "high", "low", "close"): P[c] = (P[c] * a).astype("float32")
P.to_parquet(f"{out}/lab_panel_KR_TR.parquet", compression="zstd", index=False)
F = pd.read_parquet(fills); a = fac(F); F[["Open", "High", "Low", "Close"]] = F[["Open", "High", "Low", "Close"]].mul(a, axis=0); F.to_parquet(f"{out}/lab_fills_KR_TR.parquet", index=False); T.to_frame().to_parquet(f"{out}/kospi_tr.parquet")
print("빈칸", int(np.isnan(a).sum()), "코스피 배당률", y.groupby(y.index.year).mean().round(2).to_dict())
