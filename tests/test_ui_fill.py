"""빈자리마다 채우기 결과(ui_fill) — 작은 가짜 성적으로 세는 법과 이름을 확인한다."""
import json

import numpy as np
import pytest

import ui_fill as F

META = dict(it=[['C', 0, 0], ['C', 1, 0], ['S', 0, 3], ['R', 11, 2], ['M', 1008, 0], ['C', 2, 0], ['R', 7, 1]],
            R=[['per', '3', '5~10'], ['dy', '6', '5% 이상'], ['rs', '1', '0~10']], st=[['금리 아래', '금리 위']], nS=1,
            w8=[[0, 3, 7, 3], [0, 3, 9, 5]], w90=[[0, 3, 7, 3], [1, 1, 9, 5]], ix={'0': [10., -50., 9., 8., '2004-08-02']}, end='2026-12-07')


@pytest.fixture
def lab(tmp_path, monkeypatch):
    d = tmp_path / f'KR_b0_{F.ver('KR')}'
    d.mkdir()
    json.dump(META, open(d / 'meta.json', 'w'))
    two = dict(p=[[0, -1, 0], [0, 1, 0], [1, 2, 1]], c=[[0, 0], [150, 100], [F.BAD, 300]], d=[[0, 0], [400, 503], [0, 200]], c5=[[0, 0], [100, 50], [0, 200]], c3=[[0, 0], [100, 50], [0, 200]], n=[[0, 0], [99, 99], [3, 99]], s=[0, 0, 0], u=[[0, 0], [15, 0], [0, 15]])
    one = dict(p=[0], c=[[120, 90]], d=[[300, 600]], c5=[[95, 10]], c3=[[70, 10]], n=[[50, 50]], s=[0], u=[[7, 0]])
    for k, v in two.items():
        np.save(d / f'{k}.npy', np.array(v))
    for k, v in one.items():
        np.save(d / f'one_{k}.npy', np.array(v))
    monkeypatch.setattr(F, 'STORE', str(tmp_path))
    F._load.clear()
    yield F.load('KR', 'b0')
    F._load.clear()


def go(*a, **k):
    q = dict(conds=(), logic='AND', orders=(), counts=(), sells=(), nf=0, rec=(), xr=None)
    q.update(k)
    return F.collect.__wrapped__('KR', 'b0', *q.values())


def test_기준_미달은_세지_않고_지수보다_나은_것만_따로_센다(lab):
    x = go()
    assert (x['n'], x['win']) == (5, 3)                       # 한 개짜리 2 + 두 개짜리 3(미달 1 제외)
    assert x['by'] == {1: [2, 1], 2: [3, 2]}


def test_52주_보유만_골라도_성적이_나온다(lab):
    x = go(sells=((9, 5),))
    assert (x['n'], x['win']) == (3, 1) and x['pts'] and x['ret'][0][0] == 30.


def test_조건과_최근_성적으로_거른다(lab):
    assert go(conds=((1,),))['n'] == 3
    assert go(conds=((0,), (1,)))['n'] == 2
    assert go(conds=((0,), (1,)), logic='OR')['n'] == 5
    assert go(rec=('c3',))['n'] == 2                          # 지수보다 최근 3년이 나은 것
    assert go(nf=2)['n'] == 3


def test_이름(lab):
    assert lab['text'] == ['PER 5~10배', '배당수익률 5% 이상', '금리 하회 시 전량 현금화', '상승 시 추가 매수(+10·20%)', '5~10월 현금 보유', '', '']
    assert F.name(lab, 2, 2) == '배당수익률 5% 이상 또는 금리 하회 시 전량 현금화'


def test_받지_못하면_지어내지_않는다(tmp_path, monkeypatch):
    monkeypatch.setattr(F, 'STORE', str(tmp_path))
    monkeypatch.setattr(F, 'URL', 'file:///nope/{}_{}.zip')
    assert F.fetch('US', 'b9') is None and not [p for p in tmp_path.iterdir()]


def test_세_개_조합_파일은_사이트_번호표와_짝이_맞는다():
    for m, n, top in (('KR', 1605, 381), ('US', 1538, 620)):     # 매주 다시 재므로 최고 성적은 기준값 근처인지만 본다(측정 시작 주 전에는 사지 않는 기준)
        t = np.load(F.TOP3.format(m))
        assert t['c'].shape == (n, 90) and len(t['P']) == n and abs(t['c'].max() - top) < 60 and len(json.loads(str(t['it']))) > 1000


