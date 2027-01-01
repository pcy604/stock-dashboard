"""'숫자 확인 중'은 점검이 틀렸거나 멈췄을 때만 — 통과했는데 늘 떠 있었다 (2026-12-22)."""
import ast
from pathlib import Path

import pandas as pd
import pytest

SRC = (Path(__file__).resolve().parents[1] / 'dashboard.py').read_text(encoding='utf-8')


def _word(rec):
    ns = {'pd': pd, '_site_check': lambda: rec}
    for f in ast.parse(SRC).body:
        if isinstance(f, ast.FunctionDef) and f.name in ('_site_check_state', '_site_check_word'):
            exec(compile(ast.Module([f], []), 'dashboard.py', 'exec'), ns)
    return ns['_site_check_word']()


def _at(minutes):
    return (pd.Timestamp.now(tz='UTC') - pd.Timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')   # tools/site_check.py 와 같은 모양


@pytest.mark.parametrize('rec, warn', [
    (dict(at=_at(20), results=[dict(item='a', ok=True)]), False),
    (dict(at=_at(20), results=[dict(item='a', ok=False)]), True),
    (dict(at=_at(11 * 60), results=[dict(item='a', ok=True)]), False),      # 실제 점검 간격 최대 10.6시간(최근 65회)
    (dict(at=_at(13 * 60), results=[dict(item='a', ok=True)]), True),
    ({}, True)])
def test_word_only_when_wrong_or_stopped(rec, warn):
    assert bool(_word(rec)) is warn


def test_login_failure_is_not_shown_as_a_number_problem():
    r = {'item': '구글 로그인 화면', 'kind': 'login', 'ok': False}
    assert _word({'at': _at(5), 'results': [r]}) == ''
    assert _word({'at': _at(5), 'results': [r, {'item': '코스피', 'ok': False}]}) != ''
