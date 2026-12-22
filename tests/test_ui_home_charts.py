"""종합 탭 차트 2×2 — 네 장이 같은 날짜 축 (2026-12-22 차니: "X축인 기간은 모두 동일해야 함").

옛 tests/test_ui_home_flow_chart.py 의 수급 약속(같은 자 · 마지막 날 숫자 · 잔차 이름 · 마감 확정치 우선)도 여기서 지킨다.
"""
import datetime as dt
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ui_home as U                                    # noqa: E402

TODAY = '2026-12-22'                                   # 화


def _days(a, b):
    x, e, out = dt.date.fromisoformat(a), dt.date.fromisoformat(b), []
    while x <= e:
        if x.weekday() < 5:
            out.append(str(x))
        x += dt.timedelta(days=1)
    return out


BR_D = [dict(date=d, up=40, down=50, flat=10) for d in _days('2026-11-02', '2026-12-22')]
BR_W = [dict(date=min(str(dt.date(2026, 7, 3) + dt.timedelta(days=7 * i)), TODAY), up=40, down=50, flat=10) for i in range(26)]
BR_M = [dict(date=d, up=40, down=50, flat=10) for d in ('2026-08-31', '2026-09-30', '2026-10-31', '2026-11-30', TODAY)]
IV = {mk: [{'date': d, '외국인': -1000 * k, '기관': 300 * k, '개인': 600 * k, '기타': 100 * k} for d in _days('2026-09-21', '2026-12-21')]
      for mk, k in (('KOSPI', 1), ('KOSDAQ', .1))}
DEP = [{'date': d, '신용잔고': 250000 + i} for i, d in enumerate(_days('2026-10-07', '2026-12-17'))]
STOCKS = [dict(market='KR', nh=[['2026-07-03', 1], ['2026-12-11', 1], ['2026-12-18', 1], ['2026-12-25', 1]], nl=['2026-10-16']),
          dict(market='KR', nh=[['2026-12-18', 1]], nl=[]), dict(market='US', nh=[['2026-12-18', 1]], nl=[])]
BR = {'d1': BR_D, 'w1': BR_W, 'm1': BR_M}


def _hilo(p):
    if p == 'd1':
        return {d: (3, 4) for d in _days('2026-11-10', TODAY)}, TODAY
    return U.hilo_series(STOCKS, 'KR', '2026-12-21', p), '2026-12-21'


def _cards(p, kr=True, **k):
    h, a = _hilo(p)
    out = U.charts(kr, p, BR[p], k.get('hilo', h), a, k.get('flow', IV), k.get('dep', DEP), today=TODAY)
    return out, re.split(r"(?=<div class='hm-card hm-box'>)", out)[1:]


def _tips(card):
    return re.findall(r"<i title='([^']+)' style='left:([\d.]+)%", card)


@pytest.mark.parametrize('p', ['d1', 'w1', 'm1'])
def test_four_charts_share_one_axis(p):
    _, cs = _cards(p)
    assert len(cs) == 4
    ax = [re.search(r"<div class='hm-xt'>.*?</div>", c).group(0) for c in cs]
    assert len(set(ax)) == 1, ax
    pos = {}                                            # 같은 날짜는 네 장에서 같은 자리
    for c in cs:
        for t, left in _tips(c):
            assert pos.setdefault(t.split(' · ')[0], left) == left


def test_axis_starts_where_every_series_exists():
    f = [([d for d in _days('2026-09-21', '2026-12-21')], True), ([d['date'] for d in DEP], False), ([b['date'] for b in BR_W], False)]
    w = U.chart_axis('w1', f, TODAY)
    assert w['keys'][0] == '2026-10-09' and w['keys'][-1] == '2026-12-25' and w['open'] == '2026-12-25'
    assert w['labels'][-1] == '12/22', '아직 안 온 금요일을 적으면 안 된다'
    m = U.chart_axis('m1', [f[0]], TODAY)
    assert m['keys'][0] == '2026-10', '9/21 부터 쌓인 9월 합계는 반쪽이라 뺀다'
    assert U.chart_axis('d1', [([b['date'] for b in BR_D], False)], TODAY)['keys'][0] == _days('2026-11-02', TODAY)[-30]


