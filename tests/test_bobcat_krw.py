"""두산밥캣(달러 공시) 2023Q1~2026Q2 — 원화로 환산한 값이 단위 가드·네이버 보충을 거쳐도 남는가 (2026-12-27)."""
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import kr_fund_guard as G  # noqa: E402
import kr_fundq_naver as N  # noqa: E402


def _bob():
    d = pd.read_parquet(os.path.join(ROOT, 'data/kr_fundamentals_q.parquet'))
    return d[d.sym.astype(str) == '241560'].reset_index(drop=True)


def test_원화_연매출이_단위_가드를_통과한다():
    out, gone = G.scrub(_bob())
    y = out[(out.q == 4) & out.year.between(2023, 2025)]
    assert not gone and len(y) == 3 and y.revenue.between(5e12, 1.5e13).all()


def test_네이버_보충이_환산값을_지우지_않는다():
    nav = [dict(sym='241560', year=2025, q=3, revenue=2.1608e12, op_income=1.379e11, net_income=8.44e10),
           dict(sym='241560', year=2026, q=2, revenue=2.4193e12, op_income=2.891e11, net_income=1.978e11)]
    out, st = N.merge(_bob(), nav, '2026-12-27')
    assert not st['fx_syms'] and st['mismatch_syms'] == 0
    assert out[(out.year >= 2023)].revenue.notna().all()
