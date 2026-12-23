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
            assert M.px(v, False) in U.page1(r) and M.px(v, False) in U.s_val(r)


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