def test_us_history_reaches_26_weeks_and_draws_two_cards():
    out, cs = _cards('w1', kr=False, hilo={b['date'] if b['date'] != TODAY else '2026-12-25': (1, 2) for b in BR_W})
    assert len(cs) == 2 and '투자자별 순매수' not in out and '신용잔고' not in out
    assert len(_tips(cs[1])) == 26


def test_late_data_is_blank_not_zero():
    """신용잔고는 며칠 늦다 — 마지막 칸을 0 으로 그리거나 당겨 붙이지 않는다."""
    _, cs = _cards('d1')
    tips = [t for t, _ in _tips(cs[3])]
    assert not any(t.startswith(('2026-12-18', '2026-12-21', '2026-12-22')) for t in tips) and tips[-1].startswith('2026-12-17')
    assert '12-17까지' in cs[3] and '12-21까지' in cs[2]


def test_period_sum_for_flow_and_period_end_for_credit():
    _, cs = _cards('w1')
    t = dict((x.split(' · ')[0], x) for x, _ in _tips(cs[2]))
    assert '외국인 -5,500억' in t['2026-12-18 주']                       # -1,100 × 5일
    c = dict((x.split(' · ')[0], x) for x, _ in _tips(cs[3]))
    assert '25.0조' in c['2026-12-11 주']
    assert '주간 합계' in cs[2]


def test_hilo_month_counts_a_stock_once():
    m = U.hilo_series(STOCKS, 'KR', '2026-12-21', 'm1')
    assert m['2026-12'] == (2, 0) and m['2026-10'] == (0, 1) and m['2026-09'] == (0, 0)
    w = U.hilo_series(STOCKS, 'KR', '2026-12-21', 'w1')
    assert w['2026-12-18'] == (2, 0) and w['2026-12-25'] == (1, 0)


def test_missing_hilo_says_so():
    _, cs = _cards('d1', hilo={})
    assert '자료 준비 중' in cs[0] and 'hm-plot' not in cs[0] and 'hm-plot' in cs[1]


def test_flow_lanes_share_one_scale_and_say_the_last_day():
    _, cs = _cards('d1')
    svg = unquote(cs[2])
    hs = [float(x) for x in re.findall(r"<rect [^>]*height='([\d.]+)'", svg)]
    n = len(hs) // 3
    assert abs(hs[n] / hs[0] - .3) < .02 and abs(hs[2 * n] / hs[0] - .6) < .02
    big = re.sub('<[^>]+>', '', re.search(r"<div class='hm-big'>(.*?)</div>", cs[2]).group(1))
    assert '외국인 -1,100억' in big and '기관 +330억' in big


def test_market_split_and_residual_name():
    _, cs = _cards('d1')
    assert '코스피 · 코스닥 따로 보기' in cs[2] and '기타(잔차)' in cs[2] and '기타법인' not in cs[2]


def test_sealed_snapshot_wins_and_extends():
    """마감 확정치가 이긴다(2026-12-16). 수집기보다 먼저 확정된 날은 뒤에 붙인다 — 잠정치는 아니다."""
    seal = lambda d, **k: dict(sealed=k.get('sealed', True), flow={m: dict(date=d, 개인=1., 외국인=-9365., 기관=3., 기타=0., prov=k.get('prov', False)) for m in IV})  # noqa: E731
    a = U._flow_series(U._sealed_flow(IV, seal('2026-12-21')))
    assert a[-1] == ('2026-12-21', {'외국인': -18730., '기관': 6., '개인': 2.})
    b = U._flow_series(U._sealed_flow(IV, seal('2026-12-22')))
    assert b[-1][0] == '2026-12-22' and len(b) == len(a) + 1
    assert U._flow_series(U._sealed_flow(IV, seal('2026-12-22', prov=True)))[-1][0] == '2026-12-21'


def test_one_market_only_is_not_a_total():
    iv = {'KOSPI': IV['KOSPI'], 'KOSDAQ': IV['KOSDAQ'][:-1]}
    assert U._flow_series(iv)[-1][0] == '2026-12-18'


def test_every_drawn_chart_can_zoom():
    out, cs = _cards('d1')
    assert all(c.count("<details class='hm-zm'>") == 1 for c in cs)
    assert '확대' not in re.sub("<[^>]+>", '', out)                  # 글자는 CSS 로만 — 카드 글을 읽는 SNS 캡처에 섞이지 않게
    assert all('px' not in x for x in re.findall(r"class='yt' style='([^']+)'", out))   # 눈금은 비율이라야 확대해도 맞는다
