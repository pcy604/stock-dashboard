"""12-23 — 계획표는 지수를 네이버·야후에서 직접 받고, 그 주 마지막 종가를 확인하지 못하면 사지 않는다."""
import importlib.util
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'live'))
sys.path.insert(0, ROOT)
import plan as P  # noqa: E402

SAT = pd.Timestamp('2026-12-19 18:23')


def bars(end, start=5000.0, drop=()):
    ix = pd.date_range('2026-09-01', end, freq='B')
    s = pd.Series([start + i for i in range(len(ix))], index=ix, dtype=float)
    return s.drop(pd.to_datetime(list(drop)))


def files(end):
    s = bars(end)
    return pd.DataFrame({'SPX': bars('2026-12-18'), 'KOSPI': s, 'KOSDAQ': s})


def run(monkeypatch, file_end, naver, yahoo, now=SAT):
    calls = []

    def fetch(src, k):
        calls.append((src, k))
        x = naver if src == 'naver' else yahoo
        if x is None:
            raise OSError('막힘')
        return x
    monkeypatch.setattr(P, '_now_kst', lambda: now)
    monkeypatch.setattr(P, '_live_fetch', fetch)
    monkeypatch.setattr(P, 'LIVE_WAIT', 0)
    d = P._live_kr(files(file_end))
    monkeypatch.setattr(P, '_index_px', lambda: d)
    return P.index_ok(now), calls


def test_file_stopped_on_monday_is_repaired_by_a_live_source(monkeypatch):
    for n, y in ((bars('2026-12-18'), None), (None, bars('2026-12-18')), (bars('2026-12-18'), bars('2026-12-18'))):
        out, _ = run(monkeypatch, '2026-12-14', n, y)
        assert out['KR']['ok'] and out['KR']['last'] == round(bars('2026-12-18').iloc[-1], 1)


def test_monday_data_is_not_called_a_friday_close(monkeypatch):
    out, calls = run(monkeypatch, '2026-12-14', None, None)
    assert out['KR']['ok'] is False and out['KR']['stale'] and '12-18 종가 없음(자료 끝 12-14)' in out['KR']['note']
    assert calls.count(('naver', 'KOSPI')) == 3 and calls.count(('yahoo', 'KOSDAQ')) == 3, '출처마다 세 번 시도'


def test_file_with_friday_is_enough_when_both_sites_are_down(monkeypatch):
    out, _ = run(monkeypatch, '2026-12-18', None, None)
    assert out['KR']['ok'] and out['KQ']['ok']


def test_friday_holiday_does_not_block(monkeypatch):
    now = pd.Timestamp('2026-12-26 18:23')                       # 금요일 12-25 휴장 → 마지막 거래일 12-24
    out, _ = run(monkeypatch, '2026-12-22', bars('2026-12-24'), None, now)
    assert out['KR']['ok'] and out['KR']['last'] == round(bars('2026-12-24').iloc[-1], 1)
    out, _ = run(monkeypatch, '2026-12-22', None, bars('2026-12-24'), now)
    assert out['KR']['ok'] is False, '야후만으로는 휴장인지 구멍인지 모른다'


def test_yahoo_fills_a_day_missing_at_naver(monkeypatch):
    out, _ = run(monkeypatch, '2026-12-14', bars('2026-12-17'), bars('2026-12-18'))
    assert out['KR']['last'] == round(bars('2026-12-18').iloc[-1], 1)


@pytest.mark.parametrize('shift,ok', [(1.001, True), (1.03, False)])
def test_disagreement_blocks_only_when_it_could_flip_the_answer(monkeypatch, shift, ok):
    out, _ = run(monkeypatch, '2026-12-18', bars('2026-12-18'), bars('2026-12-18') * shift)
    assert out['KR']['ok'] is ok


def test_intraday_bar_is_dropped(monkeypatch):
    now = pd.Timestamp('2026-12-18 14:30')
    monkeypatch.setattr(P, '_now_kst', lambda: now)
    monkeypatch.setattr(P, '_live_fetch', lambda *_: bars('2026-12-18'))
    d = P._live_kr(files('2026-12-16'))
    assert str(d['KOSPI'].dropna().index.max().date()) == '2026-12-17'


def test_livermore_uses_the_same_rule(monkeypatch):
    sp = importlib.util.spec_from_file_location('_lv', os.path.join(ROOT, 'live', 'plan_livermore.py'))
    lv = importlib.util.module_from_spec(sp); sp.loader.exec_module(lv)
    monkeypatch.setattr(P, '_now_kst', lambda: SAT); monkeypatch.setattr(P, 'LIVE_WAIT', 0)

    def down(*_):
        raise OSError
    monkeypatch.setattr(P, '_live_fetch', down)
    for end, ok in (('2026-12-18', True), ('2026-12-14', False)):
        d = P._live_kr(files(end))
        monkeypatch.setattr(P, '_index_px', lambda d=d: d)
        monkeypatch.setattr(lv, '_v19', lambda: P)
        g = lv.gate(SAT)
        assert g['KR']['ok'] is ok and bool(g['KR'].get('why')) is not ok
