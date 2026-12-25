# -*- coding: utf-8 -*-
"""🔬 연구실 — 구간 선택(연도) 성적 (2026-12-22 차니 "2020~2023 만 궁금할 수도 있잖아").

12-23 — 원천을 후보 월간 곡선에서 **전 칸의 연도별 조각**(results/exhaustive_years)으로 바꿨다.

여기서 지키는 것:
  ① 조각을 이으면 어느 구간이든 원곡선에서 바로 잰 CAGR·주간 MDD 와 같다
  ② 저장된 자료의 전체 구간은 장부의 CAGR·MDD·매도와 같다
  ③ 자료가 없는 칸은 빈칸이다 — 전체 기간 값을 섞지 않는다. 샤프·장세처럼 기간 값이 없는 열도 비운다
  ④ 포트폴리오 규칙 칸은 **4단계 결과가 없어도 사라지지 않는다**
"""
from __future__ import annotations

import importlib.util
import json
import os

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


UE = _mod('_ue_period', 'ui_exhaustive.py')


YR = _mod('_yr_period', 'research/exhaustive_years.py')


def _direct(eq, y0, y1):
    """원곡선에서 바로 — 그 구간 직전 값(첫해는 첫 값)을 기준점으로."""
    y = eq.index.year
    a = max(int(np.flatnonzero(y == y0)[0]) - 1, 0)
    s = eq.iloc[a:int(np.flatnonzero(y == y1)[-1]) + 1]
    days = (s.index[-1] - s.index[0]).days
    v = s.to_numpy(float)
    return (v[-1] / v[0]) ** (365.25 / days) * 100 - 100, (v / np.maximum.accumulate(v) - 1).min() * 100, days


def test_연도별_조각을_이으면_원곡선과_같은_CAGR_MDD_가_나온다():
    """모든 (시작, 끝) 조합에서 — 해를 넘기는 낙폭과 새 고점이 여기서 걸린다."""
    rng = np.random.default_rng(7)
    ix = pd.date_range('2015-03-02', '2022-11-28', freq='W-MON')
    for k in range(6):
        eq = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.001, 0.03, len(ix)))), index=ix)
        s = YR.slices(eq, [ix[5], ix[60], ix[61]])
        ys = sorted(s)
        A = {c: np.array([[s[y][j] for y in ys]]) for j, c in enumerate(YR.COLS)}
        for i, y0 in enumerate(ys):
            for y1 in ys[i:]:
                c, d, days = _direct(eq, y0, y1)
                got = YR.period(A, ys, y0, y1, days)
                assert abs(got[0][0] - c) < 0.15 and abs(got[1][0] - d) < 0.05, (k, y0, y1, got, c, d)
        assert YR.period(A, ys, ys[0], ys[-1], 1000)[2][0] == 3


@pytest.mark.parametrize('mk', ['KR', 'US'])
def test_저장된_자료는_전체_구간에서_장부와_같다(mk):
    y = UE._years.__wrapped__(()).get(mk)
    if y is None:
        pytest.skip('연도별 자료가 아직 없는 시장')
    ys, meta = y['meta']['years'], y['meta']
    man = json.load(open(os.path.join(ROOT, 'results', 'exhaustive', 'manifest.json'), encoding='utf-8'))
    EY = _mod('ey', 'research/exhaustive_years.py')
    old = EY.still_shown(man, mk, y['uid'])           # 새 판이 완주할 때까지 화면은 옛 판 — 그 판의 장부와 맞춰 본다
    assert (old or meta['data'] in EY.same_data(man, mk)) and meta['end'] == man['end'], '장부와 다른 자료로 잰 조각이다'
    c, d, n = YR.period(y['A'], ys, ys[0], ys[-1], YR.span_days(meta, ys[0], ys[-1]))
    led = {}
    for f in ('tried.jsonl', f'tried.{mk}.jsonl'):
        with open(os.path.join(ROOT, 'results', 'exhaustive', f), encoding='utf-8') as fh:
            for ln in fh:
                r = json.loads(ln)
                led[r['uid']] = r
    bad = [u for i, u in enumerate(y['uid']) if u in led and (abs(c[i] - led[u]['CAGR']) > .02 or abs(d[i] - led[u]['MDD']) > .02
                                                              or n[i] != led[u]['매도'])]
    assert not bad, f'장부와 다른 칸 {len(bad)}개: {bad[:3]}'


