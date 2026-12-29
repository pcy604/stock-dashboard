"""연구실 첫 화면 = 결론 → 비교표 → 그래프 → 목록. 작업 기록(데이터 지문·회차)은 맨 아래 접는 상자(2026-12-25)."""
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

import ui_exhaustive as U

SRC = (Path(__file__).resolve().parents[1] / 'ui_exhaustive.py').read_text(encoding='utf-8')
RENDER = SRC[SRC.index('\ndef render('):]


def test_결론_그래프_목록_자세히_순서로_보인다():
    assert RENDER.index('_headline(') < RENDER.index('_charts(DP') < RENDER.index('_tops(DP') < RENDER.index('자세히 보기') < RENDER.index('_limits(D')
    assert 'st.expander' not in RENDER.split('_tops(DP')[1], '목록 아래에 접는 상자가 다시 쌓였다(2026-12-25 차니 "보기 안 좋아")'
    assert '_conditions_banner' not in RENDER and '출발 규칙' not in open(U.__file__, encoding='utf-8').read().split('def _factor_view')[1]


def test_합본에_지수가_비어도_시장별_파일에서_채운다(monkeypatch, tmp_path):
    p = tmp_path / 's.json'
    p.write_text('{"검증": {"기준선": {"KR": {"BM_CAGR": 8.7}}}}', encoding='utf-8')
    monkeypatch.setattr(U, '_shard_sum', lambda m: str(p))
    monkeypatch.setattr(U, '_index_mdd', lambda *a: -50.0)
    D = {'summary': {'검증': {'기준선': {'KR': {'CAGR': 10.0, 'MDD': -40.0, 'BM_CAGR': None}}}}}
    b = U._baseline(D, 'KR')
    assert b['BM_CAGR'] == 8.7 and b['BM_MDD'] == -50.0
    D['summary']['기간'] = [2022, 2026]                 # 기간을 고르면 전체 기간 값을 섞지 않는다
    assert U._baseline(D, 'KR')['BM_CAGR'] is None


def test_우수_전략은_수익과_낙폭_둘_다_지수보다_나은_것(monkeypatch):
    monkeypatch.setattr(U, '_baseline', lambda D, m: {'BM_CAGR': 8.0, 'BM_MDD': -40.0})
    T = pd.DataFrame({'market': 'KR', 'stage': 1, '매도': 50, 'CAGR': [9.0, 9.0, 7.0, np.nan], 'MDD': [-30.0, -50.0, -10.0, -5.0]})
    x = U._market_facts({'tried': T}, ['KR'], 30)[0]
    assert (x['n'], x['over'], x['win']) == (3, 2, 1)
    monkeypatch.setattr(U, '_baseline', lambda D, m: {})
    assert U._market_facts({'tried': T}, ['KR'], 30)[0]['win'] is None      # 비교값이 없으면 0 이 아니라 확인 불가


def test_늦게_시작한_전략은_자기_기간의_지수와_견준다(monkeypatch):
    """한국 ROE 전략(2016년부터)을 2004년부터의 지수와 견주면 자료가 없던 12년을 진 것으로 센다(2026-12-26)."""
    monkeypatch.setattr(U, '_baseline', lambda D, m: {'BM_CAGR': 8.0, 'BM_MDD': -40.0})
    T = pd.DataFrame({'market': 'KR', 'stage': 1, '매도': 50, 'CAGR': [8.5, 8.5], 'MDD': [-30.0, -30.0], 'BM_CAGR': [np.nan, 9.0], 'BM_MDD': [np.nan, -45.0]})
    assert U._market_facts({'tried': T}, ['KR'], 30)[0]['win'] == 1


def test_운용_규칙에_코드_이름이_보이지_않는다():
    t = U._rule_txt('p3|2a|KR|rsi:14:7+per:2~~hold=big20,wt=score,every=13')
    assert t == '시총 큰 순 20종목 · 시가총액 × 모멘텀 점수 · 13주마다 교체' and '기본' not in t       # 적용하지 않은 규칙(손절·상대강도·지수 조건)은 적지 않는다
    assert U._rule_txt('p3|0|KR|base~~hold=all,wt=equal,every=1') == '조건에 맞는 종목 전부 · 같은 금액 · 매주 교체'


