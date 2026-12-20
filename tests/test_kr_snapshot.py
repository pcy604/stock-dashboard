# -*- coding: utf-8 -*-
"""단일 스냅샷과 그 날 드러난 6가지 정합성 결함 (2026-12-16).

하루에 같은 사실이 화면마다 다른 숫자로 나갔다. 아래는 그날 실물에서 가져온 숫자로
각 결함을 재현하고, 고친 코드가 실제로 막는지 본다. 바깥 서버 없이 돈다.
"""
import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import kr_snapshot as KS            # noqa: E402
import market_report as M           # noqa: E402
import market_narrate as N          # noqa: E402
import market_why as W              # noqa: E402


# ── #1 지수 등락률 — Yahoo 가 전일 봉을 비워 둔 날 ──────────────────────────
def test_a_hole_in_yesterdays_bar_does_not_shift_the_daily_change():
    """Yahoo ^KS11 의 2026-12-15 봉이 `close=null` 이었다.

    `.dropna()` 가 그 구멍을 지우니 `iloc[-2]` 가 12-14 가 되고,
    d1 = 5,039.69 / 5,131.24 - 1 = **-1.78%** 가 나왔다. 실제는 **+0.59%**
    (12-15 종가 5,010.04). 종가는 맞고 전일 종가가 틀린 사고라, 화면·쇼츠·시황이
    한목소리로 틀렸다 — 어디서도 어긋나 보이지 않아 더 오래 갔다.
    """
    import pandas as pd
    KI = _ki()
    #  실제 거래일 달력(= 네이버 수급이 기록한 장 열린 날). 12-15 는 장이 열렸다.
    KI._CAL = ['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-14', '2026-12-15', '2026-12-16']

    #  구멍이 난 모습 그대로: 12-15 가 아예 없다(dropna 뒤의 시계열)
    holed = pd.Series([5064.32, 5131.24, 5039.69],
                      index=pd.to_datetime(['2026-12-11', '2026-12-14', '2026-12-16']))
    assert KI.prev_close(holed, '^KS11') == (None, None), '구멍을 못 보고 12-14 를 전일이라고 집었다'
    assert KI.check_gaps(holed) and '2026-12-15' in KI.check_gaps(holed)[0]

    #  네이버처럼 12-15 가 있으면 그대로 쓴다
    whole = pd.Series([5064.32, 5131.24, 5010.04, 5039.69],
                      index=pd.to_datetime(['2026-12-11', '2026-12-14', '2026-12-15', '2026-12-16']))
    pv, pvd = KI.prev_close(whole, '^KS11')
    assert (pv, pvd) == (5010.04, '2026-12-15')
    assert round((5039.69 / pv - 1) * 100, 2) == 0.59
    assert KI.check_gaps(whole) == []


def test_a_holiday_is_not_mistaken_for_a_hole():
    """공휴일을 결손이라 부르면 안 된다 — 달력에 없는 날은 애초에 거래일이 아니다.

    영업일 수로만 재던 옛 방식은 여기서 틀린다: 2026-12-14(월) 가 휴장이면 12-11 → 12-15 는
    영업일로 2일이라 '구멍' 으로 읽힌다. 거래일 달력에는 12-14 가 없으니 구멍이 아니다.
    """
    import pandas as pd
    KI = _ki()
    KI._CAL = ['2026-12-10', '2026-12-11', '2026-12-15', '2026-12-16']      # 12-14 휴장
    s = pd.Series([5064.32, 5010.04], index=pd.to_datetime(['2026-12-11', '2026-12-15']))
    assert KI.prev_close(s, '^KS11') == (5064.32, '2026-12-11')
    assert KI.check_gaps(s) == []


def test_a_weekend_is_not_a_hole_even_without_a_calendar():
    """달력이 없는 환경(처음 돌릴 때)에서도 금 → 월 은 그냥 하루다."""
    import pandas as pd
    KI = _ki()
    KI._CAL = []
    s = pd.Series([1.0, 2.0], index=pd.to_datetime(['2026-12-11', '2026-12-14']))   # 금 → 월
    assert KI.prev_close(s, 'x')[0] == 1.0


def _ki():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
    import kr_index as KI
    return KI


# ── #4 요일 ────────────────────────────────────────────────────────────────
def test_last_friday_never_returns_today_on_a_friday():
    """주봉은 그 주가 끝나야 확정된다 — 금요일에 '지난 금요일' 은 일주일 전이다."""
    assert KS.last_friday('2026-12-16') == '2026-12-11'      # 수 → 직전 금
    assert KS.last_friday('2026-12-11') == '2026-12-04'      # 금 → 일주일 전 금
    assert KS.last_friday('2026-12-14') == '2026-12-11'      # 월
    for d in ('2026-12-11', '2026-12-04', '2026-11-27'):
        assert KS.dow(d) == '금'


