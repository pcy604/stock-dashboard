"""지수 화면 — 글로벌 마켓 14칸이 전부 **그 지수 자체의** 차트로 간다 (2026-12-22 차니: 코스피를 눌러도 코스피 차트가 아니었다)."""
import re

import pandas as pd

import ui_home as U
import ui_index as X


def _json(live=False, n=300, pre=False):
    ix = pd.bdate_range(end='2026-12-22', periods=n)
    ts = [int((t + pd.Timedelta(hours=9)).timestamp()) - 32400 for t in ix]
    c = [100 + i for i in range(n)]
    c[5] = None
    start = ts[-1] + (86400 if pre else 0)                # pre = 다음 장 개장 전(정규장 시간표가 이미 내일 것)
    return {'chart': {'result': [{'timestamp': ts, 'meta': {'gmtoffset': 32400, 'regularMarketTime': ts[-1] + (3600 if live else 23400),
                                                             'currentTradingPeriod': {'regular': {'start': start, 'end': start + 23400}}},
                                  'indicators': {'quote': [{'open': c, 'high': c, 'low': c, 'close': c}]}}]}}


def test_every_card_links_to_its_own_chart(monkeypatch):
    out = []
    monkeypatch.setattr(U, '_html', out.append)
    U.market_cards([dict(name=n, close=1.0) for n in U._CARD_ORDER])
    keys = re.findall(r"\?idx=(\w+)'", out[0])
    assert keys == [X.BY_NAME[n] for n in U._CARD_ORDER] and len(set(keys)) == 14
    assert '?sym=' not in out[0]
    assert X.SPEC['KOSPI'][1] == '^KS11' and X.SPEC['KOSDAQ'][1] == '^KQ11'


def test_codes_match_the_report_that_draws_the_cards():
    import market_report as R
    src = {n: s for s, n in R.INDICES + R.US_ASSETS}
    for name, code, *_ in X.SPEC.values():
        if name in src:
            assert src[name] == code, name


def test_parse_skips_null_and_flags_live_bar():
    d, live = X.parse_chart(_json())
    assert len(d) == 299 and not live and str(d.index[-1].date()) == '2026-12-22'
    assert X.parse_chart(_json(live=True))[1] and not X.parse_chart(_json(pre=True))[1]


def test_unfinished_week_is_labelled_with_the_last_real_day():
    d, _ = X.parse_chart(_json())
    w = X.bars(d, '주봉')
    assert str(w.index[-1].date()) == '2026-12-22' and w['Close'].iloc[-1] == d['Close'].iloc[-1]


def test_stats_are_honest_when_short():
    d, _ = X.parse_chart(_json(n=60))
    s = {a: b for a, b, _ in X.stats(d)}
    assert s['1년'] is None and s['200일선 대비'] is None and round(s['1일'], 3) == round((159 / 158 - 1) * 100, 3)
    b = {a: (v, u) for a, v, u in X.stats(d, bp=True)}
    assert b['1일'] == (100.0, 'bp')
