"""상장 시장 고르기(2026-12-29 차니 "한국 누르면 코스피 코스닥 나눠서 볼 수 있게 … 미국도 마찬가지")."""
import copy
import io
import os
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pytest

import ui_exhaustive as U
import ui_steps as X

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research'))


@pytest.mark.parametrize('m,b', [('KR', 'KOSPI'), ('KR', 'KOSDAQ'), ('US', 'NYSE'), ('US', 'NASDAQ')])
def test_시장_조건은_시총_바로_뒤에_들어가고_순위도_그_안에서_매긴다(m, b):
    import exhaustive_search as E
    s = E.spec_of(f'p4|2a|{m}|per:0+vol:26:0', E.base_spec(m, 'v19', start=X.START[m], end='2026-12-07'))
    was = copy.deepcopy(s)
    t = X.boarded(s, b)
    assert s == was, '원래 명세를 고쳤다'
    assert t['filters'][0]['field'] == 'marcap' and t['filters'][1] == dict(field=f'board:{b}', op='>=', value=1)
    assert t['filters'][2:] == s['filters'][1:] and t['pct_base'] == [0, 1]
    assert t.get('bench') == (b if m == 'KR' else s.get('bench')), '미국은 거래소를 나눠도 S&P 500 과 견준다'
    assert X.boarded(s, '') is s


def test_미국_거래소_목록은_두_거래소뿐이고_겹치지_않는다():
    d = pd.read_csv(ROOT / 'data' / 'us_exchange.csv', keep_default_na=False)
    assert set(d['exchange']) == {'NYSE', 'NASDAQ'} and not d['sym'].duplicated().any() and len(d) > 2000


def test_내려받다_끊기면_아무것도_남기지_않는다(monkeypatch, tmp_path):
    import urllib.request
    monkeypatch.setattr(U, 'WAYS', str(tmp_path / 'b'))
    monkeypatch.setattr(U, '_way', lambda: 'big20-mcap-13')
    d = tmp_path / 'b' / 'big20-mcap-13'
    monkeypatch.setattr(urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(b'broken'))
    assert U._fetch('KR', 'KOSPI') is False and os.listdir(d) == []
    z, got = io.BytesIO(), []
    with zipfile.ZipFile(z, 'w') as q:
        q.writestr('KR.json', '{}')
        q.writestr('../x', 'no')
    monkeypatch.setattr(urllib.request, 'urlopen', lambda u, **k: got.append(u) or io.BytesIO(z.getvalue()))
    assert U._fetch('KR', 'KOSPI') and U._fetch('US') and sorted(os.listdir(d)) == ['KOSPI', 'US'] and os.listdir(U._rdir('KR', 'KOSPI')) == ['KR.json']
    assert [u.rsplit('/', 1)[1] for u in got] == ['lab_way_KR_KOSPI_big20-mcap-13.zip', 'lab_way_US_big20-mcap-13.zip']


def test_고른_시장은_이름과_폴더에_함께_반영된다(monkeypatch):
    monkeypatch.setattr(U.st, 'session_state', {'exh_bd': ('KR', 'KOSDAQ')})
    assert U._bd('KR') == 'KOSDAQ' and U._bd('US') == ''
    assert U._mn('KR').endswith('코스닥') and U._mn('US') == U.MK['US']
    monkeypatch.setattr(U.st, 'session_state', {})
    assert U._mn('KR') == U.MK['KR']
    assert set(U.BOARD_TXT) == {'KOSPI', 'KOSDAQ', 'NYSE', 'NASDAQ'}
