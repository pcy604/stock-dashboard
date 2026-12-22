# -*- coding: utf-8 -*-
"""2026-12-22 — 08:40 주문 뒤 09:10 체결 확인이 통째로 빠졌는데 경보가 없었다."""
import importlib.util
from datetime import datetime
from pathlib import Path

_s = importlib.util.spec_from_file_location('srv_check', Path(__file__).resolve().parent.parent / 'server' / 'check.py')
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)

L = {'pending': {'a': {'at': '2026-12-22', 'o': {'name': '대한광통신'}}, 'b': {'at': '2026-12-21', 'o': {'name': '어제'}}}}


def at(h, m, d=22):
    return datetime(2026, 12, d, h, m, tzinfo=C.KST)


def test_flags_todays_unsettled_after_0920():
    assert C.unsettled(L, at(9, 30)) == ['대한광통신']


def test_silent_before_check_after_close_weekend_and_empty():
    assert C.unsettled(L, at(9, 0)) == []
    assert C.unsettled(L, at(16, 0)) == []
    assert C.unsettled({'pending': {'a': {'at': '2026-12-26', 'o': {}}}}, at(10, 0, 26)) == []
    assert C.unsettled({}, at(9, 30)) == [] and C.unsettled(None, at(9, 30)) == []


def test_alert_once_a_day(monkeypatch, tmp_path):
    import json
    sent = []
    monkeypatch.setattr(C.Path, 'home', classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(C, 'tg', lambda t: sent.append(t) or 'ok')

    class S:
        _sb = staticmethod(lambda: None)
        _remote = staticmethod(lambda sb, n: {'live/ledger.json': json.dumps(L)})
    assert '1건' in C.settle_alert(S, at(9, 30))
    C.settle_alert(S, at(10, 0))
    assert len(sent) == 1
