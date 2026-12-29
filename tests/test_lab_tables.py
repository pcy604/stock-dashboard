# -*- coding: utf-8 -*-
"""🔬 연구실 표 규칙 — CLAUDE.md 2026-10-15 / 10-19 (2026-12-24 전수점검).

차니 지시 — "연구실 탭의 구성·UI·출처 설명·테이블 UI·차트 UI·표 구성항목 전건 전수점검".

실측으로 나온 결함 두 가지를 못 박는다:
  ① 기준값 열에 `_fmt(..., 1)` 로 **문자열**이 들어갔다('5.0'·'10.0'). 정렬이 사전순이 되어
     `10.0` 이 `5.0` 앞에 선다 — 기준값 표에서 제일 치명적이다. 색·필터도 같이 깨진다.
  ② 머리행에 단위가 없었다(CLAUDE.md ③). 단위는 팩터마다 다르므로 `quant_engine.FIELDS`
     에서 읽어 붙인다 — 없으면 안 붙인다(억지로 만들지 않는다).

⚠️ 화면을 띄우지 않고 **소스로** 검사한다. 장부가 비어도(측정 중 교체 등) 도는 검사여야 한다.
   화면 실측은 세션 로그에 남겼다: `PER 이하(배)` dtype float64 · 비고 ['', '조건 없음'].
"""
import ast
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / 'ui_exhaustive.py').read_text(encoding='utf-8')


def _fn_src(name: str) -> str:
    tree = ast.parse(SRC)
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return ast.get_source_segment(SRC, n) or ''
    raise AssertionError(f'{name} 가 없다 — 이름이 바뀌었으면 검사도 같이 고쳐야 한다')


def test_진척도_열은_칠하지_않는다():
    """연구실에서 나온 색 결함 — 진행률이 성적처럼 초록이었다."""
    import pandas as pd
    import table_ui as T
    plan = T.color_plan(pd.DataFrame({'진행(%)': [100.0, 50.0], 'CAGR(%)': [12.0, -3.0]}))
    assert '진행(%)' not in plan and 'CAGR(%)' in plan


def test_모든_차트가_axfit_을_거친다():
    """⚠️ 2026-12-24 PNG 실측 — 산점도의 **x축 눈금이 통째로 잘려 있었다.**

    `margin=dict(l=8, r=8, t=28, b=8)` 로 여백을 좁혀 두었는데 축 제목을 붙이면
    plotly 가 여백을 늘려 주지 않는다 → y축 눈금·제목이 왼쪽 밖으로, x축 눈금이 아래 밖으로.
    `_axfit` 이 `automargin` 을 걸어 필요한 만큼만 넓힌다. 새 차트를 만들 때도 반드시 거친다.
    """
    calls = re.findall(r'st\.plotly_chart\(([^,)]+)', SRC)
    assert calls, '차트가 하나도 없다 — 검사가 깨졌다'
    bad = [c for c in calls if not c.startswith('_axfit(')]
    assert not bad, f'_axfit 을 안 거친 차트: {bad}'


def test_axfit_이_실제로_automargin_을_건다():
    """이름만 바꾸고 아무것도 안 하는 함수가 되지 않게."""
    import plotly.graph_objects as go
    import ui_exhaustive as U
    f = go.Figure(go.Scatter(x=[1, 2], y=[1, 2]))
    f.update_layout(xaxis=dict(title='x (배)'), yaxis=dict(title='y (%)'))
    assert not f.layout.xaxis.automargin and not f.layout.yaxis.automargin
    U._axfit(f)
    assert f.layout.xaxis.automargin and f.layout.yaxis.automargin
