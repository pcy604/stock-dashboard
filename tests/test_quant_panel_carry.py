"""market.db 캐시가 축출돼도 미국 패널 과거가 줄지 않는다 (2026-12-20)."""
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'research'))
import quant_panel as Q  # noqa: E402


def _panel(start, n, sym='AAPL'):
    return pd.DataFrame({'sym': sym, 'date': pd.date_range(start, periods=n, freq='W-MON'), 'close': range(1, n + 1),
                         'marcap': 1e12, 'volume': 1e9})


def test_DB_없으면_직전_패널을_그대로(tmp_path, monkeypatch):
    prev = tmp_path / 'p.parquet'
    _panel('2014-02-24', 20).to_parquet(prev)
    monkeypatch.setattr(Q, 'PREV_US', str(prev))
    monkeypatch.setattr(Q, '_DB', str(tmp_path / 'none.db'))
    d = Q.us()
    assert len(d) == 20 and Q.SEAM.get('carried')


def test_DB도_직전도_없으면_실패(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, 'PREV_US', str(tmp_path / 'x.parquet'))
    monkeypatch.setattr(Q, '_DB', str(tmp_path / 'none.db'))
    with pytest.raises(SystemExit):
        Q.us()


def test_통째_판이_없으면_앞_구간을_직전_패널에서(tmp_path, monkeypatch):
    prev = tmp_path / 'p.parquet'
    _panel('2014-02-24', 300).to_parquet(prev)
    monkeypatch.setattr(Q, 'PREV_US', str(prev))
    Q.SEAM.clear()
    new = _panel('2018-01-01', 10)
    out = Q._us_splice_prev(new)
    assert out.date.min() == pd.Timestamp('2014-02-24'), '과거가 2018 로 줄면 안 된다'
    assert not out.duplicated(['sym', 'date']).any(), '겹치는 주는 새 판이 이긴다(앞 구간만 붙인다)'
    assert (out[out.date >= '2018-01-01'].close.values == new.close.values).all()


def test_앞_구간_시총은_뒤_배당까지_제_가격으로_되돌린다(tmp_path, monkeypatch):
    """2026-12-22 — 앞 구간만 떼어 계산하면 2018년 이후 배당을 2017년 주가로 되돌려 과거 시총이 부풀었다(MSFT 2014 +17%)."""
    import numpy as np
    import us_capfix as F
    w = pd.date_range('2014-02-24', periods=600, freq='W-MON')
    raw = np.linspace(40, 400, 600)
    ex = [(w[i] + pd.Timedelta(days=2), raw[i] * .01) for i in range(20, 600, 13)]
    adj = raw.copy()
    for d, x in ex:
        i = w.searchsorted(d, side='right') - 1
        adj[:i] *= 1 - x / raw[i - 1]
    full = pd.DataFrame({'sym': 'MSFT', 'date': w, 'close': adj, 'marcap': 1e11, 'volume': 1e9})
    prev = tmp_path / 'p.parquet'
    full.to_parquet(prev)
    monkeypatch.setattr(Q, 'PREV_US', str(prev))
    monkeypatch.setattr(F, 'load_events', lambda *a: ({}, {'MSFT': ex}))
    monkeypatch.setattr(F, 'load_sec', lambda: {'MSFT': pd.DataFrame({'end': [w[0]], 'filed': [w[0]], 'shares': [8e9]})})
    out = Q._us_splice_prev(full[full.date >= '2018-01-01'].copy()).sort_values('date')
    head = out[out.date < '2018-01-01']
    assert np.allclose(head.marcap / 8e9, raw[:len(head)], rtol=0.002)


def test_재무_접합_규칙_세_가지():
    """2026-12-20 밤 — v1.9 KR 17.65→21.7% 로 틀어졌던 원인 세 가지를 소스에 고정한다."""
    src = open(os.path.join(ROOT, 'research', 'quant_panel.py'), encoding='utf-8').read()
    assert 'tolerance=pd.Timedelta(days=STALE_DAYS)' in src, '낡은 재무를 영원히 끌고 가지 않는다(200일)'
    assert 'q.sort_values(["known", "pi"], kind="stable")' in src, '같은 날 알려진 분기는 최신 분기가 이긴다'
    assert 'q["known"] = _k1.where(_r1, _k0.where(_k0.notna(), _k1))' in src, '최초 제출일(실측)이 정정공시 날짜보다 먼저'
