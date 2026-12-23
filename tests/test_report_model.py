# -*- coding: utf-8 -*-
"""종목 리포트 — 가격표는 손계산과 같아야 하고, 재료가 없으면 숫자를 만들지 않아야 한다."""
import copy
import json
import os
import re

import pandas as pd
import pytest

import report_canslim as CL
import report_events as EV
import report_model as M
import ui_report as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def raw(**kw):
    q = [{'end': f'{y}-{m}', 'revenue': 100.0, 'op_income': 20.0, 'net_income': 10.0, 'equity': 400.0, 'assets': None, 'liabilities': None}
         for y in (2025, 2026) for m in ('03-31', '06-30', '09-30', '12-31')][:7]
    band = lambda now, a, b, c: {'kind': 'x', 'pct': {'10': a / 2, '25': a, '50': b, '75': c, '90': c * 2}, 'now': now, 'rank': 40.0, 'n': 60, 'series': [['2025-01-31', a], ['2025-02-28', b], ['2025-03-31', c]]}
    d = {'sym': 'TST', 'kr': False, 'name': '시험', 'sector': 's', 'price': 100.0, 'prev': 99.0, 'price_date': '2026-10-30', 'hi52': 120.0, 'lo52': 60.0, 'ma200': 90.0,
         'mcap': 1e10, 'shares': 10.0, 'rs': 85.0, 'vol': 70.0, 'px_w': [[f'2026-01-{i % 28 + 1:02d}', 50.0 + i] for i in range(53)], 'ix_w': [], 'ix_name': 'S&P500 (SPY)', 'q': q, 'annual': [],
         'fest': {'eps_0y': 5.0, 'eps_1y': 6.0}, 'vb': {'eps_ttm': 4.0, 'eps_12mf': 5.0, 'per_ttm': 25.0, 'per_12mf': 20.0}, 'cons': {},
         'bands': {'pe': band(25, 10, 20, 30), 'pb': band(2, 1, 2, 3), 'ps': band(3, 2, 4, 6)}, 'snap': {'type': {'cyclical': False}}}
    d.update(kw)
    return d


def size(k='pe', v=(10, 20, 30, 40, 50)):
    return {'size': {k: [[f'c{i}', float(x)] for i, x in enumerate(v)]}}


def test_가격표는_이익_곱하기_배수():
    s = M.grid(raw(ex=size()))                                             # 이익 40 ÷ 10주 = 4 · 100 ÷ 4 = 25배 · 덩치 중간값 30배
    assert s['mult'] == 'PER' and [round(c['m'], 6) for c in s['cols']] == [17.5, 25, 30]
    assert [[round(v, 6) for v in x['cells']] for x in s['rows']] == [[35, 50, 60], [70, 100, 120], [87.5, 125, 150]]


def test_적자는_매출과_PSR():
    r = raw(fest={'revenue_1y': 800.0}, ex=size('ps', (1, 2, 3, 4, 5)))
    for x in r['q']:
        x['net_income'] = -1.0
    s = M.grid(r)                                                          # 매출 400 ÷ 10주 = 40 · 100 ÷ 40 = 2.5배
    assert s['mult'] == 'PSR' and [round(v, 6) for v in s['rows'][1]['cells'][:2]] == [70, 100] and s['size']['med'] == 3 and s['rows'][1]['cells'][2] is None and round(s['rows'][2]['cells'][1], 6) == 200


@pytest.mark.parametrize('kw', [{}, {'ex': size(v=(10, 20, 30, 40))}])
def test_비슷한_덩치가_5곳이_안_되면_비운다(kw):
    s = M.grid(raw(**kw))
    assert [x['cells'][2] for x in s['rows']] == [None] * 3 and '그 칸은 비웠다' in U._grid(M.build(raw(**kw), {}))


@pytest.mark.parametrize('v', [None, -1.0])
def test_전망이_없거나_적자면_그_줄은_비운다(v):
    assert M.grid(raw(vb={'eps_12mf': v}))['rows'][2]['cells'] == [None] * 3


