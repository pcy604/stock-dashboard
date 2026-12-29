# -*- coding: utf-8 -*-
"""화면이 적는 **실행 주기**와 **측정 구간** — 원본에서 읽는지 (2026-12-24 차니).

🚨 화면 열 곳 남짓이 "6시간마다"라고 적고 있었는데 실제는 **2시간마다**였다(롤포워드는
   "3시간마다"라 적고 실제 2시간). 주기를 바꿀 때 워크플로만 고치고 화면을 안 고쳤기 때문이다.
   사람이 두 곳을 맞추는 일은 반드시 어긋난다 → 워크플로 cron 에서 읽는다.
🚨 차니 — "어느 기간의 데이터로 백테스팅한 결과이며"가 화면에 **없었다.** 종료일만 적고
   시작일을 한 번도 안 적었다. manifest 에는 처음부터 있었다.
"""
import ast
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import ui_exhaustive as U

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'tools'))
from platform_watch import RETIRED  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
WF = ROOT / '.github' / 'workflows'


def _screen_strings(src: str) -> list[str]:
    """그 소스의 **화면에 나갈 수 있는** 문자열만 — 주석과 docstring 은 뺀다.

    2026-12-24 — 처음엔 줄 단위로 훑었더니 `_cad` 의 **docstring 예시**(` · 2시간마다`)를
    잡아 좋은 코드에서 실패했다. 설명문에 숫자를 쓰는 것은 막을 일이 아니다 —
    막아야 하는 것은 **화면 문자열**에 주기를 박는 것뿐이다. 그래서 ast 로 가른다.
    """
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


def test_화면_문자열에_주기를_손으로_적지_않는다():
    """화면에 나갈 문자열에 '6시간마다' 같은 숫자를 박아 두면 또 어긋난다."""
    src = (ROOT / 'ui_exhaustive.py').read_text(encoding='utf-8')
    bad = [v[:70] for v in _screen_strings(src) if re.search(r'\d시간마다|\d시간 주기', v)]
    assert not bad, f'화면 문자열에 주기를 손으로 적었다: {bad}'


def test_그_검사가_장식이_아니다():
    """주기를 박은 **화면 문자열**은 잡고, **설명문**은 안 잡는지 — 이번 세션에 장식 테스트 3회."""
    got = _screen_strings('x = "6시간마다 자동 실행"\n'
                          'def f():\n'
                          '    """6시간마다 라고 적힌 설명문"""\n'
                          '    return 1\n')
    assert any('자동 실행' in v for v in got), '화면 문자열을 못 잡는다 — 검사가 장식이다'
    assert not any('설명문' in v for v in got), 'docstring 까지 잡으면 좋은 코드에서 실패한다'
