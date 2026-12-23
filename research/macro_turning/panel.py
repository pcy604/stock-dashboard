# -*- coding: utf-8 -*-
"""주봉 패널을 (주 × 종목) 행렬로. 날짜 표시는 그 주 월요일, 값은 금요일 종가."""
import os, numpy as np, pandas as pd
import data as D

FLOOR = dict(KR=1e11, US=3e8)
FEED = dict(KR=["pbr", "per", "rev_yoy", "oi_g", "roe"], US=["pbr", "per", "rev_yoy", "oi_g", "roe"])


def load(m, cols=("close", "high", "low", "volume", "marcap")):
    d = pd.read_parquet(os.path.join(D.PANEL, f"quant_panel_{m}.parquet"), columns=["sym", "date", *cols]); d["date"] = pd.to_datetime(d.date)
    d = d[d.date + pd.Timedelta(days=4) <= pd.Timestamp(D.END) + pd.Timedelta(days=1)]             # 끝나지 않은 주는 뺀다
    dt, st = np.sort(d.date.unique()), np.sort(d.sym.unique()); i, j = np.searchsorted(dt, d.date.values), d.sym.astype("category").cat.set_categories(st).cat.codes.values; M = {}
    for c in cols: a = np.full((len(dt), len(st)), np.nan, np.float32); a[i, j] = d[c].values; M[c] = a
    M["close"][M["close"] <= 0] = np.nan; return pd.DatetimeIndex(dt), st, M


def lag(a, k): b = np.full_like(a, np.nan); b[k:] = a[:-k]; return b
def rets(c): return np.clip(c / lag(c, 1) - 1, -.95, 2.)                                             # 데이터 오류 방어(주 +200% 상한)
def rank(a, ok): return pd.DataFrame(np.where(ok, a, np.nan)).rank(axis=1, pct=True).values.astype(np.float32)
def rs(c, ok): f = lambda k: rank(c / lag(c, k) - 1, ok); return rank(.4 * f(13) + .2 * (f(26) + f(39) + f(52)), ok)
def hi52(c, h): return c / pd.DataFrame(h).rolling(52, min_periods=40).max().values - 1
