"""야후 period=max 가 앞쪽을 하루씩 밀어내도 지난 파일의 앞쪽 날짜를 지우지 않는다 (2026-12-24)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import fetch_macro_long as F  # noqa: E402


def test_keeps_only_older_head_and_new_wins(tmp_path):
    idx = pd.bdate_range('2020-01-01', periods=10)
    old = pd.DataFrame({'SPX': range(10), 'TLT': range(10)}, index=idx, dtype=float)
    p = tmp_path / 'px.parquet'
    old.to_parquet(p)
    new = {'SPX': pd.Series([100.0] * 9, index=idx[1:]),            # 앞 하루를 잃고 값도 바뀜
           'TLT': pd.Series([200.0] * 10, index=idx)}                # 길이 그대로 · 값 재조정
    out = F._keep_old_head(new, str(p))
    assert out['SPX'].index[0] == idx[0] and out['SPX'].iloc[0] == 0.0   # 앞쪽 옛 값 유지
    assert (out['SPX'].iloc[1:] == 100.0).all()                         # 겹치는 구간은 새 값
    assert (out['TLT'] == 200.0).all() and len(out['TLT']) == 10


def test_no_old_file(tmp_path):
    new = {'SPX': pd.Series([1.0], index=pd.to_datetime(['2020-01-01']))}
    assert F._keep_old_head(new, str(tmp_path / 'none.parquet')) is not None
