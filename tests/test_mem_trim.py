import mem_trim as M


def test_20초에_한_번만(monkeypatch):
    monkeypatch.setitem(M._state, 'at', 0.0)
    assert M.trim(100.0) and not M.trim(110.0) and M.trim(121.0)


def test_리눅스가_아니어도_죽지_않는다(monkeypatch):
    monkeypatch.setattr(M, '_libc', lambda: None)
    monkeypatch.setitem(M._state, 'at', 0.0)
    monkeypatch.setitem(M._state, 'tuned', False)
    M.tune()
    assert M.trim(1.0)


def test_급할_때는_연달아_불러도_매번_비운다():
    """2026-12-26 — 한국 주가표를 열 자리를 만들려고 네 번 비웠는데 간격 제한에 걸려 한 번도 비우지 않았고, 계산을 거절했다."""
    assert [M.trim(force=True) for _ in range(3)] == [True] * 3
    assert M.trim() is False                                   # 보통 호출은 그대로 간격을 지킨다


def test_연구실은_자리를_만들_때_간격_제한을_받지_않는다(monkeypatch):
    import ui_steps as X
    mb, calls = [700], []

    def trim(now=None, force=False):
        calls.append(force)
        mb[0] -= 120 if force else 0
        return force
    U = type('U', (), {})()
    U._panel = type('P', (), {'clear': staticmethod(lambda: None)})
    U._lab = type('L', (), {'clear': staticmethod(lambda: None), '__call__': lambda self, m: m})()
    monkeypatch.setattr(M, 'trim', trim)
    monkeypatch.setattr(X, 'rss_mb', lambda: mb[0])
    monkeypatch.setattr(X, 'limit_mb', lambda: 1000)
    monkeypatch.setattr(X.time, 'sleep', lambda s: None)
    monkeypatch.setitem(X._HELD, 'm', 'US')
    assert X._open(U, 'KR') == 'KR' and all(calls)
