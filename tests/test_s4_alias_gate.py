# -*- coding: utf-8 -*-
"""4단계 관문이 alias 를 같이 빼는가 — 안 빼면 4b·4c 가 영영 안 열린다.

2026-12-23 사고: US 4a 267칸 중 23칸은 축 값이 바탕의 기본값과 같아 명세가 바탕과
똑같아졌고, 그래서 alias 로 적혔다(영원히 `done` 에 안 들어간다). alias 를 모르는
관문은 매 회차 "4a 가 아직 안 끝났다"고 보고 4a 만 돌려주고, plan() 은 그 23칸을
alias 라 걸러내 0칸을 받는다 → "✓ 계획표를 다 끝냈다" 를 찍으며 4b 를 한 칸도 안 연다.
run 45~48 네 회차가 그렇게 헛돌았다.
"""
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import research.exhaustive_search as E  # noqa: E402

SRC = os.path.join(os.path.dirname(os.path.abspath(E.__file__)), 'exhaustive_search.py')
TXT = open(SRC, encoding='utf-8').read()


def test_관문_두_곳이_alias_를_함께_뺀다():
    """`u not in done` 만 보는 관문이 남아 있으면 안 된다."""
    gates = re.findall(r'if \[u for u in (out|b4) if u not in done[^\]]*\]', TXT)
    assert len(gates) == 2, f'관문이 2개여야 한다(4a→4b, 4b→4c): {gates}'
    for g in re.findall(r'if \[u for u in (?:out|b4) if u not in done([^\]]*)\]', TXT):
        assert 'not in al' in g, (
            '관문이 alias 를 안 뺀다 — 기본값과 같은 축 칸이 alias 로 적히면 '
            f'그 단계가 영영 안 열린다: {g!r}')


def test_장부에_alias_인_4a_칸이_실제로_있다():
    """카나리 — alias 가 0 이면 위 테스트는 아무것도 지키지 못한다."""
    al = E.load_alias()
    a4 = [u for u in al if u.split('|')[1:2] == ['4a']]
    assert a4, 'alias 에 4a 칸이 없다 — 관문 버그를 재현할 표본이 사라졌다(사고가 재발해도 모른다)'


def _done():
    out = {}
    for p in ('tried.jsonl', 'tried.US.jsonl', 'tried.KR.jsonl'):
        f = os.path.join(E.OUT, p)
        if not os.path.exists(f):
            continue
        for line in open(f, encoding='utf-8'):
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get('uid'):
                out[r['uid']] = {**E._uid_meta(r['uid']), **r}
    return out


def test_4a_가_끝난_시장은_4b_가_열린다():
    """실제 장부로 — 4a 가 (alias 제외) 다 끝났으면 계획표에 4b 가 나와야 한다."""
    done, al = _done(), E.load_alias()
    for mk in ('KR', 'US'):
        out = E._s4_uids(mk, done, random.Random(f'{E.PLAN_VER}|{mk}'))
        a4 = [u for u in out if u.split('|')[1] == '4a']
        if not a4 or [u for u in a4 if u not in done and u not in al]:
            continue                      # 이 시장은 아직 4a 중 — 검사 대상이 아니다
        assert [u for u in out if u.split('|')[1] == '4b'], (
            f'{mk}: 4a 가 끝났는데 4b 가 한 칸도 안 열렸다')
