"""2026-12-22 — 자가 복구가 주중에 실주문 계획표를 다시 만들면 안 된다(금요일 종가 규칙)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import auto_heal as H  # noqa: E402


def test_live_plan_is_never_redispatched():
    todo, manual = H.plan([dict(state='stale', job='live-plan', path='live/public_perf.json')], {})
    assert todo == [] and manual == ['live/public_perf.json']


def test_other_workflows_still_heal():
    todo, _ = H.plan([dict(state='stale', job='daily-refresh', path='x')], {})
    assert todo == ['daily-refresh']