def test_the_plan_basis_states_its_real_weekday():
    """쇼츠 6컷이 `2026-12-14 금요일 종가 확정` 으로 나갔다 — 12-14 는 월요일이다."""
    assert KS.dow('2026-12-14') == '월'
    assert KS.dow('2026-12-11') == '금'


# ── #5 상승/하락 비율 ───────────────────────────────────────────────────────
def test_the_down_ratio_is_counted_not_subtracted():
    """상승 445 · 하락 800 · 보합 46 · 전체 1,291 — 그날 실물.

    화면은 '상승 34%'(= 445/1,291), 시황은 '하락 64%'(= 100 - 445/1,245)였다.
    더하면 98 이다. 분모가 둘이었고, 하락은 **빼서** 만들었다 — 그 뺄셈이 보합 46종을
    통째로 하락으로 넘겼다.
    """
    hist = [dict(date=f'2026-12-{d:02d}', up=445, down=800, flat=46) for d in range(1, 17)]
    bc = M.breadth_context(hist)
    assert bc['today'] == 34 and bc['down'] == 62 and bc['flat'] == 4
    assert bc['today'] + bc['down'] + bc['flat'] == 100, '세 비율이 100 이 안 된다'
    assert bc['universe'] == 1291 and '전체' in bc['denom_txt']
    #  옛 방식(100 - 상승)이라면 66 이 나온다 — 그 값이 다시 나오면 안 된다
    assert bc['down'] != 100 - bc['today']

    f = dict(kind='kr', ctx=dict(breadth=bc), indices=[
        dict(sym='^KS11', name='코스피', d1=0.59, close=5039.69)], stocks={}, us={})
    says = N.breadth(f) if hasattr(N, 'breadth') else None
    if says is None:                      # 함수 이름이 다르면 summary 로 본다
        says = N.summary(f) if hasattr(N, 'summary') else ''
    if '내렸고' in says:
        assert '62%' in says, f'서술이 다시 뺄셈을 쓴다 — {says}'


# ── #6 기사 방향 ────────────────────────────────────────────────────────────
#  그날 실제로 수집된 코스피 마감 기사 다섯 (results/market_report.json 의 narrative.why)
_ARTICLES = [
    'AI 규제 우려에…코스피, 5000선 턱걸이 마감',
    '4800대에서 돌아선 코스피...반도체 매수에 5000대 회복 [마감시황]',
    '코스피, 장 초반 3% 급락 딛고 반등…5039.69 마감',
    '코스피, AI반도체 저가매수 유입에 5000선 회복 마감',
    '[마감 시황] 코스피, 2%대 급락 출발 딛고 0.59% 상승 반전…5,039.69 마감',
]


def test_an_up_day_cites_an_article_that_says_the_market_rose():
    """코스피 +0.59% 인 날에 'AI 규제 우려에…턱걸이 마감' 이 재료로 뽑혔다.

    방향 게이트는 **반대 방향만 버렸다** — '턱걸이' 는 상승도 하락도 아니라 그냥 통과한다.
    같은 목록에 '0.59% 상승 반전' 기사가 있는데도. 이제 **같은 방향을 먼저** 고른다.
    """
    items = [dict(title=t, source='-', url='', date='12-16 15:40') for t in _ARTICLES]
    hit = W._pick(items, ('코스피',), 1, prefer=W._CAUSE)
    assert hit is not None
    assert any(w in hit['title'] for w in W._UPW), \
        f'오른 날인데 오른 이야기를 하지 않는 기사를 골랐다 — {hit["title"]}'
    #  반대 방향은 여전히 버린다
    only_down = [dict(title='코스피 급락 마감', source='-', url='', date='')]
    assert W._pick(only_down, ('코스피',), 1) is None


def test_articles_from_another_day_are_dropped():
    """창(hours)은 실행 시각에 매달려 있다. 리포트가 다루는 **장의 날짜**로 자른다."""
    import market_why
    src = '''<?xml version="1.0"?><rss><channel>
      <item><title>코스피, 0.59% 상승 반전 마감 - 데이터투자</title><source>데이터투자</source>
        <link>u1</link><pubDate>Wed, 16 Dec 2026 06:40:00 GMT</pubDate></item>
      <item><title>코스피, 2.7% 급락 마감 어제의 이야기 - 어제신문</title><source>어제신문</source>
        <link>u2</link><pubDate>Tue, 15 Dec 2026 06:40:00 GMT</pubDate></item>
    </channel></rss>'''

    class _R:
        content = src.encode()

        def raise_for_status(self):
            pass

    old = market_why.requests.get
    market_why.requests.get = lambda *a, **k: _R()
    try:
        both = market_why._rss('코스피 마감', hours=24 * 30)
        oneday = market_why._rss('코스피 마감', hours=24 * 30, on='2026-12-16')
    finally:
        market_why.requests.get = old
    assert len(both) == 2, both
    assert [x['title'] for x in oneday] == ['코스피, 0.59% 상승 반전 마감'], oneday


