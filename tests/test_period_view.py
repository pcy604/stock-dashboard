# -*- coding: utf-8 -*-
"""🔬 연구실 — 구간 선택(연도) 성적 (2026-12-22 차니 "2020~2023 만 궁금할 수도 있잖아").

여기서 지키는 것:
  ① 저장된 월간 곡선으로 전체 구간을 재면 **장부에 실린 CAGR 과 같다** — 계산식이 어긋나면 잡는다
  ② 월말 기준 MDD 는 **절대 실제보다 깊게 나오지 않는다**(항상 얕거나 같다) — 위험을 과장이 아니라
     과소평가하는 쪽이므로, 화면이 '월말'이라고 밝히는 한에서만 쓸 수 있다
  ③ 월간 곡선이 **없는 칸은 만들어내지 않는다**(얇은 줄 tried.jsonl 에는 곡선이 없다)
  ④ 포트폴리오 규칙 칸은 **4단계 결과가 없어도 사라지지 않는다** — 차니가 "빠져있던데" 라고 한 그 자리.
     p3 는 아직 2단계라 4단계 칸이 0개인데, 전에는 칸 자체를 안 그려 기능이 없어진 것처럼 보였다.
  ⑤ 카나리 — 망가진 입력에 숫자를 지어내지 않는다
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


UE = _mod('_ue_period', 'ui_exhaustive.py')


def _cand_rows(limit=400):
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'results', 'exhaustive', 'cand*.jsonl'))):
        with open(f, encoding='utf-8') as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get('m') and r.get('m_from') and r.get('CAGR') is not None:
                    rows.append(r)
                if len(rows) >= limit:
                    return rows
    return rows


@pytest.mark.skipif(not _cand_rows(5), reason='후보 장부가 아직 없는 체크아웃')
def test_전체_구간을_재면_장부에_실린_CAGR_과_같다():
    bad = []
    for r in _cand_rows(300):
        y0 = int(r['m_from'][:4])
        ps = UE._period_stats(r['m_from'], r['m'], y0, 2100)
        if not ps:
            continue
        #   월간 곡선은 첫 달 수익률부터라 장부의 전체 CAGR 과 한 달 어긋날 수 있다 → 0.6%p 허용.
        if abs(ps['CAGR'] - float(r['CAGR'])) > 0.6:
            bad.append((r['uid'], ps['CAGR'], r['CAGR']))
    assert not bad[:5], f'월간 곡선으로 잰 CAGR 이 장부와 어긋난다: {bad[:5]}'


@pytest.mark.skipif(not _cand_rows(5), reason='후보 장부가 아직 없는 체크아웃')
def test_월말_MDD_는_실제보다_깊게_나오지_않는다():
    """화면이 'MDD(구간·월말)' 이라고 밝히는 근거 — 틀리더라도 **얕은 쪽**으로만 틀린다.

    깊게 나오는 칸이 하나라도 있으면 '월말이라 얕다' 는 화면 설명이 거짓이 된다.
    """
    import pandas as pd
    worst = 0.0
    for r in _cand_rows(120):
        a0, b0 = int(r['m_from'][:4]), int(r['m_from'][5:7])
        idx = pd.period_range(start=pd.Period(f'{a0}-{b0:02d}', 'M'), periods=len(r['m']), freq='M')
        ser = pd.Series(np.asarray(r['m'], dtype='float64') / 1e4, index=idx)
        for y0, y1 in ((a0, a0 + 3), (a0 + 2, a0 + 5), (a0, 2100)):
            sub = ser[(ser.index.year >= y0) & (ser.index.year <= y1)]
            if len(sub) < 6:
                continue
            eq = np.concatenate(([1.0], (1.0 + sub).cumprod().to_numpy(float)))
            truth = float((eq / np.maximum.accumulate(eq) - 1).min()) * 100
            got = UE._period_stats(r['m_from'], r['m'], y0, y1).get('MDD')
            if got is None:
                continue
            worst = min(worst, got - truth)          # 음수 = 월말이 더 깊게 나왔다
    assert worst > -0.01, f'월말 MDD 가 실제보다 {-worst:.2f}%p 깊게 나왔다 — 화면 설명이 거짓이 된다'


def test_곡선이_없는_칸은_만들어내지_않는다():
    class _D(dict):
        pass
    assert UE._mcurves(_D()) == {}, '장부가 없는데 곡선을 지어냈다'
    import pandas as pd
    df = pd.DataFrame({'uid': ['a', 'b'], 'm_from': ['2020-01', None], 'm': [[1, 2, 3], None]})
    got = UE._mcurves({'cand': df})
    assert set(got) == {'a'}, f'곡선이 없는 칸까지 담았다: {sorted(got)}'


def test_포트폴리오_규칙_칸은_4단계가_없어도_사라지지_않는다():
    """2026-12-22 차니 — "연구실 필터에 포트폴리오 팩터 빠져있던데 다시 넣어줘".

    원인은 코드가 지워진 게 아니라 **장부가 p2 → p3 로 바뀌어 4단계 칸이 0개**가 된 것.
    `if _p2 and _axv:` 로 칸 자체를 안 그려서 기능이 없어진 것처럼 보였다 → `if _p2:` 로.
    """
    src = open(os.path.join(ROOT, 'ui_exhaustive.py'), encoding='utf-8').read()
    body = '\n'.join(l for l in src.splitlines() if not l.lstrip().startswith('#'))
    assert 'if _p2 and _axv:' not in body, \
        '4단계 칸이 없으면 포트폴리오 규칙 칸이 통째로 사라진다 — 칸은 두고 이유를 적을 것'
    assert '_arch_axis_count' in body, '4단계가 비었을 때 보관본 칸 수를 세어 알려 주는 길이 없다'


def test_보관본_4단계_칸을_파일에서_센다():
    f = os.path.join(ROOT, 'results', 'exhaustive', 'archive_p2', 'tried.jsonl')
    if not os.path.exists(f):
        pytest.skip('보관본이 없는 체크아웃')
    n = UE._arch_axis_count.__wrapped__()
    real = sum(1 for l in open(f, encoding='utf-8')
               if (lambda u: bool(u) and u.split('|')[1:2] and u.split('|')[1].startswith('4'))(
                   (json.loads(l).get('uid') if l.strip().startswith('{') else '') or ''))
    assert n == real, f'보관본 4단계 칸을 {n} 로 셌는데 실제는 {real}'


def test_카나리_망가진_입력에_숫자를_지어내지_않는다():
    for bad in (('', [1, 2, 3]), ('2020-1', [1, 2, 3]), ('abcd-ef', [1] * 40), ('2020-01', [])):
        assert UE._period_stats(bad[0], bad[1], 2020, 2023) == {}, f'망가진 입력에 값을 냈다: {bad[0]!r}'
    assert UE._period_stats('2020-01', [10] * 60, 2050, 2060) == {}, '구간에 자료가 없는데 값을 냈다'
