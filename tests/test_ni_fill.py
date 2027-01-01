"""미국 분기 순이익 — 회사가 항목 이름을 바꿔도 이어지는지(2027-01-01 브로드컴·마스터카드 PER 빈칸)."""
import leaders_build as LB


def _u(rows):
    return {'units': {'USD': [dict(start=a, end=b, val=v, filed=f, form='10-Q') for a, b, v, f in rows]}}


def test_later_tag_fills_only_missing_quarters():
    q = [('2025-01-01', '2025-03-31', 10, '2025-05-01'), ('2025-04-01', '2025-06-30', 11, '2025-08-01'), ('2025-07-01', '2025-09-30', 12, '2025-11-01'), ('2025-01-01', '2025-12-31', 46, '2026-02-01')]
    n = [('2025-07-01', '2025-09-30', 99, '2025-11-01'), ('2026-01-01', '2026-03-31', 14, '2026-05-01')]
    f = {'facts': {'us-gaap': {'NetIncomeLoss': _u(q), 'ProfitLoss': _u(n)}}}
    m = {k: v[0] for k, v in LB.filled_series(f, LB.NI_FILL).items()}
    assert m == {'2025-03-31': 10, '2025-06-30': 11, '2025-09-30': 12, '2025-12-31': 13, '2026-03-31': 14}


def test_trading_column_is_untouched():
    assert LB.TAGS['netinc'] == ['NetIncomeLoss']            # 흑자전환 후보(live/plan.py)가 읽는 열은 바꾸지 않는다
