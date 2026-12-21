"""실사이트 값 검증기(tools/site_check.py) — 화면 글자 파싱·비교·카나리. 네트워크 없이 고정 화면 글자로."""
import os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import site_check as S  # noqa: E402

TXT = open(os.path.join(ROOT, 'tests', 'fixtures', 'site_home.txt'), encoding='utf-8').read()
NOW = pd.Timestamp('2026-12-21 09:00')


def _truth(kospi_1218=5150.48, kosdaq_1218=746.92):
    px = pd.read_parquet(os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet'))
    px = px[px.index <= '2026-12-18'].copy()
    px.loc[pd.Timestamp('2026-12-18'), ['KOSPI', 'KOSDAQ']] = [kospi_1218, kosdaq_1218]
    return {'코스피': {'daily': px['KOSPI'].dropna(), 'agree_max_pct': 0.01},
            '코스닥': {'daily': px['KOSDAQ'].dropna(), 'agree_max_pct': 0.01}}


def test_parse_reads_hero_not_status_bar():
    s = S.parse_screen(TXT)
    assert s['week'] == '2026-12-18'
    assert s['head'].startswith('신규 매수 가능 — ')
    assert s['rows']['코스피'] == {'close': 5160.4, 'ma': 5050.4, 'above': True}
    assert s['cards']['코스피']['dd'] == -43.5


def test_catches_intraday_close_on_screen():
    """12-21 실제 사고: 주봉 줄 5,160.40(장중) vs 종가 5,150.48 — 잡아야 한다."""
    r = {x['item']: x for x in S.compare(S.parse_screen(TXT), _truth(), NOW)}
    assert not r['코스피 주봉 종가']['ok']
    assert r['코스피 일간 종가']['ok'] and r['코스피 52주 고점 대비']['ok'] and r['판정 문구']['ok']


def test_all_ok_when_screen_matches():
    r = S.compare(S.parse_screen(TXT), _truth(5160.4, 748.1), NOW)
    bad = [x for x in r if not x['ok'] and '일간' not in x['item'] and '고점' not in x['item']]
    assert not bad, bad


def test_stale_week_fails_after_plan_time():
    t = TXT.replace('2026-12-18 주봉 기준', '2026-12-11 주봉 기준')
    r = {x['item']: x for x in S.compare(S.parse_screen(t), _truth(), NOW)}
    assert not r['주봉 기준 주']['ok']                    # 월요일 아침에 12-11 주봉 = 오늘 아침 사고


def test_lag_window_allows_previous_week():
    sat = pd.Timestamp('2026-12-19 12:00')                 # 토 계획표 전에는 지난주도 허용
    assert pd.Timestamp('2026-12-11') in S.allowed_weeks(sat)
    assert S.allowed_weeks(pd.Timestamp('2026-12-21 09:00')) == [pd.Timestamp('2026-12-18')]


def test_unreadable_is_failure():
    r = S.compare(S.parse_screen('빈 화면'), _truth(), NOW)
    assert r and not any(x['ok'] for x in r)


def test_canary_catches_planted_errors():
    assert S.canary(S.parse_screen(TXT), _truth(5160.4, 748.1), NOW) == []