def test_가운데_칸은_언제나_현재가다():
    for p in (3.3, 100.0, 1185000.0):
        assert M.grid(raw(price=p))['rows'][1]['cells'][1] == p


@pytest.mark.parametrize('chg', [lambda r: r['q'][-1].update(net_income=None), lambda r: r.update(q=r['q'][:3]), lambda r: r.update(shares=None)])
def test_재료가_모자라면_계산하지_않는다(chg):
    r = raw()
    chg(r)
    s = M.grid(r)
    assert not s['ok'] and s['why'] and 'rows' not in s and '계산 불가' in U._grid(dict(M.build(raw(), {}), grid=s))


def test_1쪽과_뒤쪽_숫자가_같다():
    r = M.build(raw(ex=size()), {})
    for x in r['grid']['rows']:
        for v in x['cells']:
            assert M.px(v, False) in U.s_money(r)
    _same_words(r)


def _same_words(r):
    """1쪽의 여섯 결론(큰 숫자·문장)이 본문 해당 쪽과 글자까지 같다."""
    one, pg = U.page1(r), {2: U.s_biz(r), 3: U.s_money(r), 4: U.s_px(r), 5: U.s_watch(r)}
    assert list(r['v']) == ['biz', 'earn', 'val', 'px', 'flow', 'next']
    for v in r['v'].values():
        assert f"<span class='t'>{U.e(v['line'])}</span>" in one and f"<h2>{U.e(v['line'])}</h2>" in pg[v['page']]
        assert f"<span class='n'>{U.e(v['big'])}</span>" in one and f"<div class='n'>{U.e(v['big'])}<small>" in pg[v['page']]


@pytest.mark.parametrize('f', sorted(__import__('glob').glob(os.path.join(ROOT, 'results', 'report', '*.json'))))
def test_실제_종목도_1쪽과_본문이_같고_다섯_쪽이다(f):
    r = M.build(json.load(open(f, encoding='utf-8')))
    _same_words(r)
    assert U.body(r).count("<section class='rp-pg") == 5 and '총점' not in U.page1(r)
    assert len([g for g in r['cycle']['big'] if g['no']]) <= 4
    assert U.cards(r).count("<article class='rp cd") == 5 == U.cards(r).count('투자 권유가 아님')


def test_등수는_동점이_같고_적자는_빠진다():
    b = pd.DataFrame({'시장': ['US'] * 4 + ['KR'], '_mc_local': [100, 50, 50, 10, 999], '매출YoY(%)': [1, None, 3, 4, 9], 'RS': [90, 80, 70, 60, 99]}, index=list('ABCDK'))
    f = {k: {'ttm_rev': 10, 'ttm_op': v, 'ttm_ni': v} for k, v in zip('ABCD', (5, 1, 2, -1))}
    r = lambda s, **k: {a: x['place'] for a, x in M.ranks(b, f, s, 'US', **k).items()}
    assert r('A') == {'size': 25, 'grow': 100, 'margin': 25, 'cheap': 34, 'rs': 25}      # PER 20·50·25
    assert r('B')['size'] == r('C')['size'] == 50 and r('B')['grow'] is None
    assert r('D')['cheap'] is None and M.ranks(b, f, 'D', 'US')['cheap']['n'] == 3        # 적자는 등수도 비교 대상도 아니다
    assert r('D', mcap=1000)['size'] == 25


@pytest.mark.parametrize('p,has', [((5, 2, 34, 90), '이익률 2등, 주가 힘 90등'), ((2, 1, 14, 33), '가장 뒤처진 주가 힘도 33등'), ((99, 70, 80, 90), '모두 뒤쪽'), ((45, 50, 55, 60), '가운데'), ((1, 90, None, 50), '이익률 90등')])
def test_제목은_가장_어긋난_두_등수(p, has):
    pl = {k: {'place': v} for k, v in zip(('grow', 'margin', 'cheap', 'rs'), p)}
    assert has in M.contrast(pl) and not M.BANNED.search(M.contrast(pl))