# ── 스냅샷 전체 ─────────────────────────────────────────────────────────────
def _fake_tree(tmp, *, prov=False):
    os.makedirs(os.path.join(tmp, 'results'), exist_ok=True)
    os.makedirs(os.path.join(tmp, 'live'), exist_ok=True)
    rep = dict(latest_kr=dict(facts=dict(
        indices=[dict(name='코스피', sym='^KS11', date='2026-12-16', close=5039.69,
                      prev_close=5010.04, prev_date='2026-12-15', d1=0.59),
                 dict(name='코스닥', sym='^KQ11', date='2026-12-16', close=732.52,
                      prev_close=740.52, prev_date='2026-12-15', d1=-1.08)],
        internals_kr=dict(asof='2026-12-16', universe=1291, basis='시총 1,000억+',
                          breadth_all=dict(up=445, down=800, flat=46),
                          new_high_52w=dict(n=3, n_intraday=9, n_reversed=6, universe=1291,
                                            top=[], reversed_top=[]),
                          new_low_52w=dict(n=24)))))
    json.dump(rep, open(os.path.join(tmp, 'results', 'market_report.json'), 'w'), ensure_ascii=False)
    json.dump(dict(investor={'KOSPI': [dict(date='2026-12-16', 개인=-2021.0, 외국인=-9365.0,
                                            기관=2145.0, 기타=9241.0, prov=prov)],
                             'KOSDAQ': [dict(date='2026-12-16', 개인=3601.0, 외국인=-3144.0,
                                             기관=-535.0, 기타=78.0, prov=prov)]}),
              open(os.path.join(tmp, 'results', 'kr_flow.json'), 'w'), ensure_ascii=False)
    json.dump(dict(date='2026-12-15', stocks=[
        dict(market='KR', sym='000001', nh=[['2026-12-11', 1.0], ['2026-12-18', 1.0]], nl=[])]),
        open(os.path.join(tmp, 'results', 'perf_latest.json'), 'w'), ensure_ascii=False)
    json.dump(dict(made='2026-12-15', price_basis='2026-12-14'),
              open(os.path.join(tmp, 'live', 'plan_public.json'), 'w'), ensure_ascii=False)


@pytest.fixture
def snap(monkeypatch):
    tmp = tempfile.mkdtemp()
    _fake_tree(tmp)
    monkeypatch.setattr(KS, 'BASE', tmp)
    from datetime import datetime
    return KS.build(fetch_flow=False, now=datetime(2026, 12, 16, 17, 0, tzinfo=KS.KST))


def test_the_snapshot_states_what_the_change_is_measured_against(snap):
    """등락률 옆에 **무엇 대비인지**를 같이 싣는다 — 이게 없어서 12-15 결손을 아무도 못 봤다."""
    ks = snap['indices']['코스피']
    assert (ks['d1'], ks['prev_date'], ks['prev_close']) == (0.59, '2026-12-15', 5010.04)
    assert snap['indices']['코스닥']['d1'] == -1.08
    assert snap['sealed'] is True and snap['asof'] == '2026-12-16'


def test_one_breadth_denominator_for_everyone(snap):
    b = snap['breadth']
    assert (b['up_pct'], b['down_pct'], b['flat_pct']) == (34.5, 62.0, 3.6)
    assert b['denom'] == 'universe' and b['universe'] == 1291


