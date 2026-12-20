"""live_data 원격 캐시 만료(2026-12-21) — 만료 없던 _MEM 이 옛 계획표를 며칠씩 보였다."""
import live_data as LD


def test_remote_cache_expires(monkeypatch):
    calls = []
    import sys, types
    fake = types.SimpleNamespace(ready=lambda: True, _sb=lambda: None,
                                 _remote=lambda sb, names: (calls.append(1) or {names[0]: f'v{len(calls)}'}))
    monkeypatch.setitem(sys.modules, 'state_store', fake)
    monkeypatch.setattr(LD, '_MEM', {})
    t = [1000.0]
    import time
    monkeypatch.setattr(time, 'time', lambda: t[0])
    assert LD._remote('x.json') == 'v1'
    assert LD._remote('x.json') == 'v1'          # 5분 안: 다시 안 읽는다
    t[0] += LD.TTL + 1
    assert LD._remote('x.json') == 'v2'          # 5분 뒤: 새 값
    assert len(calls) == 2


def test_remote_keeps_last_on_failure(monkeypatch):
    import sys, types, time
    state = {'ok': True}
    fake = types.SimpleNamespace(ready=lambda: True, _sb=lambda: None,
                                 _remote=lambda sb, names: ({names[0]: 'old'} if state['ok'] else {}))
    monkeypatch.setitem(sys.modules, 'state_store', fake)
    monkeypatch.setattr(LD, '_MEM', {})
    t = [0.0]
    monkeypatch.setattr(time, 'time', lambda: t[0])
    assert LD._remote('y.json') == 'old'
    state['ok'] = False; t[0] += LD.TTL + 1
    assert LD._remote('y.json') == 'old'         # 실패하면 직전 값 — 빈 화면보다 낫다
