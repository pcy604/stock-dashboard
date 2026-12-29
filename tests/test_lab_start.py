# -*- coding: utf-8 -*-
"""성적을 언제부터 세나 — 자료가 있는 첫 해부터, 같은 기간의 지수와(2026-12-26)."""
import json

import numpy as np
import pandas as pd
import pytest

import lab_start as L


def test_전략마다_시작하는_해():
    f = L.of_uid
    assert f('p3|0|KR|base') == 2004 and f('p4|1b|US|rs:3') == 2015
    assert f('p3|2a|KR|per:3+roe:2') == 2016 and f('p3|1c|KR|roe:pct>=0.8') == 2016
    assert f('p3|2a|KR|pbr:0+rs:1') == 2016 and f('p3|2a|KR|pbr:10+rs:1') == 2004        # 자본잠식 표시만 늦다
    assert f('p4|3|US|per:0~GC1040') == 2018 and f('p4|2a|US|dist_hi:52:0+per:10') == 2015
    assert f('p3|4a|KR|ni_yoy:3~max_pos=20') == 2009


@pytest.mark.parametrize('m', ['KR', 'US'])
def test_저장된_성적은_연도별_조각과_같은_기간의_지수에서_나온다(m):
    from research import exhaustive_years as Y
    J = json.load(open(f'results/lab_real/{m}.json', encoding='utf-8'))
    d = pd.read_parquet(f'results/lab_real/{m}.parquet').sample(3000, random_state=1)
    d = d[d['has_y']]
    assert (d['y0'] == [L.of_uid(u) for u in d['uid']]).all()
    A = {c: d[[f'{c}{y}' for y in J['years']]].to_numpy() for c in L.COLS}
    c, x, n, bc, bd = L.cut(Y, A, J, d['y0'])
    assert np.nanmax(abs(c - d['CAGR'])) < .01 and np.nanmax(abs(x - d['MDD'])) < .01 and (n == d['매도']).all()
    assert np.nanmax(abs(bc - d['BM_CAGR'])) < .02 and np.nanmax(abs(bd - d['BM_MDD'])) < .02
    assert J['BM_CAGR'] == round(L.index(Y, J, L.BASE[m])[0], 2)
