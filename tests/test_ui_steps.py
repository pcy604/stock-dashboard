# -*- coding: utf-8 -*-
"""팩터 3~5개를 그 자리에서 계산하는 화면(ui_steps) — 조건 합치기 · 단계 그림 · 문장."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'research')]

import ui_exhaustive as U
import ui_steps as X

E = U._ex_mod()


def test_이웃한_구간은_한_조건으로_이어_붙인다():
    assert X.conds(E, 'per', (1, 3), 'p4') == [dict(field='per', op='>=', value=0.0), dict(field='per', op='<', value=15.0)]
    assert X.conds(E, 'debt', (2, 5), 'p4') == [dict(field='debt', op='pct_between', value=[.2, .6])]
    assert X.conds(E, 'per', (21, 21), 'p4') == [dict(field='per', op='>=', value=100.0)]      # 위가 열린 칸
    assert X.conds(E, 'opm', (0, 1), 'p4') == [dict(field='opm', op='<', value=5.0)]           # 아래가 열린 칸


def test_적자_칸은_숫자_칸과_합치지_않는다():
    assert X.conds(E, 'per', (0, 3), 'p4') is None
    assert X.conds(E, 'per', (0, 0), 'p4') == [dict(field='ni_neg', op='==', value=1)]


def test_한_칸짜리_조건은_미리_잰_전략과_같은_명세다():
    u = 'p4|2b|US|debt:0+dist_hi:52:2+psr:5'
    b = E.base_spec('US', 'v19', start='2014-03-01', end='2026-12-07')
    cs = [c for f, i in (('debt', 0), ('dist_hi:52', 2), ('psr', 5)) for c in X.conds(E, f, (i, i), 'p4')]
    assert X.spec(E, 'US', cs, {}, '2014-03-01', '2026-12-07') == E.spec_of(u, b)


def test_도움이_안_된_조건과_표본_부족을_말한다():
    r = lambda c, d, n: dict(CAGR=c, MDD=d, 매도=n, BM_CAGR=8.0, BM_MDD=-50.0)
    rows = [('조건 없음', r(5, -40, 500)), ('+ PER 0~15', r(9, -30, 200)), ('+ RSI 60~70', r(8, -31, 20))]
    t = X.verdict(rows, 30)
    assert 'RSI 60' in t and 'PER' not in t and '표본 부족' in t
    f = X.steps_fig(rows, 'CAGR', '#2563EB', 30)
    assert list(f.data[0].marker.color) == ['#B8C0CC', '#2563EB', '#B8C0CC'] and f.data[0].marker.opacity[2] < 1
    assert '(+4.0)' in f.data[0].text[1]


def test_배포_서버의_한국은_2015년부터():
    assert X.window('KR', (None, None), True)[0] == '2015-01-01' and X.window('KR', (None, None), False)[0] == '2004-08-16'
    assert X.window('KR', (2012, 2020), True) == ('2015-01-01', '2020-12-31') and X.window('US', (2022, 2026), True)[0] == '2022-01-01'


def test_메모리_여유가_없으면_계산하지_않는다(monkeypatch):
    monkeypatch.setitem(X._HELD, 'm', None)
    monkeypatch.setattr(X, 'rss_mb', lambda: 900)
    assert not X.room('US') and not X.room('KR')
    r = X.run(E, 'US', [], {}, ('2014-03-01', None), '2026-12-07')
    assert '메모리' in r['오류'] and X._HELD['m'] is None      # 주가표를 열지 않는다
    monkeypatch.setattr(X, 'rss_mb', lambda: 500)
    assert X.room('US') and X.room('KR')


def test_주가표를_열_하나씩_읽어도_통째로_읽은_것과_같다(tmp_path):
    import numpy as np
    import pandas as pd
    import quant_engine as Q
    d = pd.to_datetime(['2012-12-28', '2013-01-04', '2013-01-11'])
    df = pd.DataFrame([(s, x, n, g, k, 10. + i, 0. if i == 1 else 9., np.nan) for s, n, g, k in
                       (('000020', '가', '제약', 'KOSPI'), ('000010', '나', None, 'KOSDAQ')) for i, x in enumerate(d)],
                      columns=['sym', 'date', 'name', 'sector', 'market', 'close', 'low', 'per'])
    df.to_parquet(tmp_path / 'p.parquet')
    for lo in (None, '2013-01-01'):
        a, b = Q.Panel(df[df.date >= lo] if lo else df), Q.Panel.from_parquet(tmp_path / 'p.parquet', lo)
        assert a.names == b.names and a.syms.equals(b.syms) and a.dates.equals(b.dates) and list(a._base) == list(b._base)
        assert 'per' not in b._base and a._sector.equals(b._sector) and len(b.sym_market) == len(b.dates) * 2
        for c in a._base:
            pd.testing.assert_frame_equal(a._base[c], b._base[c])