def test_stocks_kr_does_not_shadow_internals(monkeypatch):
    """2026-12-17 사고 재현 — stocks.KR 이 같이 있으면 그걸 먼저 집었다.

    stocks.KR 의 breadth_all 은 전 종목(2,653종) 개수인데 universe 는
    시총 1,000억+ 필터(1,303종)라 up_pct 가 101.4% 로 봉인됐고,
    new_high_52w 가 없어 hilo 일간이 비었다. 재료는 internals_kr 이다.
    """
    tmp = tempfile.mkdtemp()
    _fake_tree(tmp)
    p = os.path.join(tmp, 'results', 'market_report.json')
    rep = json.load(open(p))
    rep['latest_kr']['facts']['stocks'] = dict(KR=dict(
        asof='2026-12-16', universe=1303, basis='d1',
        breadth_all=dict(up=1321, down=1186, flat=146, limit_up=6, limit_down=0)))
    json.dump(rep, open(p, 'w'), ensure_ascii=False)
    monkeypatch.setattr(KS, 'BASE', tmp)
    from datetime import datetime
    s = KS.build(fetch_flow=False, now=datetime(2026, 12, 16, 17, 0, tzinfo=KS.KST))
    b = s['breadth']
    assert (b['up'], b['universe'], b['up_pct']) == (445, 1291, 34.5)
    assert s['hilo']['daily']['n'] == 3


def test_the_flow_is_one_sealed_row_with_a_total(snap):
    """세 화면이 저마다 읽던 숫자를 한 벌로. 합계도 여기서 한 번만 더한다."""
    fl = snap['flow']
    assert fl['KOSPI']['외국인'] == -9365.0 and fl['KOSDAQ']['외국인'] == -3144.0
    assert fl['합계']['외국인'] == -12509.0
    assert not any(v.get('prov') for v in fl.values() if isinstance(v, dict))


def test_a_provisional_flow_is_announced_not_passed_off_as_final(monkeypatch):
    """12-16 의 kr_flow.json 은 12:58 KST 생성 — 장중 값이었는데 아무 표시가 없었다."""
    tmp = tempfile.mkdtemp()
    _fake_tree(tmp, prov=True)
    monkeypatch.setattr(KS, 'BASE', tmp)
    from datetime import datetime
    s = KS.build(fetch_flow=False, now=datetime(2026, 12, 16, 17, 0, tzinfo=KS.KST))
    assert any('잠정' in w for w in s['warnings']), s['warnings']


def test_the_weekly_high_never_labels_an_unfinished_week_as_final(snap):
    """perf 날짜가 12-15 인데 마지막 주 라벨이 `2026-12-18` 이었다 — 아직 오지 않은 금요일이다."""
    w = snap['hilo']['weekly']
    assert w['week'] == '2026-12-11', w
    assert w['in_progress']['week'] == '2026-12-18'
    assert '2026-12-18' not in [x[0] for x in w['series']]
    assert any('진행 중' in m for m in snap['warnings'])


def test_daily_and_weekly_highs_are_told_apart(snap):
    """쇼츠 2컷 '주간 신고가 28' 과 5컷 '52주 신고가 9' 가 같은 것의 다른 값으로 읽혔다."""
    d, w = snap['hilo']['daily'], snap['hilo']['weekly']
    assert d['label'] != w['label'] and '주간' in w['label']
    assert (d['n'], d['n_intraday'], d['n_reversed']) == (3, 9, 6), d


def test_a_basis_that_is_not_friday_is_not_called_friday(snap):
    b = snap['basis']
    assert (b['price_basis'], b['price_basis_dow'], b['is_friday']) == ('2026-12-14', '월', False)
    assert b['last_friday'] == '2026-12-11'
    assert any('금요일이 아니다' in m for m in snap['warnings'])

def test_a_change_rate_without_a_previous_close_is_dropped_not_copied(monkeypatch):
    """리포트에 **전일 종가 없이 d1 만** 있으면 그 d1 은 버린다 — '무엇 대비' 를 모르는 숫자다.

    2026-12-16 실측 — CI 가 성공했는데 스냅샷에 `prev_close: None` 과 `d1: -1.78` 이 같이
    실렸다. 그날 돌아간 것이 미국 리포트라 `latest_kr` 이 **옛 코드로 만든 값**이었다.
    """
    tmp = tempfile.mkdtemp()
    _fake_tree(tmp)
    rep = json.load(open(os.path.join(tmp, 'results', 'market_report.json'), encoding='utf-8'))
    rep['latest_kr']['facts']['indices'] = [
        dict(name='코스피', sym='^KS11', date='2026-12-16', close=5039.69,
             prev_close=None, prev_date=None, d1=-1.78)]
    json.dump(rep, open(os.path.join(tmp, 'results', 'market_report.json'), 'w'), ensure_ascii=False)
    monkeypatch.setattr(KS, 'BASE', tmp)
    from datetime import datetime
    s = KS.build(fetch_flow=False, now=datetime(2026, 12, 16, 17, 0, tzinfo=KS.KST))
    assert s['indices']['코스피']['d1'] is None, '전일 없는 등락률을 그대로 실었다'
    assert any('d1 만 있어' in w for w in s['warnings']), s['warnings']


