# -*- coding: utf-8 -*-
"""종목 리포트 — 시나리오 가격은 손계산과 같아야 하고, 재료가 없으면 숫자를 만들지 않아야 한다."""
import copy
import json
import os
import re

import pytest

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


def _p(s):
    return [round(r['price'], 6) for r in s['rows']]


def test_흑자는_이익_곱하기_PER():
    s = M.scenario(raw())
    assert s['mult'] == 'PER' and _p(s) == [4 * 10, 5 * 20, 5 * 30]        # 나쁨 = 지금 이익 4, 보통·좋음 = 전망 5
    assert [round(r['up']) for r in s['rows']] == [-60, 0, 50]


def test_전망이_지금보다_나쁘면_나쁨은_전망을_쓴다():
    assert _p(M.scenario(raw(vb={'eps_ttm': 4.0, 'eps_12mf': 3.0}))) == [30, 60, 90]


def test_전망이_없으면_지금_이익만_쓰고_그렇게_적는다():
    s = M.scenario(raw(vb={'eps_ttm': 4.0}))
    assert _p(s) == [40, 80, 120] and s['has_fwd'] is False
    assert {r['base_src'] for r in s['rows']} == {'최근 1년 이익'}


def test_경기순환은_PBR():
    s = M.scenario(raw(snap={'type': {'cyclical': True}}))
    assert s['mult'] == 'PBR' and _p(s) == [40, 80, 120]                    # 자본 400 ÷ 10주 = 40


def test_적자는_PSR():
    r = raw()
    for x in r['q']:
        x['net_income'] = -1.0
    s = M.scenario(r)
    assert s['mult'] == 'PSR' and _p(s) == [80, 160, 240]                   # 매출 400 ÷ 10주 = 40


@pytest.mark.parametrize('chg', [
    lambda r: r['bands']['pe'].update(n=35), lambda r: r.update(bands={}), lambda r: r['vb'].update(eps_12mf=-1.0),
    lambda r: r['q'][-1].update(net_income=None), lambda r: r.update(q=r['q'][:3])])
def test_재료가_모자라면_계산하지_않는다(chg):
    r = raw()
    chg(r)
    s = M.scenario(r)
    assert not s['ok'] and s['why'] and 'rows' not in s
    assert '계산 불가' in U.page1(M.build(r, {}))


def test_1쪽과_뒤쪽_숫자가_같다():
    r = M.build(raw(), {})
    for x in r['scen']['rows']:
        t = M.px(x['price'], False)
        assert t in U.page1(r) and t in U.s_val(r)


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


def test_세_경우가_한쪽이면_경고한다():
    r = raw(price=20.0)
    assert M.scenario(r)['oneside'] == 'up' and '모두 현재가보다 높다' in U.page1(M.build(r, {}))
    assert M.scenario(raw())['oneside'] is None and '<b>주의.</b>' not in U.page1(M.build(raw(), {}))