def test_조건_네_개_조합도_이름과_매도_규칙까지_나온다(lab, tmp_path, monkeypatch):
    f = tmp_path / 't_KR.npz'
    k = dict(c=[[200, 100]] * 2, d=[[100, 100]] * 2, c5=[[1, 1]] * 2, c3=[[1, 1]] * 2, n=[[40, 40]] * 2, s=[0, 0], u=[[15, 0]] * 2)
    np.savez(f, P=np.array([[0, 2, 0, 4, -1], [0, 1, 1, 2, 4]]), it=np.array(json.dumps(META['it'])), **{x: np.array(v) for x, v in k.items()})
    monkeypatch.setattr(F, 'TOP3', str(tmp_path / 't_{}.npz'))
    (tmp_path / f"KR_b0_{F.ver('KR')}").rename(tmp_path / f"KR_all_{F.ver('KR')}")
    F._load.clear()
    L = F.load('KR', 'all')
    assert [(x['k'], len(x['P'])) for x in L['src'][2:]] == [(3, 1), (4, 1)]
    assert F.name(L, 4, 0) == '(PER 5~10배 또는 배당수익률 5% 이상) + 금리 하회 시 전량 현금화 + 5~10월 현금 보유'
    assert F._line(L, 'KR', (20., -10., 4, 0, 0, True))['조건 수'] == 4


def test_성적으로_거르고_1위를_뽑는다(lab):
    assert go(lim=(12., None, 0))['n'] == 3 and go(lim=(None, -45, 0))['n'] == 3 and go(lim=(None, None, 60))['n'] == 3
    x = go()
    assert [a[:2] for a in x['all']] == [(30., -20.), (15., -40.)]      # 네 가지가 모두 지수보다 나은 것만, 수익÷낙폭 순
    assert x['ret'][0][0] == 30. and x['mdd'][0][1] == -20.


def test_팩터마다_평균을_가장_크게_웃돈_구간을_고른다():
    import ui_factor as P
    r = lambda f, b, *x, ok=True, n=50, y=9: dict(f=f, b=b, x=list(x), ok=ok, n=n, w=[[1.] * y + [None]] * 4)
    R = [r('per', '0~5', 1, 2, 3, None), r('per', '5~10', 2, 1, 4, 9), r('dy', '5% 이상', 3, 3, -1, 1, ok=False), r('pbr', '0~0.5', 9, 9, 9, 9, n=2), r('psr', '0~1', 9, 9, 9, 9, y=7), r('rs', '0~10', 9, 9, 9, 9)]
    g = lambda *a: [(x['f'], x['b']) for x in P.pick(R, *a, F.NM)[0]]
    assert g(1, False) == [('dy', '5% 이상'), ('per', '0~5')]                    # 팩터마다 하나, 5종목 미만·8년 미만·RS 는 빠진다
    assert g(1, True) == [('per', '0~5')] and g(3, True) == [('per', '5~10')]
    assert P.pick(R[2:3], 1, True, F.NM) == ([R[2]], False)                     # 통과한 구간이 없으면 모든 구간으로 넓히고 그렇다고 알린다
    assert P.wins([1, -1, None, .01]) == [2, 3]


def test_팩터_표_숫자는_자료와_맞는다():
    import types
    import ui_factor as P
    d = F._rel(0.)
    U = types.SimpleNamespace(_mn=lambda m: m, COL={'KR': '#1', 'US': '#2'}, NEG={'KR': '#3', 'US': '#4'})
    for h in P.HOLD:
        for m in P.payload(U, F, d, ['KR', 'US'], h, True, [], None, [])['m']:
            k = P.HOLD.index(h)
            assert m['list'] and all(len(b['w']) == len(m['years']) and len(b['g']) == len(m['groups']) for v in m['bins'].values() for b in v)
            for f, j in m['list']:
                b = m['bins'][f][j]
                assert b['x'][k] > 0 and abs(b['a'][k] - b['s'] - b['x'][k]) < .03          # 수익률 − 같은 기간 평균 = 평균 대비


def test_세_개_조합_파일이_바뀌면_바로_다시_읽는다(lab, monkeypatch):
    """새 결과를 배포했는데 화면이 최대 1시간 동안 옛 값을 보인 일(2027-01-01)."""
    a = F.load('KR', 'b0')
    assert F.load('KR', 'b0') is a
    monkeypatch.setattr(F, '_top', lambda m: 123.)
    assert F.load('KR', 'b0') is not a


def test_두_시장의_마지막_주가_다르면_나눠_적는다():
    L = lambda e: {'meta': {'end': e}}
    assert F._asof({'KR': L('2026-12-21'), 'US': L('2026-12-14')}) == '한국 2026-12-21 · 미국 2026-12-14'
    assert F._asof({'KR': L('2026-12-21'), 'US': L('2026-12-21')}) == '2026-12-21'


