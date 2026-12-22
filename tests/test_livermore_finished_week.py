"""2026-12-22 — 리버모어 계획표의 주봉 정합.
① 패널 라벨은 **그 주 월요일**(research/quant_panel.kr)인데 '다음 월요일'로 알고 perf 종가를 한 줄 더 붙여, 토요일 정기 실행에서도
   마지막 주가 두 번 들어갔다 → 직전 주 = 이번 주가 돼 '10주선 하향 돌파' 매도가 거의 안 나왔다.
② 평일에 돌면 진행 중인 주(패널 마지막 줄·perf 의 오늘 값·지수)를 확정 주봉으로 판정했다."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for p in ('live', ''):
    sys.path.insert(0, os.path.join(ROOT, p))
import plan_livermore as L  # noqa: E402

SAT, TUE = pd.Timestamp('2026-12-19 18:23'), pd.Timestamp('2026-12-22 11:46')
SYMS = ['000001', '000002', '000003', '000004']


def _panel(end, last=None):
    """월요일 라벨 주봉. 000001 은 꾸준히 오르다 12-14 주에 10주선 아래로 꺾인다. last = 진행 중 주(12-21 라벨)의 값."""
    wk = pd.date_range(end='2026-12-14', periods=80, freq='W-MON')
    rng = np.random.default_rng(0)
    px = {s: 1000 * np.cumprod(1 + 0.004 + rng.normal(0, .002 * (i + 1), len(wk))) for i, s in enumerate(SYMS)}
    C = pd.DataFrame(px, index=wk)
    C.loc['2026-12-14', '000001'] = C['000001'].iloc[-2] * 0.8
    C.loc['2026-12-14', '000002'] = C['000002'].max() * 1.05
    if last is not None:
        C.loc[pd.Timestamp('2026-12-21')] = last
    C = C.loc[:end]
    d = C.rename_axis('date').reset_index().melt('date', var_name='sym', value_name='close')
    return d.assign(name=d.sym, rev_yoy=50.0, market='KOSPI', marcap=5e11, high=d.close * 1.001)


def _run(monkeypatch, now, panel, perf_date, px, held=()):
    ix = pd.Series(1.0, index=pd.date_range('2026-01-01', perf_date, freq='B')).cumsum()
    v = L._v19()
    monkeypatch.setattr(v, '_index_px', lambda: pd.DataFrame({'SPX': ix, 'KOSPI': ix, 'KOSDAQ': ix}))
    monkeypatch.setattr(L, '_v19', lambda: v)
    monkeypatch.setattr(L, '_panel', lambda: panel)
    monkeypatch.setattr(L, '_perf', lambda: dict(date=perf_date, stocks=[
        dict(sym=s, market='KR', curr_price=float(px[s]), marcap=5e11, new_high=False) for s in SYMS]))
    monkeypatch.setattr(L, '_ledger', lambda: dict(positions={s: dict(first_px=1.0, adds=0) for s in held}))
    return L.build(now)


def _fri(d):
    return d[d.date == '2026-12-14'].set_index('sym').close


def test_토요일_10주선_하향_돌파를_놓치지_않는다(monkeypatch):
    d = _panel('2026-12-14')
    P = _run(monkeypatch, SAT, d, '2026-12-18', _fri(d), held=['000001'])
    assert [e['sym'] for e in P['exits']] == ['000001']
    w = d[d.sym == '000001'].close.tail(10)
    assert P['exits'][0]['ma10w'] == round(w.mean(), 1), '10주선에 같은 주가 두 번 들어가면 안 된다'


def test_평일에_돌려도_토요일과_같은_판정(monkeypatch):
    sat = _panel('2026-12-14')
    a = _run(monkeypatch, SAT, sat, '2026-12-18', _fri(sat), held=['000001', '000002'])
    crash = {s: 1.0 for s in SYMS}                     # 월요일 폭락 — 끝난 주 판정에는 영향이 없어야 한다
    b = _run(monkeypatch, TUE, _panel('2026-12-21', last=crash), '2026-12-21', crash, held=['000001', '000002'])
    for k in ('asof', 'index', 'exits', 'adds', 'buys', 'skipped'):
        assert a[k] == b[k], k
    assert a['asof'] == '2026-12-18' and a['index']['KR']['asof'] == '2026-12-18'
    assert a['adds'] == [], '불타기는 봇이 매일 전날 종가로 판정한다(계획표에 목록 없음)'


def test_불타기_규칙_값이_계획표와_봇에서_같다():
    import bot_livermore as LV
    assert list(LV.ADD_STEPS) == L.RULE['add_steps'] and LV.ADD_W == L.RULE['add_w'] and LV.CAP == L.RULE['cap']


def test_패널에_그_주가_없으면_perf_금요일_종가로_채운다(monkeypatch):
    full = _panel('2026-12-14')
    a = _run(monkeypatch, SAT, full, '2026-12-18', _fri(full), held=['000001'])
    b = _run(monkeypatch, SAT, _panel('2026-12-07'), '2026-12-18', _fri(full), held=['000001'])
    assert a['exits'] == b['exits'] and [x['sym'] for x in a['buys']] == [x['sym'] for x in b['buys']]


def test_끝난_주_종가가_어디에도_없으면_만들지_않는다(monkeypatch):
    with pytest.raises(RuntimeError, match='2026-12-18'):
        _run(monkeypatch, TUE, _panel('2026-12-07'), '2026-12-21', _fri(_panel('2026-12-14')))
