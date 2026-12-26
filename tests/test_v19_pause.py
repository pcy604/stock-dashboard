# -*- coding: utf-8 -*-
"""v1.9 신규·추가 매수 일시 중지 — 매수만 막고 매도는 그대로인가 (네트워크·주문 없음)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'live')); sys.path.insert(0, str(ROOT / 'tools'))
import bot as B
import plan as PL
import publish_live as PUB
import v19_pause as PZ


def _file(tmp_path, monkeypatch, text):
    f = tmp_path / 'p.json'
    if text is not None:
        f.write_text(text, encoding='utf-8')
    monkeypatch.setattr(PZ, 'FILE', f)


@pytest.mark.parametrize('text,on', [(None, False), ('{"paused": false}', False), ('{"paused": true, "why": "x"}', True),
                                     ('{깨짐', True), ('{}', True), ('[]', True)])
def test_스위치_읽기_모르면_사지_않는다(tmp_path, monkeypatch, text, on):
    _file(tmp_path, monkeypatch, text)
    assert bool(PZ.why()) is on


def _run(monkeypatch, tmp_path, phase='reg'):
    """보유 3종(손절 대상 · RS 탈락 · 불타기 조건) + 신규 1종을 모의로 돌려 보고문을 받는다."""
    from datetime import datetime
    today = str(datetime.now(B.KST).date())
    pos = lambda px, **k: dict(dict(shares=3, avg=10000, first_px=10000, peak=px, stop=8000, last_px=px, opened='2026-11-10', adds=0), **k)
    led = dict(US=dict(cash_krw=0, positions={}), KR=dict(cash_krw=3_000_000, positions={
        '000002': pos(10000, name='손절종목'), '000003': pos(10000, name='탈락종목'), '000004': pos(11500, name='불타기종목')}))
    plan = dict(made=today, index=dict(KR=dict(ok=True), KQ=dict(ok=True)), sleeves=dict(KR=dict(
        buys=[dict(sym='000001', name='신규종목', ref_px=10000, rs=99, why='흑자전환')], exits=[dict(sym='000003', rs=50)])))
    (tmp_path / 'l.json').write_text(json.dumps(led), encoding='utf-8'); (tmp_path / 'pl.json').write_text(json.dumps(plan), encoding='utf-8')
    for k, v in dict(LEDGER=tmp_path / 'l.json', PLAN=tmp_path / 'pl.json', XFER=tmp_path / 'none.json').items():
        monkeypatch.setattr(B, k, v)
    monkeypatch.setattr(B, 'is_live', lambda: False); monkeypatch.setattr(B, '_keys', lambda: (None, None))
    monkeypatch.setattr(B, 'other_lab', lambda: ({}, 0)); monkeypatch.setattr(B, 'board', lambda: {})
    monkeypatch.setattr(B, 'last_closes', lambda s: {'000001': (10000., today), '000002': (7000., today), '000003': (10000., today), '000004': (11500., today)})
    out = []
    monkeypatch.setattr(B, '_done', lambda msg, *a, **k: out.extend(msg))
    B.run(phase=phase)
    return out


@pytest.mark.parametrize('phase', ['pre', 'reg'])
def test_봇은_매수만_빼고_매도는_그대로_낸다(tmp_path, monkeypatch, phase):
    _file(tmp_path, monkeypatch, None)
    a = _run(monkeypatch, tmp_path, phase)
    assert sum('🔴 매수' in x for x in a) == 2 and sum('🔵 매도' in x for x in a) == 2, a      # 평소
    _file(tmp_path, monkeypatch, '{"paused": true, "since": "2026-12-24", "why": "검토"}')
    b = _run(monkeypatch, tmp_path, phase)
    assert not any('🔴 매수' in x for x in b), b
    assert [x for x in b if '🔵 매도' in x] == [x for x in a if '🔵 매도' in x], '매도가 달라졌다'
    note = next(x for x in b if '⏸' in x)
    assert '신규종목' in note and '불타기종목' in note and '검토' in note


def _plan(monkeypatch, tmp_path):
    monkeypatch.setattr(PL, 'OUT_J', str(tmp_path / 'o.json')); monkeypatch.setattr(PL, 'OUT_M', str(tmp_path / 'o.md'))
    monkeypatch.setattr(PL, 'usdkrw', lambda: (1300., 'd')); monkeypatch.setattr(PL, 'rs_shadow', lambda *a: {})
    monkeypatch.setattr(PL, 'candidates', lambda fx: dict(US=[], KR=[dict(sym='000001', name='신규', rs=99., why='흑자전환', price=10000., n=1, gap50=1.)]))
    ok = dict(ok=True, lbl='5주선', date='2026-12-24')
    monkeypatch.setattr(PL, 'index_ok', lambda: dict(US=ok, KR=ok, KQ=ok)); monkeypatch.setattr(PL, 'index_stale', lambda ix: [])
    monkeypatch.setattr(PL, 'gate_override', lambda: None); monkeypatch.setattr(PL, 'kr_board', lambda: {})
    monkeypatch.setattr(PL, 'RS_ALL', {'000003': 50., '000004': 90.})
    p = dict(shares=3, avg=10000, first_px=10000, last_px=10000, peak=10000, stop=8000, adds=0)
    monkeypatch.setattr(PL, 'ledger', lambda: dict(KR=dict(cash_krw=3_000_000, positions={'000003': dict(p, name='탈락'), '000004': dict(p, name='보유')})))
    return PL.plan()


def test_계획표는_매수만_비우고_매도와_손절선은_그대로(tmp_path, monkeypatch):
    _file(tmp_path, monkeypatch, None)
    P0, _ = _plan(monkeypatch, tmp_path)
    _file(tmp_path, monkeypatch, '{"paused": true, "since": "2026-12-24", "why": "검토"}')
    P1, md = _plan(monkeypatch, tmp_path)
    a, b = P0['sleeves']['KR'], P1['sleeves']['KR']
    assert a['buys'] and a['adds'] and a['exits']
    assert b['buys'] == [] and b['adds'] == []
    assert b['exits'] == a['exits'] and b['stops'] == a['stops'] and b['trims'] == a['trims']
    assert b['cash_after_krw'] == a['cash_after_krw'] + sum(x['krw'] for x in a['buys'])
    assert '추가 매수 중지' in md and '월요일 시가 매수' not in md
    pub = PUB.build_plan(P1)
    assert '검토' in pub['paused'] and PUB._check(pub, 'plan') == []


def test_리버모어_랩은_이_스위치를_보지_않는다():
    for f in ('bot_livermore.py', 'plan_livermore.py'):
        assert 'v19_pause' not in (ROOT / 'live' / f).read_text(encoding='utf-8')
