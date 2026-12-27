# -*- coding: utf-8 -*-
"""지수 지문이 **측정이 읽는 열**을 빠짐없이, 그것만 본다 (2026-12-22).

run 42 KR 이 `지수 시계열 f2d4ab64→693659b5` 로 멈췄다. 멈춘 것은 맞는 동작이지만,
바뀐 것은 macro_long_px 17열 중 **TLT·IEF·HYG** 세 열뿐이었다 — 전부 배당을 주는
채권·하이일드 ETF 라 분배금마다 수정종가가 과거까지 재조정된다. 측정은 그 열을 읽지 않는다.

여기서 지키는 것:
  ① 명세가 쓸 수 있는 지수 이름이 전부 IX_WATCH 안에 있다 — 빠지면 그 열이 바뀌어도 안 멈춘다
  ② 수정종가가 과거까지 재조정되는 열은 IX_WATCH 에 없다 — 있으면 매달 계획표가 멈춘다
  ③ _index_series() 가 IX_WATCH 밖의 열을 내보내지 않는다
"""
from __future__ import annotations

import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ex():
    sp = importlib.util.spec_from_file_location(
        '_ex_ixw', os.path.join(ROOT, 'research', 'exhaustive_search.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


E = _ex()


def test_명세가_쓰는_지수가_전부_감시_대상이다():
    """ui_quant 가 _index(...) 로 읽는 이름 = 측정이 의존하는 열."""
    src = open(os.path.join(ROOT, 'ui_quant.py'), encoding='utf-8').read()
    import re
    names = set(re.findall(r"_index(?:_daily)?\('([A-Z0-9_]+)'\)", src))
    assert names, 'ui_quant 에서 지수 이름을 찾지 못했다 — 검사가 무의미해졌다'
    missing = sorted(names - set(E.IX_WATCH))
    assert not missing, f'측정이 읽는데 감시하지 않는 열: {missing} — 바뀌어도 장부가 안 멈춘다'


def test_수정종가가_재조정되는_열은_감시하지_않는다():
    """배당 ETF·롤오버 선물은 과거가 주기적으로 다시 쓰인다 — 감시하면 매달 멈춘다."""
    churn = {'TLT', 'IEF', 'HYG', 'GLD', 'GOLD_F', 'COPPER_F', 'WTI_F', 'BTC'}
    overlap = sorted(churn & set(E.IX_WATCH))
    assert not overlap, f'{overlap} 은 수정종가가 과거까지 재조정된다 — 지문에 넣으면 계획표가 매달 멈춘다'


@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet')),
                    reason='매크로 파일이 없는 체크아웃')
def test_지수_시계열이_감시_열만_내보낸다():
    ix = E._index_series()
    assert ix, '지수 시계열이 비었다'
    assert set(ix) <= set(E.IX_WATCH), f'감시 밖의 열이 섞였다: {sorted(set(ix) - set(E.IX_WATCH))}'
    assert 'KOSPI' in ix and 'SPX' in ix, '정작 쓰는 열이 빠졌다'


@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet')),
                    reason='매크로 파일이 없는 체크아웃')
def test_지수_지문은_어느_시장_패널로_재도_같다():
    """🚨 run 45·46 KR 실패의 원인 — 지문이 패널에 딸려 있었다.

    `data_fp(패널, end, ix)` 는 패널의 종목·날짜도 해싱하므로 같은 지수 자료라도 KR 패널과
    US 패널이 **다른 값**을 낸다. 그 탓에 US job 이 자기 값을 장부에 덮어쓰고 다음 KR job 이
    멈췄다. `ix_fp` 는 지수 자료만 해싱하므로 두 시장이 같은 값을 얻는다 —
    그래야 ① 서로 덮어쓰지 않고 ② US job 에서도 검사가 돈다(전에는 아예 건너뛰었다).
    """
    E = _ex()
    ix = E._index_series()
    assert ix, '지수 시계열이 비었다'
    fp = E.ix_fp('2026-12-07', ix)
    assert fp and len(fp) == 16, f'지문이 이상하다: {fp!r}'

    #   패널을 흉내 낸 두 개를 넣어도 ix_fp 는 그것을 보지 않는다(인자로 받지도 않는다)
    import inspect
    sig = inspect.signature(E.ix_fp)
    assert 'panel' not in sig.parameters and 'P' not in sig.parameters, \
        'ix_fp 가 패널을 받는다 — 또 시장마다 다른 값이 나온다'
    assert fp == E.ix_fp('2026-12-07', dict(ix)), '같은 자료를 두 번 재니 값이 달라졌다'

    #   장부가 쓰는 쪽도 ix_fp 를 쓰는가 — data_fp 로 되돌아가면 같은 사고가 반복된다
    src = open(os.path.join(ROOT, 'research', 'exhaustive_search.py'), encoding='utf-8').read()
    body = '\n'.join(l for l in src.splitlines() if not l.lstrip().startswith('#'))
    assert 'data_fp(next(iter(panels.values())), m[\'end\'], ix)' not in body, \
        '지수 비교가 다시 패널에 딸렸다'
    #   2026-12-24 — 호출 모양을 글자 그대로 보다가 인자가 하나 늘자(start · 과녁을
    #      측정 구간으로 좁힘) 깨졌다. 여는 괄호까지만 보고, 인자는 아래에서 따로 본다.
    assert 'ix_fp(m[\'end\'], ix' in body, '장부 비교가 ix_fp 를 쓰지 않는다'
    #   과녁을 좁히려면 시작일을 **반드시** 넘겨야 한다 — 안 넘기면 옛 동작(전부 해싱)이라
    #   1928년 한 점에 또 멈춘다(12-23·12-24 실측).
    assert "ix_fp(m['end'], ix, m.get('start'))" in body, \
        '장부 비교가 시작일을 안 넘긴다 — 과녁이 측정 구간으로 좁혀지지 않는다'
    assert 'IX_VER' in body, '지문 정의가 바뀔 때 한 번만 다시 적게 하는 표시(IX_VER)가 없다'