def _uids(*u):
    return pd.DataFrame({'uid': list(u), 'market': 'KR', 'facs': [U._uid_facs(x) for x in u]})


def test_팩터_신호_운용_규칙을_한꺼번에_묶는다(monkeypatch):
    monkeypatch.setattr(U, '_ax_base', lambda m: {**U.AX0, 'max_pos': '10', 'trail': '20'})
    v = _uids('p3|2a|KR|rsi:14:7+vol:26:0', 'p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=3,trail=30',
              'p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10', 'p3|2a|KR|per:3+vol:26:0')
    m = lambda *a, **k: list(U._match(v, *a, **k))
    assert m({'rsi:14': None}, [], {}) == [True, True, True, False]
    assert m({'rsi:14': (6, 7), 'vol:26': (0, 0)}, ['20주선 위'], {}) == [False, True, True, False]
    assert m({'vol:26': None}, [], {'max_pos': ['10']}) == [True, False, True, True], '규칙을 안 바꾼 전략은 기본값(10종목)이다'
    assert m({'rsi:14': None}, ['20주선 위'], {'max_pos': ['10'], 'trail': ['20']}) == [False, False, True, False]
    assert m({'per': None}, [], {'max_pos': ['3']}, 'OR') == [False, True, False, True]
    assert m({'per': None}, [], {'max_pos': []}) == [False, False, False, True], '값을 안 고른 규칙은 조건이 아니다'


def test_고르지_않은_규칙은_모두_안_씀이다():
    """2026-12-30 차니 "디폴트로 조건 단 하나도 두지 말고"."""
    import ui_steps as X
    assert all(U._ax_label(k, v) in ('안 씀', '제한 없음', '바로 가능', '전체', '100%', '안 함(한 번에 매수)') for k, v in U.AX0.items()), U.AX0
    assert set(X.VALUES) - {'order', 'max_pos'} == set(U.AX0) and not [k for k in X.VALUES if k in ('weight', 'rebalance')]
    r = U._rule_values(_uids('p3|3|KR|rsi:14:7~20주선 위~hold=all,wt=equal,every=1', 'p3|1b|KR|rsi:14:7~~hold=all,wt=equal,every=1'))['KR']
    assert r == {'sig': ['20주선 위'], 'ax': {}}


def test_방법을_고르기_전에는_성적을_읽지_않는다(monkeypatch):
    """담을 종목·비중·교체 주기 셋을 모두 골라야 한다 — 미리 골라 둔 방법이 없다."""
    EX = U._ex_mod()
    assert list(U.HOLD) == list(EX.HOLD) and tuple(U.WT) == EX.WT and tuple(map(int, U.EVERY)) == EX.EVERY
    S = {}
    monkeypatch.setattr(U.st, 'session_state', S)
    for k, v in (('exh_way_hold', 'big20'), ('exh_way_wt', 'mcap')):
        S[k] = v
        assert U._way() == '' and not U._fetch('KR') and not U._has_real('KR')
    S['exh_way_every'] = '13'
    assert U._way() == 'big20-mcap-13' and EX.way_of('p3|1b|KR|per:2~~hold=big20,wt=mcap,every=13') == U._way_dict()


def test_새_결과가_있는_시장에_옛_결과가_섞이지_않는다():
    D = U._load.__wrapped__(())
    for m, r in D['real'].items():
        t = D['tried'][D['tried']['market'] == m]
        assert len(t) + sum(r['thin'].values()) == r['cells'] and t['uid'].is_unique         # 매도 30건 미만인 3팩터 이상은 개수만 센다
        assert m not in D['old_plan'] and not (len(D['cand']) and (D['cand']['market'] == m).any())
        v = D['summary']['검증']
        assert not any(k.startswith(m) for k in v['단계']) and not any(f['market'] == m for f in v['결선'])


