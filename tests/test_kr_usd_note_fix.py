"""달러 공시·주석 번호 오독 (2026-12-23 — 두산밥캣 PER 139주 · 삼성증권 61주)."""
import os
import sys

import pandas as pd

R = os.path.join(os.path.dirname(__file__), '..')
sys.path[:0] = [R, os.path.join(R, 'tools')]
import kr_fund_unified as U  # noqa: E402
import kr_fundq_naver as K  # noqa: E402
import kr_usd_fix as F  # noqa: E402


def test_달러_행만_환산하고_다시_돌려도_그대로():
    d = pd.DataFrame([dict(sym='241560', year=2024, q=1, revenue=1.8e9, op_income=2e8, net_income=1e8, fs_div='CFS'),
                      dict(sym='241560', year=2026, q=3, revenue=2.5e12, op_income=1.7e11, net_income=9e10, fs_div='NAVER'),
                      dict(sym='005930', year=2024, q=1, revenue=5e10, op_income=1e9, net_income=1e9, fs_div='CFS')])
    fx = pd.Series(1300.0, index=pd.date_range('2023-01-01', '2026-12-31'))
    a, n = F.convert(d, fx)
    assert n == 1 and a.revenue.tolist() == [1.8e9 * 1300, 2.5e12, 5e10]
    assert F.convert(a, fx)[1] == 0


def test_네이버_행이_섞여도_외화_종목을_찾는다():
    old = pd.DataFrame([dict(sym='241560', year=2025, q=q, revenue=1.5e9, op_income=1e8, net_income=8e7, fs_div='CFS',
                             updated='x') for q in (1, 2, 3)]
                       + [dict(sym='241560', year=2026, q=3, revenue=2.5e12, op_income=1e11, net_income=9e10, fs_div='NAVER', updated='x')])
    new = [dict(sym='241560', year=y, q=q, revenue=2.1e12, op_income=1.4e11, net_income=1.1e11)
           for y, q in ((2025, 2), (2025, 3), (2026, 3))]
    out, st = K.merge(old, new, '2026-12-23')
    assert st['fx_syms'] == ['241560']
    assert out[(out.year == 2025) & (out.q == 3)].revenue.iloc[0] == 2.1e12
    assert out[(out.year == 2025) & (out.q == 1)].revenue.isna().all()          # 네이버에 없는 외화 칸은 비운다


def test_주석_번호를_금액으로_읽지_않는다(tmp_path):
    b = dict(corp_code='1', corp_name='가', stock_code='016360', report_nm='분기보고서 (2016.03)', rcept_dt='20160516',
             rcept_no='1', err=None, CFS_rev=None, CFS_op='28', CFS_ni='2,338', CFS_mul=1,
             OFS_rev='5000000000', OFS_op='28', OFS_ni='-700000000', OFS_mul=1)
    p = tmp_path / 'h.parquet'
    pd.DataFrame([b]).to_parquet(p)
    r = U.load_hist(str(p)).iloc[0]
    assert r.fs_div == 'OFS' and r.revenue == 5e9 and r.net_income == -7e8 and pd.isna(r.op_income)
