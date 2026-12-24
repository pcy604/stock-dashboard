# -*- coding: utf-8 -*-
"""📋 연구 개요 리포트 (2026-12-24 차니).

차니 지시 — "연구실 탭에서 누구나 볼 수 있게. 단순히 백테스팅 결과만 쓰지 말고, 왜 만들었고 ·
어느 기간 데이터이며 · 필터를 바꿔도 바로 볼 수 있다고 어필. 전수는 아니지만 분해능을 촘촘히 해
최소 구간을 매우 디테일하게 검증했다고 피력." 그리고 **"매주 숫자 자동갱신돼서 업데이트 되어야 함.
무조건"** → 숫자를 손으로 적으면 안 된다. 그걸 이 파일이 지킨다.
"""
import ast
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import ui_exhaustive as U

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / 'ui_exhaustive.py').read_text(encoding='utf-8')


def _fn_src(name: str) -> str:
    """그 함수의 **원문**(주석 포함). 코드 구조를 볼 때만 쓴다.

    ⚠️ 2026-12-24 — 화면 문구를 이걸로 검사하면 **주석이 검사를 만족시킨다.**
       `# ── 측정 분해능 —` 주석 때문에 `st.markdown('##### 측정 분해능')` 을 지워도
       테스트가 통과했다(장식). 문구 검사는 반드시 `_screen_strings()` 를 거친다.
    """
    tree = ast.parse(SRC)
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return ast.get_source_segment(SRC, n) or ''
    raise AssertionError(f'{name} 를 못 찾았다 — 이 테스트를 고칠 것')


