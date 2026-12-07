# -*- coding: utf-8 -*-
"""research/sweep.py — 대량 조합 탐색의 '시도 원장' 불변식 (2026-12-07)

여기서 지키는 것은 하나다: **DSR 의 N 이 거짓이면 DSR 전체가 거짓이다.**
 · 같은 조합을 다시 돌린 것은 시도가 아니다 → 서명(spec_id) 중복 제거
 · 출발 전략 이름(PRESET_ALIAS)이 ui_quant.PRESETS 와 어긋나면 탐색이 화면과 다른 규칙을 돌린다
백테스트는 돌리지 않는다(네트워크·패널 필요). 장부 계산만 본다.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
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


# ── 가족 열쇠 — 검증 방식을 바꿔도 N 이 리셋되면 안 된다 (2026-12-07) ──────────
def test_family_key_ignores_the_split():
    """분할일·평가 방식이 달라도 같은 시장·출발 전략이면 한 가족이다.

    전에는 split 이 열쇠에 있어서, 단일 분할 → CSCV 로 바꾸자마자 N 이 1,884 → 329 로
    리셋되고 합격선이 저절로 내려갔다. 장부의 존재 이유를 깨는 버그였다.
    """
    S = _sweep()
    assert S._fam('KR', 'v19', '2023-01-01', {}) == S._fam('KR', 'v19', 'none(CSCV)', {})
    assert S._fam('KR', 'v19', 'x', {}) != S._fam('US', 'v19', 'x', {})
    assert S._fam('KR', 'v19', 'x', {}) != S._fam('KR', 'blank', 'x', {})


def test_ledger_read_picks_up_old_rows_with_the_split_in_the_family(tmp_path, monkeypatch):
    """옛 줄(fam 에 분할일이 붙어 있던 것)도 새 가족으로 읽혀야 한다 — N 은 줄지 않는다."""
    S = _sweep()
    p = tmp_path / 'led.jsonl'
    p.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in [
        dict(fam='KR|v19|2023-01-01', spec_id='a', sharpe=0.1),
        dict(fam='KR|v19|none(CSCV)', spec_id='b', sharpe=0.2),
        dict(fam='KR|v19', spec_id='c', sharpe=0.3),
        dict(fam='US|v19', spec_id='d', sharpe=0.4),
        dict(fam='KR|v19x', spec_id='e', sharpe=0.5),      # 접두사만 같은 다른 가족 — 끼면 안 된다
    ]) + '\n', encoding='utf-8')
    monkeypatch.setattr(S, 'LEDGER', str(p))
    got = {r['spec_id'] for r in S.ledger_read('KR|v19')}
    assert got == {'a', 'b', 'c'}, got


# ── 🏁 리더보드 (2026-12-07) ────────────────────────────────────────────
def _lb():
    import importlib.util
    sp = importlib.util.spec_from_file_location('_lb_t', os.path.join(ROOT, 'research', 'leaderboard.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


_LED_ROWS = [
    dict(fam='KR|v19|2023-01-01', spec_id='a', sharpe=0.10, run='1', tag='v19_wide',
         combo={'max_pos': 5}, 검증_Calmar=2.70, 검증_CAGR=78.9, 검증_MDD=-29.2, 검증_n=120),
    dict(fam='KR|v19|none(CSCV)', spec_id='b', sharpe=0.15, run='2', tag='s3_KR_v19:c',
         combo={'이름': 'op_turn==1 + acc==1'}, 최소레짐_Calmar=1.00, CAGR=22.6, MDD=-29.1, 매도=283),
    dict(fam='KR|v19|none(CSCV)', spec_id='b', sharpe=0.15, run='3', tag='s3_KR_v19:c',
         combo={'이름': 'op_turn==1 + acc==1'}, 최소레짐_Calmar=1.00, CAGR=22.6, MDD=-29.1, 매도=283),
    dict(fam='US|v19', spec_id='c', sharpe=0.11, run='2', tag='s3_US_v19:c',
         combo={'이름': 'psr<=5'}, 최소레짐_Calmar=0.59, CAGR=14.6, MDD=-25.7, 매도=496),
]


def test_leaderboard_counts_each_combo_once_across_old_and_new_families():
    LB = _lb()
    fams = {f['가족']: f for f in LB.families(ledger=_LED_ROWS)}
    assert set(fams) == {'KR|v19', 'US|v19'}
    assert fams['KR|v19']['시도N'] == 2          # a, b — b 를 두 번 돌렸어도 1개
    assert fams['KR|v19']['장부줄'] == 3
    assert fams['KR|v19']['재실행'] == 1


def test_leaderboard_puts_the_trusted_score_above_the_retired_one():
    """폐기된 단일 분할 점수(2.70)가 살아 있는 기준(1.00)을 밀어내면 안 된다."""
    LB = _lb()
    b = LB.board('KR|v19', top=10, ledger=[r for r in _LED_ROWS if r['fam'].startswith('KR|v19')])
    assert b['상위'][0]['점수기준'] == '두 레짐 중 나쁜 쪽 Calmar'
    assert b['상위'][0]['점수'] == 1.0
    assert b['상위'][-1]['점수기준'].endswith('⚠️')     # 폐기된 기준은 뒤로, 표시를 달고
    assert b['상위'][-1]['점수'] == 2.7                # 점수 자체는 숨기지 않는다


def test_leaderboard_bar_rises_with_more_trials():
    """SR0(운으로 나오는 최대 샤프)는 시도가 늘면 올라간다 — 리더보드가 그걸 보여줘야 한다."""
    LB = _lb()
    import numpy as _np
    rng = _np.random.default_rng(0)
    def rows(n):
        return [dict(fam='KR|v19', spec_id=f's{i}', sharpe=float(rng.normal(0, 0.05)),
                     Calmar=0.5, CAGR=10.0, MDD=-20.0, combo={'이름': f'x{i}'}, tag='t', run='1')
                for i in range(n)]
    small = LB.board('KR|v19', ledger=rows(50))
    big = LB.board('KR|v19', ledger=rows(1500))
    assert big['시도N'] > small['시도N']
    assert big['운으로_나오는_최대샤프'] > small['운으로_나오는_최대샤프']


def test_leaderboard_screen_block_uses_the_injected_tsrc():
    """ui_quant._leaderboard 는 dashboard 의 `_tsrc` 를 전역으로 쓰면 안 된다 — 인자로 받은 tsrc 를 쓴다.

    2026-12-07 실화면: `_tsrc` 를 전역으로 불러 NameError 가 나고 '전략 실험실 섹션을 그리지
    못했습니다' 로 탭 하나가 통째로 죽었다(guard 가 삼켜 테스트는 전부 통과했다).
    """
    import re
    src = io.open(os.path.join(ROOT, 'ui_quant.py'), encoding='utf-8').read()
    body = src[src.index('def _leaderboard('):]
    assert not re.search(r'(?<![\w.])_tsrc\s*\(', body), 'ui_quant 에 _tsrc 는 없다 — tsrc 인자를 쓰십시오'
    assert re.search(r'(?<![\w.])tsrc\s*\(', body), '표 밑에 출처·마지막 갱신을 달아야 한다(CLAUDE.md 표 규칙 ④)'


# ── S5 팩터 곡선 — 모양 지표가 '뾰족한 것' 과 '넓은 것' 을 실제로 가르는가 (2026-12-07) ──
def _fc():
    import importlib.util
    sp = importlib.util.spec_from_file_location('_fc_t', os.path.join(ROOT, 'research', 'factor_curve.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_shape_tells_a_plateau_from_a_spike():
    """고원(넓은 혹)과 톱니(뾰족한 하나)를 지표가 갈라야 한다 — 못 가르면 쓸 수 없는 지표다."""
    FC = _fc()
    x = list(range(30))
    hump = [1.0 + 2.0 * (1 - abs(i - 15) / 15) for i in x]        # 넓은 혹
    spike = [1.0] * 30
    spike[15] = 5.0                                                # 한 점만 튐
    a, b = FC._shape(x, hump), FC._shape(x, spike)
    assert a['고원폭'] > b['고원폭']
    assert a['인접안정'] > b['인접안정']
    assert (a['톱니'] or 0) < 0.2                                  # 매끈
    # 한 점만 튀는 곡선은 차분이 거의 0 이라 '톱니' 가 안 나온다 — 그래서 '평탄' 을 같이 본다.
    #   (US rs 가 30점 전부 같은 값인데 고원폭 1.00 으로 찍혀 '완벽한 고원' 처럼 보였던 사고)
    assert b['평탄'] > 0.9 and a['평탄'] == 0.0


def test_vs_base_counts_the_run_not_the_peak():
    """출발선 초과 **연속** 구간 — 좋은 구간 안에 한 점이 튀어도 구간을 잃지 않아야 한다.
    (12-07 vol:26: 24~62 전체가 출발선의 2~5배인데 45 하나가 0.98 로 튀어 고원폭이 0.03 이었다)"""
    FC = _fc()
    x = list(range(20))
    y = [0.1] * 6 + [0.4, 0.5, 0.45, 0.6, 0.98, 0.7, 0.5, 0.44] + [0.1] * 6
    v = FC._vs_base(x, y, 0.2, 1.5)                                # 기준 0.2 × 1.5 = 0.3
    assert v['최장연속'] == 8                                      # 0.4~0.44 가 끊기지 않는다
    assert v['연속구간'] == [6, 13]
    assert FC._shape(x, y)['고원폭'] < 0.2                          # 고원폭만 보면 놓친다
    assert FC._vs_base(x, y, None) == {}                          # 기준이 없으면 안 센다


def test_grid_q_uses_quantiles_not_linear_values():
    """임계값 격자는 분위수로 자른다 — 값으로 균등히 자르면 꼬리 하나가 격자를 다 먹는다."""
    FC = _fc()

    class P:                                  # per 처럼 오른쪽 꼬리가 긴 분포
        @staticmethod
        def get(_f):
            return np.concatenate([np.linspace(1, 20, 990), np.linspace(100, 650, 10)])

    g = FC.grid_q(P, 'per', 10)
    vals = [v for v, _q in g]
    assert len(vals) >= 8
    assert sum(1 for v in vals if v <= 20) >= 8        # 분위수니까 대부분 몸통에 꽂힌다
    assert all(0.01 <= q <= 0.99 for _v, q in g)
    assert vals == sorted(vals)


def test_coverage_is_the_non_missing_share():
    FC = _fc()

    class P:
        @staticmethod
        def get(_f):
            return np.array([1.0, np.nan, 3.0, np.inf, np.nan])

    assert FC.coverage(P, 'x') == 0.4          # inf 도 '없음' 으로 센다


# ── S7 2팩터 격자 — 섬과 능선 ──
def _g2():
    import importlib.util
    sp = importlib.util.spec_from_file_location('_g2_t', os.path.join(ROOT, 'research', 'factor_grid2.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_island_finds_the_biggest_connected_blob():
    G2 = _g2()
    Z = np.zeros((5, 5))
    Z[0, 0] = Z[0, 2] = 9.0                       # 고립된 섬 둘
    Z[2:5, 2] = 9.0                               # 3칸 능선
    d = G2._island(Z, 1.0)
    assert d['초과칸'] == 5 and d['최대덩어리'] == 3
    assert G2._island(np.zeros((3, 3)), 1.0)['최대덩어리'] == 0


def test_shape2_marks_a_lone_spike_as_an_island():
    """한 칸만 좋은 격자는 '이웃안정' 이 낮고 덩어리가 1 이어야 한다 = 과적합 신호."""
    G2 = _g2()
    Z = np.full((6, 6), 0.1)
    Z[3, 3] = 2.0
    m = G2._shape2(Z, list(range(6)), list(range(6)), 0.2)
    assert m['최고칸'] == [3, 3]
    assert m['이웃안정'] < 0.1
    assert m['최대덩어리'] == 1
    Z2 = np.full((6, 6), 0.1)
    Z2[2:5, 2:5] = 1.0                            # 3×3 능선
    m2 = G2._shape2(Z2, list(range(6)), list(range(6)), 0.2)
    # 최고칸은 3×3 능선의 **모서리**(2,2) 라 8이웃 중 5칸이 바깥이다 — 이웃안정이 1 이 될 수 없다.
    assert m2['최대덩어리'] == 9 and m2['이웃안정'] > 0.4
    assert m2['이웃안정'] > m['이웃안정'] * 4            # 섬보다는 훨씬 안정


def test_grid2_only_promotes_axes_that_passed_one_factor():
    """2팩터 1번 자리에는 S5 를 통과한 축만 올린다 — 전면 격자는 DSR 의 N 만 키운다."""
    G2 = _g2()
    for mkt, ax in G2.PASSED.items():
        assert ax, mkt
        assert all(a in G2.AX for a in ax)
        assert all(b in G2.AX for b in G2.PARTNERS[mkt])


# ── 불타기 조건 섭동 검사 — 무효 섭동을 집계에서 빼는가 ──
def test_nh_check_perturbations_are_single_axis():
    """섭동은 **한 축만** 바꿔야 한다. 두 축을 같이 바꾸면 무엇이 효과인지 모른다."""
    import importlib.util
    sp = importlib.util.spec_from_file_location('_nh_t', os.path.join(ROOT, 'research', 'nh_check.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    assert m.PERTURB[0] == ('그대로 v1.9', {})
    assert all(len(kw) <= 1 for _n, kw in m.PERTURB), '섭동은 한 축만'
    assert 'gain' in m.ONS and 'nh' in m.ONS


def test_zero_trade_points_are_not_a_zero_percent_curve():
    """매매가 한 건도 없던 점은 **성적 0%** 가 아니라 '해당 없음'이다.

    2026-12-07 KR add 모드: v1.9 의 `op_turn==1`(흑자전환)이 이미 걸려 있으니
    `op_yoy >= x` 는 늘 결측 → 후보 0종목 → 30점 전부 CAGR 0%. 그림에서는
    **완벽히 평평한 선**으로 보였고, 평탄 1.00 · 고원폭 1.00 으로 '조여도 안 변한다'는
    거짓 결론이 나왔다. 그 점들은 비워야 모양 계산에서 빠진다.
    """
    fc = _fc()
    dead = [dict(임계=i, CAGR=0.0, MDD=0.0, Calmar=0.0, 최소레짐_Calmar=0.0, 매도=None, 레짐=[0, 0])
            for i in range(5)]
    live = dict(임계=9, CAGR=12.0, MDD=-20.0, Calmar=0.6, 최소레짐_Calmar=0.3, 매도=30.0, 레짐=[1, 2])
    pts = dead + [live]
    assert fc._dead(dead[0]) and not fc._dead(live)
    assert fc._blank_dead(pts) == 5
    assert all(p['CAGR'] is None and p['무매매'] for p in pts[:5])
    assert pts[5]['CAGR'] == 12.0 and '무매매' not in pts[5]
    # 비운 뒤에는 유효 점이 1개뿐 → 모양이 '평탄한 고원'으로 찍히지 않는다
    sh = fc._shape([p['임계'] for p in pts], [p['CAGR'] for p in pts])
    assert sh['n'] == 1 and sh.get('평탄') is None and sh.get('고원폭') is None


def test_a_held_position_with_no_sells_is_not_called_zero_trade():
    """매도 0건이라고 다 무매매가 아니다 — 사서 끝까지 들고 있으면 매도는 0이지만 성적은 움직인다."""
    fc = _fc()
    held = dict(임계=1, CAGR=15.0, MDD=-11.0, Calmar=1.3, 최소레짐_Calmar=0.4, 매도=None)
    assert not fc._dead(held)
    assert fc._blank_dead([held]) == 0 and held['CAGR'] == 15.0


def _wf():
    sp = importlib.util.spec_from_file_location('_wf_t', os.path.join(ROOT, 'research', 'walk_fwd.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_walk_forward_picks_with_the_in_sample_eye_only():
    """고르는 눈은 IS 뿐이어야 한다 — OOS 가 아무리 좋아도 고르는 데 쓰면 그건 검증이 아니다."""
    WF = _wf()
    rows = [dict(임계=1, IS=dict(Calmar=0.2, weeks=200), OOS=dict(Calmar=9.0), 매도=50),
            dict(임계=2, IS=dict(Calmar=0.9, weeks=200), OOS=dict(Calmar=-1.0), 매도=40),
            dict(임계=3, IS=dict(Calmar=0.5, weeks=200), OOS=dict(Calmar=5.0), 매도=30)]
    assert WF._pick(rows)['임계'] == 2            # IS 최고. OOS 가 최악이어도 그걸 고른다.


def test_walk_forward_breaks_ties_toward_the_looser_threshold():
    """IS 동점이면 **매매가 많은(= 덜 조인)** 쪽을 고른다 — 동점에서 과적합 쪽으로 기울지 않게."""
    WF = _wf()
    rows = [dict(임계=1, IS=dict(Calmar=0.8, weeks=200), OOS=dict(Calmar=1.0), 매도=120),
            dict(임계=2, IS=dict(Calmar=0.8, weeks=200), OOS=dict(Calmar=1.0), 매도=12)]
    assert WF._pick(rows)['임계'] == 1


def test_walk_forward_ignores_a_window_too_short_to_judge():
    """IS 조각이 20주도 안 되면 그 점은 고르지 않는다 — 몇 주짜리 Calmar 는 숫자가 아니다."""
    WF = _wf()
    rows = [dict(임계=1, IS=dict(Calmar=99.0, weeks=5), OOS=dict(Calmar=1.0), 매도=3),
            dict(임계=2, IS=dict(Calmar=0.3, weeks=200), OOS=dict(Calmar=1.0), 매도=40)]
    assert WF._pick(rows)['임계'] == 2
    assert WF._pick([rows[0]]) is None


def test_walk_forward_windows_put_both_the_crash_and_the_boom_in_oos():
    """OOS 가 한쪽 장세만 들면 외표본이 아니라 그냥 다른 레짐이다 — 2022 폭락과 23~25 폭등을 둘 다."""
    WF = _wf()
    for mk in ('KR', 'US'):
        (a0, a1), (b0, b1) = WF.WINDOW[mk]
        assert a1 < b0 and b1 is None                       # 겹치지 않고, 뒤는 끝까지
        assert b0 <= '2022-01-01' <= (b1 or '2099')         # 폭락
        assert b0 <= '2024-01-01'                           # 폭등


def test_grid2_report_shows_the_blob_of_the_score_it_prints():
    """표 한 줄에 **CAGR 최고점과 다른 점수의 덩어리**를 섞어 찍으면 안 된다.

    2026-12-07 사고: vol:26×dist_hi:52 의 CAGR 38.25% 는 **덩어리 1칸**(이웃이 20% 대)인데,
    같은 줄에 최소레짐 덩어리 108/144 가 찍혀 '섬이 아니라 능선'으로 읽혔다(차니에게 그렇게
    보고했다가 정정). 최소레짐은 출발선이 0.183 로 낮아 1.5배를 넘기 쉽다 — 넓은 게 당연하다.
    """
    sp = importlib.util.spec_from_file_location('_g2_t', os.path.join(ROOT, 'research', 'factor_grid2.py'))
    G2 = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(G2)
    res = dict(market='KR', preset='v19', 시도=1, elapsed_s=1.0,
               base=dict(CAGR=18.0, 최소레짐_Calmar=0.183),
               쌍=[dict(A='vol:26', B='dist_hi:52', 교집합커버=0.665,
                       모양_CAGR=dict(최고=38.25, 최고칸=[64.6, -10.8], 최대덩어리=1, 전체칸=144, 이웃안정=0.54),
                       모양_최소레짐=dict(최고=1.078, 최고칸=[64.6, -10.8], 최대덩어리=108, 전체칸=144, 이웃안정=0.47),
                       시너지=dict(CAGR=13.46, 최소레짐=0.371))])
    txt = G2.report(res)
    line = [l for l in txt.splitlines() if l.startswith('vol:26')][0]
    assert '1/144' in line and '108/144' in line     # 둘 다, 각자 제 칸에
    assert line.index('1/144') < line.index('108/144')   # CAGR 덩어리가 CAGR 쪽에
    hdr = [l for l in txt.splitlines() if '최고CAGR' in l][0]
    assert '덩어리C' in hdr and '덩어리R' in hdr      # 어느 점수의 덩어리인지 머리글이 말한다


def test_walk_forward_anchored_rechooses_each_year():
    """S8b — 그 해까지만 보고 고르고, **다음 한 해**를 쓰기만 한다. 미래를 보고 고르면 안 된다."""
    WF = _wf()
    # A: 2020년까지 최고였다가 2021년에 무너진다 / B: 그 반대
    A = dict(임계=1, 매도=50, 누적={2019: dict(Calmar=0.9, weeks=120), 2020: dict(Calmar=0.9, weeks=170)},
             연도={'2020': 30.0, '2021': -40.0})
    B = dict(임계=2, 매도=50, 누적={2019: dict(Calmar=0.1, weeks=120), 2020: dict(Calmar=0.1, weeks=170)},
             연도={'2020': 5.0, '2021': 60.0})
    res = dict(market='KR', 창=dict(IS=['2017-06-01', '2021-12-31']),
               base=dict(연도={'2020': 10.0, '2021': 10.0}),
               곡선=[dict(필드='f', 점=[A, B])])
    r = WF.anchored(res, first=2018)['매년']
    assert r == []                                   # 선택이 2회뿐 → 3회 미만이면 안 쓴다
    for y in (2021, 2022):                           # 같은 모양을 한 해 더 늘린다
        A['누적'][y] = dict(Calmar=0.9, weeks=200); B['누적'][y] = dict(Calmar=0.1, weeks=200)
    A['연도']['2022'] = -10.0; A['연도']['2023'] = -10.0
    B['연도']['2022'] = 20.0; B['연도']['2023'] = 20.0
    res['base']['연도'].update({'2022': 10.0, '2023': 10.0})
    r = WF.anchored(res, first=2018)['매년'][0]
    # 고르는 해 = 연도표에 있는 해 중 마지막 전까지(2020·21·22) → 쓰는 해 2021·22·23
    assert r['n'] == 3
    assert [p['적용해'] for p in r['선택']] == [2021, 2022, 2023]
    assert [p['임계'] for p in r['선택']] == [1, 1, 1]      # 누적 Calmar 가 높은 A 를 매번 고른다
    assert r['이긴해'] == 0 and r['중앙차'] < 0             # A 는 고른 뒤 전부 졌다 — 그게 요점이다
    assert r['선택'][0]['차'] == -50.0                      # 2021: A -40 vs 출발 +10


def test_anchored_asks_whether_choosing_adds_value_not_just_the_factor():
    """'출발을 이겼다'로는 모자라다 — **고르는 행위**가 값을 만들어야 한다.

    2026-12-07 US: 출발 v1.9 의 OOS CAGR 가 -0.19% 라 19개 중 15개가 '출발을 이겼다'.
    관문이 통과한 게 아니라 **바닥이 0 이라 무엇을 더해도 이긴** 것이다. 그래서 그 해
    임계값 **전체의 중앙값**(= 아무거나 집었을 때)과도 견준다. rev_yoy 는 vs출발 +7.8 로
    4/5 를 이겼지만 vs무작위 -2.95 였다 — 조밀한 격자로 고른 의미가 없었다.
    """
    WF = _wf()
    cum = {y: dict(Calmar=0.9, weeks=200) for y in range(2019, 2025)}
    lo = {y: dict(Calmar=0.1, weeks=200) for y in range(2019, 2025)}
    yr = lambda v: {str(y): v for y in range(2020, 2025)}
    # 고른 값(A)은 출발(+0)보다 낫지만, 안 고른 값들(B·C)이 더 낫다 → 고를 이유가 없다
    pts = [dict(임계=1, 매도=50, 누적=cum, 연도=yr(5.0)),
           dict(임계=2, 매도=50, 누적=lo, 연도=yr(20.0)),
           dict(임계=3, 매도=50, 누적=lo, 연도=yr(25.0))]
    res = dict(market='KR', 창=dict(IS=['2017-06-01', '2021-12-31']),
               base=dict(연도=yr(0.0)), 곡선=[dict(필드='f', 점=pts)])
    r = WF.anchored(res, first=2019)['매년'][0]
    assert r['중앙차'] > 0 and r['이긴해'] == r['n']        # 출발은 매년 이겼다
    assert r['중앙차_무작위'] < 0 and r['무작위이긴해'] == 0  # 그런데 아무거나 집는 게 낫다
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        WF.report_anchored(res)
    assert '아무 값이나 집어도 같다' in out.getvalue()


def test_anchored_flags_a_threshold_that_filters_nothing():
    """고른 값이 출발과 성적이 한 글자도 안 달랐으면 **아무것도 안 거른 것**이다 — 통과가 아니다.
    (US rs 가 5년 중 4년을 그렇게 골랐다)"""
    WF = _wf()
    cum = {y: dict(Calmar=0.9, weeks=200) for y in range(2019, 2025)}
    yr = lambda v: {str(y): v for y in range(2020, 2025)}
    res = dict(market='KR', 창=dict(IS=['2017-06-01', '2021-12-31']),
               base=dict(연도=yr(10.0)),
               곡선=[dict(필드='f', 점=[dict(임계=1, 매도=50, 누적=cum, 연도=yr(10.0)),
                                      dict(임계=2, 매도=40, 누적=cum, 연도=yr(3.0))])])
    r = WF.anchored(res, first=2019)['매년'][0]
    assert r['무효선택'] == r['n']
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        WF.report_anchored(res)
    assert '아무것도 안 거르는 값' in out.getvalue()


def test_market_specific_threshold_is_not_reused_across_markets():
    """시장마다 **그 시장이 고른 값**을 쓴다 — 한 값을 두 시장에 쓰고 '두 시장 통과'라고 부르면 거짓이다.

    2026-12-07: 매년 다시 고르기에서 KR 은 psr 1.681 을, US 는 7.245 를 골랐다(한국 중소형과
    미국 대형의 PSR 분포가 다르다). 처음 화면에 올릴 때 1.681 을 두 시장에 썼고, US 에서는
    CAGR 5.43% 로 출발(7.2%)만 못했다. 팩터가 두 시장에서 통한다는 것과 **임계값이 옮겨간다**는
    것은 다른 주장이다.
    """
    import ui_quant as U
    name = [k for k in U.PRESETS if k.startswith('후보 ⓒ')][0]
    raw = [f['value'] for f in U.PRESETS[name]['filters'] if f['field'] == 'psr']
    assert raw == ['PSR_WF'], '후보 ⓒ 는 숫자가 아니라 시장별 자리표를 들어야 한다'
    got = {m: [f['value'] for f in U._fill(U.PRESETS[name], m)['filters'] if f['field'] == 'psr'][0]
           for m in ('KR', 'US')}
    assert got['KR'] != got['US'] and got['KR'] == 1.681 and got['US'] == 7.245
    assert '한국 1.68' in name and '미국 7.24' in name   # 이름이 두 값을 다 말한다


def _bs():
    sp = importlib.util.spec_from_file_location('_bs_t', os.path.join(ROOT, 'research', 'band_sweep.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_band_cells_are_two_sided_and_wide_enough():
    """밴드 격자 — 하한 < 상한이고 폭이 최소치 이상. 폭 0.1 짜리 띠는 종목이 모자라 성적이 아니다."""
    BS = _bs()
    cs = BS.cells(0.1, 0.2)
    assert all(hi - lo >= 0.2 - 1e-9 for lo, hi in cs)
    assert (0.0, 1.0) in cs and (0.4, 0.6) in cs
    assert (0.5, 0.5) not in cs and (0.6, 0.4) not in cs
    assert len(cs) == 45


def test_band_blob_tells_a_ridge_from_an_island():
    """1σ 를 넘는 칸이 **한 덩어리로 3칸 이상**이어야 밴드다. 1칸이면 섬(과적합)이다."""
    BS = _bs()
    Z = np.full((5, 5), 10.0)
    Z[2, 2] = 40.0                                   # 외딴 한 칸
    r = BS._blob(Z, 20.0)
    assert r['초과칸'] == 1 and r['최대덩어리'] == 1
    Z2 = np.full((5, 5), 10.0)
    Z2[1:4, 2] = 40.0                                # 세로로 3칸
    r2 = BS._blob(Z2, 20.0)
    assert r2['초과칸'] == 3 and r2['최대덩어리'] == 3


def test_band_blob_does_not_join_diagonal_cells():
    """대각선은 잇지 않는다(4방향) — 대각로 이으면 흩어진 섬들이 한 덩어리로 보인다."""
    BS = _bs()
    Z = np.full((3, 3), 1.0)
    Z[0, 0] = Z[1, 1] = Z[2, 2] = 9.0
    assert BS._blob(Z, 5.0)['최대덩어리'] == 1


def test_band_sigma_is_read_per_position_count():
    """σ 는 **그 종목 수에서** 잰 것을 쓴다 — 10칸 σ 를 30칸 지도에 들이대면 과하게 엄하다.
    (12-07 실측: KR 10칸 2.92%p · 30칸 0.74%p — 거의 1/N)"""
    import json as _j
    for n, want in ((10, 2.92), (30, 0.74)):
        f = os.path.join(ROOT, 'results', f'noise_KR_{n}.json' if n != 10 else 'noise_KR.json')
        if not os.path.exists(f):
            continue
        nz = _j.load(open(f, encoding='utf-8'))
        got = max((nz[k]['통계'].get('표준편차') or 0) for k in ('시작주', '무작위탈락'))
        assert abs(got - want) < 0.5, f'{n}칸 σ 가 {got} — 기록({want})과 다르다'
    # 10칸 σ 가 30칸 σ 보다 확실히 커야 한다(한 종목의 무게가 다르다)
    a = os.path.join(ROOT, 'results', 'noise_KR.json')
    b = os.path.join(ROOT, 'results', 'noise_KR_30.json')
    if os.path.exists(a) and os.path.exists(b):
        f = lambda p: max((_j.load(open(p, encoding='utf-8'))[k]['통계'].get('표준편차') or 0)
                          for k in ('시작주', '무작위탈락'))
        assert f(a) > f(b) * 2


def test_market_rule_is_a_perturbation_axis_not_a_search_axis():
    """시장 상태 규칙(지수 N주선)은 **섭동축**이다 — 탐색 격자의 축이 아니다.

    2026-12-07 차니 5번: "지수가 5일선 아래인 경우 매도 전략 취하면 결과가 또 어떻게 나올지
    모르잖아?" 맞는 말인데, 탐색축으로 넣으면 경우의 수가 (밴드 수)×(규칙 수)로 곱해져
    DSR 합격선이 터진다. 고정하고 찾은 뒤 흔들어서 부호가 유지되나 보는 게 맞다.
    """
    sp = importlib.util.spec_from_file_location('_nh_t', os.path.join(ROOT, 'research', 'nh_check.py'))
    NH = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(NH)
    names = [n for n, _ in NH.PERTURB]
    assert any('지수' in n for n in names), '시장 규칙이 섭동 목록에 없다'
    base = dict(filters=[dict(field='rs', op='>=', value=80)], exit=dict(cooldown=2, trail=[[0, 20]]),
                entry=dict(init=0.5, pyramid=[]), exposure=dict(index='KOSPI', ma=5, below=0.0, mode='entry'))
    got = {n: NH._apply(base, kw)['exposure'] for n, kw in NH.PERTURB if '지수' in n}
    assert got['지수 규칙 없음']['below'] == 1.0      # 밑이어도 그대로 산다 = 규칙 끔
    assert got['지수 이탈 시 반만']['below'] == 0.5
    assert got['지수선 10주']['ma'] == 10 and got['지수선 3주']['ma'] == 3
    # 섭동은 **한 축만** 건드린다 — 다른 축이 같이 움직이면 무엇 때문인지 알 수 없다
    for n, kw in NH.PERTURB:
        if '지수' in n:
            s2 = NH._apply(base, kw)
            assert s2['filters'] == base['filters'] and s2['exit'] == base['exit']


def _bp():
    sp = importlib.util.spec_from_file_location('_bp_t', os.path.join(ROOT, 'research', 'band_pair.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _fake_band(blob, n=4):
    """한 줄에 blob 칸이 이어진 가짜 지도. 첫 칸이 최고."""
    Z = [[10.0] * n for _ in range(n)]
    for k in range(blob):
        Z[1][k] = 30.0 - k                         # 30, 29, 28 … 전부 기준+1σ 위
    g = [round(0.1 * i, 1) for i in range(n)]
    return dict(종목=30, 묶음='가치', 필드='f', 하한=g, 상한=[round(0.4 + 0.2 * i, 1) for i in range(n)],
                CAGR=Z, 기준=dict(CAGR=10.0), **{'1σ': 1.0},
                한쪽=False, **{'1σ덩어리': dict(초과칸=blob, 전체칸=n * n, 최대덩어리=blob)})


def test_band_pair_only_promotes_factors_that_read_alone():
    """n=2 로 올리는 건 **S9 에서 1σ 덩어리 ≥3** 인 팩터뿐이다.

    밴드 45칸 × 45칸 = 2,025 조합/쌍 · 19팩터면 쌍이 171개 — 전수는 34만 회다. 시간보다
    DSR 합격선이 먼저 터진다. 혼자서도 읽히는 밴드끼리만 묶는다.
    """
    BP = _bp()
    r2 = _fake_band(2); r2['필드'] = '약한놈'
    r4 = _fake_band(4); r4['필드'] = '센놈'
    got = BP.passed(dict(밴드=[r2, r4]), 30, min_blob=3)
    assert set(got) == {'센놈'}


def test_band_pair_uses_the_whole_blob_not_only_the_peak():
    """덩어리 **안의** 밴드를 후보로 쓴다 — 최고점 한 칸만 쓰면 그 칸의 운을 2팩터로 끌고 간다.
    (2026-12-07 1차: vol:26×dist_hi:52 의 38.25% 가 덩어리 1칸인 섬이었다)"""
    BP = _bp()
    r = _fake_band(4)
    got = BP.passed(dict(밴드=[r]), 30, min_blob=3)['f']
    assert len(got['밴드']) == 4                    # 최고점 하나가 아니라 덩어리 전체
    assert got['밴드'][0] == [0.1, 0.4]             # 가장 좋은 칸이 먼저
    assert all(v >= 10.0 + 1.0 for v in got['혼자'].values())   # 전부 기준+1σ 위


def test_band_pair_rejects_synergy_inside_one_sigma():
    """시너지가 1σ 안이면 **좋은 쪽 하나만 걸면 된다** — 조건이 적을수록 과적합이 적다."""
    BP = _bp()
    res = dict(market='KR', posn=30, sigma=2.0, 시도=4, elapsed_s=1.0,
               base=dict(CAGR=10.0, MDD=-30.0), prereg={},
               쌍=[dict(A='a', B='b', 최고=31.0, 혼자최고=30.0, 시너지=1.0, 중앙=12.0,
                       이웃평균=20.0, 덩어리=dict(초과칸=9, 전체칸=9, 최대덩어리=9)),
                  dict(A='c', B='d', 최고=40.0, 혼자최고=30.0, 시너지=10.0, 중앙=12.0,
                       이웃평균=11.0, 덩어리=dict(초과칸=1, 전체칸=9, 최대덩어리=1))])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        BP.report(res)
    t = out.getvalue()
    assert '좋은 쪽 하나만 걸면 된다' in t          # 덩어리가 넓어도 시너지가 없으면 기각
    assert '덩어리 1칸(섬)' in t                     # 시너지가 커도 섬이면 기각
