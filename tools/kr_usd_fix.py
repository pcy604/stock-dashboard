"""달러로 공시하는 한국 상장사의 과거 실적을 원화로 (2026-12-23).

두산밥캣(241560)은 2023년부터 달러로 공시한다. 2026-10-19 이전 수집기가 그 숫자를 원화로 알고 저장했다.
지금 수집기는 외화 행을 받지 않지만, 먼저 들어온 행은 남아 있었다.
환산 = 그 분기(q=4 는 그 해) 일별 원/달러 평균. 네이버 원화 실적과 겹치는 6개 기간에서 차이 0~2%.
다시 돌려도 안전하다 — 매출이 1,000억원 미만으로 남은 칸(= 아직 달러인 칸)만 바꾼다.

    python tools/kr_usd_fix.py
"""
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'data', 'kr_fundamentals_q.parquet')
FX = os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet')
FLOW = ['revenue', 'op_income', 'net_income']
USD = {'241560': 2023}          # 종목 → 달러 공시 첫 사업연도


def convert(df: pd.DataFrame, fx: pd.Series) -> tuple[pd.DataFrame, int]:
    out, n = df.copy(), 0
    fx = fx.dropna()
    for sym, y0 in USD.items():
        rows = out.index[(out.sym.astype(str) == sym) & (out.year >= y0) & (out.revenue.abs() < 1e11)]
        for i in rows:
            y, q = int(out.at[i, 'year']), int(out.at[i, 'q'])
            a = pd.Timestamp(y, 1 if q == 4 else q * 3 - 2, 1)
            r = fx[a:pd.Timestamp(y, q * 3, 1) + pd.offsets.MonthEnd(0)]
            if len(r) < 40:                    # 환율이 모자라면 바꾸지 않는다
                continue
            out.loc[i, FLOW] = (out.loc[i, FLOW].astype(float) * r.mean()).round(-6)
            out.at[i, 'fs_div'] = 'CFS-USDFX'
            n += 1
    return out, n


if __name__ == '__main__':
    fx = pd.read_parquet(FX)['USDKRW']
    fx.index = pd.to_datetime(fx.index)
    new, n = convert(pd.read_parquet(P), fx)
    if n:
        new.to_parquet(P, index=False)
    print(f'달러 → 원화 환산 {n}행')
    sys.exit(0)