def test_구간별_경향은_팩터_하나_둘만_쓴_칸으로_그린다():
    """다른 팩터·신호·운용 규칙이 섞인 칸이 끼면 '이 팩터의 경향' 이 아니다."""
    T = pd.DataFrame([dict(uid=u, market='KR', tag=u.split('|')[1], CAGR=c, MDD=-10., 매도=n) for u, c, n in [
        ('p3|1b|KR|per:0', 1., 40), ('p3|1b|KR|per:3', 2., 5), ('p3|1b|KR|pbr:0', 9., 40), ('p3|1c|KR|per:pct<=0.1', 9., 40),
        ('p3|2a|KR|per:0+rsi:14:7', 3., 40), ('p3|2a|KR|per:1+pbr:7', 9., 40), ('p3|2b|KR|per:0+rsi:14:7+pbr:1', 9., 40),
        ('p3|1b|KR|per:4', float('nan'), 40)]])
    a = U._grid(T, ['per'], 'KR')
    assert list(a['i']) == [0, 3] and list(a['CAGR']) == [1., 2.] and list(a['매도']) == [40, 5]
    b = U._grid(T, ['rsi:14', 'per'], 'KR')
    assert b[['i', 'j', 'CAGR']].values.tolist() == [[7, 0, 3.]]          # i = 첫 팩터, j = 둘째 팩터
    assert not len(U._grid(T, ['per'], 'US'))


def test_기간을_고르면_열_이름에_그_기간이_적힌다():
    assert U._period_name((2018, 2022)) == '2018~2022년' and U._period_name((2020, 2020)) == '2020년'


def test_기간_게이지는_양_끝이면_전체이고_시장을_바꿔도_고른_해를_잇는다():
    from streamlit.testing.v1 import AppTest

    def page():
        import streamlit as st
        import ui_exhaustive as U
        m = st.radio('m', ['KR', 'US'])
        st.text(str(U._period_pick({'KR': list(range(2004, 2027)), 'US': list(range(2014, 2027))}, [m])))
    at = AppTest.from_function(page, default_timeout=60).run()
    assert at.text[0].value == '(None, None)'
    at.slider[0].set_range(2010, 2020).run()
    assert at.text[0].value == '(2010, 2020)'
    at.radio[0].set_value('US').run()
    assert at.text[0].value == '(2014, 2020)' and at.slider[0].min == 2014
    at.slider[0].set_range(2014, 2026).run()
    assert at.text[0].value == '(None, None)' and not at.exception


def test_구간_축은_경계값을_한_번씩만_적는다():
    a = U._edge_axis('per', 'p4')
    t = [x for x in a['ticktext'] if x]
    assert t[0] == '적자' and t[1:] == [str(x) for x in range(10, 101, 10)]    # 5 단위 경계는 눈금만
    assert len(a['tickvals']) == 22 and a['tickvals'][:2] == [0, .5]           # 적자 칸 가운데 · 0 은 다음 칸 왼쪽 끝
    r = U._edge_axis('rsi:14', 'p4')
    assert r['ticktext'] == [str(x) for x in range(0, 101, 10)] and r['tickvals'][0] == -.5
    assert U._edge_axis('debt', 'p4')['ticktext'][1] == '10' and U._edge_axis('roe', 'p4')['tickvals'][0] == .5   # 0 미만 칸은 왼쪽이 열려 있다


def test_산점도에서_색칠한_전략_수가_맨_위_결론과_같다():
    """그림 위 숫자와 머리글 숫자는 같은 정의(지수보다 수익률이 높고 낙폭이 얕음)여야 한다."""
    import inspect
    c, h = inspect.getsource(U._charts), inspect.getsource(U._market_facts)
    assert "x, y = _bm(s, D, m)" in c and "(s['CAGR'] > x) & (s['MDD'] > y)" in c and "x, y = _bm(v, D, m)" in h and "(v['CAGR'] > x) & (v['MDD'] > y)" in h
    assert 'exh_scatter_{m}' in c and '그림 왼쪽 밖' in c          # 시장별 한 장 · 잘린 점은 몇 개인지 적는다


