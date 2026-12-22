"""12-20 — 한국 지수 카드: 네이버 일봉이 짧아도 52주 고점·200일선이 1년 기준이다."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import market_report as M  # noqa: E402


def test_짧은_네이버_일봉은_앞_구간을_잇는다():
    m = pd.read_parquet(os.path.join(os.path.dirname(__file__), '..', 'data', 'research', 'macro_long_px.parquet'))['KOSPI'].dropna()
    short = m.iloc[-120:].copy()
    short.iloc[-1] = short.iloc[-1] * 1.0001           # 최근 값은 네이버(정본)가 이긴다
    s = M._extend_kr(short, '^KS11')
    assert len(s) >= 260 and s.index.is_monotonic_increasing
    assert s.iloc[-1] == short.iloc[-1]
    assert M._extend_kr(short, '^GSPC') is short, '미국 지수는 건드리지 않는다'


def test_스냅샷도_1년_최고로_잰다(monkeypatch):
    """12-22 실물 — 네이버 110일치만 오면 코스피가 -43.24% 대신 -28.98% 였다."""
    import kr_index as KI
    import kr_snapshot as KS
    px = pd.read_parquet(os.path.join(os.path.dirname(__file__), '..', 'data', 'research', 'macro_long_px.parquet'))
    px.index = pd.to_datetime(px.index)

    def short(sym, count=400):
        last = {'^KS11': 5173.41, '^KQ11': 744.27}[sym]
        s = px[KI.MACRO_COL[sym]].dropna()
        s = s[s.index < '2026-12-22'].iloc[-110:]
        return pd.concat([s, pd.Series([last], index=[pd.Timestamp('2026-12-22')])])
    monkeypatch.setattr(KI, 'series', short)
    out = KS._indices({}, [])
    assert out['코스피']['from_52w_high'] == -43.24 and out['코스피']['high_52w_date'] == '2026-06-22'
    assert out['코스닥']['from_52w_high'] == -39.3


def test_1년이_안_되면_52주_고점을_만들지_않는다(monkeypatch):
    import kr_index as KI
    import kr_snapshot as KS
    s = pd.Series(range(100, 210), index=pd.bdate_range(end='2026-12-22', periods=110), dtype=float)
    assert KI.high_52w(s) == (None, None)
    monkeypatch.setattr(KI, 'series', lambda sym, count=400: s)
    monkeypatch.setattr(KI, 'extend', lambda x, sym: x)      # 앞 구간 파일을 못 읽은 날
    warn = []
    out = KS._indices({}, warn)
    assert out['코스피']['from_52w_high'] is None and any('1년이 안 돼' in w for w in warn)
