"""사이트 자동 복구 — 멈춤만 고치고, 되풀이하지 않고, 못 보낸 알림을 잃지 않는가 (2026-12-22)"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tools.site_heal as H  # noqa: E402

NOW = datetime(2026, 12, 22, 11, 20, tzinfo=timezone.utc)


@pytest.fixture
def w(monkeypatch):
    s = dict(codes=[], after=200, restarts=0, past=[], sent=[], tg=True)

    def probe():
        return s['after'] if s['restarts'] else (s['codes'].pop(0) if len(s['codes']) > 1 else s['codes'][0])
    monkeypatch.setattr(H, 'probe', probe)
    monkeypatch.setattr(H, 'repairs', lambda now: s['past'])
    monkeypatch.setattr(H, 'restart', lambda now: s.update(restarts=s['restarts'] + 1))
    monkeypatch.setattr(H, 'notify', lambda t, sleep=None: s['tg'] and (s['sent'].append(t) or True))
    s['run'] = lambda st=None: H.step(st or {}, NOW, sleep=lambda x: None)
    return s


def test_멈추면_다시_켜고_알린다(w):
    w['codes'] = [503]
    out = w['run']()
    assert w['restarts'] == 1 and out['status'] == 'ok' and '자동으로 다시 켰습니다' in w['sent'][0]


@pytest.mark.parametrize('codes', [[200], [503, 502, 200], [0], [503, 0, 503, 503], [404]])
def test_정상_배포중_네트워크_문제는_건드리지_않는다(w, codes):
    w['codes'] = codes
    w['run']()
    assert not w['restarts'] and not w['sent']


@pytest.mark.parametrize('ago', [[10], [60, 300, 600]])
def test_횟수_제한에_걸리면_사람을_한_번만_부른다(w, ago):
    w['codes'], w['past'] = [503], [NOW - timedelta(minutes=m) for m in ago]
    st = w['run']()
    assert not w['restarts'] and st['status'] == 'down' and len(w['sent']) == 1 and 'Reboot' in w['sent'][0]
    w['run'](st)
    assert len(w['sent']) == 1, '같은 상태로 되풀이 알림'


def test_다시_켜도_안_살아나면_알린다(w):
    w['codes'], w['after'] = [502], 502
    assert w['run']()['status'] == 'down' and '살아나지 않았습니다' in w['sent'][0]


def test_못_보낸_알림은_다음에_다시_보낸다(w):
    w['codes'], w['tg'] = [503], False
    st = w['run']()
    assert st['pending']
    w['tg'], w['codes'], w['restarts'] = True, [200], 0
    assert w['run'](st)['pending'] == '' and w['sent'] == [st['pending']]


def test_실제_requirements_를_왕복한다():
    t = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    a = H.toggle(t)
    assert a != t and H.toggle(H.toggle(a)) == a and H.toggle(a) in (t, H.toggle(a))
    assert sum(x != y for x, y in zip(t.splitlines(), a.splitlines())) == 1
    with pytest.raises(RuntimeError):
        H.toggle('pandas\n')
