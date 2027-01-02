"""고점 대비 매도는 산 주부터 걸린다(2027-01-02 차니). 옛 규칙으로 잰 입력(표시 없음)은 옛 규칙 그대로 다시 계산한다."""
import types

import numpy as np
import pytest

import fill_deals as F


def _x(first):
    f = lambda *a: np.array([a], 'float64')
    X = types.SimpleNamespace(W=5, N=1, D=[f'2026-01-{5 + 7 * i:02d}' for i in range(5)], meta=dict(cost=0., name=['가'], sym=['1'], **({'first': 1} if first else {})), st=np.zeros((1, 5), bool), bl=np.zeros((4, 5, 1), 'uint8'),
                              O=f(100, 100, 65, 60, 60), C=f(100, 66, 64, 60, 60), L=f(100, 66, 60, 60, 60), F=f(100, 66, 64, 60, 60), dead=np.zeros((5, 1), 'uint8'), od=np.zeros((1, 5, 1), 'int64'), fi={}, fd=np.zeros((0, 4)), mo=np.ones(5))
    r = [0] * 16
    r[1], r[4], r[14], r[7] = 1, -1, -1, 5                   # 5종목, 시장 조건 없음, 고점 대비 -30%
    return F.run(X, np.ones((5, 1), bool), r, 0)[0]


@pytest.mark.parametrize('first, when, px', [(True, '2026-01-12', 70.), (False, '2026-01-19', 65.)])
def test_산_주의_매도(first, when, px):
    b, s = _x(first)[:2]
    assert (b['구분'], b['날짜'], b['가격']) == ('매수', '2026-01-12', 100.) and (s['구분'], s['날짜']) == ('매도', when) and s['가격'] == pytest.approx(px)