def test_등수가_없으면_제목을_만들지_않는다():
    assert M.contrast({k: {'place': None} for k in ('grow', 'margin', 'cheap', 'rs')}) is None


def test_지난_일정은_빠지고_날짜순이다():
    r = {'next_earn': '2027-02-24', 'date': '2026-12-21', 'plan': {'next': [{'d': '2026-11', 'end': '2026-11', 'lab': 'x', 't': '지난 일'}, {'d': '2026-12', 'end': '2026-12', 'lab': 'x', 't': '이번 달'}, {'d': '2027-03', 'end': '2027-03', 'lab': 'x', 't': '다음'}]}}
    assert [x['t'] for x in M.schedule(r)] == ['이번 달', '실적 발표', '다음']


@pytest.mark.parametrize('f', sorted(__import__('glob').glob(os.path.join(ROOT, 'data', 'report_events', '*.json'))))
def test_일정과_시장_규모는_링크가_있다(f):
    d = json.load(open(f, encoding='utf-8'))
    for x in d.get('next', []) + d.get('undated', []) + [d[k] for k in ('market', 'earn') if d.get(k)]:
        assert x['u'].startswith('https://') and x['src'] and x['t']
    assert all(x['d'] and x['end'] and x['lab'] for x in d.get('next', []))


def test_종목_유형은_봇과_같다():
    p = os.path.join(os.path.dirname(ROOT), 'buza-bot', 'decks', 'lynch.py')
    if not os.path.exists(p):
        pytest.skip('buza-bot 저장소 없음')
    import importlib.util
    import random
    import report_type as T
    sp = importlib.util.spec_from_file_location('bot_lynch', p)
    b = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(b)
    rnd = random.Random(1)
    for _ in range(3000):
        sc, g = rnd.choice([1e8, 1e9, 1e10, 1e11]), rnd.uniform(-.2, .6)
        ann = [{'period': str(2021 + j), 'revenue': sc * (1 + g) ** j, 'op_income': sc * rnd.uniform(-.1, .4)} for j in range(rnd.randint(1, 5))]
        q = [rnd.uniform(-.05, .4) * sc / 4 for _ in range(rnd.randint(0, 8))]
        kw = {k: rnd.choice([None, sc * rnd.random()]) for k in ('cash', 'debt', 'equity')}
        mc, sec = rnd.choice([None, sc * rnd.uniform(.2, 10)]), rnd.choice(['Semiconductors', 'Software', '반도체', '보안'])
        o = b.classify({'revenue': {r['period']: r['revenue'] for r in ann}, 'opinc': {r['period']: r['op_income'] for r in ann}}, q, mc, sector=sec, **kw)
        assert (None if o.get('uncertain') else o['type']) == T.classify(ann, q, mc, sector=sec, money=lambda v: f'{v}달러', **kw)['k']


def test_유형_글에_권유가_없다():
    import report_type as T
    assert not M.BANNED.search(json.dumps(T.TYPES, ensure_ascii=False))


def test_주주_표는_각주_번호를_지분으로_읽지_않는다():
    import report_people as P
    row = lambda *c: '<tr>' + ''.join(f'<td>{x}</td>' for x in c) + '</tr>'
    t = '<table>' + row('Name', 'Shares', 'Percent') + row('Big Fund, Inc.', '(14)', '1,000', '7.43', '%') + row('Jane Doe', '10', '*') + row('All directors and executive officers as a group (14 persons)', '500', '3.94', '%') + '</table>'
    r = P.parse_proxy(t)
    assert [(h['name'], h['pct']) for h in r['holders']] == [('Big Fund, Inc.', 7.43)] and r['group'] == 3.94