def test_the_snapshot_counts_the_index_itself_rather_than_copying_the_report(monkeypatch):
    """지수는 **네이버 일봉에서 직접** 센다 — 리포트의 한국 칸은 묵을 수 있다.

    리포트가 틀린 값을 들고 있어도(-1.78%) 스냅샷은 제 눈으로 센 +0.59% 를 적어야 한다.
    정본이 캐시를 베끼면 정본이 아니다.
    """
    import pandas as pd
    ki = _ki()
    idx = pd.to_datetime(['2026-12-%02d' % d for d in (8, 9, 10, 11, 15, 16)])
    ser = pd.Series([4900.0, 4950.0, 4980.0, 5000.0, 5010.04, 5039.69], index=idx)
    monkeypatch.setattr(ki, 'series', lambda sym: ser)
    monkeypatch.setattr(ki, 'trading_days', lambda path=None: [str(d.date()) for d in idx])
    warn = []
    rep = dict(indices=[dict(name='코스피', sym='^KS11', date='2026-12-16', close=5039.69,
                             prev_close=None, prev_date=None, d1=-1.78)])
    out = KS._indices(rep, warn, fetch=True)
    assert out['코스피']['src'] == 'naver', out['코스피']
    assert out['코스피']['d1'] == 0.59, out['코스피']
    assert out['코스피']['prev_date'] == '2026-12-15', out['코스피']


def test_a_stale_breadth_is_announced_not_mixed_in_silently(monkeypatch):
    """지수는 오늘인데 **시장 폭은 어제**면 그렇게 적는다 — 한 스냅샷에 두 날짜가 섞인다.

    2026-12-16 — 지수를 네이버에서 직접 세게 고친 뒤, 시장 폭·52주 신고가는 여전히
    저장된 한국 리포트에서 온다. 그 리포트가 안 돌았으면 조용히 어제 값이 실린다.
    """
    from datetime import datetime
    tmp = tempfile.mkdtemp()
    _fake_tree(tmp)
    rep = json.load(open(os.path.join(tmp, 'results', 'market_report.json'), encoding='utf-8'))
    rep['latest_kr']['facts']['internals_kr']['asof'] = '2026-12-15'       # 어제 것
    json.dump(rep, open(os.path.join(tmp, 'results', 'market_report.json'), 'w'), ensure_ascii=False)
    monkeypatch.setattr(KS, 'BASE', tmp)
    s = KS.build(fetch_flow=False, now=datetime(2026, 12, 16, 17, 0, tzinfo=KS.KST))
    assert s['internals_stale'] is True and s['internals_asof'] == '2026-12-15'
    assert any('묵었다' in w for w in s['warnings']), s['warnings']


def test_an_old_shaped_new_high_block_is_not_passed_off_as_closing_highs(monkeypatch):
    """종가/장중 구분이 없는 옛 형식이면 **'종가 신고가' 라고 부르지 않는다**.

    그 수(9종)에는 장중에 찍고 밀린 안랩(-10.9%)이 들어 있다 — 12-16 사고 그대로다.
    """
    from datetime import datetime
    tmp = tempfile.mkdtemp()
    _fake_tree(tmp)
    rep = json.load(open(os.path.join(tmp, 'results', 'market_report.json'), encoding='utf-8'))
    rep['latest_kr']['facts']['internals_kr']['new_high_52w'] = dict(n=9, universe=1291, top=[])
    json.dump(rep, open(os.path.join(tmp, 'results', 'market_report.json'), 'w'), ensure_ascii=False)
    monkeypatch.setattr(KS, 'BASE', tmp)
    s = KS.build(fetch_flow=False, now=datetime(2026, 12, 16, 17, 0, tzinfo=KS.KST))
    assert '종가' not in s['hilo']['daily']['label'] or '구분 없는' in s['hilo']['daily']['label'], \
        s['hilo']['daily']['label']
    assert any('옛 형식' in w for w in s['warnings']), s['warnings']



def test_한_화면_두_날짜면_상자_위에_날짜를_박는다():
    import ui_home as UH
    assert UH._date_guard('2026-12-18', True, 'd1', snap={'asof': '2026-12-18'}) == ''
    w = UH._date_guard('2026-12-17', True, 'd1', snap={'asof': '2026-12-18'})
    assert '2026-12-17' in w and '2026-12-18' in w
    assert UH._date_guard('2026-12-17', False, 'd1', snap={'asof': '2026-12-18'}) == '', '미국판에는 한국 스냅샷을 대지 않는다'
    assert UH._date_guard('2026-12-17', True, 'w1', snap={'asof': '2026-12-18'}) == '', '주간·월간은 기간 표시가 따로 있다'
