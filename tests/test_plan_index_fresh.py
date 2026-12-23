"""12-20 — 계획표 지수 게이트는 더 최신인 지수 일봉을 쓰고, 낡으면 판정하지 않는다."""
import os
import sys

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'live'))
sys.path.insert(0, ROOT)
import plan as P  # noqa: E402


def test_낡은_주봉은_경고():
    out = {'KR': {'date': '2026-12-11'}, 'KQ': {'date': '2026-12-18'}}
    assert P.index_stale(out, '2026-12-20') == ['KR']
    assert P.index_stale(out, '2026-12-14') == [], '월요일엔 직전 금요일(12-11)이 최신'


def test_더_최신인_원천을_고른다(tmp_path, monkeypatch):
    for rel, end in ((('data', 'research', 'macro_long_px.parquet'), '2026-12-18'), (('results', 'trade_idx.parquet'), '2026-12-11')):
        p = tmp_path.joinpath(*rel); p.parent.mkdir(parents=True, exist_ok=True)
        ix = pd.date_range('2026-10-01', end, freq='B')
        pd.DataFrame({'SPX': 1.0, 'KOSPI': 1.0, 'KOSDAQ': 1.0}, index=ix).to_parquet(p)
    monkeypatch.setattr(P, 'ROOT', str(tmp_path))
    monkeypatch.setattr(P, '_live_kr', lambda d: d)      # 직접 받기는 test_index_sources 에서
    assert str(P._index_px().index.max().date()) == '2026-12-18'