def test_표만_보고_사고파는_규칙을_알_수_있다(lab):
    x = F._line(lab, 'KR', (30., -20., 2, 2, 1, True), **{'선택 기간(%)': 1., '기간 지수(%)': 1.})
    assert set(x) == {c for v in F.HEAD.values() for c in v}              # 모든 열이 묶음 머리행 아래에 있다
    assert (x['종목 수'], x['비중(%)'], x['비중 조정'], x['매도 규칙'], x['판정 기준'], x['매도 시점']) == (20, 5., '없음', '52주 보유', '매수 후 52주', '다음 주 시가')
    y = F._line(lab, 'KR', (12., -30., 1, 0, 0, True))
    assert (y['판정 기준'], y['매도 시점']) == ('최고 주봉 종가', '주중 도달 즉시')


def test_팩터를_둘_고르면_빠짐없이_하나씩_나온다():
    import types
    import ui_factor as P
    d = F._rel(0.)
    U = types.SimpleNamespace(_mn=lambda m: m, COL={'KR': '#1', 'US': '#2'}, NEG={'KR': '#3', 'US': '#4'})
    x = P.payload(U, F, d, ['KR'], 13, True, ['dy', 'rsi:14'], None, [])
    assert sorted(f for f, _ in x['m'][0]['list']) == ['dy', 'rsi:14'] and not x['one']
    y = P.payload(U, F, d, ['KR'], 13, True, ['dy'], None, [])
    assert y['one'] and len(y['m'][0]['list']) == len(y['m'][0]['bins']['dy']) > 3


def test_필터는_한_곳에서만_고른다():
    """2027-01-02 차니 "이 페이지 내의 항목을 한 필터에서" — 팩터를 고르는 곳이 둘이면 서로 어긋난다."""
    s = open('ui_fill.py', encoding='utf-8').read()
    assert "'fill_fs'" not in s and s.count("key='fill_combo'") == 1 and 'popover' not in s and '부문별 1위' not in s


def test_시장_신호는_이름과_값으로_나뉜다():
    assert F.sig_name('지수 20주선 아래') == ('지수 이동평균선', '20주선 아래') and F.sig_name('VIX 20 이상') == ('VIX', '20 이상') and F.sig_name('VIX 5주 평균 위') == ('VIX', '5주 평균 위')
    assert F.sig_name('미국 10년 금리 40주 평균 아래') == ('미국 10년 금리', '40주 평균 아래') and F.sig_name('장단기 금리 역전') == ('장단기 금리', '역전')
    assert F.sig_name('홀수해') == ('홀수해·짝수해', '홀수해') and F.sig_name('미 대통령 재임 5년차 외') == ('미 대통령 재임(재선 포함)', '5년차 외')
    assert F.sig_name('실업률 상승(삼의 법칙)') == ('실업률(삼의 법칙)', '상승') and F.sig_name('금융여건 긴축') == ('금융여건', '긴축')


def test_연도_구간의_수익률은_두_해의_끝_자산_차이다(lab, monkeypatch):
    y = np.full((3, 2, 3), F.BAD, 'int16')                                                  # [해][규칙][전략]
    y[0, :, 0], y[1, :, 0], y[2, :, 0] = 100, 300, 200                                      # 로그×1000, 첫 전략만 2021년에 시작
    y[2, :, 1:] = 50
    Y = dict(years=[2021, 2022, 2023], ye=[51, 103, 155], ix=[.05, .0, .2], s={'0': 0.}, y={2: y, 1: y})
    S = dict(k=2, s=np.zeros(3, 'int16'))
    v, i, ok = F._span(Y, S, 0, np.arange(3), (2022, 2023))
    assert ok.tolist() == [True, False, False] and abs(v[0] - (np.exp(.1 * 52.1775 / 104) - 1) * 100) < 1e-6 and abs(i[0] - (np.exp(.15 * 52.1775 / 104) - 1) * 100) < 1e-6
    assert abs(F._span(Y, S, 0, np.arange(1), (2021, 2021))[0][0] - (np.exp(.1) - 1) * 100) < 1e-6      # 1년 미만은 연율로 바꾸지 않는다
    monkeypatch.setattr(F, '_years', lambda *a: Y)
    x = F.collect.__wrapped__('KR', 'b0', (), 'AND', (), (), (), 2, (), None, (None, None, 0), yr=(2022, 2023))
    assert x['n'] == 0 or all(abs(a[0] - v[0]) < .06 for a in x['ret'])


