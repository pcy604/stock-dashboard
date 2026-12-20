"""12-20 — 한국 지수 카드: 네이버 일봉이 짧아도 52주 고점·200일선이 1년 기준이다."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import market_report as M  # noqa: E402


def test_짧은_네이버_일봉은_앞_구간을_잇는다():
    m = pd.read_parquet(os.path.join(os.path.dirname(__file__), '..', 'data', 'research', 'macro_long_px.parquet'))['KOSPI'].dropna()
    short = m.iloc[-120:].copy()
    short.iloc[-1] = short.iloc[-1] * 1.0001           # 최근 값은 네이버(정본)가 이긴다
    s = M._extend_kr(short, '^KS11')
    assert len(s) >= 260 and s.index.is_monotonic_increasing
    assert s.iloc[-1] == short.iloc[-1]
    assert M._extend_kr(short, '^GSPC') is short, '미국 지수는 건드리지 않는다'
