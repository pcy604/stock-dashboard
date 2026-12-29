# -*- coding: utf-8 -*-
"""하한가가 낀 주의 손절 체결(2026-12-26) — 손으로 푼 답과 같아야 한다."""
import numpy as np
import pandas as pd
import pytest

import quant_engine as Q

D = pd.date_range('2020-01-06', periods=3, freq='7D')


def _p(days, live=True):
    df = pd.DataFrame([dict(sym='000001', name='가', date=d, open=100., high=100., low=100., close=100., marcap=1e12, volume=1.) for d in D])
    f = pd.DataFrame(days, columns=['Open', 'High', 'Low', 'Close', 'dn']).assign(sym='000001', date=D[1], d=pd.date_range(D[1], periods=len(days)))
    return Q.Panel(df).attach_fills(f)


@pytest.mark.parametrize('days,want', [
    ([(100, 101, 95, 96, False), (90, 92, 85, 88, False)], 90.0),            # 이틀째 시가가 이미 손절선 아래 → 시가
    ([(100, 101, 80, 96, False)], 92.0),                                     # 장중에 지나감 → 손절가
    ([(95, 95, 70, 70, True)], 70.0),                                        # 닿은 날이 하한가로 끝남 → 그날 종가
    ([(70, 70, 70, 70, True), (49, 49, 49, 49, True), (45, 50, 40, 48, False)], 45.0),   # 이틀 잠김 → 풀린 날 시가
    ([(70, 70, 70, 70, True), (49, 49, 49, 49, True)], 49.0),                # 주말까지 못 팔면 그 주 종가
    ([(0, 0, 0, 100, False), (60, 65, 55, 60, False)], 60.0),                # 거래정지 날은 건너뛴다
])
def test_체결가(days, want):
    assert _p(days).fill(1, 0, 92.0) == want


def test_일봉이_없는_주는_전과_같은_규칙이다():
    P = _p([(100, 101, 80, 96, False)])
    assert P.fill(0, 0, 92.0) is None and P.fill(2, 0, 92.0) is None
    assert Q.Panel.fills is None                                             # 달지 않은 주가표는 아무것도 바뀌지 않는다
