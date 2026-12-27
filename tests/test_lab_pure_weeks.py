# -*- coding: utf-8 -*-
"""규칙 없는 팩터 성적 — 시작 주를 엇갈리게 나눈 몫."""
import os
import sys

import numpy as np

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'research')]
import lab_pure as L


def test_어느_몫이든_첫날부터_투자하고_H주마다_간다():
    assert L.weeks(10, 40, 13).tolist() == [10, 23, 36]
    assert L.weeks(10, 40, 13, 4).tolist() == [10, 14, 27]


def test_한_종목이_꾸준히_오르면_몫이_달라도_결과가_같다():
    C = np.cumprod(np.full((60, 1), 1.01), 0)
    r = []
    for o in (0, 3, 9):
        w = L.weeks(0, 60, 13, o)
        eq, n = L.walk(C, C, 0, 60, 13, [np.ones((len(w), 1), bool)], cost=0, off=o)
        r.append(eq[0])
        assert n[0] == 1
    assert np.allclose(r[0], r[1], rtol=1e-5) and np.allclose(r[0], r[2], rtol=1e-5)
    assert np.isclose(r[0][-1], 1.01 ** 58, rtol=1e-5)


def test_종목이_다섯_미만이면_시장_전체를_담는다():
    rng = np.random.default_rng(0)
    C = np.cumprod(1 + rng.normal(0, .02, (60, 8)), 0)
    w = L.weeks(0, 60, 13)
    al, one = np.ones((len(w), 8), bool), np.zeros((len(w), 8), bool)
    one[:, 0] = True
    eq, n = L.walk(C, C, 0, 60, 13, [al, one], fill=al)
    assert np.allclose(eq[0], eq[1]) and n.tolist() == [8, 1]
    assert not np.allclose(*L.walk(C, C, 0, 60, 13, [al, one])[0])
