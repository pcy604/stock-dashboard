"""🛡️ 내 포트폴리오 숫자 — 원금 대비 수익률·MDD·자산 기록·칸별 저장 (2026-12-23)."""
import json
from pathlib import Path

import pandas as pd
import pytest

import ui_portfolio as P
import user_store as U


def _px(start, vals):
    return pd.Series(vals, index=pd.bdate_range(start, periods=len(vals)), dtype=float)


def _p(sym='A', qty=10, avg=100, day='2026-12-01', **k):
    return dict(sym=sym, qty=qty, avg=avg, buy_date=day, fx=1.0, **k)


def test_return_on_principal_includes_cash_and_reconciles():
    s = P.summary([dict(value=1200., cost=1000., prev_value=1100.)], 300, 1400)
    assert s['total'] == 1500 and s['pnl'] == 100 and s['pnl_pct'] == pytest.approx(100 / 14)
    assert s['unreal'] == 200 and s['other'] == -100              # 총손익 = 평가손익 + 실현·기타
    assert s['day_pct'] == pytest.approx(100 / 11)


def test_no_principal_or_missing_price_gives_no_return():
    pos = [dict(value=1200., cost=1000., prev_value=None)]
    assert P.summary(pos, 0, 0)['pnl_pct'] is None
    assert P.summary(pos, 0, 5000, n_miss=1)['pnl_pct'] is None   # 한 종목 가격이 없으면 큰 손실처럼 보인다


def test_mdd_is_from_the_peak_not_from_the_cost():
    cv, ret, used = P.holdings_curve([_p()], {'A': _px('2026-12-01', [100, 200, 150, 160])})
    d = P.drawdown(cv)
    assert used == ['A'] and d['mdd'] == pytest.approx(-25) and d['now'] == pytest.approx(-20)
    assert ret.iloc[-1] == pytest.approx(60)                      # 그림의 끝 = 평가수익률


def test_adding_a_stock_does_not_move_the_curve():
    px = {'A': _px('2026-12-01', [100, 100, 100, 100]), 'B': _px('2026-12-01', [50, 50, 50, 50])}
    cv, _, _ = P.holdings_curve([_p(), _p('B', 1000, 50, '2026-12-03')], px)
    assert cv.max() == cv.min() == 1


def test_loss_from_cost_on_day_one_counts():
    cv, _, _ = P.holdings_curve([_p()], {'A': _px('2026-12-01', [90, 95])})
    assert P.drawdown(cv)['mdd'] == pytest.approx(-10)


@pytest.mark.parametrize('bad', [dict(day=''), dict(avg=0), dict(day=None), dict(day='모름')])
def test_positions_without_date_or_cost_are_left_out(bad):
    assert P.holdings_curve([_p(**bad)], {'A': _px('2026-12-01', [1, 2])}) == (None, None, [])


def test_history_ignores_deposits_and_waits_for_enough_days():
    h = []
    for d, t, pr in [('2026-12-01', 1000, 1000), ('2026-12-02', 900, 1000), ('2026-12-03', 1900, 2000), ('2026-12-04', 1900, 2000)]:
        h = P.record(h, d, t, pr)
    assert P.history_curve(h) is None
    h = P.record(P.record(h, '2026-12-05', 1, 2000), '2026-12-05', 1900, 2000)       # 같은 날은 바꾼다
    assert len(h) == 5 and P.drawdown(P.history_curve(h))['mdd'] == pytest.approx(-10)


def test_names_are_escaped():
    pos = [dict(sym='A', name='<img src=x>', value=1.)]
    assert '<img' not in P.alloc_html(pos, P.summary(pos, 0, 0))


def test_update_keeps_other_fields(monkeypatch):
    """전에는 포트폴리오를 저장하면 분석 탭 설정이, 후보를 담으면 그 뒤 고친 보유 종목이 사라졌다."""
    db = {'v': json.dumps({'positions': [1], 'analysis_axes': ['수급']})}
    monkeypatch.setattr(U, 'load', lambda e: dict(json.loads(db['v']), _updated_at='x'))
    monkeypatch.setattr(U, 'save', lambda e, o: db.update(v=json.dumps(o)))
    U.update('a@b.c', positions=[2], history=lambda h: (h or []) + [3])
    assert json.loads(db['v']) == {'positions': [2], 'analysis_axes': ['수급'], 'history': [3]}


def test_update_never_overwrites_when_read_fails(monkeypatch):
    def boom(e):
        raise OSError
    monkeypatch.setattr(U, 'load', boom)
    monkeypatch.setattr(U, 'save', lambda *a: pytest.fail('덮어썼다'))
    with pytest.raises(OSError):
        U.update('a@b.c', positions=[])


def test_dashboard_writes_only_through_update():
    src = (Path(__file__).resolve().parents[1] / 'dashboard.py').read_text(encoding='utf-8')
    assert '_us.save(' not in src and '_usm.save(' not in src


def test_headline_return_matches_broker_app_and_account_total_stays():
    """2026-12-25 차니 — 대표 수익률 = 평가금액 ÷ 보유 종목 매입금액(증권사 앱과 같은 기준). 계좌 전체 손익은 따로, 지우지 않는다."""
    s = P.summary([dict(value=1200., cost=1000., prev_value=None)], 300, 1600)       # 보유 +20% · 계좌 전체 −6.25%
    h = P.head_html(s, None, 0, None, '', ('-', ''), ('-', ''))
    cell = lambda name: h.split(f'<div class="l">{name}</div>')[1].split('</div></div>')[0]
    assert '1,000원' in cell('투자원금') and '+200원' in cell('평가손익') and '+20.00%' in cell('수익률')
    assert '−100원' in cell('계좌 전체 손익').replace('-', '−') and '6.25%' in cell('계좌 전체 손익')
    assert h.index('+20.00%') < h.index('6.25%')