def test_접속자들이_표_하나를_나눠_쓴다(monkeypatch):
    """2026-12-26 메모리 초과 — 사람마다 사본을 뜨거나 옛 장부까지 읽으면 넷이 함께 열 때 1.8GB 까지 튄다."""
    import inspect
    src = inspect.getsource(U)
    assert '@st.cache_resource' in src[:src.index('def _load(')][-90:]
    if all(U._has_real(m) for m in U.MK):
        monkeypatch.setattr(U, '_readl', lambda p: (_ for _ in ()).throw(AssertionError('옛 장부를 읽었다')))
    D = U._load.__wrapped__(())
    monkeypatch.setattr(U, '_load', lambda k: D)
    a = U._shared()
    a['tried']['새 열'] = 1
    a['덧붙임'] = 1
    assert '새 열' not in D['tried'] and '덧붙임' not in D


def test_점과_표를_누르면_매매_내역이_열린다():
    import inspect
    assert '_deals(uid, m' in inspect.getsource(U._picked) and '_deals(_u, _m' in inspect.getsource(U._tops)


def test_나눠_둔_조각을_빠짐없이_읽는다(monkeypatch, tmp_path):
    """2026-12-26 — 팩터 4개부터는 파일을 나눴다. 조각 하나가 화면에서 빠지면 그 개수의 조합이 '이력 없음' 이 된다. 보관한 옛 결과(꼴이 같다)를 고른 방법의 자리에 놓고 본다."""
    import glob
    import json
    import pyarrow.parquet as pq
    os.makedirs(tmp_path / 'all-equal-1')
    for m in ('KR', 'US'):
        os.symlink(os.path.join(U.ROOT, 'results', 'lab_real'), tmp_path / 'all-equal-1' / m)
    monkeypatch.setattr(U, 'WAYS', str(tmp_path))
    monkeypatch.setattr(U, '_way', lambda: 'all-equal-1')
    for m in ('KR', 'US'):
        fs = [f for f in glob.glob(os.path.join(U._rdir(m), m + '*.parquet'))]
        assert sorted(fs) == sorted(U._real_files(m)) and max(map(os.path.getsize, fs)) < 95e6
        meta = json.load(open(os.path.join(U._rdir(m), m + '.json'), encoding='utf-8'))
        assert sum(pq.read_metadata(f).num_rows for f in fs) + sum(meta['thin'].values()) == meta['cells']
        y = U._years(U._ykey(), 2024, 2025)[m]
        assert y['uid'].is_unique and len(y['uid']) == len(y['A']['r'])


def test_목록은_조건을_종류별로_나누고_개수를_적는다():
    """2026-12-29 차니 — 조건을 한 줄로 늘어놓으면 몇 개인지, 어떤 종류인지 안 보인다."""
    c = U._split_cols('p3|3|KR|rsi:14:7+per:2+roe:2~20주선 위+흑자전환')
    assert list(c) == list(U._SPLIT_W) and c['조건'] == 5
    assert c['밸류에이션'].startswith('PER') and c['펀더멘털'].startswith('ROE') and c['시장 지표'].startswith('RSI') and c['신호'] == '흑자 전환 + 20주선 위'
    a = U._split_cols('p3|3|KR|rsi:14:7~20주선 위~hold=small10,wt=equal,every=4')
    assert a['매수 규칙'] == '시총 작은 순 10종목 · 같은 금액 · 4주마다 교체' and a['매도 규칙'] == '-' and a['밸류에이션'] == '-' and a['규칙'] == 3


def test_자산_그래프는_고른_기간의_바로_앞_주를_100으로_맞춘다():
    d = pd.date_range('2019-12-02', '2022-12-26', freq='W-MON')
    eq = pd.Series([1.01 ** i for i in range(len(d))], index=d)
    f = U._curve(eq, eq * 3, 'KR', (2021, 2021))
    k = [x for x in d if x.year == 2021]
    assert f.layout.yaxis.type == 'log' and [t.name.split()[0] for t in f.data] == ['지수', '이']
    for t in f.data:
        assert pd.Timestamp(t.x[0]) == d[d.year < 2021][-1] and pd.Timestamp(t.x[-1]) == k[-1] and abs(t.y[0] - 100) < 1e-9
        assert abs(t.y[-1] - 100 * 1.01 ** len(k)) < 1e-6
    assert U._curve(eq, None, 'US').data[0].x[0] == d[0] and U._curve(None, None, 'KR') is None


