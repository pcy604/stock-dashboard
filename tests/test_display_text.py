"""공통 표시 층(table_ui) — 글이 깨지거나 화살표가 반대로 나가지 않는다(2026-12-23 전체 화면 점검)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import table_ui as T  # noqa: E402


def test_tilde_and_dollar_are_literal():
    assert T.md_safe('재무 2016.12~2026.09 · 2021.12~ 구간') == '재무 2016.12\\~2026.09 · 2021.12\\~ 구간'
    assert T.md_safe('US $B/$M') == 'US \\$B/\\$M'
    for keep in ('~~일부러~~', '이미 \\~ 막음', '`a~b~c`', '$$x$$'):
        assert T.md_safe(keep) == keep
    assert T.md_safe('<b>1~2~3</b>', html=True) == '<b>1~2~3</b>'


def test_delta_sign_reads_number_after_words():
    assert [T.delta_sign(x) for x in ('5일 -3.23조원', '20영업일 -0.5%', '직전 20일 대비 −20%')] == [-1, -1, -1]
    assert T.delta_sign('1년 전 대비 +2.6%p') == 1
    assert [T.delta_sign(x) for x in ('2000년 이후 하위 16%', '2026-12-22 작성', '진입 20건', '약세장 (−20% 이하)')] == [0] * 4
    assert [T.delta_sign(x) for x in ('-5%', '+2.0% (5주선 대비)', '3.2%', '$12B', None, 3.2)] == [None] * 6


def test_metric_flips_arrow_and_color_together():
    got = {}

    def orig(self, label, value, delta=None, delta_color='normal', **kw):
        got.update(color=delta_color, arrow=kw.get('delta_arrow'))
    m = T._metric_patch(orig)
    m(None, 'a', 1, '5일 -3조원'); assert got == dict(color='inverse', arrow='down')                  # 빨강 ↓
    m(None, 'a', 1, '20영업일 -0.5%', 'inverse'); assert got == dict(color='normal', arrow='down')     # 빚 감소 = 초록 ↓
    m(None, 'a', 1, '5일 +3조원'); assert got == dict(color='normal', arrow=None)
    m(None, 'a', 1, '5일 -3조원', delta_arrow='off'); assert got == dict(color='normal', arrow='off')   # 직접 정한 것은 그대로


def test_grid_font_reaches_cells():
    src = (ROOT / 'table_ui.py').read_text(encoding='utf-8')
    assert "'.ag-row, .ag-header, .ag-cell, .ag-header-cell': {'font-family': _FONT" in src


def test_factor_bins_use_their_own_names():
    import pandas as pd
    import ui_exhaustive as U
    d = pd.DataFrame([dict(tag='1b', market='KR', uid=f'p3|1b|KR|per:{i}', CAGR=1.0, MDD=-1.0, 매도=50) for i in (1, 7, 21)])
    names = [r['구간'] for r in U._bins_of(d, 'per', 'KR', 5)]
    assert len(set(names)) == 3 and not any('140' in n or '%' in n or '분위' in n for n in names), names


def test_chart_dates_are_numeric_and_numbers_untouched():
    import plotly.graph_objects as go
    f = go.Figure(go.Scatter(x=['2025-01-01'], y=[1])); f.update_layout(yaxis2=dict(overlaying='y'), xaxis2=dict(tickformat='%Y'))
    T.chart_std(f)
    assert [s.value for s in f.layout.xaxis.tickformatstops] == ['%m/%d', '%Y-%m', '%Y']
    assert not f.layout.xaxis2.tickformatstops and f.layout.xaxis2.tickformat == '%Y'          # 직접 정한 형식은 그대로
    assert f.layout.yaxis2.tickmode == 'auto' and f.layout.yaxis.tickmode is None
    assert all(s.dtickrange[0] is not None for s in f.layout.xaxis.tickformatstops)            # 숫자 축에 날짜 형식이 걸리지 않게
    assert T.chart_std({'data': []}) == {'data': []}
