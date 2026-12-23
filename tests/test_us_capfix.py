# -*- coding: utf-8 -*-
"""2026-12-22 미국 시총 다시 계산 — 증자를 분할로 오인 · 첫 7주 무방비 · 배당/스핀오프로 깎인 주가."""
import numpy as np
import pandas as pd

import us_capfix as F

W = pd.date_range('2018-01-01', periods=200, freq='W-MON')
T = pd.Timestamp


def _q(rows):
    d = pd.DataFrame(rows, columns=['end', 'shares'])
    d['end'] = pd.to_datetime(d.end)
    d['filed'] = d.end + pd.Timedelta(days=30)
    return d


def test_real_issuance_does_not_inflate_the_past():
    q = _q([('2017-12-31', 5e8), ('2018-12-31', 5.1e8), ('2020-06-30', 20e8), ('2020-12-31', 20e8)])
    m = F.rebuild(W, np.full(200, 10.0), q)
    assert np.isclose(m[0], 5e9) and np.isclose(m[-1], 2e10)           # 예전 방식은 과거도 2e10 이었다


def test_recorded_split_keeps_cap_continuous():
    q = _q([('2017-12-31', 1e8), ('2018-12-31', 1e8), ('2019-12-31', 4e8), ('2020-12-31', 4e8)])
    m = F.rebuild(W, np.full(200, 25.0), q, splits=[(T('2019-07-01'), 4.0)])
    assert np.allclose(m, 1e10)


def test_restated_old_quarter_is_not_split_twice():
    # 분할(2019-07) 전 분기를 나중 공시가 이미 새 기준(4억 주)으로 고쳐 적은 경우
    q = _q([('2018-09-30', 1e8), ('2018-12-31', 1e8), ('2019-03-31', 4e8), ('2019-09-30', 4e8), ('2019-12-31', 4e8)])
    assert np.allclose(F.clean_shares(q.end, q.shares, [(T('2019-07-01'), 4.0)]), 4e8)


def test_creditor_dilution_with_reverse_split_is_not_read_as_restated():
    # TDW 2017 — 1:32 병합과 함께 채권자에게 신주. 47.1M 은 병합 전 주식수다
    q = _q([('2017-06-30', 47.1e6), ('2017-07-28', 47.1e6), ('2017-09-30', 20.7e6), ('2017-12-31', 22.1e6)])
    c = F.clean_shares(q.end, q.shares, [(T('2017-08-01'), 0.031)])
    assert c[0] < 2e6


def test_unit_error_and_blip_and_shell():
    q = _q([('2017-03-31', 5000.0), ('2017-12-31', 1e8), ('2018-03-31', 1e5), ('2018-06-30', 1.01e8), ('2018-09-30', 4e8),
            ('2018-12-31', 1.02e8), ('2019-03-31', 1.02e8)])
    c = F.clean_shares(q.end, q.shares)
    assert np.isnan(c[0]) and np.isnan(c[4])
    assert abs(c[2] / 1e8 - 1) < .01                # 천 단위로 적힌 분기


def test_spinoff_moves_price_not_shares():
    # CTVA 2026-10 — 야후는 스핀오프도 '분할'(6.665)로 적는다. 주식수는 그대로
    q = _q([('2018-03-31', 6.7e8), ('2018-12-31', 6.7e8), ('2020-12-31', 6.7e8)])
    sh, px = F.split_kinds([(T('2020-01-01'), 6.665)], q.end, q.shares)
    assert sh == [] and px[0][1] == 6.665
    m = F.rebuild(W, np.full(200, 8.0), q, splits=[(T('2020-01-01'), 6.665)])
    assert abs(m[0] / (8 * 6.665 * 6.7e8) - 1) < 1e-9 and np.isclose(m[-1], 8 * 6.7e8)


def test_spinoff_combined_with_reverse_split():
    # DD 2019-06 — 야후 0.4725 = 1:3 병합 × 스핀오프 1.4175
    q = _q([('2018-12-31', 22.5e8), ('2019-03-31', 22.4e8), ('2019-06-30', 7.5e8), ('2019-09-30', 7.4e8)])
    sh, px = F.split_kinds([(T('2019-06-03'), 0.4725)], q.end, q.shares)
    assert abs(sh[0][1] - 1 / 3) < 1e-9 and abs(px[0][1] - 1.4175) < 1e-6


def test_undiv_recovers_traded_price():
    raw = np.full(200, 100.0)
    ex = [(W[50] + pd.Timedelta(days=2), 2.0), (W[120] + pd.Timedelta(days=3), 40.0)]     # 두 번째는 특별배당(KDP)
    adj = raw.copy()
    for d, x in ex:
        i = W.searchsorted(d, side='right') - 1
        adj[:i] *= 1 - x / 100
    assert np.allclose(F.undiv(W, adj, ex), raw)


def test_mask_covers_first_weeks():
    d = pd.DataFrame({'sym': 'PALI', 'date': W[:12], 'close': 1e5, 'volume': 10.0, 'marcap': 1.9e13, 'per': 5.0})
    o = F.fix(d, ratios=('per',), events=({}, {}), sec={})
    assert o.marcap.isna().all() and o.per.isna().all()       # 예전엔 첫 7주가 그대로 남았다


def test_input_marcap_is_not_trusted_and_ratios_follow():
    q = _q([('2017-12-31', 1e8), ('2020-12-31', 1e8)])
    base = pd.DataFrame({'sym': 'AAA', 'date': W, 'close': 10.0, 'volume': 5e6})
    a = F.fix(base.assign(marcap=1e9, per=10.0), ratios=('per',), events=({}, {}), sec={'AAA': q})
    b = F.fix(base.assign(marcap=5e9, per=50.0), ratios=('per',), events=({}, {}), sec={'AAA': q})
    assert np.allclose(a.marcap, 1e9) and np.allclose(b.marcap, 1e9) and np.allclose(b.per, 10.0)
