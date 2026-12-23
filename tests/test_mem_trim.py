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
