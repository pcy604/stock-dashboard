"""한국 분기 재무 단위 가드 (2026-12-20) — 실제로 나온 사례를 그대로 박는다."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import kr_fund_guard as G  # noqa: E402


def _rows(sym, vals, src='CFS', start=2021):
    return [dict(sym=sym, year=start + i // 4, q=i % 4 + 1, revenue=v, op_income=v * .1, net_income=v * .08,
                 fs_div=src) for i, v in enumerate(vals)]


def test_한_행_튀는_값은_비운다():   # 032680 2021Q4 매출 9.25e16 (중앙값의 440만 배)
    df = pd.DataFrame(_rows('032680', [2e10] * 7 + [9.25e16]))
    out, gone = G.scrub(df, marcap={})
    assert np.isnan(out['revenue'].iloc[-1]) and out['revenue'].iloc[:-1].notna().all()
    assert {g['col'] for g in gone} >= {'revenue', 'op_income', 'net_income'}


def test_큰_회사의_연간_합계는_지우지_않는다():   # 삼성 q=4 = 연간 합계 300조+ (300조 상한이면 지웠다)
    v = [7e13, 7.5e13, 8e13, 3.3e14] * 3
    out, gone = G.scrub(pd.DataFrame(_rows('005930', v)), marcap={'005930': 4e14})
    assert not gone


def test_바이오의_0에_가까운_매출은_지우지_않는다():   # 신라젠 2021Q3 23만원
    v = [2.3e8, 1.1e9, 2.35e5, 2.7e9, 9.2e9, 2.8e9, 2.2e9, 3.1e9]
    out, gone = G.scrub(pd.DataFrame(_rows('215600', v)), marcap={})
    assert not [g for g in gone if g['col'] == 'revenue']


def test_외국_상장사_통화_섞임은_원화_쪽을_남긴다():   # 950190: DART 달러 6행 · NAVER 원화 5행
    df = pd.DataFrame(_rows('950190', [9.4e10] * 5, src='NAVER', start=2016) +
                      _rows('950190', [1.45e7] * 6, src='CFS', start=2025))
    out, gone = G.scrub(df, marcap={'950190': 1.17e11})
    assert out.loc[out.fs_div == 'NAVER', 'revenue'].notna().all(), '원화(NAVER) 쪽은 남는다'
    assert out.loc[out.fs_div == 'CFS', 'revenue'].isna().all(), '달러(DART) 쪽은 비운다'


def test_두_번_돌려도_같다():
    df = pd.DataFrame(_rows('X', [1e10] * 6 + [5e13, 4e16]))
    once, _ = G.scrub(df, marcap={})
    twice, gone2 = G.scrub(once, marcap={})
    assert not gone2


def test_저장된_파일에_단위_오류가_없다():
    p = os.path.join(os.path.dirname(__file__), '..', 'data', 'kr_fundamentals_q.parquet')
    _o, gone = G.scrub(pd.read_parquet(p))
    assert not gone, gone[:3]


def test_달러로_저장된_분기는_비운다():   # 241560 두산밥캣 2023Q1~ 달러(1.9e9) · 2022 원화(2.2e12) (2026-12-24)
    krw = [1.6e12, 2.2e12, 2.4e12, 8.6e12]
    usd = [1.9e9, 2.0e9, 1.8e9, 7.5e9] * 3
    df = pd.DataFrame(_rows('241560', krw + usd, start=2022))
    out, gone = G.scrub(df, marcap={'241560': 4.4e12})
    assert out['revenue'].iloc[:4].notna().all()          # 원화 2022 는 남는다 (틀린 쪽이 더 많아도)
    assert out['revenue'].iloc[4:].isna().all() and out['net_income'].iloc[4:].isna().all()


def test_천원_단위로_한_분기만_튀면_비운다():   # 073540 에프알텍 2023Q1 매출 4.9e12 · 평소 5e9
    v = [1.56e9, 6.99e9, 2.24e9, 1.86e10, 4.9e12, 4.28e9, 3.67e9, 2.48e10, 5.8e9, 4.3e9, 1.0e10, 2.98e10]
    out, gone = G.scrub(pd.DataFrame(_rows('073540', v, start=2022)), marcap={'073540': 2.3e10})
    assert np.isnan(out['revenue'].iloc[4]) and out['revenue'].drop(index=4).notna().all()


def test_바이오의_큰_매출_등락은_계단이_아니다():   # 226330 신테카바이오 3e6 → 8.7e8 (실제 등락, 270배)
    v = [8.1e7, 4.8e7, 3.2e6, 3e6, 2.6e6, 6.2e6, 9e5, 5.7e5, 8.7e8, 3.5e8, 4.6e8, 4.2e8]
    out, gone = G.scrub(pd.DataFrame(_rows('226330', v, start=2022)), marcap={'226330': 1e11})
    assert not [g for g in gone if g['why'].startswith('통화')]


def test_주석_번호를_읽은_손익은_비운다():   # 016360 삼성증권 2014~2016 순이익 22원 · 영업이익 28원 (dart_hist)
    df = pd.DataFrame([dict(sym='016360', year=2015, q=q, revenue=np.nan, op_income=28.0, net_income=22.0,
                            fs_div='CFS') for q in (1, 2, 3, 4)])
    out, gone = G.scrub(df, marcap={})
    assert out['op_income'].isna().all() and out['net_income'].isna().all()
