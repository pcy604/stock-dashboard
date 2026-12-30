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


def test_기준값_열은_숫자다():
    """표 칸에 문자열 숫자를 넣지 않는다."""
    src = _fn_src('_f_cap')
    assert '_fmt(x[' not in src, '기준값에 _fmt(=문자열)를 다시 넣었다 — 정렬이 사전순이 된다'
    assert "float(x['제한'])" in src, '기준값을 float 로 넣지 않는다'


def test_조건없음은_결측이_아니라_비고다():
    """「조건 없음」은 **뜻이 있는 줄**이다 — 값이 비었다고 '-' 로 뭉뚱그리면 못 찾는다."""
    src = _fn_src('_f_cap')
    assert "'비고'" in src and '조건 없음' in src, '조건 없음 줄을 구분할 방법이 사라졌다'


def test_기준값_머리행에_단위가_붙는다():
    src = _fn_src('_f_cap')
    assert '_funit(key)' in src, '단위를 머리행에 붙이지 않는다(CLAUDE.md ③)'
    assert re.search(r"_cv\s*=\s*f'\{nm\} \{op\}'", src), '열 이름을 한 곳에서 만들지 않는다'


def test_단위는_한_곳에서만_온다():
    """단위를 손으로 적지 않는다 — `quant_engine.FIELDS` 가 정본이다."""
    src = _fn_src('_funit')
    assert 'Q.FIELDS' in src, '단위를 FIELDS 가 아닌 데서 가져온다'
    import quant_engine as Q
    import ui_exhaustive as U
    assert U._funit('per') == '배' and U._funit('roe') == '%' and U._funit('opm') == '%'
    assert U._funit('ma_gap:20') == '%', '파라미터가 붙은 키도 단위를 찾아야 한다'
    #   뜻 없는 단위는 붙이지 않는다 — `(0/1)` 머리행은 읽는 사람에게 아무것도 알려 주지 않는다
    assert U._funit('acc') == '' and U._funit('macd_hist') == ''
    assert U._funit('없는키') == '', '모르는 키에 단위를 지어내면 안 된다'
    assert Q.FIELDS['per'][1] == '배'          # 정본이 바뀌면 이 검사도 같이 깨져야 한다


def test_진척도_열은_칠하지_않는다():
    """연구실에서 나온 색 결함 — 진행률이 성적처럼 초록이었다."""
    import pandas as pd
    import table_ui as T
    plan = T.color_plan(pd.DataFrame({'진행(%)': [100.0, 50.0], 'CAGR(%)': [12.0, -3.0]}))
    assert '진행(%)' not in plan and 'CAGR(%)' in plan


def test_그_검사가_장식이_아니다():
    """되돌리면 잡히는지 — 이번 세션에 장식 테스트 7회."""
    src = _fn_src('_f_cap')
    assert "_fmt(x['제한'], 1)" not in src          # 되돌린 모양
    bad = "f'{nm} {op}': ('조건 없음' if x['제한'] is None else _fmt(x['제한'], 1))"
    assert bad not in SRC, '옛 코드가 그대로 남아 있다'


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


def test_축_제목에_단위가_있다():
    """CLAUDE.md — 칸이 아니라 **머리행·축**에 단위. PBO 는 확률이라 % 로 읽는다."""
    #   ⚠️ 단위가 따옴표 **밖**에 붙는 축이 있다(`… + (f' ({_u})' if _u else '')`) —
    #      문자열 리터럴만 보면 그걸 놓치고 좋은 코드에서 실패한다(실측).
    lines = [ln for ln in SRC.splitlines() if re.search(r"title=f?'", ln)]
    axis = [ln for ln in lines if any(k in ln for k in ('CAGR', 'MDD', 'PBO', '기준값', '폭'))]
    assert len(axis) >= 4, f'축 제목을 {len(axis)}개밖에 못 찾았다 — 검사가 깨졌다'
    for ln in axis:
        assert any(u in ln for u in ('(%)', '(배)', '({_u})', '(표본')), \
            f'단위 없는 축 제목: {ln.strip()[:90]!r}'