def test_주가_변화는_이익_변화_곱하기_배수_변화():
    r = raw(price=150.0, px_w=[[f'2025-{i // 5 + 1:02d}-{i % 5 * 5 + 1:02d}', 100.0] for i in range(53)])
    r['q'] = [dict(r['q'][0], end=e, net_income=v) for e, v in (('2024-03-31', 5.0), ('2024-06-30', 5.0), ('2024-09-30', 5.0), ('2024-11-15', 5.0), ('2025-03-31', 10.0), ('2025-06-30', 10.0), ('2025-09-30', 10.0), ('2025-11-15', 10.0))]
    s = M.split_move(r)
    assert round(s['px']) == 50 and round(s['e']) == 100 and round(s['m']) == -25
    assert abs((1 + s['e'] / 100) * (1 + s['m'] / 100) - 1.5) < 1e-9 and M.move_words(s['px'], s['e']) == '이익이 는 것보다 덜 올랐다'


def test_자기_과거와_덩치_비교가_다르면_엇갈림():
    r = raw(ex=size(v=(5, 6, 7, 8, 9)))
    r['bands']['pe']['rank'] = 10.0                                        # 자기 과거로는 쌈 · 비슷한 덩치보다는 비쌈
    card = {'value': '-', 'sub': '', 'tone': 'mid', 'label': ''}
    a = next(x for x in M.axes(r, [card] * 4, M.grid(r)) if x['l'] == '가격 수준')
    assert a['v'] == '엇갈림'


def test_남는_현금과_버틸_기간():
    r = raw(ex={'stm': [{'op_cf': -10.0, 'capex': -15.0, 'net_income': 1.0, 'revenue': 9.0}] * 4, 'cash': 250.0})
    c = M.cash(r)
    assert c['free'] == -100 and c['years'] == 2.5


def test_근거_숫자가_없으면_문장도_없다():
    r = raw(q=[], bands={}, fest={}, vb={}, rs=None, vol=None, px_w=[['2026-10-30', 100.0]], ma200=None)
    assert M.points(r) == [] and M.sides(r) == ([], [])
    U.body(M.build(r, {}))


def test_권유_문구는_막는다():
    n = {'headline': '지금이 매수 기회다', 'bull': [], 'bear': [], 'quarter_end': '2026-09-30', 'written': '2026-12-23', 'business': '', 'sources': {}}
    with pytest.raises(ValueError):
        M.build(raw(), n)


def test_새_분기가_나오면_옛_글이라고_적는다():
    n = {'headline': 'h', 'bull': [], 'bear': [], 'quarter_end': '2026-03-31', 'written': '2026-05-01', 'business': '', 'sources': {}}
    assert '새 실적 반영 전' in U.page1(M.build(raw(), n))


@pytest.mark.parametrize('f', sorted(os.listdir(os.path.join(ROOT, 'data', 'report_notes'))))
def test_쓴_글은_출처와_원문이_다_있다(f):
    n = json.load(open(os.path.join(ROOT, 'data', 'report_notes', f), encoding='utf-8'))
    for x in n['bull'] + n['bear'] + n['watch']:
        s = n['sources'][x['src']]
        assert len(x['quote']) > 20 and s['url'].startswith('https://www.sec.gov/') and re.fullmatch(r'\d{4}-\d\d-\d\d', s['date'])
    assert not M.BANNED.search(json.dumps(n, ensure_ascii=False))


def test_build_는_입력을_바꾸지_않는다():
    r = raw()
    k = copy.deepcopy(r)
    M.build(r, {})
    assert r == k


def test_시총과_배수는_리포트_가격_하나로_계산한다():
    r = raw(mcap=5.0, shares=10.0, vb={'eps_ttm': 99.0, 'ttm_net_income': 40.0, 'equity': 400.0, 'per_ttm': 1.0, 'pbr': 9.0, 'eps_12mf': 5.0})
    s = dict(M.build(r, {})['stats'])
    assert M.build(r, {})['mcap'] == 1000 and s['PER 최근 1년'] == '25.0배' and s['PBR'] == '2.5배'


# ── CANSLIM ───────────────────────────────────────────────────────────────
def test_공개_방송의_템퍼스AI_82점과_같다():
    n = CL.n_score(top=10, years=2, rivals=4, gov=0, market=39.4)
    assert sum(n.values()) == 32 and 25 + 25 + sum(n.values()) == 82


