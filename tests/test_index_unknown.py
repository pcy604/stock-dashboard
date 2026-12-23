"""지수를 확인하지 못하면 신규·추가 매수를 하지 않는다(판정 불가 = 보류). 한 시장의 실패는 다른 시장 판정을 바꾸지 않는다."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'live')]
import bot as B      # noqa: E402
import plan as P     # noqa: E402

NOW = pd.Timestamp('2026-12-22 18:00')


def px(**drop):
    ix = pd.bdate_range('2025-06-02', '2026-12-21')
    d = pd.DataFrame({k: range(1000, 1000 + len(ix)) for k in ('SPX', 'KOSPI', 'KOSDAQ')}, index=ix, dtype=float)
    for k in drop:
        d[k] = float('nan')
    return d


def test_rising_index_still_allows_buying(monkeypatch):
    monkeypatch.setattr(P, '_index_px', lambda: px())
    assert all(P.index_ok(NOW)[m]['ok'] for m in ('US', 'KR', 'KQ'))


def test_unreadable_files_hold_buying(monkeypatch):
    def boom():
        raise FileNotFoundError('지수 파일 없음')
    monkeypatch.setattr(P, '_index_px', boom)
    out = P.index_ok(NOW)
    for m in ('US', 'KR', 'KQ'):
        assert out[m]['ok'] is False and out[m]['stale'] is True and '보류' in out[m]['note']


@pytest.mark.parametrize('col,m', [('SPX', 'US'), ('KOSPI', 'KR'), ('KOSDAQ', 'KQ')])
def test_one_missing_market_does_not_touch_the_others(monkeypatch, col, m):
    monkeypatch.setattr(P, '_index_px', lambda: px(**{col: 1}))
    out = P.index_ok(NOW)
    assert {k: out[k]['ok'] for k in ('US', 'KR', 'KQ')} == {k: k != m for k in ('US', 'KR', 'KQ')}


def test_bot_does_not_buy_but_still_sells_when_index_is_unknown(monkeypatch):
    monkeypatch.setattr(P, '_index_px', lambda: (_ for _ in ()).throw(OSError()))
    plan = dict(made='2026-12-19', index=P.index_ok(NOW),
                sleeves={'KR': dict(buys=[dict(sym='000001', name='새 종목', ref_px=1000, rs=90)], exits=[])})
    held = dict(name='보유', shares=10, avg=1000, first_px=1000, peak=1000, stop=800, last_px=1000, opened='2026-12-01')
    L = {B.M: dict(cash_krw=1_000_000, positions={'000002': held})}
    closes = {'000001': (1000, '2026-12-21'), '000002': (700, '2026-12-21')}
    orders, notes, _ = B.decide(L, plan, closes, {'000001': 'KR', '000002': 'KR'}, today=NOW.date())
    assert [(o['sym'], o['side']) for o in orders] == [('000002', 'SELL')], (orders, notes)


def test_public_plan_has_no_empty_numbers(monkeypatch):
    """공개본에 빈 숫자(None)를 실으면 화면의 숫자 서식이 죽는다."""
    from tools import publish_live as PL
    monkeypatch.setattr(P, '_index_px', lambda: (_ for _ in ()).throw(OSError()))
    out = PL.build_plan(dict(made='2026-12-26', index=P.index_ok(NOW), sleeves={}))
    for x in out['index'].values():
        assert x['ok'] is False and None not in x.values() and 'last' not in x
