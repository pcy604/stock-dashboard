"""업종 칸이 빈 상장사 목록을 정상으로 받지 않는다 (2026-12-23 밤 — KR 업종 0종)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import krx_listing as K      # noqa: E402


def _df(industry):
    return pd.DataFrame({'Code': [f'{i:06d}' for i in range(2700)], 'Sector': None, 'Industry': industry})


def test_업종이_비면_전날_파일로_넘어간다(monkeypatch):
    import FinanceDataReader as fdr
    import requests
    bodies = [_df(None).to_csv(), _df('반도체 제조업').to_csv()]

    class R:
        status_code = 200

        def __init__(self, text):
            self.text = text

    monkeypatch.setattr(fdr, 'StockListing', lambda *_: _df(None))
    monkeypatch.setattr(requests, 'get', lambda *a, **k: R(bodies.pop(0)))
    d = K.desc_listing()
    assert not bodies and d['Industry'].notna().all() and d.attrs['source'] == 'fdr_krx_data_cache'
