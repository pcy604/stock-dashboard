"""지수 화면의 밸류에이션·구성 (2026-12-23) — 매크로 탭과 같은 값, 없는 자료는 없다고."""
import ast
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
import index_val as V
import site_check as S
import ui_home as U
import ui_index as X

LONG = json.load(open(os.path.join(ROOT, 'results/index_valuation_long.json'), encoding='utf-8'))
OURS = json.load(open(os.path.join(ROOT, 'results/index_valuation.json'), encoding='utf-8'))
KRX = json.load(open(os.path.join(ROOT, 'results/krx_extra.json'), encoding='utf-8'))
SRC = dict(long=LONG['indices'], ours=OURS['indices'], krx=KRX, made='2026-12-19')


def test_values_are_the_source_values():
    for k, n in (('KOSPI', '코스피'), ('KOSDAQ', '코스닥')):
        v = X.valuations(k, SRC)
        assert v['per']['cur'] == LONG['indices'][n]['per'][-1][1] and v['pbr']['cur'] == LONG['indices'][n]['pbr'][-1][1]
        assert v['div']['cur'] == KRX['dividend'][n][-1][1]
    assert X.valuations('SPX', SRC)['cape']['cur'] == LONG['indices']['S&P500']['cape'][-1][1]


def test_missing_series_is_empty_not_an_error():
    r = V.read({}, {}, '코스피', '코스피', 'per')
    assert r['cur'] is None and r['pct'] is None and len(r['ours']) == 0
    one = V.read({}, {'나스닥': {'series': [{'date': '2026-12-14', 'per': 26.9}]}}, None, '나스닥', 'per')
    assert one['cur'] == 26.9 and one['pct'] is None, '한 칸짜리에 역사 속 위치를 만들지 않는다'


def test_place_wording():
    assert X._place(0.3) == '낮은 쪽 1%' and X._place(93) == '높은 쪽 7%' and X._place(100) == '높은 쪽 1%'


def test_price_place_skips_periods_longer_than_history():
    ix = pd.bdate_range(end='2026-12-22', periods=400)
    d = pd.DataFrame({'Close': range(1, 401)}, index=ix)
    r = X.price_place(d)
    assert [x[0] for x in r] == ['1년'] and r[0][3] == 100


def test_every_index_draws(monkeypatch):
    html, cap = [], []
    monkeypatch.setattr(U, '_html', html.append)
    monkeypatch.setattr(X.st, 'caption', cap.append)
    d = pd.DataFrame({'Close': range(1, 3001)}, index=pd.bdate_range(end='2026-12-22', periods=3000))
    f = dict(asof='2026-12-22', n=10, up=6, down=3, flat=1, hi=2, lo=1, top=[['005930', '삼성전자', 24.6]])
    for k in X.SPEC:
        html.clear()
        X.details(k, d, U, dict(SRC, facts=lambda m, g: f, etf=lambda s: {}))
        assert html, k
        assert ('구성 종목' in ''.join(html)) == (k in X.HAS), k
    assert not any(str(c).startswith('`') for c in cap)


def test_etf_ratios_are_flipped_back():
    """야후가 역수로 준다 — 실사이트 SOXX 가 'PER 0.0배'였다."""
    src = open(os.path.join(ROOT, 'dashboard.py'), encoding='utf-8').read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == '_etf_ratio')
    ns = {}
    exec(compile(ast.Module([fn], []), 'x', 'exec'), ns)
    r = ns['_etf_ratio']({'Price/Earnings': .04, 'Price/Book': .1, '3 Year Earnings Growth': .2})
    assert round(r['Price/Earnings']) == 25 and round(r['Price/Book']) == 10 and r['3 Year Earnings Growth'] == .2
    assert ns['_etf_ratio']({'Price/Earnings': 25.0, 'Price/Book': .6}) == {'Price/Earnings': 25.0, 'Price/Book': .6}


def test_tab_never_calls_a_function_defined_below_it():
    """2026-12-23 — 탭이 그려진 뒤에 정의된 _close_fetch 를 불러 구성 종목이 조용히 비었다."""
    t = ast.parse(open(os.path.join(ROOT, 'dashboard.py'), encoding='utf-8').read())
    fns = {n.name: n for n in t.body if isinstance(n, ast.FunctionDef)}
    run = next(n.lineno for n in ast.walk(t) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
               and getattr(n.value.func, 'id', '') == '_tab_analysis')
    seen, todo = set(), ['_tab_analysis']
    while todo:
        f = todo.pop()
        if f in fns and f not in seen:
            seen.add(f)
            todo += [x.id for x in ast.walk(fns[f]) if isinstance(x, ast.Name)]
    assert '_close_fetch' in seen and not [f for f in seen if fns[f].lineno > run]


def test_site_check_reads_the_index_page_and_its_canary_works():
    per, pbr = LONG['indices']['코스피']['per'][-1][1], LONG['indices']['코스피']['pbr'][-1][1]
    s = S.parse_index(f'코스피\n밸류에이션\nPER 거래소 · 26.12\n{per:.1f}배\n2000년 이후\nPBR 거래소 · 26.12\n{pbr:.2f}배\n')
    assert all(x['ok'] for x in S.compare_index(s, LONG)) and S.canary_index(s, LONG) == []
    assert not any(x['ok'] for x in S.compare_index(S.parse_index('빈 화면'), LONG))


def test_휴장일은_갱신_지연으로_세지_않는다():
    import datetime as dt
    import ui_home as U
    f = lambda gen, *d: dict(generated=gen + ' KST', investor=dict(KOSPI=[dict(date=x) for x in d]))
    at = lambda *a: dt.datetime(*a)
    assert U.last_open(at(2027, 1, 1, 14, 0), f('2027-01-01 12:15', '2026-12-29', '2026-12-30')) == '2026-12-30'      # 12-31·1-1 휴장
    assert U.last_open(at(2027, 1, 4, 9, 0), {}) == '2026-12-30'                                                     # 기록을 못 읽어도 정해진 휴장일은 안다
    assert U.last_open(at(2027, 2, 9, 20, 0), f('2027-02-09 19:00', '2027-02-04', '2027-02-05')) == '2027-02-05'      # 설 연휴
    assert U.last_open(at(2027, 1, 5, 20, 0), f('2027-01-05 12:00', '2027-01-04')) == '2027-01-05'                    # 그날 받은 기록이 아직 없으면 거래일로 본다 → 늦으면 늦었다고 말한다
