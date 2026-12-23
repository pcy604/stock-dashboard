"""산업 지도 — 출처 없는 줄이 없는가 · 등급 규칙 · 병목 쪽/막힌 쪽 판정 (2026-12-23)."""
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import industry_map as M  # noqa: E402
import ui_industry as U  # noqa: E402

FILES = sorted(os.listdir(os.path.join(ROOT, 'data/industry')))


def _load(fn):
    with open(os.path.join(ROOT, 'data/industry', fn), encoding='utf-8') as f:
        return json.load(f)


@pytest.mark.parametrize('fn', FILES)
def test_every_line_has_source(fn):
    D = _load(fn)
    ids, syms = {s['id'] for s in D['stages']}, [c['sym'] for c in D['companies']]
    assert len(syms) == len(set(syms)) and all(c['stage'] in ids for c in D['companies'])
    for x in D['evidence'] + D['relief'] + D['links'] + [c['src'] for c in D['companies']] + [c['filed'] for c in D['companies'] if c.get('filed')]:
        assert x['url'].startswith('https://') and re.fullmatch(r'\d{4}-\d\d-\d\d', x['date']) and x['quote'].strip() and x['ko'].strip()
    assert all(e['co'] in syms and e['stage'] in ids and e['side'] in ('buyer', 'self') for e in D['evidence'])
    assert all(c['pure'] or c['why'] for c in D['companies'])          # 계산에서 뺀 회사는 이유를 적는다


@pytest.mark.parametrize('fn', FILES)
def test_photos_are_licensed(fn):
    for c in _load(fn)['companies']:
        p = c['photo']
        if p:
            assert re.match(r'(CC BY(-SA)? \d|CC0|Public domain)', p['license']), p
            assert p['artist'] and p['page'].startswith('https://commons.wikimedia.org/')
            f = os.path.join(ROOT, 'static/products', p['file'])
            assert os.path.exists(f) and os.path.getsize(f) < 120_000


@pytest.mark.parametrize('fn', FILES)
def test_no_advice_words(fn):
    t = json.dumps(_load(fn), ensure_ascii=False)
    assert not re.search(r'매수|매도|사야|추천|수혜주', t)


@pytest.mark.parametrize('num,n,buyers,want', [(True, 2, 1, 'red'), (True, 1, 1, 'numbers'), (True, 3, 0, 'numbers'), (False, 2, 1, 'filings'),
                                               (None, 2, 2, 'filings'), (None, 0, 0, 'unknown'), (False, 1, 1, 'none')])
def test_grade(num, n, buyers, want):
    assert M.grade(num, dict(n=n, buyers=buyers)) == want


def test_shortage_counts_companies_and_drops_old():
    ev = [dict(co='A', side='buyer', date='2026-12-01'), dict(co='A', side='buyer', date='2026-11-01'), dict(co='B', side='self', date='2026-12-01'),
          dict(co='C', side='buyer', date='2026-01-01')]
    assert M.shortage(ev, '2026-12-23') == dict(n=2, buyers=1)


def _mini(third):
    co = [dict(sym=s, stage=g, pure=p) for s, g, p in [('a', 'x', True), ('b', 'x', True), ('c', 'x', third), ('d', 'y', True), ('e', 'y', True), ('f', 'y', True)]]
    D = dict(companies=co, stages=[dict(id='x', ready=True), dict(id='y', ready=True)], evidence=[])
    fund = {s: dict(rev_yoy=v) for s, v in zip('abcdef', (90, 80, 70, 10, 20, 30))}
    mg = {s: ((20, [10] * 4) if s in 'abc' else (5, [10] * 4)) for s in 'abcdef'}
    return M.compute(D, fund, mg, '2026-12-23')['stages']


def test_number_signal():
    s = _mini(True)
    assert (s['x']['grow'], s['x']['margin_up'], s['x']['grade']) == (True, True, 'numbers')
    assert (s['y']['grow'], s['y']['margin_up'], s['y']['grade']) == (False, False, 'none')
    assert _mini(False)['x']['grade'] == 'unknown'                      # 계산할 회사 2곳이면 숫자 신호 없음


def test_short_history_uses_filed_numbers_only():
    D = dict(companies=[dict(sym='n', stage='x', pure=True, filed=dict(opm_past=[-10, -10]))], stages=[], evidence=[])
    f = {'n': dict(rev_yoy=1)}
    assert M.compute(D, f, {'n': (50, [40, 40])}, '2026-12-23')['companies']['n']['opm_avg'] == 15
    D['companies'][0].pop('filed')
    assert M.compute(D, f, {'n': (50, [40, 40])}, '2026-12-23')['companies']['n']['opm_avg'] is None


def test_side_of_bottleneck():
    D = _load('ai_datacenter.json')
    R = dict(stages={s['id']: dict(grade='red' if s['id'] == 'memory' else 'none') for s in D['stages']})
    f = lambda s: U.neck_side(D, R, next(c for c in D['companies'] if c['sym'] == s), '2026-12-23')[0]
    assert f('000660').startswith('병목 쪽') and f('DELL').startswith('막힌 쪽') and f('CLS') == '확인 안 됨'
    old = U.neck_side(D, R, next(c for c in D['companies'] if c['sym'] == 'DELL'), '2028-01-01')[0]
    assert old == '확인 안 됨'                                           # 오래된 공시로는 말하지 않는다


def test_saved_result_matches_rule():
    """화면이 읽는 등급 = 저장된 숫자에 규칙을 다시 적용한 값."""
    for fn in FILES:
        with open(os.path.join(ROOT, 'results/industry', fn), encoding='utf-8') as f:
            R = json.load(f)
        for s in _load(fn)['stages']:
            v = R['stages'][s['id']]
            if s['ready']:
                num = None if v['grow'] is None else v['grow'] and v['margin_up']
                assert v['grade'] == M.grade(num, v['shortage'])