def test_매매_규칙_조건과_성과_기준은_해당_전략만_남긴다(lab):
    f = lambda **k: F.collect.__wrapped__('KR', 'b0', (), 'AND', (), (), (), 0, (), None, k.pop('lim', (None, None, 0)), **k)
    L = F.load('KR', 'b0')
    a, r = f(), tuple(i for i, t in enumerate(L['meta']['it']) if t[0] == 'R')
    b = f(must=(r,))
    has = lambda x: any(int(i) in r for S in L['src'] if S['k'] == x[2] for i in S['P'][x[3]])
    assert a['n'] > b['n'] == len([1 for x in a['ret'] if has(x)]) and all(has(x) for x in b['ret'])
    x = f(lim=(None, None, 0, 5))
    assert all(v[0] >= F.detail(L, v)['b'][0] + 5 for v in x['ret']) and x['n'] == len([1 for v in a['ret'] if v[0] >= F.detail(L, v)['b'][0] + 5])
    y = f(lim=(None, None, 0, None, 1.))
    assert all(v[0] >= -v[1] for v in y['ret']) and y['n'] == len([1 for v in a['ret'] if v[0] >= -v[1]])


def test_현금_비중과_1위_종목_비중():
    import pandas as pd
    import ui_exhaustive as U
    w = pd.to_datetime(['2026-01-05', '2026-01-12', '2026-01-19'])
    H = pd.DataFrame({'주': [w[0], w[0], w[2]], '종목': ['가', '나', '다'], '비중': [30., 45., 100.]})
    x = U._weights(H, w)
    assert x['현금'].tolist() == [25., 100., 0.] and x['1위'].tolist() == [45., 0., 100.] and x['이름'].tolist() == ['나', '보유 없음', '다']


def test_정기_교체_방법_이름과_번호():
    import fill_deals as FD
    assert [n for _, n in F.TSCOPE] == [n for _, n in FD.THOLD] and [o for o, n in F.TSCOPE if n] == [o for o, n in FD.THOLD if n]
    assert len(F.TEVERY) == len(FD.TEV) and all(t == '매주' or t == f'{e}주' for t, e in zip(F.TEVERY.values(), FD.TEV))
    assert F.way((0, 0, 0)) == '조건 충족 전 종목 · 동일 비중 · 매주 교체' and F.way([5, 2, 3]) == '시총 작은 순 20종목 · 시총×모멘텀 비중 · 26주마다 교체'
    assert F.is_turn('t_all') and F.is_turn('yr_t_x0') and not any(F.is_turn(b) for m in F.BANDS.values() for b in m) and not F.is_turn('')


def test_정기_교체_성적을_읽고_거른다(tmp_path, monkeypatch):
    import json
    n, g = 40, np.random.default_rng(2)
    p = np.full((n, 6), -1, 'int16')
    p[:, 0] = g.integers(0, 5, n)
    p[20:, 1] = 5
    meta = dict(m='KR', band='', it=[['C', i, 0] for i in range(6)], R=[['per', str(i), f'{i}~{i + 1}'] for i in range(6)], ways=[(h, w, e) for h in range(7) for w in range(3) for e in range(5)],
                ix={'0': [5., -50., 5., 5., '2010-01-04']}, start0='2010-01-04', end='2026-12-28', n=n, tried=n)
    json.dump(meta, open(tmp_path / 'meta.json', 'w'))
    c = g.integers(-50, 200, (n, 105)).astype('int16')
    for k, v in dict(p=p, s=np.zeros(n, 'int16'), c=c, d=np.full((n, 105), 300, 'uint16'), c5=c, c3=c, n=np.full((n, 105), 99, 'uint16'), u=((c > 50) * 1 + 2).astype('uint8')).items():
        np.save(tmp_path / f'{k}.npy', v)
    L = F._load_turn(str(tmp_path))
    assert [(s['k'], len(s['P'])) for s in L['src']] == [(1, 20), (2, 20)] and F.name(L, 2, 0).count(' + ') == 1
    monkeypatch.setattr(F, 'load', lambda m, b: L)
    f = F.collect.__wrapped__
    assert f('KR', 't_all', (), 'AND', (), (), (), 0, (), None)['n'] == n * 105
    x = f('KR', 't_all', ((5,),), 'AND', (4, 5), (1,), ((3,),), 0, (), None)
    assert x['n'] == 20 * 2 and x['win'] == int((c[20:][:, [4 * 15 + 8, 5 * 15 + 8]] > 50).sum())
    assert f('KR', 't_all', (), 'AND', (-1,), (), (), 0, (), None)['n'] == 0


def test_지수는_가장_많은_전략이_시작한_해_하나만():
    assert F._main_start(['2017', '2016', '2017']) == '2017' and F._main_start(['2017', '2016']) == '2016'