def test_점_위의_더블클릭과_폰의_탭이_고른_점을_취소하지_않는다():
    import inspect
    assert '_DOT_JS' in inspect.getsource(U._charts) and 'st-key-exh_scatter_' in U._DOT_JS
    assert 'mousedown' in U._DOT_JS and 'touchstart' in U._DOT_JS and 'customdata' in U._DOT_JS      # 빈 곳의 더블클릭은 막지 않는다


def test_점_상세에는_코드가_보이지_않고_지수와_나란히_적는다():
    """2026-12-29 차니 — 'max_pos=3, trail=0' 과 빈 카드 9개가 코딩처럼 보였다."""
    import inspect
    u = 'p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=3,max_w=0.5,rebalance=1,trail=0'
    r = dict(CAGR=17.33, MDD=-67.55, Sharpe=.76, 매도=302, 승률=48.3, 장세_상승=-10.7, 장세_횡보=9.29, 장세_하락=float('nan'))
    h = U._detail_html(r, 'KR', 10.52, -52.93, U._cond_groups(u), U._rule_parts(u))
    assert 'max_pos' not in h and 'trail' not in h and '3종목' in h and '13주 수익률 플러스' in h
    assert '지수보다 6.8%p 높음' in h and '지수보다 14.6%p 깊음' in h and '지수보다 10.7%p 낮음' in h
    assert '하락장' not in h and 'nan' not in h and 'nan' not in U._detail_html(r, 'KR', float('nan'), float('nan'), {}, [])
    s = inspect.getsource(U._picked)
    assert 'st.code' not in s and '.metric(' not in s


def test_날짜_게이지는_그_주의_보유_종목과_현금을_합쳐_100이_되게_보인다():
    w = pd.Timestamp('2023-04-17')
    H = pd.DataFrame({'주': [w, w, w - pd.Timedelta(days=7)], '종목': ['가', '나', '다'], '코드': ['1', '2', '3'], '비중': [20., 45.5, 90.], '수익률': [5., -3., 1.], '산 주': [w, w, w]})
    h = U._held_at(H, w)
    assert list(h['종목']) == ['나', '가', '현금'] and abs(h['비중(%)'].sum() - 100) < .2
    e = U._held_at(H, pd.Timestamp('2024-01-01'))
    assert list(e['종목']) == ['현금'] and e['비중(%)'][0] == 100 and list(U._held_at(None, w)['종목']) == ['현금']


def test_날짜_게이지와_달력은_같은_주를_가리킨다():
    from streamlit.testing.v1 import AppTest

    def page():
        import pandas as pd
        import ui_exhaustive as U
        d = pd.date_range('2022-12-26', '2023-12-25', freq='W-MON')
        eq = pd.Series([1 + i / 50 for i in range(len(d))], index=d)
        H = pd.DataFrame({'주': d[20:30], '종목': '가', '코드': '1', '비중': 60., '수익률': 1., '산 주': d[20]})
        U._time_view(eq, eq, H, 'KR', (None, None), 'u', 'k')
    at = AppTest.from_function(page, default_timeout=60).run()
    assert not at.exception and '2023-12-25 주의 구성' in ' '.join(x.value for x in at.markdown)
    import datetime
    at.date_input[0].set_value(datetime.date(2023, 7, 8)).run()          # 토요일 → 그 주 월요일
    assert not at.exception and str(at.select_slider[0].value) == '2023-07-03' and '2023-07-03 주의 구성' in ' '.join(x.value for x in at.markdown)
    at.select_slider[0].set_value(datetime.date(2023, 5, 22)).run()
    assert at.date_input[0].value == datetime.date(2023, 5, 22) and '2023-05-22 주의 구성' in ' '.join(x.value for x in at.markdown)


def test_공개_화면에_파일_이름과_내부_이름과_옛_구간_설명이_없다():
    import ast
    t = ast.parse(open(U.__file__, encoding='utf-8').read())
    doc = {id(n.value) for n in ast.walk(t) if isinstance(n, ast.Expr)}
    txt = [n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc]
    assert not [x for x in txt if '5×5' in x or '같은 결과(개)' in x or ('차니' in x and '*' not in x)]
    assert '.py' not in U.SRC_PUB and U._nbins()[0].isdigit()


