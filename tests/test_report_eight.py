# -*- coding: utf-8 -*-
"""종목 리포트 첫 쪽(8칸) — 없는 숫자를 만들지 않고, 손계산과 같고, 권유하지 않는다."""
import copy
import glob
import json
import os
import re

import pytest

import report_eight as E
import report_model as M
import ui_eight as V

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QE = [f'{y}-{m}' for y in (2024, 2025, 2026) for m in ('03-31', '06-30', '09-30', '12-31')][:11]
KEYS = ['ind', 'pos', 'f0', 'f1', 'f2', 'v0', 'v1', 'v2']


def raw(rev=None, ni=10.0, **kw):
    """분기 11개(2024.1Q~2026.3Q). 기본: 매출 2024=100억·2025=200억·2026=400억씩, 이익은 매출의 ni%."""
    rev = rev or [100e8] * 4 + [200e8] * 4 + [400e8] * 3
    q = [{'end': d, 'revenue': r, 'op_income': r * .2, 'net_income': r * ni / 100, 'equity': None, 'assets': None, 'liabilities': None} for d, r in zip(QE, rev)]
    d = {'sym': 'TST', 'kr': True, 'name': '시험', 'sector': '업종', 'peer_label': '업종', 'price': 100.0, 'price_date': '2026-10-30', 'shares': 1e9, 'mcap': 1e11, 'q': q, 'one': '',
         'annual': [{'period': str(y), 'revenue': sum(rev[i:i + 4]), 'op_income': sum(rev[i:i + 4]) * .2, 'net_income': 1} for y, i in ((2024, 0), (2025, 4))],
         'px_w': [[str(x.date()), 50.0 + i * 50 / 60] for i, x in enumerate(M.pd.date_range(end='2026-10-30', periods=61, freq='7D'))], 'ix_w': [], 'ex': {},
         'fest': {'revenue_0y': 1700e8, 'revenue_1y': 2550e8}, 'vb': {'per_12mf': 5.0}, 'bands': {}, 'snap': {},
         'peer_rows': [{'지표': 'PER(배)', '값': 7.0, '순위': 1, '비교수': 9, '업종중앙': 20.0}, {'지표': '매출YoY(%)', '값': 100.0, '순위': 2, '비교수': 9, '업종중앙': 12.0}]}
    d.update(kw)
    return d


def cells(r, w=None):
    x = E.eight(r, w)
    assert list(x['cells']) == KEYS and [c['no'] for c in x['cells'].values()] == list(range(1, 9))
    return x['cells'], x


def test_현재_배수와_과거_배수는_손계산과_같다():
    r = raw()
    b = E.base(r)
    assert b['k'] == 'net_income' and b['now'] == pytest.approx(100 * 1e9 / (1400e8 * .1))           # 200+400×3 = 1,400억 의 10%
    assert (1 + b['px'] / 100) * (1 + b['dil'] / 100) == pytest.approx((1 + b['e'] / 100) * (1 + b['m'] / 100))
    assert b['past'] * (1 + b['m'] / 100) == pytest.approx(b['now'])


def test_주식_수가_늘면_1년_전_배수에_반영한다():
    a, b = E.base(dict(raw(), _w={})), E.base(dict(raw(), _w={'shares': 1e9, 'shares_1y': 5e8}))
    assert b['dil'] == pytest.approx(100) and b['past'] == pytest.approx(a['past'] / 2) and '주식 수는 100% 늘었다' in E.moved(b)


def test_적자면_매출로_재고_PER을_쓰지_않는다():
    c, x = cells(raw(ni=-5))
    assert x['base']['mult'] == 'PSR' and '적자라' in c['v1']['line'] and 'PER' not in c['v0']['u'] + c['v1']['u'] + c['v2']['u']


@pytest.mark.parametrize('f', [{}, {'revenue_0y': 0.0, 'revenue_1y': 0.0}, {'revenue_0y': 1700e8, 'revenue_1y': 0.0}])
def test_전망이_없거나_0이면_전망_없음(f):
    c, x = cells(raw(fest=f, vb={'per_12mf': 0.0}))
    assert c['f2']['big'] == c['v2']['big'] == '전망 없음' and c['f2']['fig'] is None


def test_1년_전_매출이_아주_작으면_금액으로_적는다():
    c, _ = cells(raw([1e8] * 8 + [9e8] * 3))
    assert c['f1']['big'] == '9.0배' and c['f1']['line'].startswith('1억원 → 9억원') and '속도' not in c['f1']['line']


def test_비교할_회사가_5곳이_안_되면_비운다():
    r = raw()
    for p in r['peer_rows']:
        p['비교수'] = 4
    c, _ = cells(r)
    assert c['ind']['big'] == '-' and '견줄 만한 회사가 부족' in c['v1']['line'] and c['v1']['fig'] is None


