"""지수별·날짜별 보기 — 일봉 표에서 계산한 값이 리포트(market_internals)와 같은 식이고, 고른 조건을 지킨다 (2026-12-22)."""
import numpy as np
import pandas as pd
import pytest

import market_internals as MI
import market_panel as P


@pytest.fixture(scope='module')
def p(tmp_path_factory):
    rng = np.random.default_rng(3)
    ix = pd.bdate_range(end='2026-12-22', periods=420)
    syms = [f'{i:06d}' for i in range(160)]
    c = pd.DataFrame(10000 * np.exp(np.cumsum(rng.normal(0, .02, (420, 160)), axis=0)), index=ix, columns=syms).round()
    q = dict(dates=[str(d.date()) for d in ix], syms=syms, market='KR',
             meta={s: dict(name='종목' + s, mc=1e12 + i * 1e10, ind=f'업종{i % 9}', hm=f'묶음{i % 5}', th=[f'테마{i % 11}'],
                           grp=['코스피' if i % 3 else '코스닥']) for i, s in enumerate(syms)})
    q.update(Close=c, High=(c * 1.01).round(), Low=(c * .99).round())
    q['Volume'] = pd.DataFrame(np.tile(1000. + np.arange(160), (420, 1)), index=ix, columns=syms)
    raw = {k: (v.to_numpy('float32') if k in P.F else v) for k, v in q.items()}
    f = tmp_path_factory.mktemp('p') / 'panel_KR.npz'
    P.dump(raw, str(f))
    return P.parse(f.read_bytes())


def _report(p, upto=None):
    c, h, v, lo = (p[k].loc[:upto].astype('float64') for k in ('Close', 'High', 'Volume', 'Low'))
    k = c.iloc[-1] / p['Close'].astype('float64').iloc[-1]        # 과거 날짜의 시총 = 지금 시총 × 그날 주가 비율(2026-12-22)
    M = {s: dict(r, mc=r['mc'] * k[s]) for s, r in p['meta'].items()}
    return MI._pack(c, h, v, {s: (r['name'], r['mc']) for s, r in M.items()}, set(c.columns), lambda a: f'{a / 1e8:,.0f}억', 1e12,
                    lambda s: M[s]['ind'], 30, hm_of=lambda s: M[s]['hm'], themes_of=lambda s: M[s]['th'], lo=lo, lim=MI._LIM_KR)


@pytest.mark.parametrize('per', ['d1', 'w1', 'm1'])
@pytest.mark.parametrize('end', [None, '2026-10-15'])
def test_same_numbers_as_the_report(p, per, end):
    r, v = _report(p, end), P.view(p, '전체', end, per)
    want, got = (r if per == 'd1' else r['periods'][per]), v['m']
    for k in ('universe', 'breadth_all', 'sectors', 'megacaps', 'new_high_52w', 'new_low_52w', 'top', 'bottom', 'heatmap', 'themes_top', 'since', 'asof'):
        assert got[k] == want[k], k
    if per == 'd1':
        assert v['breadth'] == r['breadth_hist'] and v['hilo'] == {x['date']: (x['hi'], x['lo']) for x in r['hilo_hist']}
    else:
        assert v['breadth'] == r[{'w1': 'breadth_hist_w', 'm1': 'breadth_hist_m'}[per]]


def test_two_markets_add_up_to_the_whole(p):
    a, b, t = (P.view(p, g)['m']['breadth_all'] for g in ('코스피', '코스닥', '전체'))
    assert {k: a[k] + b[k] for k in t} == t


def test_past_day_does_not_see_the_future(p):
    q = dict(p, **{k: p[k].copy() for k in P.F})
    for k in P.F:
        q[k].loc['2026-10-16':p[k].index[-2]] = 1            # 마지막 날 종가만 남긴다 — 그날 시총을 거꾸로 셈하는 데 쓰인다
    assert P.view(p, end='2026-10-15') == P.view(q, end='2026-10-15')


def test_weekend_falls_back_to_the_last_session(p):
    assert P.view(p, end='2026-10-18')['asof'] == '2026-10-16'


def test_range_is_from_the_close_before_the_first_day(p):
    v = P.view(p, end='2026-12-18', start='2026-12-14')
    assert (v['k'], v['since'], v['first'], v['asof']) == (5, '2026-12-11', '2026-12-14', '2026-12-18')
    s = v['m']['top'][0]
    c = p['Close'][s['sym']]
    assert s['ret'] == round(float((c['2026-12-18'] / c['2026-12-11'] - 1) * 100), 1)
    assert P.view(p, end='2026-12-18', start='2026-12-18')['m']['breadth_all'] == P.view(p, end='2026-12-18')['m']['breadth_all']


def test_empty_when_not_enough_history(p):
    assert P.view(p, end='2025-06-02') == {}
    v = P.view(p, end='2026-12-19', start='2026-12-19')                # 토요일 하루 → 직전 거래일(금)
    assert (v['asof'], v['k']) == ('2026-12-18', 1)
    lo, hi = P.span(p)
    assert P.view(p, end=lo) and str(hi) == '2026-12-22'


def test_membership_lists_reject_broken_downloads():
    assert P.sp500(lambda: 'Symbol\nAAPL\n') == set()
    assert P.nasdaq(lambda: {'fields': ['cik', 'name', 'ticker', 'exchange'], 'data': [[1, 'a', 'AAPL', 'Nasdaq']]}) == set()
    assert 'BRK-B' in P.sp500(lambda: 'Symbol\nBRK.B\n' + '\n'.join(f'A{i}' for i in range(499)))


def test_korean_day_before_the_official_close_is_dropped(p):
    c = p['Close']
    assert P.settled(c, pd.Timestamp('2026-12-22 15:50')).index[-1] == pd.Timestamp('2026-12-21')
    assert len(P.settled(c, pd.Timestamp('2026-12-22 16:30'))) == len(P.settled(c, pd.Timestamp('2026-12-23 09:00'))) == len(c)


def test_past_market_cap_follows_that_days_price(p):
    v = P.view(p, end='2026-10-15')['m']['heatmap']
    c = p['Close'].astype('float64')
    for x in v[:20]:
        s = x['sym']
        assert x['mc'] == pytest.approx(p['meta'][s]['mc'] * c.at[pd.Timestamp('2026-10-15'), s] / c[s].iloc[-1] / 1e12, abs=.06)


def test_latest_file_is_the_same_as_the_picked_view(p):
    import json
    v = json.loads(json.dumps(P.latest(p), default=float))
    for k in ('d1', 'w1', 'm1'):
        assert v[k] == json.loads(json.dumps(P.view(p, '전체', None, k), default=float))


def test_index_facts_match_the_group_view(p):
    f = P.latest(p)['idx']
    for g in P.GROUPS[p['market']][1:]:
        b = P.view(p, g)['m']['breadth_all']
        assert (f[g]['up'], f[g]['down'], f[g]['flat']) == (b['up'], b['down'], b['flat'])
        w = [x[2] for x in f[g]['top']]
        assert w == sorted(w, reverse=True) and 0 < sum(w) <= 100.1
