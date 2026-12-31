"""실전 봇 점검 — '장 밖 건너뜀'을 정상 실행으로 세던 거짓 초록불 (2026-12-15)

사고: 봇이 12-08 09:10 이후 닷새(12-09·10·11·14·15) 동안 토스에 한 번도 닿지 않았는데
      점검은 계속 ✅ 였다. 날짜만 봤기 때문이다 — 장 밖 실행도
      '장 밖 2026-12-14 17:14 KST — 건너뜀' 으로 **날짜를 남긴다.**
      이걸 잡으라고 만든 live-heartbeat 는 같은 기간 Supabase 401 로 눈이 멀어 있었다.
"""
import datetime as dt

import pytest

import tools.known_answers as K


class _Live:
    """live_data 대역 — bot_last.txt 한 줄과 원장을 원하는 대로 준다."""

    def __init__(self, last_line='', ledger=None):
        self._line, self._led = last_line, ledger if ledger is not None else {}

    def text(self, name):
        assert name == 'bot_last.txt'
        return self._line

    def ledger(self):
        return self._led


def _one(part):
    for _area, q, fn in K.CHECKS:
        if part in q:
            return fn()
    raise KeyError(part)


@pytest.fixture
def at(monkeypatch):
    """기준 거래일을 고정한다 — 실행 시각에 따라 테스트가 흔들리지 않게. 기본은 '중지 아님'."""
    def _set(session='2026-12-15', live=None, paused=''):
        monkeypatch.setattr(K, '_kr_session', lambda: (session, '관측 종가'))
        monkeypatch.setattr(K, '_paused', lambda: paused)
        if live is not None:
            monkeypatch.setattr(K, '_live', lambda: live)
    return _set


# ───────────────────────── bot_last.txt ─────────────────────────

def test_장_밖_건너뜀은_실행으로_치지_않는다(at):
    """12-15 사고 재현 — 날짜(12-14)는 최신인데 장중 실행이 아니다."""
    at(session='2026-12-14',
       live=_Live('장 밖 2026-12-14 17:14 KST — 건너뜀(노트북은 살아 있음)\n'))
    ok, detail = _one('실제로 돌았는가')
    assert not ok, '장 밖 건너뜀이 정상 실행으로 통과했다 — 거짓 초록불이 되돌아왔다'
    assert '장중 실행이 아니다' in detail


def test_공개본_줄이_머리말보다_먼저_와도_장중_실행을_찾는다(at):
    """12-24~30 사고 — 원장 저장 때 공개본(publish_live)이 '평가액 스냅샷'을 머리말보다 먼저 찍어
    토스 접속·수량 대조는 초록인데 이 점검만 매일 빨간불이었다."""
    at(session='2026-12-30',
       live=_Live('  평가액 스냅샷 — KR 2026-12-29 기록(누적 6점)\n✅ 공개본 검사 통과(금액 없음)\n'
                  '🔴 실전 주문 봇 2026-12-30 · 🇰🇷 · 정규장\n  · 매수 없음\n'))
    ok, detail = _one('실제로 돌았는가')
    assert ok, detail


def test_공개본_줄만_있고_머리말이_없으면_실패(at):
    at(session='2026-12-30', live=_Live('  평가액 스냅샷 — KR 2026-12-29 기록\n'))
    ok, _ = _one('실제로 돌았는가')
    assert not ok


def test_장중_실행이면_통과(at):
    at(session='2026-12-15',
       live=_Live('🔴 실전 주문 봇 2026-12-15 · 🇰🇷 · 정규장\n  · 매수 없음\n'))
    ok, _ = _one('실제로 돌았는가')
    assert ok


def test_장중_실행이어도_날짜가_밀리면_실패(at):
    at(session='2026-12-15',
       live=_Live('🔴 실전 주문 봇 2026-12-11 · 🇰🇷 · 정규장\n'))
    ok, detail = _one('실제로 돌았는가')
    assert not ok and '2026-12-11' in detail


def test_모의_실행도_실행으로는_센다(at):
    """🧪 모의도 '돌긴 돌았다' — 실전이 아닌 건 live-heartbeat 가 따로 본다."""
    at(session='2026-12-15',
       live=_Live('🧪 모의 주문 봇 2026-12-15 · 🇰🇷 · 정규장\n'))
    ok, _ = _one('실제로 돌았는가')
    assert ok


def test_bot_last_없으면_통과시키지_않는다(at):
    at(session='2026-12-15', live=_Live(''))
    ok, detail = _one('실제로 돌았는가')
    assert not ok and '비공개 원장' in detail


# ───────────────────────── 원장 toss.at ─────────────────────────

def test_토스_접속이_멈추면_잡는다(at):
    """12-15 사고 그대로 — toss.at 이 12-08 에 멈춰 있다."""
    at(session='2026-12-15',
       live=_Live(ledger={'toss': {'at': '2026-12-08 09:10 KST'}}))
    ok, detail = _one('토스에 닿았는가')
    assert not ok, 'toss.at 이 닷새 멈춰 있는데 통과했다'
    assert '2026-12-08' in detail and '2026-12-15' in detail


def test_토스_접속이_최신이면_통과(at):
    at(session='2026-12-15',
       live=_Live(ledger={'toss': {'at': '2026-12-15 09:10 KST'}}))
    ok, _ = _one('토스에 닿았는가')
    assert ok


def test_토스_칸이_없으면_판정_생략(at):
    """토스 키를 안 쓰는 설치·첫 실행 전 — 없는 걸 실패로 적지 않는다."""
    at(session='2026-12-15', live=_Live(ledger={'KR': {'positions': {}}}))
    ok, detail = _one('토스에 닿았는가')
    assert ok and '판정 생략' in detail


