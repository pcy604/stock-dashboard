"""실사이트 값 검증기(tools/site_check.py) — 화면 글자 파싱·비교·카나리. 네트워크 없이 고정 화면 글자로."""
import os, sys
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import site_check as S  # noqa: E402

TXT = open(os.path.join(ROOT, 'tests', 'fixtures', 'site_home.txt'), encoding='utf-8').read()
NOW = pd.Timestamp('2026-12-21 09:00')


@pytest.fixture(autouse=True)
def _buying(monkeypatch):
    """화면 예시는 봇이 매수하던 때의 것 — 매수 중지 상태는 아래 test_paused_wording 이 따로 본다."""
    monkeypatch.setattr(S, 'buy_paused', lambda: False)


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


def test_hero_current_close_is_checked():
    """신호 카드의 큰 숫자(지금)도 원자료와 맞춰 본다 — 2026-12-22 두 칸 구성."""
    s = S.parse_screen(TXT)
    assert s['now'] == {'코스피': 5150.48, '코스닥': 746.92} and s['kr_date'] == '12-18'
    r = {x['item']: x for x in S.compare(s, _truth(), NOW)}
    assert r['코스피 신호 카드 일간 종가']['ok']
    s['now']['코스피'] *= 1.03
    assert not {x['item']: x for x in S.compare(s, _truth(), NOW)}['코스피 신호 카드 일간 종가']['ok']


def test_parser_reads_what_hero_draws(monkeypatch):
    """문구를 바꾸면 여기서 먼저 깨진다 — 파서와 화면이 따로 놀지 않게 실제 hero 출력으로 읽는다."""
    import re
    import ui_home as U
    got = []
    monkeypatch.setattr(U, '_html', got.append)
    for d, word in (('2026-12-18', '확정'), ('2026-12-25', '진행 중')):
        got.clear()
        row = lambda lab, ok: dict(lab=lab, last=5150.48, ma=5050.4, rule_ok=ok, date=d)   # noqa: E731
        U.hero(dict(rows=[row('코스피', True), row('코스닥', False)], head='부분 허용 — 코스피 소속 종목만 신규 매수', tone='y'),
               {'코스피': dict(close=5173.41, gap=0.8), '코스닥': dict(close=750.0, gap=None)}, today='2026-12-22')
        h = got[0].split('</style>')[-1]
        t = re.sub(r'\n\s*\n+', '\n', re.sub(r'<[^>]+>', '', re.sub(r'</(div|h3|p)>|</span>(?=<span)', '\n', h)))
        s = S.parse_screen(t)
        assert word in t and s['week'] == d and s['head'].startswith('부분 허용 — 코스피')
        assert s['now'] == {'코스피': 5173.41, '코스닥': 750.0}
        assert s['rows']['코스피'] == {'close': 5150.48, 'ma': 5050.4, 'above': True} and not s['rows']['코스닥']['above']


def test_up_down_counts_are_checked_against_the_confirmed_close():
    v = {'asof': '2026-12-22', 'd1': {'m': {'breadth_all': {'up': 566, 'down': 684, 'flat': 60}}}}
    s = S.parse_screen('43%\n상승 566 · 보합 60 · 하락 684\n')
    assert s['updn'] == [566, 684]
    ok = lambda scr, vv, d: S.compare_updn(scr, vv, d)[0]['ok']
    assert ok(s, v, '2026-12-22')
    assert not ok({'updn': [524, 721]}, v, '2026-12-22')              # 마감 직후 값이 남아 있으면 잡는다
    assert not ok({'updn': None}, v, '2026-12-22') and not ok(s, None, '2026-12-22')
    assert ok({'updn': [1, 2]}, v, '2026-12-23')                      # 확정판이 나오기 전에는 비교하지 않는다


# ── 구글 로그인(2026-12-23) ──
U = 'https://stockstudian.streamlit.app/'
AUTH = 'https://accounts.google.com/o/oauth2/v2/auth?client_id=SECRETISH&redirect_uri={}&state=x'
GOOD = 'https%3A%2F%2Fstockstudian.streamlit.app%2Foauth2callback'


def _login(cb, last):
    return S.compare_login(S.parse_login([U + '~/+/auth/login?provider=t', AUTH.format(cb), last]), U)


def test_login_ok():
    assert all(r['ok'] for r in _login(GOOD, 'https://accounts.google.com/v3/signin/identifier?x=1'))


def test_login_catches_the_two_real_failures():
    """12-23 실제 사고 — 옛 주소로 돌아감 · redirect_uri_mismatch."""
    old = _login(GOOD.replace('stockstudian', 'stock-dashboard-old'), 'https://accounts.google.com/v3/signin/identifier')
    assert not old[0]['ok']
    assert not _login(GOOD, 'https://accounts.google.com/signin/oauth/error?authError=x')[1]['ok']
    assert S.canary_login(U) == []


def test_login_unreadable_is_failure_and_leaks_nothing():
    assert not any(r['ok'] for r in S.compare_login({'error': 'TimeoutError'}, U))
    assert 'SECRETISH' not in str(S.parse_login([AUTH.format(GOOD)]))


class _Pg:
    """접속 뒤 시간에 따라 달라지는 화면. frames = [(이 초부터, 로딩 표시 수, 글자)]"""
    def __init__(self, frames, clock):
        self.f, self.c = frames, clock

    async def wait_for_timeout(self, ms):
        self.c[0] += ms / 1000

    def locator(self, sel):
        cur = [x for x in self.f if x[0] <= self.c[0]][-1]

        class L:
            first = property(lambda s: s)
            async def count(s): return cur[1]
            async def inner_text(s, timeout=None): return cur[2]
        return L()


def _read(monkeypatch, frames, **k):
    import asyncio, time
    clock = [0.0]
    monkeypatch.setattr(time, 'monotonic', lambda: clock[0])
    return asyncio.run(S._read_main(_Pg(frames, clock), **k))


def test_slow_first_screen_is_waited_for(monkeypatch):
    """12-24 실제 사고 — 접속 직후 로딩 표시도 글자도 없는 순간에 읽어 '못 읽음'이 됐다."""
    assert S.screen_ready(TXT)
    txt, sec = _read(monkeypatch, [(0, 0, ''), (4, 1, '사용법'), (35, 1, TXT[:900]), (38, 0, TXT)])
    assert txt == TXT and 38 <= sec < 45


def test_screen_that_never_finishes_still_fails(monkeypatch):
    txt, sec = _read(monkeypatch, [(0, 0, '사용법')], limit=60)
    assert sec > 60 and not S.compare(S.parse_screen(txt), {}, S.pd.Timestamp('2026-12-24 10:00'))[0]['ok']


def test_paused_wording(monkeypatch):
    monkeypatch.setattr(S, 'buy_paused', lambda: True)
    t = TXT.replace('신규 매수 가능', '자동매매 매수 중지')
    bad = lambda x: [r for r in S.compare(S.parse_screen(x), _truth(5160.4, 748.1), NOW) if r['item'] == '판정 문구' and not r['ok']]
    assert not bad(t) and bad(TXT)