@pytest.mark.parametrize('med,say', [(20.0, r'이익이 64% 줄어야'), (5.0, r'이익이 43% 늘어야'), (7.14, '비슷한 배수')])
def test_버틸_폭(med, say):
    r = raw()
    r['peer_rows'][0]['업종중앙'] = med
    assert re.search(say, cells(r)[0]['v2']['line'])


@pytest.mark.parametrize('v,want', [([10, 20, 30, 40], '빨라짐'), ([10, 20, 40, 36], '느려짐'), ([10, 20, 30, 35], '비슷'), ([10, 20, 30, 28], '비슷'), ([130, -40, 30, -8], '들쭉날쭉'), ([10, None, 30, 40], None), ([10, 20, 30], None)])
def test_속도_판정(v, want):
    assert E.pace([{'v': x} for x in v]) == want


def test_분기가_빠지면_증가율을_만들지_않는다():
    r = raw()
    del r['q'][-3]
    assert E.growth(r)[-1]['v'] is None and cells(r)[0]['f1']['big'] == '-'


def test_남은_분기에_필요한_매출():
    n = E.need(raw(), E.outlook(raw()))
    assert n['v'] == pytest.approx(500e8) and n['x'] == pytest.approx(2.5)                            # 1,700 − 400×3 = 500억 · 작년 4분기 200억
    r = raw()
    r['q'] = r['q'][:-1]
    assert E.need(r, E.outlook(r)) is None                                                            # 두 분기만 나왔으면 말하지 않는다


@pytest.mark.parametrize('px,x,say', [(231, -5, '주가만 올랐다'), (54, 202, '더 많이 늘었다'), (-26, 128, '주가는 내렸다'), (30, -40, '줄었는데 주가는 올랐다'), (-40, -10, '더 많이 내렸다'), (-10, -50, '더 많이 줄었다'), (127, 114, '비슷하게')])
def test_배수가_움직인_이유(px, x, say):
    m = ((1 + px / 100) / (1 + x / 100) - 1) * 100
    assert say in E.moved({'lab': '이익', 'px': px, 'e': x, 'm': m, 'dil': 0})


def test_고른_경쟁사는_표에서_계산하고_한_곳이라도_모르면_적자라고_하지_않는다(monkeypatch):
    cm = M.pd.DataFrame({'_mc_local': [600.0, 900.0]}, index=['A', 'B'])
    f = {'A': {'ttm_rev': 100.0, 'rev_yoy': 5.0, 'ttm_op': -1.0}, 'B': {'ttm_rev': 100.0, 'rev_yoy': 7.0, 'ttm_op': None}}
    monkeypatch.setattr(E, 'written', lambda s: {'peers': [['A', '가'], ['B', '나']], 'ind': {'line': '줄', 'who': '회사'}})
    w = E.load(raw(ni=-5), cm, f)
    assert [r['ps'] for r in w['rivals']] == [6.0, 9.0]
    assert '적자' not in cells(raw(ni=-5), w)[0]['ind']['big']
    f['B']['ttm_op'] = 2.0
    assert cells(raw(ni=-5), E.load(raw(ni=-5), cm, f))[0]['ind']['big'] == '3곳 중 1곳 적자'          # 시험 회사 자신은 영업흑자


@pytest.mark.parametrize('f', sorted(glob.glob(os.path.join(ROOT, 'results', 'report', '*.json'))))
def test_실제_종목_첫_쪽(f):
    r = json.load(open(f, encoding='utf-8'))
    rep, w = M.build(copy.deepcopy(r)), E.load(r)
    x = E.eight(r, w, rep['one'])
    h = V.page(rep, x, w)
    t = re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<style>.*?</style>', '', h))
    assert '투자 권유가 아니다' in t and not re.search(r'\b(None|nan|inf)\b', t) and '한글 요약 실패' not in t
    assert not M.BANNED.search(t)
    for c in x['cells'].values():
        assert V.e(c['big'] if c['big'] != '-' else '자료 없음') in h


@pytest.mark.parametrize('f', sorted(glob.glob(os.path.join(ROOT, 'data', 'report_eight', '*.json'))))
def test_손으로_쓴_칸은_출처와_사진_조건이_있다(f):
    w = json.load(open(f, encoding='utf-8'))['eight']
    assert w['ind']['src'] and w['pos']['src'] and all(u.startswith('https://') for k in ('ind', 'pos') for _, u in w[k]['src'])
    p = w['pos'].get('photo')
    assert not p or (p['credit'] and p['url'].startswith('https://') and (p.get('draw') or os.path.exists(os.path.join(ROOT, 'static/products', p['file']))))
