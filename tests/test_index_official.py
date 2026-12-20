"""지수 종가 정합(2026-12-21) — 장중에 받은 값이 종가로 박히던 것."""
import importlib.util, json, os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))


def _plan():
    sp = importlib.util.spec_from_file_location('lp', os.path.join(ROOT, 'live', 'plan.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


def test_official_overlay(tmp_path, monkeypatch):
    m = _plan()
    (tmp_path / 'results').mkdir()
    json.dump({'latest_kr': {'facts': {'indices': [{'name': '코스피', 'date': '2026-12-18', 'close': 5150.48}]}}},
              open(tmp_path / 'results' / 'market_report.json', 'w', encoding='utf-8'))
    monkeypatch.setattr(m, 'ROOT', str(tmp_path))
    d = pd.DataFrame({'KOSPI': [5039.69, 5160.37], 'KOSDAQ': [732.5, 748.1], 'SPX': [1, 1]},
                     index=pd.to_datetime(['2026-12-16', '2026-12-18']))
    o = m._official_kr(d)
    assert o.loc['2026-12-18', 'KOSPI'] == 5150.48          # 장중 값 → 공식 종가
    assert o.loc['2026-12-16', 'KOSPI'] == 5039.69          # 리포트에 없는 날짜는 그대로
    assert o.loc['2026-12-18', 'KOSDAQ'] == 748.1


def test_drop_intraday():
    import fetch_macro_long as F
    c = pd.Series([1.0, 2.0], index=pd.to_datetime(['2026-12-17', '2026-12-18']).tz_localize('Asia/Seoul'))
    assert len(F._drop_intraday(c, '^KS11', now='2026-12-18 14:34')) == 1     # 장중 → 오늘 칸 버림
    assert len(F._drop_intraday(c, '^KS11', now='2026-12-18 16:00')) == 2     # 마감 뒤 → 둔다
    assert len(F._drop_intraday(c, '^KS11', now='2026-12-19 07:53')) == 2     # 다음 날 → 둔다