def test_표의_칸_폭은_내용에_맞춰_좁고_긴_글은_상한에서_멈춘다():
    d = pd.DataFrame({'시장': ['KR'], '조건': [4], '밸류에이션': ['-'], '매수 규칙': ['가' * 200], 'CAGR(%)': [25.7]})
    w = {c: U._colw(d, c) for c in d}
    assert w['시장'] < 60 and w['조건'] < 60 and w['밸류에이션'] < 100 and w['CAGR(%)'] < 90 and w['매수 규칙'] == U._SPLIT_W['매수 규칙']


def test_팩터_개수는_신호와_규칙을_빼고_센다():
    import inspect
    v = pd.DataFrame({'facs': [U._uid_facs(x) for x in ('p3|0|KR|base', 'p3|1b|KR|pbr:1', 'p3|3|KR|pbr:1~52주신고가', 'p3|2a|KR|pbr:1+ma_x:10-40:3', 'p3|2f|KR|dist_hi:52:9+ma_gap:20:8+pbr:1+psr:0+roe:1+rsi:14:6')] + [None]})
    assert U._n_facs(v).tolist() == [0, 1, 1, 2, 6, 0]
    s = inspect.getsource(U._charts)
    assert "key='exh_nf'" in s and s.index("key='exh_nf'") < s.index('front = _pareto_mk(pick)')      # 최상위와 목록도 고른 개수 안에서


def test_전체_해제를_누르면_체크_표시까지_풀린다():
    from streamlit.testing.v1 import AppTest

    def app():
        import streamlit as st
        import ui_exhaustive as U
        for k in ('exh_v|f|per', 'exh_v|s|52주신고가'):
            st.checkbox(k, key=k)
        st.button('전체 해제', key='exh_clear', on_click=U._clear)
    at = AppTest.from_function(app).run()
    for c in at.checkbox:
        c.check()
    at.session_state['exh_band|per'] = ('0', '5')
    at.run()
    assert all(c.value for c in at.checkbox)
    at.button[0].click().run()
    assert not any(c.value for c in at.checkbox) and 'exh_band|per' not in at.session_state and not at.exception
    assert "key='exh_clear', type='tertiary', on_click=_clear" in SRC


def test_QoQ_신호는_적힌_기간에만_켜지고_주가가_없는_주는_비운다(tmp_path):
    import quant_engine as Q
    d = pd.date_range('2024-01-01', periods=6, freq='7D')
    df = pd.DataFrame([dict(date=t, sym=s, open=10., high=10., low=10., close=10., volume=1., marcap=1e12) for s in ('000001', '000002') for i, t in enumerate(d) if not (s == '000002' and i == 3)])
    p = tmp_path / 'q.parquet'
    pd.DataFrame(dict(sym=['000001', '000002', '999999'], k=['op_turn_q', 'op_turn_q', 'acc_q'], a=d[[1, 2, 0]], b=d[[2, 4, 5]])).to_parquet(p)
    P = Q.Panel(df).attach_flags(p)
    v = P.get('op_turn_q')
    assert v['000001'].tolist() == [0, 1, 1, 0, 0, 0]
    assert v['000002'].fillna(-1).tolist() == [0, 0, 1, -1, 1, 0]
    assert P.get('acc_q').isna().all().all()                      # 이 표에 없는 신호는 빈칸 = 조건 거짓


def test_QoQ_신호_둘이_화면과_계산기에_모두_있다():
    E = U._ex_mod()
    f = {d[0]: d[1] for d in E.DIGITAL}
    assert f['흑자전환QoQ'] == 'op_turn_q' and f['이익가속QoQ'] == 'acc_q' and set(f) == set(U.SIG)
    for m in ('KR', 'US'):
        x = pd.read_parquet(f'data/research/qoq_{m}.parquet')
        assert set(x['k']) == {'op_turn_q', 'acc_q'} and (x['b'] >= x['a']).all() and x['sym'].nunique() > 1000
