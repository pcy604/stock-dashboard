# -*- coding: utf-8 -*-
"""사이트 설명서의 봇 명령 표 ↔ 실제 봇(`buza-bot/bot.py`)의 환영 문구 (2026-12-13).

CLAUDE.md 에 규칙만 있고 검사가 없었다: "봇 문구(`BOT_CMDS`)는 buza-bot `bot.py`
WELCOME 과 맞춘다." 두 저장소를 따로 운영하므로, 봇에서 명령이 없어지거나 이름이 바뀌어도
사이트 설명서·PDF 는 **옛 명령을 계속 안내한다.** 사용자는 설명서를 보고 누른 뒤
'알 수 없는 명령' 을 받는다.

문구까지 같을 필요는 없다 — 설명서는 명세 문체이고 봇은 메시지 문체다.
**같아야 하는 것은 명령 자체**다.

### 저장소가 둘이라 생기는 한계

이 검사는 `buza-bot` 폴더가 **옆에 있을 때만** 돈다(차니 PC·세션 컨테이너).
stock-dashboard CI 에는 그 폴더가 없어 건너뛴다 — 건너뛴 이유를 메시지로 남긴다.
드리프트는 **두 저장소를 같이 열어 놓고 작업할 때** 생기므로, 바로 그 자리에서 잡힌다.
(저장소 합치기는 2026-12-13 에 '합치지 않는다' 로 결론 났다 — 대신 이런 계약 검사를 둔다.)
"""
import ast
import os
import re
from pathlib import Path

import pytest

import manual

ROOT = Path(__file__).resolve().parents[1]
# 같은 저장소가 환경마다 다른 이름으로 체크아웃된다(buza-bot/sources.py 의 _CAND 와 같은 방식).
_CAND = ('buza-bot', 'buza_bot', 'bot')


def _bot_py() -> Path | None:
    env = os.environ.get('BUZA_DIR')
    if env and (Path(env) / 'bot.py').exists():
        return Path(env) / 'bot.py'
    for base in (ROOT.parent, ROOT.parent.parent):
        for name in _CAND:
            p = base / name / 'bot.py'
            if p.exists():
                return p
    return None


def _welcome(path: Path) -> str:
    """`bot.py` 를 **import 하지 않고** WELCOME 만 꺼낸다(봇은 supabase·텔레그램 설정을 요구한다)."""
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == 'WELCOME' for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f'{path} 에 WELCOME 이 없다')


def _cmds(text: str) -> set:
    """`</b>` 같은 닫는 태그는 빼고 `/명령` 만."""
    return set(re.findall(r'(?:^|[^<\w])/([a-z]+)', text))


@pytest.fixture(scope='module')
def welcome():
    p = _bot_py()
    if p is None:
        pytest.skip('buza-bot 폴더가 옆에 없다 — 이 검사는 두 저장소를 같이 열어 둔 곳에서만 돈다 '
                    '(BUZA_DIR 로 경로를 알려 줄 수 있다)')
    return _welcome(p)


def test_설명서가_안내하는_명령은_봇에_다_있다(welcome):
    """없는 명령을 안내하면 설명서가 거짓말이 된다."""
    doc = _cmds(' '.join(c for c, _d in manual.BOT_CMDS))
    missing = sorted(doc - _cmds(welcome))
    assert not missing, f'manual.BOT_CMDS 가 안내하는데 봇 WELCOME 에 없는 명령: {missing}'


def test_봇이_맨_먼저_내세우는_명령은_설명서에도_있다(welcome):
    """WELCOME 의 '빠른 시작' 4줄 = 처음 보는 사람이 읽는 전부. 설명서가 그걸 빠뜨리면 안 된다."""
    head = welcome.split('<b>전체 명령어</b>')[0]
    doc = _cmds(' '.join(c for c, _d in manual.BOT_CMDS))
    missing = sorted(_cmds(head) - doc)
    assert not missing, f'봇이 빠른 시작으로 내세우는데 manual.BOT_CMDS 에 없는 명령: {missing}'
