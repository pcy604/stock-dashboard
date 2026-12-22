"""지수 PER 은 적자를 포함해 더한다 (2026-12-22 — 적자를 빼서 코스닥이 13.6배로 나왔다. 거래소 공식 46.5배)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import index_valuation as V


def _p(*rows):
    return pd.DataFrame([dict(date=pd.Timestamp('2026-12-21'), sym=s, market='KOSDAQ', marcap=m, per=per, pbr=pbr, roe=roe,
                              ni_neg=neg) for s, m, per, pbr, roe, neg in rows])


N = np.nan


def test_loss_makers_are_added_not_dropped():
    #  흑자 100/10배 = +10 · 적자 자본 50 × ROE −10% = −5 → 200 ÷ 5 = 40배 (적자를 빼면 10배)
    r = V.agg(V.prepare(_p(('000010', 100, 10, 1, 10, 0), ('000020', 100, N, 2, -10, 1)), True))
    assert r['per'] == 40.0 and r['n_loss'] == 1 and r['cover_per'] == 100.0


def test_no_per_when_the_index_loses_money():
    assert V.agg(V.prepare(_p(('000010', 100, 10, 1, 10, 0), ('000020', 100, N, 1, -30, 1)), True))['per'] is None


def test_preferred_share_cap_counts_only_with_its_common_share():
    r = V.agg(V.prepare(_p(('005930', 100, 10, 1, 10, 0), ('005935', 20, N, N, N, N)), True))
    assert r['per'] == 12.0
    r = V.agg(V.prepare(_p(('005930', 100, 10, 1, 10, 0), ('000025', 20, N, N, N, N)), True))
    assert r['per'] == 10.0 and r['cover_per'] < 100, '보통주 이익을 모르면 시총도 뺀다'


def test_thin_coverage_gives_no_number():
    r = V.agg(V.prepare(_p(('000010', 50, 10, 1, 10, 0), ('000020', 50, N, N, N, N)), True))
    assert r['per'] is None and r['cover_per'] == 50.0


def test_broken_market_cap_does_not_swallow_the_index():
    """패널의 PALI(소형주) 시총이 18조 달러였다 — 적자를 넣자 미국 2014년 PER 이 42배로 튀었다."""
    r = V.agg(V.prepare(_p(('AAA', 100, 10, 1, 10, 0), ('PALI', 1e6, N, 2e6, -225, 1), ('HD', 100, 20, 1200, 900, 0)), False))
    assert r['per'] == round(200 / 15, 2) and r['n'] == 2
