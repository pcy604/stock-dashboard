"""일부러 끈 워크플로(RETIRED)는 수동으로 꺼져 있을 때만 경보에서 빠진다(2026-12-29)."""
import importlib
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))


def _run(monkeypatch, wfs):
    P = importlib.import_module('platform_watch')

    def api(url, tok):
        if url.endswith('/actions/workflows?per_page=100'):
            return True, 200, {'workflows': wfs}
        return True, 200, {'workflow_runs': []}
    monkeypatch.setattr(P, '_api', api)
    monkeypatch.setattr(P, '_file_age_days', lambda p: 0)
    rows, bad, _ = P.workflows()
    return P, rows, dict(bad)


def test_retired_manual_off_is_not_an_alarm(monkeypatch):
    P, rows, bad = _run(monkeypatch, [
        dict(id=1, name='research-exhaustive', path='.github/workflows/research-exhaustive.yml', state='disabled_manually'),
        dict(id=2, name='daily-refresh', path='.github/workflows/daily-refresh.yml', state='disabled_manually'),
    ])
    assert 'research-exhaustive' in P.RETIRED
    assert 'research-exhaustive' not in bad              # 일부러 끈 것
    assert 'daily-refresh' in bad                        # 다른 워크플로가 꺼지면 그대로 잡는다
    assert any(r['name'] == 'research-exhaustive' and r['state'].startswith('retired') for r in rows)


def test_retired_but_inactivity_off_still_alarms(monkeypatch):
    _, _, bad = _run(monkeypatch, [
        dict(id=1, name='research-exhaustive', path='.github/workflows/research-exhaustive.yml', state='disabled_inactivity'),
    ])
    assert 'research-exhaustive' in bad


def test_known_answers_retired_only_when_manually_off(monkeypatch):
    import subprocess
    K = importlib.import_module('known_answers')

    class R:
        def __init__(self, out): self.stdout = out
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: R('disabled_manually\n'))
    assert K._ex_retired()
    monkeypatch.setattr(subprocess, 'run', lambda *a, **k: R('active\n'))
    assert K._ex_retired() is None                      # 다시 켜면 원래 점검
