# -*- coding: utf-8 -*-
"""메모리를 줄이려고 나눠 계산해도(2026-12-28) 한꺼번에 계산한 값과 한 칸도 다르지 않아야 한다."""
import numpy as np
import pandas as pd

import quant_engine as Q

T, N = 450, 903                                             # 주 200개·종목 400개 묶음의 경계를 넘는 크기


def _panel():
    g = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(g.normal(0, .04, (T, N)), 0))
    c[:60, ::7] = np.nan                                    # 늦게 상장한 종목
    d = pd.date_range('2015-01-05', periods=T, freq='7D')
    i, j = np.indices((T, N)).reshape(2, -1)
    v = c.reshape(-1)
    df = pd.DataFrame(dict(sym=np.char.add('S', j.astype(str)), name='x', date=d[i], open=v, high=v * 1.02, low=v * .98, close=v,
                           volume=g.integers(1, 9, T * N) * 1000., marcap=v * 1e7))
    P = Q.Panel(df[np.isfinite(v)])
    P.univ_floor = 9e8
    return P


def test_나눠_계산한_값이_한꺼번에_계산한_값과_같다():
    P = _panel()
    c, h, q, m = (P.base(k) for k in ('close', 'high', 'volume', 'marcap'))
    d = c.diff()
    ru, rd = (x.ewm(alpha=1 / 14, adjust=False).mean() for x in (d.clip(lower=0), (-d).clip(lower=0)))
    mac = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    r = {k: c / c.shift(k) - 1 for k in (13, 26, 39, 52)}
    want = {'ret:13': (c / c.shift(13) - 1) * 100, 'ma:20': c.rolling(20, min_periods=20).mean(),
            'rsi:14': 100 - 100 / (1 + ru / rd.replace(0, np.nan)), 'macd_hist': mac - mac.ewm(span=9, adjust=False).mean(),
            'dist_hi:52': ((c / h.rolling(52, min_periods=26).max() - 1) * 100).clip(upper=0),
            'vol_x:4': q / q.shift(1).rolling(4, min_periods=2).mean(),
            'vol:26': (c / c.shift(1) - 1).rolling(26, min_periods=13).std() * np.sqrt(52) * 100,
            'rs': (0.4 * r[13] + 0.2 * r[26] + 0.2 * r[39] + 0.2 * r[52]).where(m >= P.univ_floor).rank(axis=1, pct=True) * 99}
    for k, w in want.items():
        assert np.array_equal(P.get(k).values, w.astype('float32').values, equal_nan=True), k
    base = np.random.default_rng(1).random((T, N)) < .5
    base[3], base[4, 1:] = False, False                      # 모수가 0·1 종목인 주는 전부 거짓
    X = P.get('rs').where(base)
    k = X.rank(axis=1, pct=True)
    w = ((k >= .2) & (k <= .7)).values & (X.notna().sum(axis=1) >= 2).values[:, None]
    assert np.array_equal(Q._pct_cond(P.get('rs'), 'pct_between', (.2, .7), base).values, w)


def test_파생_행렬은_용량으로도_막는다(monkeypatch):
    P = _panel()
    monkeypatch.setattr(Q, '_MAX_DERIVED_MB', 5)              # 행렬 하나 1.6MB → 셋까지
    for n in range(2, 9):
        P.get(f'ma:{n}')
    assert len(P._m) == 3 and 'ma:8' in P._m
