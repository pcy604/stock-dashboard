# -*- coding: utf-8 -*-
"""🔭 전수 탐색 · 🧩 팩터별 보기 — **모든 팩터**가 같은 격자로 보이는지 (2026-12-16).

차니 지시: "per 만 만든다고 삽질하지 말고, 모든 팩터에 대해 볼 수 있게."
여기서 지키는 것은 **팩터 일반성**이다.
  ① 22개 팩터가 전부 같은 격자(분위 NB칸 · 단측 임계 18칸)를 시장마다 갖는다
     — 한 팩터만 손으로 채워 넣으면 여기서 걸린다.
  ② 팩터 색인(_fx_index)이 장부를 **직접 훑은 결과와 같다** — 색인이 틀리면 남의 칸이 섞인다.
  ③ ⓒ '짝' 표는 2팩터 칸(2a)만 쓴다 — 3팩터 칸(2b)을 섞으면 '짝' 이 거짓말이 된다
     (12-16 실측: 'RS 상대강도' 줄의 최고 칸이 사실은 이익개선폭+RS+PER 3겹이었다).
  ④ _shape 는 정해진 말만 돌려준다(표에서 잘리지 않게 짧게).
"""
from __future__ import annotations

import collections
import importlib.util
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIED = os.path.join(ROOT, 'results', 'exhaustive', 'tried.jsonl')

pytestmark = pytest.mark.skipif(not os.path.exists(TRIED), reason='장부가 없으면 볼 것이 없다')


def _ex():
    sp = importlib.util.spec_from_file_location('_ex_fx', os.path.join(ROOT, 'research', 'exhaustive_search.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _rows():
    out = []
    with open(TRIED, encoding='utf-8') as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
            except Exception:
                continue
            p = str(r.get('uid', '')).split('|')
            if len(p) >= 4:
                out.append((p[1], p[2], p[3]))
    return out


def _keys(body: str) -> list[str]:
    return [lay.rpartition(':')[0] for lay in body.split('~')[0].split('+') if lay.rpartition(':')[0]]


def test_every_factor_has_the_same_grid():
    """① 팩터마다 분위 NB칸 · 임계 18칸이 시장마다 똑같이 있다."""
    EX = _ex()
    cnt = collections.Counter()
    for tag, mk, body in _rows():
        for k in set(_keys(body)):
            cnt[(k, tag, mk)] += 1
    missing = []
    for _g, f in EX.FIELDS:
        for mk in EX.MARKETS:
            if cnt[(f, '1b', mk)] != EX.NB:
                missing.append(f'{f}/{mk} 분위 {cnt[(f, "1b", mk)]}≠{EX.NB}')
            if cnt[(f, '1c', mk)] == 0:
                missing.append(f'{f}/{mk} 임계 0칸')
    assert not missing, '팩터마다 격자가 다르면 팩터끼리 비교할 수 없다: ' + ' · '.join(missing[:8])


def test_factor_index_matches_a_plain_scan():
    """② ui_exhaustive 의 팩터 색인 = 장부를 직접 훑은 결과."""
    import ui_exhaustive as U
    uids = []
    with open(TRIED, encoding='utf-8') as fh:
        for ln in fh:
            try:
                uids.append(str(json.loads(ln)['uid']))
            except Exception:
                continue
    idx = U._fx_index(('t',), tuple(uids))
    raw: dict[str, set] = {}
    for i, u in enumerate(uids):
        p = u.split('|')
        if len(p) < 4:
            continue
        for k in set(_keys(p[3])):
            raw.setdefault(k, set()).add(i)
    for k, pos in idx.items():
        assert len(pos) == len(set(pos)), f'{k}: 같은 칸이 두 번 들어갔다'
        assert set(pos) == raw.get(k, set()), f'{k}: 색인이 장부와 다르다'


def test_pair_view_uses_two_factor_cells_only():
    """③ 2a 는 두 겹, 2b 는 세 겹 — '짝' 표가 2a 만 쓰는 근거."""
    n2 = n3 = 0
    for tag, _mk, body in _rows():
        if tag == '2a':
            n2 += 1
            assert len(_keys(body)) == 2, f'2a 인데 겹이 2개가 아니다: {body}'
        elif tag == '2b':
            n3 += 1
            assert len(_keys(body)) == 3, f'2b 인데 겹이 3개가 아니다: {body}'
    assert n2 and n3
    src = open(os.path.join(ROOT, 'ui_exhaustive.py'), encoding='utf-8').read()
    # 2팩터 탭은 2a 만, 3팩터 탭은 2b 만 — 섞으면 '짝'·'세 겹'이라는 말이 거짓이 된다
    pair = src[src.index('def _f_pair('):src.index('def _f_triple(')]
    assert "'2a'" in pair and "'2b'" not in pair, '2팩터 탭이 3팩터 칸을 섞고 있다'
    trip = src[src.index('def _f_triple('):src.index('def _f_digital(')]
    assert "'2b'" in trip, '3팩터 탭이 2b 칸을 쓰지 않는다'


def test_shape_words_are_short_and_fixed():
    """④ 표에 들어가는 말은 정해진 짧은 말뿐 — 길면 열에서 잘린다."""
    import ui_exhaustive as U
    sides, steps = {'큰 쪽', '작은 쪽', '없음', '확인 불가'}, {'한 방향', '들쭉날쭉', '-'}
    cases = [
        ([1, 2, 3, 4, 5], ('큰 쪽', '한 방향')),
        ([5, 4, 3, 2, 1], ('작은 쪽', '한 방향')),
        ([10, 1, 9, 1, -1], ('작은 쪽', '들쭉날쭉')),
        ([1, 5, 0, 6, 1.2], ('없음', '들쭉날쭉')),
        ([1, 2], ('확인 불가', '-')),
    ]
    for vals, want in cases:
        got = U._shape([{'CAGR': v} for v in vals])
        assert got == want, f'{vals} → {got} (기대 {want})'
        assert got[0] in sides and got[1] in steps
        assert all(len(x) <= 7 for x in got)
