"""quant_search — 축 적용·이웃·판정이 사전 등록대로 움직이나 (2026-11-20)."""
import numpy as np
import pandas as pd
import quant_engine as Q
import quant_search as QS


def _P():
    d = pd.date_range('2018-01-01', periods=260, freq='W-MON')
    rng = np.random.default_rng(1)
    rows = []
    for k in range(8):
        px = 100 * np.cumprod(1 + rng.normal(0.003 * (k - 3), 0.04, len(d)))
        for t, p in zip(d, px):
            rows.append(dict(sym=f'S{k}', name=f'S{k}', date=t, open=p, high=p * 1.02, low=p * 0.98, close=p, volume=1e6, marcap=1e10))
    return Q.Panel(pd.DataFrame(rows))


def test_apply_does_not_mutate_base_and_sets_axes():
    base = Q.merged(dict(start='2018-01-01', filters=[], rank=dict(field='rs', desc=True)))
    s = QS.apply(base, {'trail': 20, 'rs_min': 80, 'max_pos': 5, 'rs_exit': 50})
    assert s['exit']['trail'] == [[0, 20.0]] and s['max_pos'] == 5 and s['max_w'] >= 0.2
    assert {'field': 'rs', 'op': '>=', 'value': 80.0} in s['filters']
    assert base['exit']['trail'] == [] and base['filters'] == []
    s0 = QS.apply(s, {'trail': 0, 'rs_min': 0, 'rs_exit': 0})
    assert s0['exit']['trail'] == [] and not any(f['field'] == 'rs' for f in s0['filters'])


def test_search_end_to_end():
    P = _P()
    base = Q.merged(dict(start='2018-06-04', filters=[], rank=dict(field='rs', desc=True), max_pos=3, max_w=0.34, exit=dict(signals=[])))
    res = QS.search(base, {'max_pos': [2, 3, 4], 'trail': [0, 20]}, lambda s: Q.run(P, s), '2021-01-04')
    assert len(res['df']) == 6 and res['verdict']['pick'] in res['df'].index
    assert len(res['verdict']['crit']) == 4 and 'pbo' in res['verdict']
    assert len(QS._neighbors(res['df'], res['axes'], 0)) == 2       # (2,0) 이웃 = (3,0)·(2,20)


def test_combo_cap():
    import pytest
    with pytest.raises(ValueError):
        QS.search({}, {'max_pos': list(range(QS.MAX_COMBOS + 1))}, lambda s: {}, '2020-01-01')


# ── 2026-12-07 추가 축 7개 (오프라인 대량 탐색용) ────────────────────────────
def test_new_axes_write_real_spec_fields():
    """축이 엔진에 **실제로 있는** 명세 항목을 쓰는가. 오타 난 키는 조용히 무시되어 '탐색했는데 다 같은 값' 이 된다."""
    base = Q.merged(dict(start='2018-01-01', filters=[], rank=dict(field='rs', desc=True)))
    s = QS.apply(base, {'cooldown': 4, 'max_new': 3, 'max_w': 0.2, 'weight': 'mcap',
                        'trim': 'target', 'rank_out': 40, 'ma_entry': 5})
    assert s['exit']['cooldown'] == 4
    assert s['max_new'] == 3 and s['max_w'] == 0.2
    assert s['weight'] == 'mcap' and s['trim'] == 'target'
    assert dict(type='rank_out', m=40) in s['exit']['signals']
    assert dict(field='ma_gap:5', op='>', value=0) in s['filters']
    # 전부 DEFAULT_SPEC 에 있는 키여야 한다(엔진이 읽는 곳)
    for k in ('max_new', 'max_w', 'weight', 'trim'):
        assert k in Q.DEFAULT_SPEC, k
    for k in ('cooldown',):
        assert k in Q.DEFAULT_SPEC['exit'], k


def test_new_axes_zero_means_off():
    base = Q.merged(dict(start='2018-01-01', filters=[dict(field='ma_gap:5', op='>', value=0)],
                         rank=dict(field='rs', desc=True),
                         exit=dict(cooldown=2, signals=[dict(type='rank_out', m=40)])))
    s = QS.apply(base, {'cooldown': 0, 'max_new': 0, 'rank_out': 0, 'ma_entry': 0})
    assert s['exit']['cooldown'] == 0
    assert s['max_new'] is None                                  # 0 = 상한 없음
    assert not any(x.get('type') == 'rank_out' for x in s['exit']['signals'])
    assert not any(str(f['field']).startswith('ma_gap:') for f in s['filters'])


def test_apply_order_is_axes_order_not_combo_order():
    """_max_pos 가 max_w 를 끌어올리므로, 둘을 같이 쓸 때 dict 순서로 결과가 달라지면 안 된다."""
    base = Q.merged(dict(start='2018-01-01', filters=[], rank=dict(field='rs', desc=True)))
    a = QS.apply(base, {'max_pos': 5, 'max_w': 0.15})
    b = QS.apply(base, {'max_w': 0.15, 'max_pos': 5})
    assert a['max_w'] == b['max_w'] == 0.15, (a['max_w'], b['max_w'])
    assert a['max_pos'] == b['max_pos'] == 5


def test_banned_axes_stay_banned():
    """손절은 전부 '고점 대비'(CLAUDE.md) · 모수(시총 하한)는 고정 — 탐색 축으로 열지 않는다."""
    assert 'stop' not in QS.AXES
    assert not any('시총' in nm for nm, _v, _f in QS.AXES.values())


def test_screen_axis_input_handles_text_axes():
    """화면 입력칸 파싱 — 글자 축(비중 배분·상한 처리)이 '숫자를 넣으십시오' 로 막히면 탐색이 시작되지 않는다."""
    import ui_quant as UQ
    assert UQ.axis_values(QS, 'weight', 'equal, mcap') == (['equal', 'mcap'], None)
    vals, err = UQ.axis_values(QS, 'weight', 'equal, 없는값')
    assert vals == ['equal'] and err and 'inv_vol' in err
    assert UQ.axis_values(QS, 'max_pos', '5, 10, 10')[0] == [5, 10]          # 중복 제거 · 정수화
    assert UQ.axis_values(QS, 'max_w', '0.15, 0.3')[0] == [0.15, 0.3]        # 비중은 소수 유지
    assert UQ.axis_values(QS, 'cooldown', '0,2,abc') == ([], 
        '매도 후 재매수 금지(주): 숫자를 쉼표로 구분해 주십시오')
    # 모든 축의 기본 후보가 자기 파서를 통과해야 한다(화면을 열면 그 값이 그대로 들어간다)
    for k, (nm, dflt, _fn) in QS.AXES.items():
        got, err = UQ.axis_values(QS, k, ', '.join(str(v) for v in dflt))
        assert err is None, f'{k}: {err}'
        assert len(got) == len(set(dflt)), f'{k}: {got} vs {dflt}'
