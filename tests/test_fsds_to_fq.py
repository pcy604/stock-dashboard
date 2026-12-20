"""SEC 일괄(FSDS)로 companyfacts 분기 재무를 덮는다 (2026-12-20)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import fsds_to_fq as F  # noqa: E402


def _fq():   # companyfacts: 애플 회계 주말(28일) · 2분기만
    return pd.DataFrame({'period_end': ['2024-06-29', '2024-09-28'], 'filed_at': ['2024-08-05', '2024-11-05'],
                         'revenue': [85.0, 94.0], 'gross': [None, None], 'opinc': [25.0, None], 'netinc': [21.0, 14.0],
                         'equity': [66.0, None], 'liabilities': [None, None]})


def _fs():   # FSDS: 월말 · 한 분기 더(2024-03) · 2024-09 영업익 있음
    return pd.DataFrame({'ddate': pd.to_datetime(['2024-03-31', '2024-06-30', '2024-09-30']),
                         'revenue': [90.8, 85.8, 94.93], 'gross': [None, None, None], 'opinc': [27.9, 25.35, 29.59],
                         'netinc': [23.6, 21.4, 14.7], 'equity': [74.2, 66.7, 56.95], 'liab': [None, None, None],
                         'known': pd.to_datetime(['2024-05-03', '2024-08-02', '2024-11-01'])})


def test_같은_분기는_15일_안에서_맞추고_FSDS_가_이긴다():
    out = F.overlay(_fq(), _fs())
    r = out[out.period_end == '2024-09-28'].iloc[0]
    assert r.revenue == 94.93 and r.opinc == 29.59 and r.equity == 56.95
    assert r.filed_at == '2024-11-01', '공시일도 FSDS 첫 제출일'


def test_FSDS_에만_있는_분기는_새_행():
    out = F.overlay(_fq(), _fs())
    assert '2024-03-31' in set(out.period_end) and len(out) == 3


def test_FSDS_에_없는_분기는_그대로():
    fq = _fq()
    fq.loc[len(fq)] = ['2024-12-28', '2025-01-31', 124.3, None, 42.8, 36.3, 66.8, None]
    out = F.overlay(fq, _fs())
    r = out[out.period_end == '2024-12-28'].iloc[0]
    assert r.revenue == 124.3 and r.filed_at == '2025-01-31'
