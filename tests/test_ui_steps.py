# -*- coding: utf-8 -*-
"""팩터 3~5개를 그 자리에서 계산하는 화면(ui_steps) — 조건 합치기 · 단계 그림 · 문장."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'research')]

import ui_exhaustive as U
import ui_steps as X

E = U._ex_mod()
W = dict(way='big20-mcap-13')                       # 담을 종목·비중·교체 주기 — 화면에서 꼭 고르는 셋


def test_이웃한_구간은_한_조건으로_이어_붙인다():
    assert X.alts(E, 'per', (1, 3), 'p4') == [[dict(field='per', op='>=', value=0.0), dict(field='per', op='<', value=15.0)]]
    assert X.alts(E, 'debt', (2, 5), 'p4') == [[dict(field='debt', op='pct_between', value=[.2, .6])]]
    assert X.alts(E, 'per', (21, 21), 'p4') == [[dict(field='per', op='>=', value=100.0)]]      # 위가 열린 칸
    assert X.alts(E, 'opm', (0, 1), 'p4') == [[dict(field='opm', op='<', value=5.0)]]           # 아래가 열린 칸


def test_적자_칸과_숫자_칸은_또는으로_묶는다():
    flag = [dict(field='ni_neg', op='==', value=1)]
    assert X.alts(E, 'per', (0, 0), 'p4') == [flag]
    assert X.alts(E, 'per', (0, 3), 'p4') == [flag] + X.alts(E, 'per', (1, 3), 'p4')
    s = X.spec(E, 'US', [X.alts(E, 'per', (0, 3), 'p4'), X.alts(E, 'psr', (1, 1), 'p4')], W, '2014-03-01', '2026-12-07')
    assert s['logic'] == '1 AND (((2) OR (3 AND 4)) AND ((5 AND 6)))' and s['pct_base'] == [0]          # 백분율 순위는 늘 시장 전체에서


def test_하나라도_만족은_갈래끼리_모수를_줄이지_않는다():
    g = [X.alts(E, 'per', (1, 1), 'p4'), X.alts(E, 'debt', (0, 0), 'p4')]
    s = X.spec(E, 'US', g, W, '2014-03-01', '2026-12-07', 'OR')
    assert s['logic'] == '1 AND (((2 AND 3)) OR ((4)))' and s['pct_base'] == [0]


def test_보유_기간_불타기_손절을_명세에_옮긴다():
    s = X.spec(E, 'KR', [], {'max_hold': '13', 'stop': '10', 'pyramid': '없음', 'trail': '0', 'rs_exit': '0', **W}, '2015-01-01', '2026-12-07')
    assert s['exit']['max_hold'] == 13 and s['exit']['stop'] == 10 and s['exit']['trail'] == [] and s['exit']['signals'] == []
    assert s['entry']['init'] == 1.0 and s['entry']['pyramid'] == []
    d = X.spec(E, 'KR', [], {**{k: v for k, v in U.AX0.items() if v != '전체'}, **W}, '2015-01-01', '2026-12-07')
    n = X.spec(E, 'KR', [], W, '2015-01-01', '2026-12-07')
    assert all(d[k] == n[k] for k in ('entry', 'max_w', 'filters', 'rank')) and not d['exposure'].get('index') and not any(d['exit'][k] for k in ('signals', 'trail', 'stop', 'max_hold', 'cooldown'))      # '안 씀' = 고르지 않은 것


def test_보유_기간이_지나면_판다():
    import numpy as np
    import pandas as pd
    import quant_engine as Q
    d = pd.date_range('2020-01-06', periods=20, freq='7D')
    P = Q.Panel(pd.DataFrame([('A', x, 10. + i, 10. + i, 1e12) for i, x in enumerate(d)], columns=['sym', 'date', 'open', 'close', 'marcap']))
    s = dict(start='2020-01-01', filters=[dict(field='marcap', op='>=', value=1)], rank=dict(field='marcap'), rebalance=1, max_pos=1, max_w=1.0, exit=dict(signals=[], max_hold=4, cooldown=50))
    q = Q.run(P, s)['trades']
    b, x = q[q['구분'] == '매수'].iloc[0], q[q['구분'] == '매도'].iloc[0]
    assert (x['날짜'] - b['날짜']).days == 28 and '보유 기간 4주' in x['사유']


def test_한_칸짜리_조건은_미리_잰_전략과_같은_명세다():
    u = 'p4|2b|US|debt:0+dist_hi:52:2+psr:5~~hold=big20,wt=mcap,every=13'
    b = E.base_spec('US', 'v19', start='2014-03-01', end='2026-12-07')
    cs = [X.alts(E, f, (i, i), 'p4') for f, i in (('debt', 0), ('dist_hi:52', 2), ('psr', 5))]
    assert X.spec(E, 'US', cs, W, '2014-03-01', '2026-12-07') == E.spec_of(u, b)


def test_도움이_안_된_조건과_표본_부족을_말한다():
    r = lambda c, d, n: dict(CAGR=c, MDD=d, 매도=n, BM_CAGR=8.0, BM_MDD=-50.0)
    rows = [('조건 없음', r(5, -40, 500)), ('+ PER 0~15', r(9, -30, 200)), ('+ RSI 60~70', r(8, -31, 20))]
    t = X.verdict(rows, 30)
    assert 'RSI 60' in t and 'PER' not in t and '표본 부족' in t
    f = X.steps_fig(rows, 'CAGR', '#2563EB', 30)
    assert list(f.data[0].marker.color) == ['#B8C0CC', '#2563EB', '#B8C0CC'] and f.data[0].marker.opacity[2] < 1
    assert '(+4.0)' in f.data[0].text[1]


def test_고른_팩터의_자료가_있는_해부터_센다():
    assert X.window('KR', (None, None), []) == (2004, None) and X.window('KR', (None, None), ['per', 'roe']) == (2016, None)
    assert X.window('KR', (2012, 2020), ['per']) == (2012, 2020) and X.window('US', (2012, 2020), ['per', 'per:0']) == (2018, 2020)


def test_메모리_여유가_없으면_계산하지_않는다(monkeypatch):
    monkeypatch.setitem(X._HELD, 'm', None)
    monkeypatch.setattr(X, 'rss_mb', lambda: 900)
    monkeypatch.setattr(X.time, 'sleep', lambda s: None)
    assert not X.room('US') and not X.room('KR')
    r = X.run(E, 'US', [], W, (2015, None), '2026-12-07')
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
        assert a.names == b.names and a.syms.equals(b.syms) and a.dates.equals(b.dates) and not b._base      # 열은 쓸 때 연다(2026-12-26)
        assert b.base('per').isna().all().all() and a.base('per').equals(b.base('per')) and a._sector.equals(b._sector) and len(b.sym_market) == len(b.dates) * 2
        for c in list(a._base):
            pd.testing.assert_frame_equal(a.base(c), b.base(c))
        assert not b._todo - {'open', 'high', 'volume'}


def test_소속_시장_표는_글자표와_범주표에서_같은_답을_낸다():
    import numpy as np
    import pandas as pd
    import quant_engine as Q
    d = pd.date_range('2020-01-03', periods=8, freq='W-FRI')
    df = pd.DataFrame([(s, x, 10. + i) for s in ('A', 'B', 'C') for i, x in enumerate(d)], columns=['sym', 'date', 'close'])
    P = Q.Panel(df)
    #   A 는 중간에 이전 상장 · B 는 앞 주가 비어 있음 · C 는 지수에 없는 시장
    m = pd.DataFrame([('A', d[0], 'KOSDAQ'), ('A', d[5], 'KOSPI'), ('B', d[3], 'KOSPI'), ('C', d[0], 'KONEX')], columns=['sym', 'date', 'market'])
    up, dn = pd.Series(range(1, 9), index=d, dtype=float), pd.Series(range(9, 1, -1), index=d, dtype=float)
    a = Q.market_block(P, m, {'KOSPI': up, 'KOSDAQ': dn}, 3)
    b = Q.market_block(P, m.astype({'sym': 'category', 'market': 'category'}), {'KOSPI': up, 'KOSDAQ': dn}, 3)
    assert (a == b).all() and a[2:5, 0].all() and not a[5:, 0].any() and not a[:, 1:].any()
    assert Q.market_block(P, m, {'KOSPI': dn}, 3)[2:, 1].all()                    # 앞 빈 주는 뒤 주 값으로


def test_전체_구간인_팩터가_하나면_구간별로_편다():
    from streamlit.testing.v1 import AppTest

    def app():
        import os
        import sys
        sys.path[:0] = [os.getcwd()]
        import streamlit as st
        import ui_exhaustive as U
        import ui_steps as X
        got = st.session_state.setdefault('본조건', [])

        def fake(EX, m, cs, rules, win, end, logic='AND'):
            got.append(cs)
            return dict(CAGR=float(len(got) % 5), MDD=-20.0, 매도=50, BM_CAGR=2.0, BM_MDD=-30.0)
        X.run = fake
        X.render(dict(way='big20-mcap-13', way_txt='', EX=U._ex_mod(), mkts=['US'], facs=[('psr', 'PSR', None)], sigs=['5주선 위'], rules={}, rname=lambda k: k, rlab=lambda k, v: v, logic='AND', period=(None, None), min_sell=30, plan='p4', MK=U.MK,
                      COL=U.COL, SIG=U.SIG, short=U._short, axis=U._edge_axis, fit=U._axfit, tsrc=lambda *a, **k: None, src='', asof=''))
    import importlib
    try:
        at = AppTest.from_function(app, default_timeout=30).run()
        assert not at.exception and '계산하기' in at.button(key='exh_step_go').label
        at.button(key='exh_step_go').click().run()
        assert not at.exception, at.exception
        n, got = len(E.bins_of('psr', 'p4')), at.session_state['본조건']
        assert len(got) == 2 + n and got[0] == [] and len(got[1]) == 1            # 조건 없음 → + 5주선 → 구간마다
        assert all(g[0] == got[1][0] and len(g) == 2 for g in got[2:])            # 구간마다 5주선이 함께 붙는다
    finally:
        importlib.reload(X)


def test_내려받은_주가표도_나중에_열을_연다(tmp_path, monkeypatch):
    """배포 서버에는 파일이 없어 임시 파일로 받는다 — 닫아 버리면 나중에 여는 열이 서버에서만 깨진다."""
    import io
    import pandas as pd
    import ui_quant as UQ
    d = pd.to_datetime(['2013-01-04', '2013-01-11'])
    pd.DataFrame([('A', x, 'a', 's', 'NYSE', 10. + i, 1e12, 5. + i) for i, x in enumerate(d)], columns=['sym', 'date', 'name', 'sector', 'market', 'close', 'marcap', 'per']).to_parquet(tmp_path / 'p.parquet')
    raw = (tmp_path / 'p.parquet').read_bytes()
    monkeypatch.setattr(UQ.os.path, 'exists', lambda q: False)
    monkeypatch.setattr(UQ.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(raw))
    P = UQ._panel.__wrapped__('US')
    assert list(P.get('per')['A']) == [5., 6.] and P.get('ret:1')['A'].notna().any()
    P.slim()
    assert 'per' not in P._base and not P._m and list(P.get('per')['A']) == [5., 6.] and P.get('pbr').isna().all().all()
    P.slim()
    assert P.get('pbr').isna().all().all()                 # 자료에 없는 열은 비운 뒤에도 빈 표


def test_뺀_달에는_전부_팔고_쉰다():
    """실전 규칙(mode='entry')은 지수가 약해도 보유분을 안 판다 — 운용월은 그와 상관없이 첫 주부터 비운다."""
    import pandas as pd
    import quant_engine as Q
    d = pd.date_range('2019-01-07', periods=150, freq='7D')
    P = Q.Panel(pd.DataFrame([('A', x, 10. + i, 10. + i, 1e12) for i, x in enumerate(d)], columns=['sym', 'date', 'open', 'close', 'marcap']))
    s = X.spec(E, 'KR', [], {'months': '1,2,3,4,11,12', 'way': 'all-equal-1'}, '2019-01-01', '2021-12-31')
    assert s['exposure']['rest'] and s['exposure']['mode'] == 'entry' and not s['exposure']['index']
    for mode in ('entry', 'scale'):
        r = Q.run(P, dict(start='2019-01-01', filters=[dict(field='marcap', op='>=', value=1)], rank=dict(field='marcap'), rebalance=1, max_pos=1, max_w=1.0, exit=dict(signals=[]),
                          exposure=dict(s['exposure'], mode=mode, index='')))
        m = (r['exposure'].index + pd.Timedelta(days=4)).month
        w = r['exposure'].to_numpy()
        assert (w[~m.isin([1, 2, 3, 4, 11, 12])] == 0).all() and (w[m.isin([1, 2, 3, 4, 11, 12])][1:] > .9).all()
        assert set(r['trades'].query("구분 == '매도'")['사유']) == {'쉬는 달'}


def test_운용월은_여러_개를_골라도_규칙_하나다():
    assert X.months(['11', '9', '1']) == '1,9,11' and X.months([]) == '' and X.months(X.VALUES['months']) == ''
    assert U._ax_label('months', '1,2,3,4,11,12') == '11·12·1·2·3·4월' and U._ax_label('months', '1,2,3,4,5,6,7,8,10,11,12') == '9월 제외'


def test_코스피만_코스닥만_고르면_그_주에_그_시장_종목만_담는다():
    import pandas as pd
    import quant_engine as Q
    d = pd.date_range('2019-01-07', periods=60, freq='7D')
    P = Q.Panel(pd.DataFrame([(c, x, 10. + i, 10. + i, 1e12) for c in 'AB' for i, x in enumerate(d)], columns=['sym', 'date', 'open', 'close', 'marcap']))
    P.sym_market = pd.DataFrame([('A', x, 'KOSPI') for x in d] + [('B', x, 'KOSDAQ' if i < 30 else 'KOSPI') for i, x in enumerate(d)], columns=['sym', 'date', 'market'])
    k, q = P.get('board:KOSPI'), P.get('board:KOSDAQ')
    assert (k['A'] == 1).all() and list(k['B']) == [0.] * 30 + [1.] * 30 and ((k + q) == 1).all().all()      # 이전 상장도 주마다 따른다
    s = X.spec(E, 'KR', [], {'board': 'KOSDAQ', 'way': 'all-equal-1'}, '2019-01-01', '2021-12-31')
    assert s['bench'] == 'KOSDAQ' and dict(field='board:KOSDAQ', op='>=', value=1) in s['filters']
    r = Q.run(P, dict(start='2019-01-01', filters=[s['filters'][-1]], rank=dict(field='marcap'), rebalance=1, max_pos=2, max_w=.5, exit=dict(signals=[])))
    assert set(r['trades'].query("구분 == '매수'")['코드']) == {'B'}


def test_어느_시장을_열었는지_몰라도_앞_주가표를_내려놓는다(monkeypatch):
    """배포로 모듈이 새로 읽히면 기억이 지워진다 — 미국 주가표가 남은 채 한국을 열려다 라이브에서 늘 거절됐다(2026-12-26)."""
    import types
    log = []

    class F:
        def __call__(self, m):
            return m

        def clear(self):
            log.append('clear')
    monkeypatch.setattr(X, '_HELD', {'m': None})
    monkeypatch.setattr(X, 'rss_mb', lambda: 100)
    U = types.SimpleNamespace(_panel=F(), _lab=F())
    assert X._open(U, 'KR') == 'KR' and log == ['clear'] * 2 and X._HELD['m'] == 'KR'
    X._open(U, 'KR')
    assert log == ['clear'] * 2


def test_배포_뒤_연구실_파일을_다시_읽는다():
    import re
    s = open('dashboard.py', encoding='utf-8').read()
    f = s[s.index('def _fresh_lab'):s.index('_DC_ERR = None')]
    assert all(m in f for m in ('quant_engine', 'lab_start', 'ui_quant', 'ui_steps', 'ui_exhaustive'))
    assert len(re.findall(r'_fresh_lab\(\)\n\s+import ui_(?:quant|exhaustive)', s)) == 2


def test_두_사람의_계산이_섞이지_않는다():
    import threading
    import time
    log, said = [], []

    def job(n):
        with X.turn(said.append):
            for _ in range(4):
                with X._LOCK:                         # 안쪽 계산도 같은 자물쇠를 쓴다 — 스스로 막히지 않아야 한다
                    log.append(n)
                time.sleep(.01)
    ts = [threading.Thread(target=job, args=(n,)) for n in 'ab']
    [t.start() for t in ts]
    [t.join(5) for t in ts]
    assert ''.join(log) in ('aaaabbbb', 'bbbbaaaa') and len(said) == 1


def test_조건마다_하는_일을_숫자로만_정한다():
    f = dict(CAGR=5.4, MDD=-33.2)
    R = X.roles(f, [('PER', dict(CAGR=8.2, MDD=-42.4)), ('ROE', dict(CAGR=3.5, MDD=-41.9)), ('RSI', dict(CAGR=4.9, MDD=-34.3)), ('나쁨', dict(CAGR=9, MDD=-20)), ('없음', dict(CAGR=None, MDD=None))])
    assert [r[3] for r in R] == ['맞바꿈', '꼭 필요', '영향 작음', '도움 안 됨', '비교 불가']
    assert X.role(-.1, 7.2) == '꼭 필요'


def _curve(v, n0='2004-08-16'):
    import pandas as pd
    return pd.Series(v, pd.date_range(n0, periods=len(v), freq='W-MON'), dtype=float)


def test_한_번도_안_산_조합은_0퍼센트가_아니라_거래_없음이다(monkeypatch):
    import numpy as np
    import pandas as pd
    import types
    import ui_quant as UQ
    flat, up = _curve(np.ones(700)), _curve(np.linspace(1, 3, 700))
    buy = pd.DataFrame(dict(구분=['매수', '매도'], 날짜=[flat.index[20], flat.index[60]]))
    monkeypatch.setattr(X, '_open', lambda *a: None)
    for eq, t, none in ((flat, buy[:0], True), (up, buy[:1], False), (flat, buy, False)):
        monkeypatch.setattr(UQ, 'run_raw', lambda *a, _q=(eq, t): dict(equity=_q[0], trades=_q[1], bench=up))
        r = X.score(X._calc.__wrapped__('KR', '{}', 'x'), 2004)
        assert (r['CAGR'] is None) == none and r['BM_CAGR'] > 5


def test_자료가_없던_해의_지수_상승을_진_것으로_세지_않는다(monkeypatch):
    """한국 ROE 전략은 2016년까지 한 주도 못 샀다. 그 앞 12년의 지수 상승까지 진 것으로 세고 있었다(2026-12-26)."""
    import numpy as np
    import pandas as pd
    import ui_quant as UQ
    n = 1100
    bm = _curve(np.exp(np.linspace(0, 2, n)))
    eq = _curve(np.where(bm.index.year < 2016, 1.0, np.nan)).set_axis(bm.index)
    k = int((bm.index.year < 2016).sum())
    eq[k:] = np.exp((np.arange(k, n) - k + 1) * 2 / (n - 1))          # 산 뒤로는 지수와 똑같이 올랐다
    monkeypatch.setattr(X, '_open', lambda *a: None)
    monkeypatch.setattr(UQ, 'run_raw', lambda *a: dict(equity=eq, trades=pd.DataFrame(dict(구분=['매도'], 날짜=[bm.index[-1]])), bench=bm))
    q = X._calc.__wrapped__('KR', '{}', 'x')
    a, b = X.score(q, 2004), X.score(q, 2016)
    assert a['CAGR'] < a['BM_CAGR'] - 3 and abs(b['CAGR'] - b['BM_CAGR']) < .02


def test_고르지_않은_규칙은_하나도_적용되지_않는다():
    """2026-12-30 차니 "디폴트로 조건 단 하나도 두지 말고" — 방법만 고르면 순서·손절·상대강도·지수 조건·상한이 모두 없다."""
    get = lambda r, m='US', w='big20-mcap-13': X.spec(E, m, [], dict(r, way=w), '2014-03-01', '2026-12-07')
    for m in ('KR', 'US'):
        s = get({}, m)
        assert s['full'] and s['exit'] == dict(stop=0, trail=[], cooldown=0, signals=[]) and not s['exposure'].get('index') and s['max_w'] == 1.0 and s['entry'] == dict(init=1.0, pyramid=[])
        assert (s['max_pos'], s['weight'], s['rebalance']) == (20, 'mcap', 13) and s['rank'] == dict(field='marcap', desc=True)
        assert {f['field'] for f in s['filters']} == {'marcap'}                    # 종목 조건은 시가총액 하한뿐
        assert s == dict(E.spec_of(f"{'p3' if m == 'KR' else 'p4'}|0|{m}|base~~hold=big20,wt=mcap,every=13", E.base_spec(m, 'v19', start='2014-03-01', end='2026-12-07')), logic=s['logic'], pct_base=s['pct_base'])
        assert get({'index_ma': '10'}, m)['exposure']['index'] == E.base_spec(m, 'v19')['exposure']['index'] and get({'index_ma': '10'}, m)['exposure']['ma'] == 10
    assert get({'rs_exit': '70'})['exit']['signals'] and get({'trail': '20'})['exit']['trail'] == [[0, 20.0]] and get({'max_w': '0.1'})['max_w'] == .1
    assert get({}, w='all-equal-1')['max_pos'] > 5000 and get({}, w='small10-score-52')['rank'] == dict(field='marcap', desc=False)


def test_고르는_순서를_바꾼다():
    get = lambda r: X.spec(E, 'US', [], dict(r, way='big20-equal-4'), '2014-03-01', '2026-12-07')
    assert list(X.ORDER) == list(U.AXV['order'])
    assert get({'order': 'PER 낮은'})['rank'] == dict(field='per', desc=False) and get({'order': 'RS'})['exit']['signals'] == []


def test_시총_순서가_실제_매수에_쓰인다():
    import pandas as pd
    import quant_engine as Q
    d = pd.date_range('2020-01-06', periods=8, freq='7D')
    P = Q.Panel(pd.DataFrame([(s, x, 10., 10., m) for s, m in (('A', 1e10), ('B', 3e10), ('C', 2e10)) for x in d], columns=['sym', 'date', 'open', 'close', 'marcap']))
    for v, want in (('시총 큰', 'B'), ('시총 작은', 'A')):
        s = dict(start='2020-01-01', filters=[dict(field='marcap', op='>=', value=1)], rebalance=1, max_pos=1, max_w=1.0, exit=dict(signals=[]))
        X._ord(s, v)
        q = Q.run(P, s)['trades']
        assert set(q.loc[q['구분'] == '매수'].iloc[:, :].astype(str).agg(' '.join, axis=1).str.contains(want)) == {True}


def test_배포로_다시_읽을_때_옛_주가표를_내려놓는다():
    """함수 코드가 바뀌면 옛 함수의 저장분은 새 clear() 로 지워지지 않는다 — 다시 읽는 순간 옛 이름으로 지운다(2026-12-27)."""
    import importlib
    import ui_quant as UQ
    hit, keep = [], UQ._lab
    UQ._lab = type('F', (), {'clear': lambda self: hit.append(1)})()
    importlib.reload(UQ)
    assert hit == [1] and hasattr(UQ._lab, 'clear') and UQ._lab is not keep


def test_배당_넣은_주가표는_배당_넣은_지수와_견준다(monkeypatch):
    import ui_quant as UQ
    seen = []
    monkeypatch.setattr(UQ, '_index', lambda n: seen.append(n))
    monkeypatch.setattr(UQ.Q, 'run', lambda P, s, **k: {})
    for tr, b, want in ((True, None, 'KOSPITR'), (True, 'KOSDAQ', 'KOSDAQTR'), (False, None, 'KOSPI')):
        P = type('P', (), {'tr': tr, 'sym_market': None})()
        seen.clear()
        UQ.run_raw('KR', dict(filters=[], exposure={}, **({'bench': b} if b else {})), P)
        assert seen == [want]


def test_백분율_순위는_저장된_전략과_바로_계산이_같은_모수를_쓴다():
    """2026-12-28: 화면 설명은 시장 전체 순위인데 다른 조건을 통과한 종목 안에서 순위를 매기고 있었다."""
    b = E.base_spec('US', 'v19', start='2014-03-01', end='2026-12-07')
    assert E.spec_of('p4|2a|US|per:2+debt:3', b)['pct_base'] == [0] and 'pct_base' not in E.spec_of('p4|1b|US|per:2', b)
    assert X.spec(E, 'US', [X.alts(E, 'per', (2, 2), 'p4'), X.alts(E, 'debt', (3, 3), 'p4')], W, '2014-03-01', '2026-12-07')['pct_base'] == [0]


def test_보유_이력을_남겨도_계산_결과는_같다():
    import inspect
    import quant_engine as Q
    s = inspect.getsource(Q.run)
    assert "hold_log = [] if S.get('log_held') else None" in s and s.count('hold_log = ') == 1 and s.count('hold_log.append') == 1 and "log_held=True" in inspect.getsource(X)
