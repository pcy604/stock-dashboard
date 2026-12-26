# -*- coding: utf-8 -*-
"""🔬 연구실 문체 — 운용보고서 (2026-12-24 차니).

차니 지시 — "리포트는 실제 증권가/자문사에서 쓰는듯한 전문적인 어투" → 범위 확정:
**"연구실 문구 전부 전문 어투로"**.

규칙(CLAUDE.md 2026-11-15 3차 '공개 문구 = 규칙 명세 문체' 와 같은 방향):
  · 질문형·구어체·명령형을 쓰지 않는다
  · 평가어(좋다/나쁘다) 대신 사실 기술(지수 상회/하회)
  · 종결체는 `~입니다` 로 통일한다 — 실측 284 대 17 로 압도적이었고,
    284곳을 평서체로 뒤집으면 사이트 전체와 기존 번역 3,411항목이 함께 깨진다
  · ⚠️ **뜻과 경고 강도는 낮추지 않는다** — PBO·생존편향·'검증 통과가 아니다' 는 그대로

⚠️ 이 검사는 `ui_exhaustive.py` 의 **화면 문자열만** 본다. 주석·docstring 은 제외한다
   (설명문에 구어체를 쓰는 것은 막을 일이 아니다).
   `research/exhaustive_search.py` 가 만드는 REPORT.md 본문은 **측정 산출물**이라 제외한다.
"""
import ast
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / 'ui_exhaustive.py').read_text(encoding='utf-8')


def _screen_strings(src: str) -> list[str]:
    """화면에 나갈 수 있는 문자열만 — 주석과 docstring 은 뺀다."""
    tree = ast.parse(src)
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            b0 = (n.body or [None])[0]
            if isinstance(b0, ast.Expr) and isinstance(b0.value, ast.Constant) \
                    and isinstance(b0.value.value, str):
                doc.add(id(b0.value))
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc
            and re.search('[가-힣]', n.value)]


SCREEN = _screen_strings(SRC)


def test_화면에_문구가_실제로_있다():
    """장식 방지 — 추출이 비면 아래 검사가 전부 공짜로 통과한다."""
    assert len(SCREEN) > 300, f'화면 문자열이 {len(SCREEN)}개뿐 — 추출이 깨졌다'


def test_질문형을_쓰지_않는다():
    bad = [v[:70] for v in SCREEN if re.search(r'[?？]', v)]
    assert not bad, f'질문형: {bad}'


def test_명령형_구어체를_쓰지_않는다():
    bad = [v[:70] for v in SCREEN if re.search(r'(보세요|마세요|하세요|해요|거예요|네요|합시다)', v)]
    assert not bad, f'명령형·구어체: {bad}'


def test_평가어_대신_사실을_적는다():
    """'좋다/나쁘다' 는 판단이다. '지수 상회/하회' 는 사실이다."""
    bad = [v[:70] for v in SCREEN if re.search(r'(좋다|좋은|좋아|나쁘다|나쁜|나빠|훌륭)', v)]
    assert not bad, f'평가어: {bad}'


#   ⚠️ 2026-12-24 — 이 판정을 검사와 '장식이 아니다' 양쪽에 따로 적었더니 **두 곳이 어긋났다**
#      (한쪽에만 `~보다` 예외가 있어 좋은 문장에서 실패했다). 한 함수로 둔다.
_PLAIN = re.compile(r'(?<=[가-힣])(?<!니)(?<!마)다(?=[\s.,)·—*]|$)')


def _plain_endings(v: str) -> list[str]:
    """그 문자열의 **평서체 종결** 자리들. 관형절·인용·비교 조사는 뺀다."""
    out = []
    for m in _PLAIN.finditer(v):
        #   `**...낮다**는 모양` 처럼 굵게 표시 뒤에 조사가 온다 — `*` 를 건너뛰고 본다.
        if v[m.end():].lstrip('*')[:1] in ('는', '고', '며', '면', '가', '도', '만', '시'):
            continue                # ~다는/~다고 = 관형절·인용, 종결이 아니다
        if v[max(0, m.start() - 1):m.end()] == '보다':
            continue                # ~보다 = 비교 조사
        out.append(v[max(0, m.start() - 36):m.end() + 2])
    return out


def test_종결체가_존댓말로_통일돼_있다():
    """`~이다`·`~한다` 와 `~입니다` 를 섞지 않는다."""
    bad = [h for v in SCREEN for h in _plain_endings(v)]
    assert not bad, f'평서체 종결이 섞여 있다({len(bad)}건): {bad[:6]}'


def test_개별_종목_권유는_여전히_금지다():
    """CLAUDE.md 2026-11-22 — 실적 공개는 뒤집혔지만 **권유 금지는 그대로**다."""
    for v in SCREEN:
        for w in ('사세요', '담으세요', '추천합니다', '매수하십시오', '사십시오'):
            assert w not in v, f'권유 문구: {v[:70]}'


def test_경고의_강도를_낮추지_않았다():
    """문체를 다듬다가 경고를 물타기하면 안 된다 — 이 문장들은 반드시 남아 있어야 한다."""
    #   ⚠️ 2026-12-24 — 처음엔 `검증 통과가 아닙니다` 하나만 봤다. 같은 문구가 여러 곳에
    #      있어 **한 곳을 물타기해도 통과했다**(장식). 문장별로 따로 못 박는다.
    need = ['벤치마크 초과는 통계적 검증 통과와 다릅니다.',        # 벤치마크 초과 ≠ 검증 통과
            '지수 초과는 검증 통과가 아닙니다',                   # 지수 초과 ≠ 검증 통과
            '합격 증명이 아닙니다',                               # PBO·DSR 은 단계 단위
            '생존편향',                                           # 한계를 지우지 않는다
            '추천 목록이 아니라',                                 # 측정 기록이다
            '최적 전략」으로 해석하지 않습니다']                   # CAGR 1등 ≠ 최적
    miss = [x for x in need if not any(x in v for v in SCREEN)]
    assert not miss, f'경고 문장이 사라졌다: {miss}'


def test_그_검사가_장식이_아니다():
    """구어체·평서체를 실제로 잡는지 — 이번 세션에 장식 테스트 6회."""
    got = _screen_strings('def f():\n'
                          '    """설명 — 좋다고 보세요?"""\n'
                          '    a = "오른쪽 위로 갈수록 좋다"\n'
                          '    b = "한 번 보세요"\n'
                          '    c = "이 값 이상을 사면?"\n'
                          '    d = "그래서 장부를 지우지 않는다."\n'
                          '    e = "지수보다 높다는 뜻입니다"\n'
                          '    return a, b, c, d, e\n')
    assert any('좋다' in v for v in got), '평가어를 못 잡는다'
    assert any('보세요' in v for v in got), '명령형을 못 잡는다'
    assert any('?' in v for v in got), '질문형을 못 잡는다'
    assert not any('설명' in v for v in got), 'docstring 까지 잡으면 좋은 코드에서 실패한다'
    hits = [v for v in got if _plain_endings(v)]
    assert any('지우지 않는다' in v for v in hits), '평서체 종결을 못 잡는다'
    assert not any('높다는 뜻입니다' in v for v in hits), '~다는 관형절을 잡으면 오탐이다'
    assert not _plain_endings('지수보다 낮습니다'), '~보다 비교 조사를 잡으면 오탐이다'
    assert not _plain_endings('양 끝이 낮다**는 모양입니다'), '굵게 표시 뒤 조사를 못 건너뛴다'