def test_원장을_못_읽으면_통과시키지_않는다(at):
    at(session='2026-12-15', live=_Live(ledger={}))
    ok, detail = _one('토스에 닿았는가')
    assert not ok and '비공개 원장' in detail


# ───────────────────────── 계획된 운용 중지 ─────────────────────────
# 2026-12-15 — 12-15~31 노트북을 쓸 수 없다(live/pause.json). 그 기간에 매일 빨간불을 내면
#   사람이 빨간불을 무시하게 된다 — 거짓 초록불과 같은 고장이다.

def test_계획된_중지_중에는_빨간불을_내지_않는다(at):
    at(session='2026-12-15', paused='운영자 사정으로 노트북 실행 불가',
       live=_Live('장 밖 2026-12-14 17:14 KST — 건너뜀\n',
                  ledger={'toss': {'at': '2026-12-08 09:10 KST'}}))
    for q in ('실제로 돌았는가', '토스에 닿았는가'):
        ok, detail = _one(q)
        assert ok, q
        assert '계획된 운용 중지' in detail and 'pause.json' in detail, q


def test_중지가_끝나면_다시_빨간불(at):
    """until 이 지나면 _paused() 가 '' 를 준다 — 감시가 저절로 돌아와야 한다."""
    at(session='2026-12-15', paused='',
       live=_Live(ledger={'toss': {'at': '2026-12-08 09:10 KST'}}))
    ok, _ = _one('토스에 닿았는가')
    assert not ok


def test_pause_파일이_없으면_중지가_아니다(monkeypatch, tmp_path):
    """못 읽는 것을 중지로 치면 감시가 조용히 꺼진다. 기본값은 '감시 켜짐'이다."""
    monkeypatch.setattr(K, 'BASE', str(tmp_path))
    assert K._paused() == ''


def test_pause_판정은_live_heartbeat_와_같은_곳(monkeypatch, tmp_path):
    """규칙을 베껴 쓰지 않는다 — until 이하면 중지, 넘으면 아니다."""
    import json
    (tmp_path / 'live').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'live/pause.json').write_text(json.dumps(
        {'until': '2026-12-31', 'why': '운영자 사정'}), encoding='utf-8')
    monkeypatch.setattr(K, 'BASE', str(tmp_path))
    monkeypatch.setattr(K, 'datetime', _fixed_now(2026, 12, 20, 10, 0))
    assert K._paused() == '운영자 사정'
    monkeypatch.setattr(K, 'datetime', _fixed_now(2027, 1, 2, 10, 0))
    assert K._paused() == ''


# ───────────────────────── 기준 거래일 ─────────────────────────

def _fixed_now(y, m, d, hh, mm):
    class _DT(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(y, m, d, hh, mm, tzinfo=tz)
    return _DT


def test_기준일은_주말을_건너뛴다(monkeypatch, tmp_path):
    """시황 리포트가 없을 때의 달력 경로 — ui_home.last_session 과 같은 규칙이어야 한다.

    두 곳에 같은 규칙이 적혀 있다(known_answers 는 CI 에서 돌아야 해서 streamlit 을 끌고 올 수 없다).
    베껴 쓴 쪽이 조용히 갈라지지 않도록 여기서 못을 박는다.
    """
    pytest.importorskip('streamlit', reason='ui_home 이 streamlit 을 import 한다(정식 의존성)')
    import ui_home as U
    monkeypatch.setattr(K, 'BASE', str(tmp_path))          # market_report 없음 → 달력
    for y, m, d, hh, mm in [(2026, 12, 15, 10, 0), (2026, 12, 15, 16, 0),
                            (2026, 12, 13, 12, 0), (2026, 12, 14, 9, 0)]:
        monkeypatch.setattr(K, 'datetime', _fixed_now(y, m, d, hh, mm))
        got, src = K._kr_session()
        assert got == U.last_session(dt.datetime(y, m, d, hh, mm)), (y, m, d, hh, mm)
        assert '달력' in src


def test_휴장일엔_관측_종가를_쓴다(monkeypatch, tmp_path):
    """달력은 공휴일을 모른다. 관측 종가는 휴장일에 안 올라가므로 거짓 빨간불이 안 난다."""
    import json
    (tmp_path / 'results').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'results/market_report.json').write_text(json.dumps(
        {'latest_kr': {'facts': {'stocks': {'KR': {'asof': '2026-12-11'}}}}}), encoding='utf-8')
    monkeypatch.setattr(K, 'BASE', str(tmp_path))
    monkeypatch.setattr(K, 'datetime', _fixed_now(2026, 12, 15, 16, 0))   # 달력은 12-15
    got, src = K._kr_session()
    assert got == '2026-12-11' and src == '관측 종가'


def test_시황_리포트가_멈추면_기준으로_쓰지_않는다(monkeypatch, tmp_path):
    """리포트가 고장나 멈추면 기준도 멈춰 봇이 죽어도 조용히 통과한다 — 그건 막는다."""
    import json
    (tmp_path / 'results').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'results/market_report.json').write_text(json.dumps(
        {'latest_kr': {'facts': {'stocks': {'KR': {'asof': '2026-11-01'}}}}}), encoding='utf-8')
    monkeypatch.setattr(K, 'BASE', str(tmp_path))
    monkeypatch.setattr(K, 'datetime', _fixed_now(2026, 12, 15, 16, 0))
    got, src = K._kr_session()
    assert got == '2026-12-15' and '멈춰' in src