def test_봇의_채점식과_같다():
    p = os.path.join(os.path.dirname(ROOT), 'buza-bot', 'decks', 'canslim.py')
    if not os.path.exists(p):
        pytest.skip('buza-bot 저장소 없음')
    import importlib.util
    sp = importlib.util.spec_from_file_location('bot_canslim', p)
    b = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(b)
    f = lambda x: x['points'] if isinstance(x, dict) else x[0] if isinstance(x, tuple) else x
    for cur, pr in ((130, 100), (110, 100), (90, 100), (5, -10), (-5, -10)):
        assert abs(f(b.score_c(cur, pr)) - CL.clamp(CL.growth(cur, pr) - 5)) < .51
    for x, y in ((100, 144), (100, 110), (-5, 50), (50, -5)):
        assert abs(f(b.score_a(x, y, 2)) - CL.clamp(CL.cagr(x, y, 2) - 5)) < .51


def _ann(*op):
    return [{'period': str(2025 - i), 'revenue': 100.0, 'op_income': v} for i, v in enumerate(op)]


def test_적자에서_시작하면_0점이지만_이유를_적는다():
    g = CL.grade(raw(annual=_ann(50.0, 20.0, -5.0)))
    assert g['A'] == 0 and '약하다는 뜻이 아니다' in g['a_note']


def test_흑자_전환은_만점이되_금액이_작다고_적는다():
    r = raw(mcap=1e6)
    r['q'][-5]['op_income'], r['q'][-1]['op_income'] = -30.0, 1.0
    g = CL.grade(r)
    assert g['C'] == 25 and g['turn'] and '아직 작다' in g['c_note']


def test_근거가_없는_항목은_0점이_아니라_확인_못_함():
    rep = M.build(raw(annual=_ann(50.0, 40.0, 30.0)), {})
    g = rep['canslim']
    assert [x['pt'] for x in g['rows'] if x['k'] in ('경쟁사 수', '새 시장 성장률')] == [None, None] and '확인 못 함' in U._can(rep, True)
    assert CL.grade(raw(q=[])) is None


# ── 상승·하락 구간 ──────────────────────────────────────────────────────────
def _legs():
    v = list(range(100, 201, 5)) + list(range(200, 99, -5)) + list(range(100, 251, 5)) + list(range(250, 149, -5))
    c = pd.Series([float(x) for x in v], index=pd.bdate_range('2024-01-01', periods=len(v)))
    return c, EV.facts(EV.legs(c), c, pd.Series(dtype=float), [])


def test_진행_중_구간은_과거_통계에서_뺀다():
    c, lg = _legs()
    s = EV.stats(lg)
    assert [g['dir'] for g in lg] == ['up', 'down', 'up', 'down'] and lg[-1]['live']
    assert s['down']['n'] == 1 and s['down']['med'] == -50 and round(s['live']['ret']) == -40 and s['down']['recover_n'] == 1


def test_번호는_방향별_3개이고_지금과_바로_앞은_꼭_들어간다():
    r = [50, -60, 300, -35, 200, -70, 900, -50, 40, -31]
    lg = [{'ret': x, 'dir': 'up' if x > 0 else 'down', 'live': i == 9, 'start': f'20{10 + i}'} for i, x in enumerate(r)]
    assert [g['ret'] for g in EV.biggest(lg)] == [-60, 300, -70, 900, 40, -31]


@pytest.mark.parametrize('f', sorted(os.listdir(os.path.join(ROOT, 'data', 'report_events'))))
def test_구간_메모는_날짜와_링크가_있고_그_구간_안의_일이다(f):
    d = json.load(open(os.path.join(ROOT, 'data', 'report_events', f), encoding='utf-8'))
    for k, g in d['legs'].items():
        assert g['events'] and g['end']
        for x in g['events']:
            assert x['u'].startswith('https://') and x['src'] and x['t']
            assert pd.Timestamp(k) - pd.Timedelta(days=14) <= pd.Timestamp(x['d']) <= pd.Timestamp(g['end']) + pd.Timedelta(days=14)
    assert not M.BANNED.search(json.dumps(d, ensure_ascii=False))


