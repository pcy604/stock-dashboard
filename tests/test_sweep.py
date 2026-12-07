# -*- coding: utf-8 -*-
"""research/sweep.py — 대량 조합 탐색의 '시도 원장' 불변식 (2026-12-07)

여기서 지키는 것은 하나다: **DSR 의 N 이 거짓이면 DSR 전체가 거짓이다.**
 · 같은 조합을 다시 돌린 것은 시도가 아니다 → 서명(spec_id) 중복 제거
 · 출발 전략 이름(PRESET_ALIAS)이 ui_quant.PRESETS 와 어긋나면 탐색이 화면과 다른 규칙을 돌린다
백테스트는 돌리지 않는다(네트워크·패널 필요). 장부 계산만 본다.
"""
from __future__ import annotations

import importlib.util
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sweep():
    p = os.path.join(ROOT, 'research', 'sweep.py')
    sp = importlib.util.spec_from_file_location('_sweep_under_test', p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_spec_id_is_stable_and_discriminating():
    S = _sweep()
    a = {'max_pos': 10, 'exit': {'trail': [[0, 20.0]]}}
    b = {'exit': {'trail': [[0, 20.0]]}, 'max_pos': 10}        # 키 순서만 다름
    c = {'max_pos': 10, 'exit': {'trail': [[0, 25.0]]}}
    assert S._spec_id(a) == S._spec_id(b), '같은 전략이 다른 서명을 받으면 중복 제거가 안 된다'
    assert S._spec_id(a) != S._spec_id(c)


def test_family_dsr_counts_each_combo_once(tmp_path, monkeypatch):
    """재실행으로 N 을 불릴 수 없어야 한다 — 장부 30줄, 서로 다른 조합 10개면 N=10."""
    S = _sweep()
    led = tmp_path / 'sweep_trials.jsonl'
    fam = 'KR|v19|2023-01-01'
    rng = np.random.default_rng(0)
    with open(led, 'w', encoding='utf-8') as f:
        for i in range(10):
            row = dict(fam=fam, spec_id=f'sig{i:02d}', sharpe=float(0.02 + 0.004 * i), tag='t')
            for _ in range(3):                                  # 같은 조합을 세 번 적는다
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    monkeypatch.setattr(S, 'LEDGER', str(led))

    r = rng.normal(0.004, 0.03, 300)
    got = S.family_dsr(fam, r)
    assert got['rows'] == 30
    assert got['dup'] == 20
    assert got['n'] == 10, f"서로 다른 조합만 세야 한다 — {got}"
    assert got['dsr'] is not None

    # 다른 가족의 줄은 섞이지 않는다
    with open(led, 'a', encoding='utf-8') as f:
        f.write(json.dumps(dict(fam='US|v19|2023-01-01', spec_id='x', sharpe=9.9, tag='t')) + '\n')
    assert S.family_dsr(fam, r)['n'] == 10


def test_more_trials_raise_the_bar():
    """시도가 늘면 '운으로 나오는 최대 샤프'(sr0)가 올라가고 DSR 은 내려간다 — 탐색의 대가."""
    S = _sweep()
    O = S._overfit()
    rng = np.random.default_rng(1)
    r = rng.normal(0.005, 0.03, 400)
    few = rng.normal(0.08, 0.05, 12)
    many = rng.normal(0.08, 0.05, 2000)
    d_few, d_many = O.dsr(r, few), O.dsr(r, many)
    assert d_many['sr0'] > d_few['sr0']
    assert d_many['dsr'] <= d_few['dsr']


def test_presets_match_the_screen():
    """탐색의 출발 전략은 화면(ui_quant.PRESETS)에 실제로 있는 것이어야 한다."""
    S = _sweep()
    import ui_quant as UQ
    for short, full in S.PRESET_ALIAS.items():
        assert full in UQ.PRESETS, f"'{short}' → '{full}' 가 ui_quant.PRESETS 에 없다"


def test_axes_are_real_axes():
    S = _sweep()
    import quant_search as QS
    # 기본 --axes 값이 전부 실재하는 축이어야 한다(오타가 있으면 KeyError 로 죽는다)
    for k in 'max_pos,trail,rs_min,rs_exit,rebalance,min_hold'.split(','):
        assert k in QS.AXES, k


# ── S1 축별 민감도 (2026-12-07) ──────────────────────────────────────
def test_sens_axes_are_real_and_cover_defaults():
    """SENS 의 촘촘한 후보는 실재하는 축이어야 하고, AXES 기본값을 전부 품어야 한다.
    (기본값이 빠지면 S1 의 '최고 값' 과 S2 격자가 서로 다른 눈금을 본다)"""
    S = _sweep()
    import quant_search as QS
    assert set(S.SENS) == set(QS.AXES), set(S.SENS) ^ set(QS.AXES)
    for k, vals in S.SENS.items():
        assert len(vals) >= 3, k
        missing = [v for v in QS.AXES[k][1] if v not in vals]
        assert not missing, f'{k}: AXES 기본값 {missing} 이 SENS 에 없다'


def test_sens_axes_apply_without_error():
    """축마다 모든 SENS 값이 spec 에 들어가야 한다 — 백테스트는 돌리지 않는다."""
    S = _sweep()
    import quant_search as QS
    import quant_engine as Q
    base = Q.merged(dict(start='2018-01-01', filters=[], rank=dict(field='rs', desc=True)))
    for k, vals in S.SENS.items():
        for v in vals:
            spec = QS.apply(base, {k: v}, 'SPX')
            assert isinstance(spec, dict) and spec is not base
            S._spec_id(spec)                       # 서명이 만들어지는가(직렬화 가능한가)


def test_spearman_without_scipy():
    """학습↔검증 순위상관은 순위→피어슨으로 낸다. pandas 의 method='spearman' 은 scipy 를 부르는데
    이 환경·Streamlit Cloud 에는 scipy 가 없다(2026-12-07 실제로 터졌다)."""
    import pandas as pd
    try:
        import scipy  # noqa: F401
        has = True
    except ImportError:
        has = False
    a, b = [1.0, 2.0, 3.0, 4.0], [10.0, 5.0, 7.0, 1.0]
    rho = float(pd.Series(a).rank().corr(pd.Series(b).rank()))
    assert rho < 0
    if has:                                        # scipy 가 있는 환경이면 같은 값이 나오는지도 본다
        assert abs(rho - float(pd.Series(a).corr(pd.Series(b), method='spearman'))) < 1e-9
