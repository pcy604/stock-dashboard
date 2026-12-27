"""첫 화면 속도 — 정답 점검 81개(약 30초)를 방문자 화면 안에서 돌리지 않는다 (2026-12-24)."""
import ast
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, 'dashboard.py'), encoding='utf-8').read()
TREE = ast.parse(SRC)


def _fn(name):
    return next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == name)


def test_known_answers_runs_only_on_the_admin_page():
    used = [n for n in ast.walk(TREE) if isinstance(n, (ast.Import, ast.ImportFrom)) and 'known_answers' in ast.dump(n)]
    f = _fn('_known_answers')
    assert used and all(f.lineno <= n.lineno <= f.end_lineno for n in used)
    calls = [n.lineno for n in ast.walk(TREE) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') in ('_known_answers', '_ops_counts')]
    top = [n for n in TREE.body if isinstance(n, ast.If) and getattr(n.test, 'id', '') == '_ADMIN']
    admin = [(n.body[0].lineno, n.body[-1].end_lineno) for n in top]
    funcs = [(n.lineno, n.end_lineno) for n in ast.walk(TREE) if isinstance(n, ast.FunctionDef)]
    office = SRC[:SRC.index('_UO.render(st, _ops_counts()')].count('\n') + 1          # 경영실(소유자 전용)
    for ln in calls:
        assert ln == office or any(a <= ln <= b for a, b in admin + funcs), f'{ln}행: 모든 방문자가 기다리는 자리'


def test_badge_reads_ci_result_and_refuses_stale(monkeypatch):
    f = _fn('_ops_counts')
    f.decorator_list = []
    checks = [dict(ok=False, area='한국 재무'), dict(ok=False, area='실전 봇'), dict(ok=True, area='x')]

    def run(hours):
        t = pd.Timestamp.now(tz='UTC').tz_localize(None) - pd.Timedelta(hours=hours)
        ns = dict(pd=pd, json=json, Path=str, load_json=lambda p: dict(generated=str(t)[:16], checks=checks))
        exec(compile(ast.Module([f], []), 'x', 'exec'), ns)
        return ns['_ops_counts']()[0]
    assert run(5) == 1 and run(72) is None          # 실전 봇 경보는 따로 · 낡은 기록을 '정상'으로 읽지 않는다
