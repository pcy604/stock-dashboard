"""한국 재무 통합 원장 (2026-12-20 P6)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import kr_fund_unified as U  # noqa: E402


def _multi(tmp_path):
    rows = []
    for acct, dt, v in [('매출액', '2024.01.01 ~ 2024.03.31', '100'), ('자본총계', '2024.03.31 현재', '500'),
                        ('당기순이익(손실)', '2024.01.01 ~ 2024.03.31', '10')]:
        rows.append(dict(rcept_no='20240515000001', reprt_code='11013', bsns_year='2024', stock_code='000001',
                         fs_div='CFS', account_nm=acct, thstrm_dt=dt, thstrm_amount=v, currency='KRW', ord='1'))
    rows.append(dict(rows[0], stock_code='950190', currency='USD'))           # 외국 통화 → 빠진다
    rows.append(dict(rows[0], stock_code='000002', thstrm_dt='2023.07.01 ~ 2024.03.31'))   # 6월 결산 회사 → 빠진다(끝 월 03 이지만…)
    p = tmp_path / 'm.parquet'
    pd.DataFrame(rows).to_parquet(p)
    return str(p)


def test_재무상태표_날짜_현재_도_읽는다(tmp_path):
    m = U.load_multi(_multi(tmp_path))
    r = m[m.sym == '000001'].iloc[0]
    assert r.revenue == 100 and r.equity == 500 and r.net_income == 10, '12-20: "현재" 꼬리 때문에 BS 가 전부 빠졌었다'
    assert str(r.known.date()) == '2024-05-16', '접수일 다음 날'
    assert '950190' not in set(m.sym), '원화만'


def test_원문_파싱은_외국_상장사와_12월_아닌_결산을_뺀다(tmp_path):
    h = pd.DataFrame([dict(rcept_no='1', corp_code='a', corp_name='x', stock_code='000001', report_nm='사업보고서 (2012.12)',
                           rcept_dt='20130330', CFS_rev='1000', CFS_op='100', CFS_ni='50', CFS_mul='1',
                           OFS_rev=None, OFS_op=None, OFS_ni=None, OFS_mul=None),
                      dict(rcept_no='2', corp_code='b', corp_name='y', stock_code='000002', report_nm='사업보고서 (2012.09)',
                           rcept_dt='20121220', CFS_rev='1000', CFS_op='1', CFS_ni='1', CFS_mul='1',
                           OFS_rev=None, OFS_op=None, OFS_ni=None, OFS_mul=None),
                      dict(rcept_no='3', corp_code='c', corp_name='z', stock_code='900140', report_nm='사업보고서 (2012.12)',
                           rcept_dt='20130330', CFS_rev='5', CFS_op='1', CFS_ni='1', CFS_mul='1',
                           OFS_rev=None, OFS_op=None, OFS_ni=None, OFS_mul=None)])
    p = tmp_path / 'h.parquet'
    h.to_parquet(p)
    out = U.load_hist(str(p))
    assert list(out.sym) == ['000001'] and out.iloc[0].q == 4


def test_겹치면_현행이_이기고_빈칸은_아래_원천이_채운다():
    k = dict(sym='000001', year=2016, q=1)
    #   금액은 억원 단위로 — 12-24 가드가 1만원 미만 손익을 '주석 번호 오독'으로 비운다(kr_fund_guard._tiny)
    E8 = 1e8
    cur = pd.DataFrame([dict(k, revenue=100.0 * E8, op_income=10.0 * E8, net_income=5.0 * E8, equity=None, fs_div='CFS', src='cur')])
    multi = pd.DataFrame([dict(k, revenue=999.0 * E8, op_income=9.0 * E8, net_income=9.0 * E8, equity=700.0 * E8, fs_div='CFS',
                               known=pd.Timestamp('2016-05-17'), src='multi')])
    hist = pd.DataFrame(columns=list(multi.columns))
    out, info = U.build(multi, hist, cur)
    r = out.iloc[0]
    assert r.revenue == 100 * E8 and r.equity == 700 * E8 and r.known == pd.Timestamp('2016-05-17')
