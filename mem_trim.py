"""화면을 다 그린 뒤 쓰지 않는 메모리를 서버에 돌려준다 (2026-12-22).

왜: 화면을 새로 그릴 때마다 몇십 MB 를 잠깐 쓰고 버리는데, 리눅스 기본 할당기는 그 빈 칸을 프로세스가 계속 쥔다.
  새로고침·배포가 겹치면 쌓여서(실측 빈 칸 150~260MB) 무료 서버의 메모리 한도에 닿는다.
"""
import ctypes
import gc
import threading
import time

GAP = 20                                        # 초 — 이보다 자주는 하지 않는다(gc 는 잠깐 화면을 멈춘다)
_lock = threading.Lock()
_state = {'at': 0.0, 'tuned': False}


def _libc():
    try:
        return ctypes.CDLL('libc.so.6')
    except OSError:                             # 윈도우·맥 — 할 일이 없다
        return None


def tune():
    """프로세스에 한 번. 스레드마다 따로 쥐는 창고 수를 2개로, 256KB 넘는 덩어리는 쓰고 바로 돌려주게."""
    if _state['tuned']:
        return
    _state['tuned'] = True
    c = _libc()
    if c is not None and hasattr(c, 'mallopt'):
        c.mallopt(-8, 2)                        # M_ARENA_MAX
        c.mallopt(-3, 256 * 1024)               # M_MMAP_THRESHOLD — 고정하면 자동으로 커지지도 않는다


def trim(now=None, force: bool = False) -> bool:
    """GAP 초에 한 번만. 했으면 True. force = 간격과 상관없이 지금(큰 주가표를 막 내려놓았을 때).

    2026-12-26: 부르는 쪽이 now 를 GAP 만큼 앞당겨 넘겨 간격을 피했는데, 그 앞당긴 시각이 저장돼 20초 안의 두 번째부터는 전부 건너뛰었다.
    """
    now = time.monotonic() if now is None else now
    with _lock:
        if not force and _state['at'] and now - _state['at'] < GAP:
            return False
        _state['at'] = now
    gc.collect()
    c = _libc()
    if c is not None and hasattr(c, 'malloc_trim'):
        c.malloc_trim(0)
    return True
