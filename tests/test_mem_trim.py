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


def test_급할_때는_연달아_불러도_매번_비운다(monkeypatch):
    """2026-12-26 — 한국 주가표를 열 자리를 만들려고 네 번 비웠는데 간격 제한에 걸려 한 번도 비우지 않았고, 계산을 거절했다."""
    import ui_steps as X
    n = []
    monkeypatch.setattr(M.gc, 'collect', lambda: n.append(1))
    for _ in range(3):
        X._sweep()
    assert len(n) == 3 and M.trim() is False                   # 보통 호출은 그대로 간격을 지킨다


def test_배포_직후_옛_mem_trim_으로도_계산한다(monkeypatch):
    """서버는 배포해도 앞서 읽은 모듈을 쥐고 있다. 화면이 옛 trim(now) 에 없는 인자를 부르면 계산이 전부 실패한다."""
    import ui_steps as X
    mb = [700]

    def old_trim(now=None):
        if M._state['at']:
            return False
        M._state['at'] = 1.0
        mb[0] -= 120
        return True
    U = type('U', (), {})()
    U._panel = type('P', (), {'clear': staticmethod(lambda: None)})
    U._lab = type('L', (), {'clear': staticmethod(lambda: None), '__call__': lambda self, m: m})()
    monkeypatch.setattr(M, 'trim', old_trim)
    monkeypatch.setattr(X, 'rss_mb', lambda: mb[0])
    monkeypatch.setattr(X, 'limit_mb', lambda: 1000)
    monkeypatch.setattr(X.time, 'sleep', lambda s: None)
    monkeypatch.setitem(X._HELD, 'm', 'US')
    assert X._open(U, 'KR') == 'KR'