def _toy():
    ix = pd.date_range('2019-01-07', '2022-12-26', freq='W-MON')
    up = pd.Series(np.linspace(100, 300, len(ix)), index=ix)
    late = pd.Series(np.r_[np.linspace(300, 100, len(ix) // 2), np.linspace(100, 250, len(ix) - len(ix) // 2)], index=ix)
    ys = [2019, 2020, 2021, 2022]
    sl = [YR.slices(up, ix[::4]), YR.slices(late, ix[::4])]
    meta = dict(years=ys, base={str(y): str(ix[max(int(np.flatnonzero(ix.year == y)[0]) - 1, 0)])[:10] for y in ys},
                last={str(y): str(ix[ix.year == y][-1])[:10] for y in ys}, bench={str(y): v[:4] for y, v in YR.slices(up).items()})
    Y = {'KR': dict(uid=pd.Index(['b', 'x']), meta=meta,
                    A={c: np.array([[s[y][j] for y in ys] for s in sl]) for j, c in enumerate(YR.COLS)})}
    T = pd.DataFrame(dict(uid=['b', 'x', '없음'], market='KR', stage=[0, 2, 2], CAGR=[30., -4., 9.], MDD=[-1., -60., -9.],
                          Sharpe=1.0, 승률=50.0, 매도=[50., 50., 50.], 장세_상승=1.0))
    return dict(tried=T, summary={'검증': {'기준선': {'KR': {'CAGR': 30}}}}), Y


def test_기간을_고르면_자료가_없는_칸은_빈칸이고_원본은_그대로다():
    D, Y = _toy()
    P, info = UE._apply_period(D, Y, 2021, 2022)
    t = P['tried'].set_index('uid')
    assert t.loc['x', 'CAGR'] > 40 and t.loc['x', 'MDD'] > -5, '최근만 좋은 칸이 최근 성적으로 바뀌지 않았다'
    assert t.loc['x', '전체CAGR'] == -4 and t.loc['x', '전체MDD'] == -60
    assert np.isnan(t.loc['없음', 'CAGR']), '연도별 자료가 없는 칸에 전체 기간 값이 섞였다'
    assert t['Sharpe'].isna().all() and t['장세_상승'].isna().all(), '전체 기간 샤프·장세가 기간 성적처럼 남았다'
    assert info[0]['있음'] == 2 and info[0]['전체'] == 3
    b = P['summary']['검증']['기준선']['KR']
    assert b['CAGR'] == t.loc['b', 'CAGR'] and abs(b['BM_CAGR'] - b['CAGR']) < .01, '기준선이 같은 기간으로 바뀌지 않았다'
    D['tried'] = pd.concat([D['tried'], pd.DataFrame(dict(uid=['us'], market='US', stage=0, CAGR=9.5, MDD=-34., BM_CAGR=12.9, 매도=50.))], ignore_index=True)
    D['cand'] = D['tried'][D['tried']['uid'] == 'us']
    us = UE._baseline(UE._apply_period(D, Y, 2021, 2022)[0], 'US')
    assert np.isnan(us['CAGR']) and np.isnan(us['BM_CAGR']), '자료가 없는 시장에 전체 기간 기준선이 남았다'
    assert D['tried'].loc[1, 'CAGR'] == -4 and D['summary']['검증']['기준선']['KR'] == {'CAGR': 30}, '원본 장부가 바뀌었다'


def test_자료가_없거나_깨지면_지어내지_않는다(tmp_path, monkeypatch):
    monkeypatch.setattr(UE, 'YDIR', str(tmp_path))
    (tmp_path / 'KR.json').write_text('{깨짐', encoding='utf-8')
    assert UE._years.__wrapped__(()) == {}
    assert UE._period_pick({}, ['KR']) == (None, None)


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


def test_연도별_반올림이_쌓이지_않는다():
    """해마다 따로 반올림하면 23년치 오차가 쌓여 장부와 0.02%p 넘게 어긋났다(2026-12-23, 17,435칸 중 82칸)."""
    import numpy as np
    import pandas as pd
    from research import exhaustive_years as EY
    ix = pd.date_range('2004-01-02', '2026-12-04', freq='W-FRI')
    ys = sorted(set(ix.year))
    for seed in range(60):
        eq = pd.Series(np.exp(np.cumsum(np.random.default_rng(seed).normal(0, .03, len(ix)))), index=ix)
        s = EY.slices(eq)
        v = eq.to_numpy()
        # 연도 합계의 오차는 햇수와 관계없이 한 번 반올림한 만큼(1/10,000)뿐이어야 한다
        assert abs(sum(s[y][0] for y in ys) - np.log(v[-1] / v[0]) * EY.K) <= .5 + 1e-6


def test_사람이_같다고_판정한_옛_자료만_이어_쓴다():
    from research import exhaustive_years as EY
    man = {'data': {'KR': 'new', 'US': 'u'}, 'data_was': {'KR': [{'old': 'old', 'new': 'new'}]}}
    assert EY.same_data(man, 'KR') == {'new', 'old'}
    assert EY.same_data(man, 'US') == {'u'}


def test_매매가_한_번도_없던_칸을_아직_계산_안_됐다고_하지_않는다():
    D, Y = _toy()
    row = {**D['tried'].iloc[0].to_dict(), 'market': 'KR', 'uid': 'never', 'stage': 2, 'CAGR': 0.0, 'MDD': 0.0, '매도': np.nan}
    before = UE._apply_period(D, Y, 2021, 2022)[1]
    after = UE._apply_period(dict(D, tried=pd.concat([D['tried'], pd.DataFrame([row])], ignore_index=True)), Y, 2021, 2022)[1]
    f = lambda info: [x['전체'] - x['있음'] - x['얇음'] for x in info if x['market'] == 'KR']
    assert f(after) == f(before)


def test_새_판이_완주하기_전에는_옛_판_조각을_지우지_않는다():
    EY = _mod('ey', 'research/exhaustive_years.py')
    man = {'plans': {'KR': 'p5'}, 'plans_done': {}}
    assert EY.still_shown(man, 'KR', ['p3|0|KR|base'])
    assert not EY.still_shown(man, 'KR', ['p5|0|KR|base'])
    assert not EY.still_shown({**man, 'plans_done': {'KR': 'p5'}}, 'KR', ['p3|0|KR|base'])
    assert not EY.still_shown({}, 'KR', ['p3|0|KR|base'])


def test_연도별_자료_파일이_바뀌면_캐시도_바뀐다(monkeypatch, tmp_path):
    """2026-12-25 — 인자 이름이 _key 라 캐시가 파일 시각을 무시했고, 배포한 한국 자료가 화면에 안 나왔다."""
    UE._years.clear()
    monkeypatch.setattr(UE, 'YDIR', str(tmp_path))
    assert UE._years((1.0,)) == {}
    monkeypatch.undo()
    assert 'US' in UE._years((2.0,))
    UE._years.clear()
