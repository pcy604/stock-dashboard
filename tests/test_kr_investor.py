import kr_investor as K

HTML = """<table><tr><th>날짜</th><th>종가</th><th>전일비</th><th>등락률</th><th>거래량</th><th>기관 순매매량</th><th>외국인 순매매량</th><th>외국인 보유주수</th><th>외국인 보유율</th></tr>
<tr><td>2026.11.13</td><td>100,000</td><td>1</td><td>+1%</td><td>10</td><td>+2,000</td><td>-1,000</td><td>5</td><td>50.10%</td></tr>
<tr><td>2026.11.12</td><td>99,000</td><td>1</td><td>+1%</td><td>10</td><td>-500</td><td>3,000</td><td>5</td><td>50.00%</td></tr></table>"""


def test_parse_summary():
    d = K.parse(HTML)
    assert list(d['날짜'].dt.day) == [12, 13] and d['외국인'].tolist() == [3000, -1000]
    s = K.summary(d, 20)
    assert round(s['frgn'], 4) == round((3000 * 99000 - 1000 * 100000) / 1e8, 4)
    assert round(s['hold_chg'], 2) == 0.10


def test_모바일_JSON도_같은_표가_된다():
    r = [{'bizdate': '20261113', 'closePrice': '100,000', 'organPureBuyQuant': '+2,000', 'foreignerPureBuyQuant': '-1,000', 'foreignerHoldRatio': '50.10%'},
         {'bizdate': '20261112', 'closePrice': '99,000', 'organPureBuyQuant': '-500', 'foreignerPureBuyQuant': '3,000', 'foreignerHoldRatio': '50.00%'}]
    a, b = K.parse(HTML), K.parse_api(r)
    assert a.values.tolist() == b[list(a.columns)].values.tolist()
    assert K.parse_api([]).empty


def test_주간_상위_횟수():
    import importlib.util
    import os
    import pandas as pd
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'weekly_top.py')
    sp = importlib.util.spec_from_file_location('weekly_top', p)
    w = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(w)
    d = pd.date_range('2026-01-02', periods=6, freq='W-FRI')
    px = pd.DataFrame({f's{i}': [100 * (1 + i / 100) ** k for k in range(6)] for i in range(30)}, index=d)
    r = w.summarize(px, d[-1], n=4)                                  # 마지막 주는 아직 안 끝났다 → 세지 않는다
    assert list(r['top20'])[-1] == str(d[-2].date()) and r['stocks']['s29'] == [4, 4, 0.0]
    assert r['stocks']['s9'][0] == 0 and r['stocks']['s10'][0] == 4 and r['stocks']['s10'][1] == 0
