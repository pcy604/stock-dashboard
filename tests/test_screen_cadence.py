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


def test_주기를_워크플로에서_실제로_읽는다():
    """`None` 으로 조용히 떨어지면 고침이 무용지물이다 — 실제로 2026-12-24 그랬다
    (`io` 를 import 하지 않고 `io.open` 을 불러 except 로 빠졌다)."""
    for wf in ('research-exhaustive', 'research-rollforward'):
        got = U._cron_fmt((WF / f'{wf}.yml').read_text(encoding='utf-8')) if wf in RETIRED else U._cron_every(wf)
        assert got, f'{wf} 의 주기를 못 읽었다 — 화면이 주기를 아예 안 적게 된다'
        assert re.fullmatch(r'(매시간|\d+시간마다|하루 \d+번)', got), got


def test_일부러_끈_워크플로는_주기를_적지_않는다():
    """2026-12-29 — 옛 전수 측정은 꺼져 있는데 파일 cron 때문에 '2시간마다 자동 실행'이라 적혔다(거짓)."""
    for wf in RETIRED:
        assert U._cron_every(wf) is None, wf


def test_화면_주기가_워크플로_cron_과_같다():
    txt = (WF / 'research-exhaustive.yml').read_text(encoding='utf-8')
    hours = re.findall(r"cron:\s*'[^']*?\s\*/(\d+)\s", txt)
    assert hours, 'research-exhaustive 의 cron 에서 시 간격을 못 찾았다 — 이 테스트를 고칠 것'
    assert U._cron_fmt(txt) == f'{hours[0]}시간마다'
    if 'research-exhaustive' in RETIRED:                 # 꺼 둔 동안은 출처에 주기를 적지 않는다
        assert '시간마다' not in U.SRC, U.SRC
    else:
        assert U._cron_every('research-exhaustive') == f'{hours[0]}시간마다'
        assert f'{hours[0]}시간마다' in U.SRC, f'출처 문구가 cron 과 다르다: {U.SRC}'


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


def test_못_읽으면_주기를_아예_안_적는다():
    """틀린 숫자를 적느니 안 적는다 — CLAUDE.md '없는 데이터를 있는 척하지 않는다'."""
    assert U._cron_every('이런-워크플로는-없다') is None
    assert U._cad('이런-워크플로는-없다') == ''


def test_cron_모양별_문구():
    f = U._cron_fmt
    assert f("    - cron: '0 * * * *'") == '매시간'
    assert f("    - cron: '0 */6 * * *'") == '6시간마다'
    assert f("    - cron: '30 2,14 * * *'") == '하루 2번'
    assert f("    - cron: '0 9 * * 1-5'") == '하루 1번'
    assert f("    - cron: 'bad'") is None, '5칸이 아닌 cron 을 읽은 척하면 안 된다'
    assert f('cron 이 없다') is None
    #   주기가 섞여 있으면 한마디로 못 적는다 — 우기지 않는다
    assert f("    - cron: '0 */2 * * *'\n    - cron: '0 */6 * * *'") is None


def test_측정_구간이_시작일부터_적힌다():
    m = {'end': '2026-12-07', 'start': {'KR': '2004-08-16', 'US': '2014-03-01'}}
    t = U._span_txt(m)
    assert '2004-08-16' in t and '2014-03-01' in t, f'시작일이 없다: {t}'
    assert '2026-12-07' in t
    assert '22.3년' in t and '12.8년' in t, f'연수가 없다 — 미국이 10년 짧은 게 안 보인다: {t}'


def test_시작일이_없으면_확인_불가라고_적는다():
    """추측하지 않는다 — CLAUDE.md 데이터 원칙."""
    assert '확인 불가' in U._span_txt({'end': '2026-12-07'})
    assert '확인 불가' in U._span_txt({'end': '2026-12-07', 'start': {}})
    assert '확인 불가' in U._span_txt({'start': {'KR': '2004-08-16'}})
    assert '확인 불가' in U._span_txt({})


def test_배너가_구간_함수를_실제로_쓴다():
    """장식 방지 — 함수만 있고 안 부르면 화면은 그대로다(2026-12-24 세 번 겪었다)."""
    src = (ROOT / 'ui_exhaustive.py').read_text(encoding='utf-8')
    body = '\n'.join(ln for ln in src.splitlines() if not ln.lstrip().startswith('#'))
    i = body.index('def _conditions_banner')
    assert '_span_txt(m)' in body[i:i + 3000], '측정 조건 배너가 구간을 적지 않는다'


def test_실제_장부에_구간이_있다():
    """지금 장부로도 구간이 나오는지 — 테스트가 가짜 데이터로만 통과하면 장식이다."""
    import json
    p = ROOT / 'results' / 'exhaustive' / 'manifest.json'
    if not p.exists():
        return
    t = U._span_txt(json.loads(p.read_text(encoding='utf-8')))
    assert '확인 불가' not in t, f'실제 장부에서 구간을 못 읽는다: {t}'
    assert '한국' in t and '미국' in t, t
