# -*- coding: utf-8 -*-
"""정밀 격자(f1) — 10·20분위 · 절대값 · 상/하한 (2026-12-18).

차니 지시에서 지켜야 하는 것:
  ① **5분위를 쪼개 10·20분위인 척하지 않는다** — 분위 칸은 f1 장부에서만 온다.
  ② 절대값 구간 경계는 **[이상, 미만) 반열림** — 중복도 누락도 없다(10 은 10~15 에 들어간다).
     엔진의 between 은 양끝 포함이라 경계가 겹치므로, 조건을 `>=하한` 과 `<상한` 두 개로 건다.
  ③ PER 이 음수·0 인 칸은 저PER 그룹에 들어가지 않는다(패널이 순이익 양수일 때만 적는다).
  ④ 절대값·제한 격자는 **팩터마다 눈금이 다르다** — 한 팩터 전용 코드가 아니고, 모든 팩터에
     같은 눈금을 강제하지도 않는다.
  ⑤ 패턴 분류는 정해진 말만 쓰고, '검증'·'유의' 같은 단정으로 쓰지 않는다.
"""
from __future__ import annotations

import importlib.util
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINE = os.path.join(ROOT, 'results', 'exhaustive', 'fine.jsonl')


def _ff():
    sp = importlib.util.spec_from_file_location('_ff_t', os.path.join(ROOT, 'research', 'factor_fine.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_absolute_bins_are_half_open_without_gaps():
    """② 구간 경계에 틈도 겹침도 없다 — 한 값은 정확히 한 구간에 든다."""
    FF = _ff()
    assert FF.ABS, '절대값 눈금이 비어 있다'
    for fld, spec in FF.ABS.items():
        prev = object()
        for i, (lo, hi) in enumerate(spec):
            if i:
                assert prev == lo, f'{fld}: {prev} 다음이 {lo} — 틈이거나 겹친다'
            assert lo is None or hi is None or lo < hi, f'{fld}: 뒤집힌 구간 {lo}~{hi}'
            prev = hi
        assert spec[-1][1] is None, f'{fld}: 마지막 구간이 열려 있지 않다(가장 큰 값이 어디에도 안 든다)'


def test_absolute_conditions_never_use_inclusive_between():
    """② 엔진의 between(양끝 포함)으로 절대 구간을 만들지 않는다 — 경계가 두 구간에 들어간다."""
    src = open(os.path.join(ROOT, 'research', 'factor_fine.py'), encoding='utf-8').read()
    blk = src[src.index("m['kind'] == 'abs'"):]
    blk = blk[:blk.index('\n\n\n')] if '\n\n\n' in blk else blk
    assert "'between'" not in blk, 'between 은 양끝을 포함해 경계가 겹친다'
    assert "op='>='" in blk and "op='<'" in blk, '반열림은 >=하한 과 <상한 두 조건으로 건다'


def test_grid_is_factor_generic_not_per_only():
    """④ 절대값·제한 눈금이 팩터마다 따로 있고, PER 전용이 아니다."""
    FF = _ff()
    assert len(FF.ABS) >= 5 and 'per' in FF.ABS
    assert set(FF.ABS) - {'per'}, 'PER 전용이면 안 된다'
    # 눈금이 팩터마다 달라야 한다 — 전부 같은 구간을 강제하면 뜻이 없다
    shapes = {fld: tuple(spec) for fld, spec in FF.ABS.items()}
    assert len(set(shapes.values())) > 1, '모든 팩터에 같은 절대값 구간을 강제하고 있다'
    # 이하(cap) 와 이상(flr) 은 뜻이 있는 쪽만 — 겹치면 같은 질문을 두 번 묻는 것
    assert not (set(FF.CAPS) & set(FF.FLRS)), '같은 팩터에 이하·이상 곡선을 둘 다 돌리고 있다'
    assert FF.NBS == (10, 20), f'분위 해상도가 {FF.NBS} 다'


def test_quantile_cells_are_not_derived_from_five():
    """① 10·20분위는 f1 장부에서만 온다 — 장부가 없으면 '미실행'이지 추정이 아니다."""
    import pandas as pd
    import ui_exhaustive as U
    empty = dict(fine=pd.DataFrame(), fsum={}, fbins={}, bad=0, have=False)
    D = dict(tried=pd.DataFrame({c: pd.Series(dtype='object' if c in ('uid', 'market', 'tag') else 'float64')
                                 for c in ('uid', 'market', 'tag', 'stage', 'CAGR', 'MDD', 'Sharpe',
                                           '승률', '매도', 'BM_CAGR')}))
    for nb in (10, 20):
        assert U._qbins(D, empty, 'per', 'KR', nb) == [], f'{nb}분위를 장부 없이 만들어 냈다'
    src = open(os.path.join(ROOT, 'ui_exhaustive.py'), encoding='utf-8').read()
    blk = src[src.index('def _qbins('):src.index('def _abs_rows(')]
    assert "_fsel(F, f'q{nb}'" in blk, '10·20분위가 f1 장부(_fsel)에서 오지 않는다'


@pytest.mark.skipif(not os.path.exists(FINE), reason='정밀 격자 장부가 없으면 볼 것이 없다')
def test_ledger_is_consistent_and_separate_from_p2():
    """f1 장부는 p2 와 **다른 판**이다 — uid 앞머리가 섞이면 같은 몸통이 두 뜻이 된다."""
    FF = _ff()
    seen = set()
    n = 0
    with open(FINE, encoding='utf-8') as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            r = json.loads(ln)
            u = r['uid']
            assert u.startswith(FF.VER + '|'), f'f1 장부에 다른 판 uid 가 섞였다: {u}'
            assert u not in seen, f'같은 uid 가 두 줄: {u}'
            seen.add(u)
            m = FF.meta_of(u)
            assert m, f'uid 를 해석하지 못한다: {u}'
            n += 1
    assert n, '장부가 비어 있다'


@pytest.mark.skipif(not os.path.exists(FINE), reason='정밀 격자 장부가 없으면 볼 것이 없다')
def test_per_has_no_negative_or_zero_bins():
    """③ 저PER 그룹에 적자 기업이 섞이지 않는다 — 음수·0 구간 자체를 만들지 않는다."""
    FF = _ff()
    for lo, hi in FF.ABS['per']:
        assert lo is None or lo >= 0, f'PER 절대 구간에 음수 하한 {lo}'
        assert hi is None or hi > 0, f'PER 절대 구간에 0 이하 상한 {hi}'
    fb = os.path.join(ROOT, 'results', 'exhaustive', 'fine_bins.json')
    if os.path.exists(fb):
        try:
            B = json.load(open(fb, encoding='utf-8'))
        except Exception:
            B = {}
        for mk, v in (B or {}).items():
            st = (v or {}).get('PER상태') or {}
            if st:
                assert int(st.get('음수/0 PER', 0)) == 0, f'{mk}: 음수·0 PER 칸이 생겼다 — 패널 규칙이 바뀌었다'


def test_pattern_words_are_fixed_and_not_a_significance_claim():
    """⑤ 패턴 이름은 정해진 말뿐이고, 화면은 '유의성 판정이 아니다'라고 적는다."""
    import ui_exhaustive as U
    cases = [([1, 2, 3, 4], '단조 증가'), ([4, 3, 2, 1], '단조 감소'),
             ([1, 1.1, 1.2, 1.05], '평탄'), ([1, 2, 30, 2, 1], '구간 집중'),
             ([10, 2, 1, 2, 10], 'U자형'), ([1, 9, 10, 9, 1], '역U자형'),
             ([1, 2], '판정 불가')]
    for vals, want in cases:
        got = U._pattern(vals)
        assert got['패턴'] == want, f'{vals} → {got["패턴"]} (기대 {want})'
        assert got['패턴'] in U.PATTERNS
    src = open(os.path.join(ROOT, 'ui_exhaustive.py'), encoding='utf-8').read()
    assert '유의성 판정이 아닙니다' in src, '패턴 분류를 통계적 판정처럼 보이게 두면 안 된다'


def test_descriptive_columns_are_not_coloured():
    """구성비·묘사 지표에 색을 칠하지 않는다 — 초록이면 '좋다'로 읽혀 뜻이 뒤집힌다.

    '재무 없음 33%' 가 초록이면 "데이터가 없을수록 좋다", '이웃차'가 초록이면
    "한 칸 옆에서 성적이 뒤집힐수록 좋다" 가 된다.
    """
    import pandas as pd
    import table_ui as T
    off = {'폭(%p)': [16.9, 13.2], '이웃차(%p)': [5.8, 2.6], '방향일치(%)': [78, 67],
           '꼭지 집중도': [0.33, 0.53], '커버리지(%)': [46.3, 65.8],
           '정상 PER(%)': [46.3, 65.8], '적자·순이익 결측(%)': [20.5, 26.3],
           '재무 없음(%)': [33.2, 7.9], '정상(%)': [41.4, 57.1], '재무없음(%)': [44.0, 21.1],
           '지수 CAGR(%)': [8.67, 13.19], '폭(%)': [20, 30]}
    on = {'CAGR(%)': [1.0, -4.0], 'MDD(%)': [-49.6, -28.2], '승률(%)': [23.3, 55.0],
          '지수대비(%p)': [-7.7, 1.9], '낙폭(%)': [-5.0, -9.0], '매출YoY(%)': [12.0, -3.0]}
    for n, v in off.items():
        assert not T.signed_column(n, pd.Series(v)), f'{n} 에 색이 칠해진다 — 뜻이 뒤집힌다'
    for n, v in on.items():
        assert T.signed_column(n, pd.Series(v)), f'{n} 은 부호에 뜻이 있어 칠해야 한다'
