"""H3 (2026-12-20 차니 승인) — 노트북은 계획표만 받는다. 원장은 건드리지 않는다."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import state_store as S  # noqa: E402


def _setup(tmp_path, monkeypatch, remote):
    monkeypatch.setattr(S, 'ROOT', tmp_path)
    monkeypatch.setattr(S, 'BASE', tmp_path / '.state_base')
    monkeypatch.setattr(S, '_sb', lambda: None)
    monkeypatch.setattr(S, '_remote', lambda sb, names=None: {n: remote[n] for n in (names or S.PRIVATE) if n in remote})
    (tmp_path / 'live').mkdir()
    (tmp_path / 'live' / 'ledger.json').write_text('LOCAL', encoding='utf-8')


def test_계획표만_받고_원장은_그대로(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {'live/plan_latest.json': 'NEW', 'live/plan_latest.md': 'NEWMD', 'live/ledger.json': 'REMOTE'})
    assert S.pull(['live/plan_latest.json', 'live/plan_latest.md']) == 0
    assert (tmp_path / 'live' / 'plan_latest.json').read_text(encoding='utf-8') == 'NEW'
    assert (tmp_path / 'live' / 'ledger.json').read_text(encoding='utf-8') == 'LOCAL'


def test_원격에_계획표가_없으면_실패(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {})
    with pytest.raises(RuntimeError):
        S.pull(['live/plan_latest.json'])


def test_모르는_파일은_거부(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {})
    with pytest.raises(RuntimeError):
        S.pull(['live/../secrets.toml'])