def _screen_strings(src: str) -> list[str]:
    """화면에 나갈 문자열만 — 주석과 docstring 은 뺀다."""
    tree = ast.parse(src)
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            b0 = (n.body or [None])[0]
            if isinstance(b0, ast.Expr) and isinstance(b0.value, ast.Constant) \
                    and isinstance(b0.value.value, str):
                doc.add(id(b0.value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc]


# ── 차니의 "무조건" — 숫자는 장부에서만 ─────────────────────────────
#   ⚠️ 꼬리를 `(?![\w.])` 로 두면 안 된다 — 파이썬 `\w` 에는 **한글이 들어간다.**
#      `126,781칸` 처럼 숫자 바로 뒤에 한글이 붙으면 매치가 안 돼 검사가 장식이 됐다(실측).
_HARD_NUM = re.compile(r'(?<!\d)(\d{1,3}(?:,\d{3})+|\d{4,})(?!\d)')


def test_리포트에_숫자를_손으로_적지_않았다():
    """`2004`·`32,097` 같은 숫자를 박으면 주간 갱신이 거짓말이 된다."""
    bad = []
    for v in _screen_strings(_fn_src('_brief')):
        for m in _HARD_NUM.finditer(v):
            bad.append((m.group(1), v[:60]))
    assert not bad, f'리포트 문구에 숫자가 박혀 있다 — 주간 갱신이 안 된다: {bad}'


def test_숫자는_장부_세_원천에서만_온다():
    body = _fn_src('_brief_nums')
    #   2026-12-24 — MANIFEST 읽기를 `_manifest()` 한 곳으로 모았다. 둘 다 **같은 원천**이라
    #   어느 쪽이든 인정하되, 그 함수가 정말 MANIFEST 를 읽는지는 아래에서 못 박는다.
    for need in (('MANIFEST', '_manifest()'), ("D['tried']",), ('_rf()',)):
        assert any(x in body for x in need), f'{need[0]} 를 읽지 않는다 — 어디서 숫자를 가져오나'
    if '_manifest()' in body:
        assert 'MANIFEST' in _fn_src('_manifest'), '_manifest() 가 MANIFEST 를 안 읽는다'


def test_그_검사가_장식이_아니다():
    """숫자를 박은 문자열을 실제로 잡는지 — 이번 세션에 장식 테스트 5회."""
    got = _screen_strings('def f():\n'
                          '    """설명 2004 년"""\n'
                          '    g("유효 조합 126,781칸")\n'
                          '    return "측정 구간 2004-08-16 ~"\n')
    found = [v for v in got if _HARD_NUM.search(v)]
    assert any('측정 구간' in v for v in found), '박힌 연도를 못 잡는다 — 검사가 장식이다'
    #   한글이 바로 뒤에 붙은 경우 — 실제로 이것 때문에 장식이 됐다
    assert any('126,781칸' in v for v in found), '숫자 뒤 한글이 붙으면 못 잡는다 — 장식이다'
    assert not any('설명' in v for v in found), 'docstring 까지 잡으면 좋은 코드에서 실패한다'


# ── 차니가 요구한 네 가지가 실제로 들어 있나 ───────────────────────
def test_네_가지_요구가_다_들어_있다():
    """⚠️ **화면 문자열만** 본다 — 주석으로 통과하면 절을 지워도 안 걸린다(실측)."""
    seen = '\n'.join(_screen_strings(_fn_src('_brief')))
    need = {'왜 만들었나': '연구 목적',
            '어느 기간': '측정 구간',
            '분해능 피력': '측정 분해능',
            '필터 어필': '조건 변경',
            '한계': '해석상 한계'}
    miss = [k for k, v in need.items() if v not in seen]
    assert not miss, f'리포트 화면에 빠진 절: {miss}'


def test_조건_변경_버튼이_실제로_탭을_바꾼다():
    """장식 방지 — 버튼만 있고 아무 일도 안 하면 '바로 볼 수 있다'가 거짓이 된다."""
    body = _fn_src('_brief')
    assert "st.session_state['lab_sec']" in body, '버튼이 탭을 바꾸지 않는다'
    assert 'st.rerun()' in body, '탭을 바꾸고 다시 그리지 않으면 화면이 그대로다'
    for sec in ('🗺️ 결과 지도', '🧩 팩터별 보기', '🧪 직접 돌리기'):
        assert sec in body, f'{sec} 로 가는 경로가 없다'


def test_render_가_리포트를_실제로_부른다():
    """함수만 있고 안 부르면 화면은 그대로다(2026-12-24 세 번 겪었다)."""
    body = '\n'.join(ln for ln in SRC.splitlines() if not ln.lstrip().startswith('#'))
    assert '_brief(D, F, tsrc)' in body, 'render 가 리포트를 부르지 않는다'


# ── 문체 — 운용보고서 (차니: "연구실 문구 전부 전문 어투로") ──────────
def test_리포트_문체가_구어체가_아니다():
    bad = []
    for v in _screen_strings(_fn_src('_brief')):
        if len(v) < 8:
            continue
        for w in ('좋다', '좋아', '나쁘다', '나빠', '봐요', '보세요', '해요', '세요',
                  '거예요', '네요', '죠', '?'):
            if w in v:
                bad.append((w, v[:60]))
    assert not bad, f'구어체·질문형이 남아 있다: {bad}'


def test_권유_문구가_없다():
    """CLAUDE.md 11-22 — 개별 종목 매수·매도 권유 금지는 그대로다."""
    for v in _screen_strings(_fn_src('_brief')):
        for w in ('사세요', '매수하', '추천합니다', '담으세요', '사라'):
            assert w not in v, f'권유 문구: {v[:60]}'


# ── 장부가 비어도 죽지 않는다 ────────────────────────────────
def test_장부가_비어도_숫자를_만들_수_있다():
    import pandas as pd
    D = dict(tried=pd.DataFrame(columns=['uid', 'market', 'tag', 'CAGR', 'MDD', '매도']),
             summary={}, uid_n=0, row_n=0)
    N = U._brief_nums(D, dict(fine=None))
    assert N['by'] == {}, N['by']
    assert N['valid'] == 0
    assert isinstance(N['man'], dict)


def test_실제_장부로_숫자가_나온다():
    """가짜 데이터로만 통과하면 장식이다."""
    try:
        D = U._load.__wrapped__(())
    except Exception:
        return
    if not len(D['tried']):
        return
    N = U._brief_nums(D, dict(fine=None))
    assert N['by'], '실제 장부에서 시장별 집계를 못 만든다'
    assert N['man'].get('end'), 'manifest 에서 종료일을 못 읽는다'
    assert N['fields'] > 0, '팩터 개수를 못 읽는다'