@pytest.mark.parametrize('px,e_,m,has', [(-26, 128, -67, '이익은 128% 늘었지만 시장이 주는 배수가 67% 내려 주가는 26% 내렸다'), (127, 114, 6, '이익은 114% 늘고 시장이 주는 배수가 6% 올라 주가는 127% 올랐다'), (10, -20, 38, '이익은 20% 줄었지만')])
def test_부제목은_왜_엇갈렸나를_말한다(px, e_, m, has):
    assert has in M.why({'px': px, 'e': e_, 'm': m, 'lab': '이익'})
    assert M.why(None) == ''


def test_수급의_큰_숫자와_문장이_같은_이야기다():
    inv = lambda f, o: {'n': 20, 'frgn': f, 'inst': o, 'frgn5': 1.0, 'inst5': -1.0, 'hold_now': 10.0, 'hold_chg': 1.0}
    v = lambda **k: M.build(raw(kr=True, ex=dict(size(), **k)), {})['v']['flow']
    a = v(inv=inv(-30377, -35602))
    assert a['big'] == '-3.0조원' and '외국인이 3.0조원, 기관이 3.6조원어치 팔았다' in a['line']
    assert '외국인은 100억원어치 사고, 기관은 50억원어치 팔았다' in v(inv=inv(100, -50))['line']
    assert v()['big'] == '-' and '자료를 받지 못했다' in v()['line']


def test_업데이트_기록은_달라진_날에만_쌓인다():
    r = {'date': '2026-12-21', 'price': 10.0, 'quarters': [{'lab': '26.3Q'}], 'breaks': [{'name': 'A', 'state': 'warn'}, {'name': 'B', 'state': 'ok'}]}
    one = M.log_next([], r)
    assert len(one) == 1 and one[0]['hit'] == ['A']
    assert M.log_next(one, dict(r, date='2026-12-22')) == one                         # 그대로면 쌓지 않는다
    two = M.log_next(one, dict(r, date='2026-12-22', breaks=[{'name': 'A', 'state': 'ok'}, {'name': 'B', 'state': 'warn'}]))
    assert two[:1] == one and two[1]['t'] == 'B 새로 해당, A 벗어남'
    assert M.log_next(two, dict(r, date='2027-02-01', quarters=[{'lab': '26.4Q'}], breaks=[{'name': 'B', 'state': 'warn'}]))[-1]['t'] == '26.4Q 실적 반영'


def test_이익률이_두_분기_연속_내려야_해당():
    f = lambda *m: M.margin_break([{'opm': x} for x in m])
    assert f(50, 45, 40)['state'] == 'warn' and f(50, 55, 40)['state'] == 'ok' and f(50, None, 40) is None and f(1, 2) is None


@pytest.mark.parametrize('a,b,w', [(30, 50, '많이 오른'), (5, 9, '오름세 안'), (-5, 9, '쉬는'), (5, -9, '반등'), (-5, -9, '내림세 안')])
def test_차트_위치_말(a, b, w):
    assert w in M.place_words({'d50': a, 'd200': b})[0] and M.place_words({'d50': a, 'd200': None}) is None


def test_작은_매출은_금액으로_적는다():
    r = raw(kr=True)
    for x in r['q']:
        x['revenue'] = 4e8
    r['q'][-1]['revenue'] = 39e8
    assert '4억원에서 39억원으로' in M.build(r, {})['v']['earn']['line']


@pytest.mark.parametrize('f', sorted(__import__('glob').glob(os.path.join(ROOT, 'data', 'report_events', '*.json'))))
def test_오해와_이익의_출처에도_링크가_있다(f):
    d = json.load(open(f, encoding='utf-8'))
    for x in d.get('myth', []) + [d[k] for k in ('moat', 'cust', 'ret') if d.get(k)]:
        assert x['u'].startswith('https://') and x['src']
