"""계획된 운용 중지 중에는 봇 원장 산출물(pausable)의 낡음을 실패로 세지 않는다 — 중지가 끝나면 다시 센다(12-20)."""
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))


def _run(monkeypatch, why):
    import check_freshness_ci as C
    import data_freshness as F
    import live_heartbeat as H
    monkeypatch.setattr(H, 'paused', lambda today: why)
    monkeypatch.setattr(F, 'statuses', lambda only=None: [dict(path='live/public_perf.json', state='stale', date='2026-12-08',
                                                               age=12, max_age=8, note='12일 정지')])
    return C.by_job('live-plan')


def test_중지_중엔_초록(monkeypatch):
    assert _run(monkeypatch, '노트북 불가') == 0


def test_중지가_끝나면_빨강(monkeypatch):
    assert _run(monkeypatch, '') == 1


def test_중지_예외는_봇_원장_산출물만():
    import data_freshness as F
    assert {s['path'] for s in F.SOURCES if s.get('pausable')} == {'live/public_perf.json'}
