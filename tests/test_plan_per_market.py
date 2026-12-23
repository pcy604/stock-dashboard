# -*- coding: utf-8 -*-
"""판 번호를 시장별로 — 한 시장만 다시 재도 다른 시장 장부가 안 날아간다.

2026-12-23 차니 결정. 12-22 미국 시총 수리로 US 패널 과거값만 바뀌었는데, `PLAN_VER` 를
통째로 올리면 uid 가 전부 달라져 **자료가 멀쩡한 한국 19,969칸까지 버려진다**
("기존 p3 결과는 절대 버리지 말라" — 차니 12-22).
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import research.exhaustive_search as E  # noqa: E402


def test_시장마다_판이_다르게_나온다():
    assert E.plan_ver('KR') == E.PLAN_VER
    assert E.plan_ver('US') == E.PLAN_MARKET.get('US', E.PLAN_VER)
    assert E.plan_ver() == E.PLAN_VER
    assert E.plan_ver('kr') == E.plan_ver('KR'), '대소문자로 판이 갈리면 uid 가 둘로 쪼개진다'


def test_uid_의_판은_그_시장_판이다():
    """계획표가 짜는 uid 의 첫 칸이 그 시장의 판이어야 한다."""
    for mk in E.MARKETS:
        for u in E._s1_uids(mk)[:5] + E._s2_pair_uids(mk)[:5]:
            assert u.split('|')[0] == E.plan_ver(mk), f'{u} 의 판이 {mk} 의 판과 다르다'
            assert u.split('|')[2] == mk


def test_plan_live_가_시장마다_그_판만_살린다():
    assert E.plan_live(f'{E.plan_ver("KR")}|2a|KR|per:0+psr:1')
    assert E.plan_live(f'{E.plan_ver("US")}|2a|US|per:0+psr:1')
    other = 'p9'
    assert not E.plan_live(f'{other}|2a|KR|per:0+psr:1')
    if E.plan_ver('US') != E.plan_ver('KR'):
        assert not E.plan_live(f'{E.plan_ver("KR")}|2a|US|per:0+psr:1'), (
            '옛 판의 US 줄이 장부에 섞이면 두 측정 조건이 한 검증에 들어간다')


def test_새_판도_p3_눈금을_쓴다():
    """⚠️ PLAN_SAME_GRID 에 안 넣으면 bins_of 가 p2 의 5분위를 씌워 없는 성적을 지어낸다."""
    for v in E.PLAN_MARKET.values():
        assert v in E.PLAN_SAME_GRID, f'{v} 가 PLAN_SAME_GRID 에 없다'
    for f in ('per', 'pbr', 'psr'):
        assert E.bins_of(f, E.PLAN_VER) == E.bins_of(f, E.plan_ver('US')), f'{f} 눈금이 판마다 다르다'
    assert E.bins_of('per', 'p2') != E.bins_of('per', E.PLAN_VER), '카나리 — p2 눈금은 달라야 한다'


def _row(uid):
    p = uid.split('|')
    st = {'0': 0, '1b': 1, '1c': 1, '2a': 2, '2b': 2, '3': 3, '4a': 4, '4b': 4, '4c': 4}.get(p[1])
    return json.dumps({'uid': uid, 'market': p[2], 'stage': st, 'tag': p[1],
                       'CAGR': 1.0, 'MDD': -1.0, '매도': 99}, ensure_ascii=False) + '\n'


def test_보관이_그_시장_옛_판만_옮긴다():
    """다른 시장 줄과 지금 판 줄은 원본에 남아야 한다 — 하나라도 옮겨 가면 장부가 사라진다."""
    d = tempfile.mkdtemp()
    try:
        keep_kr = _row('p3|2a|KR|per:0+psr:1')
        keep_us_new = _row('p4|0|US|base')
        gone = _row('p3|2a|US|per:0+psr:1')
        open(os.path.join(d, 'tried.jsonl'), 'w', encoding='utf-8').write(keep_kr + gone + keep_us_new)
        open(os.path.join(d, 'tried.US.jsonl'), 'w', encoding='utf-8').write(gone)
        old_out = E.OUT
        try:
            E.OUT = d
            mv = E.archive_market_plan('US', 'p3')
        finally:
            E.OUT = old_out
        assert mv.get('tried.jsonl') == 1 and mv.get('tried.US.jsonl') == 1, mv
        left = open(os.path.join(d, 'tried.jsonl'), encoding='utf-8').read()
        assert keep_kr in left, '한국 줄이 보관본으로 끌려갔다'
        assert keep_us_new in left, '지금 판의 US 줄까지 옮겼다'
        assert gone not in left
        arch = open(os.path.join(d, 'archive_p3_US', 'tried.jsonl'), encoding='utf-8').read()
        assert gone in arch and keep_kr not in arch
        # 멱등 — 두 번 돌려도 더 옮기지 않는다
        E.OUT = d
        try:
            assert E.archive_market_plan('US', 'p3') == {}
        finally:
            E.OUT = old_out
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_판을_올리기_전에_보관한다():
    """🚨 save_all 은 장부를 done 에서 통째로 다시 쓴다 — 보관을 안 하면 다음 회차가 지운다.
    ensure_manifest 안에서 판 변경 자리가 archive_market_plan 을 부르는지 본문으로 검사한다."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(E.__file__)),
                            'exhaustive_search.py'), encoding='utf-8').read()
    body = src.split('def ensure_manifest', 1)[1].split('\ndef ', 1)[0]
    assert 'archive_market_plan' in body, 'ensure_manifest 가 보관을 안 부른다 — 장부가 지워진다'
    i, j = body.index('archive_market_plan'), body.index("plans[mk] = want")
    assert i < j, '보관보다 판 기록이 먼저면, 중간에 죽을 때 옛 장부가 남지 않는다'
    assert '_gate_or_exit()' in body[:i], '판을 올리면서 data_final 관문을 안 지난다'


def test_보관_뒤_저장해도_보관본과_다른_시장이_남는다():
    """🚨 진짜 위험한 길 — load() 가 옛 판을 거른 채 save_all() 이 장부를 통째로 다시 쓴다.
    보관을 먼저 했으면 원본에서 지워질 게 없고, 보관본과 다른 시장 줄은 그대로여야 한다."""
    d = tempfile.mkdtemp()
    old_out, old_shard = E.OUT, E.SHARD
    try:
        E.OUT = d
        kr = _row(f'{E.plan_ver("KR")}|1b|KR|per:9')
        us_old = _row('p3|1b|US|psr:1')
        us_new = _row(f'{E.plan_ver("US")}|0|US|base')
        open(os.path.join(d, 'tried.jsonl'), 'w', encoding='utf-8').write(kr + us_old)
        open(os.path.join(d, 'tried.US.jsonl'), 'w', encoding='utf-8').write(us_old + us_new)
        E.archive_market_plan('US', 'p3')
        E.use_shard('US')
        E.OUT = d
        E.TRIED = os.path.join(d, 'tried.US.jsonl')
        E.JOURNAL = os.path.join(d, 'tried.part.US.jsonl')
        E.CAND = os.path.join(d, 'cand.US.jsonl')
        E.ALIAS = os.path.join(d, 'alias.US.jsonl')
        done = E.load()
        assert set(done) == {f'{E.plan_ver("US")}|0|US|base', f'{E.plan_ver("KR")}|1b|KR|per:9'}, done.keys()
        E.save_all(done)
        whole = open(os.path.join(d, 'tried.jsonl'), encoding='utf-8').read()
        assert f'{E.plan_ver("KR")}|1b|KR|per:9' in whole, '한국 줄이 사라졌다'
        arch = open(os.path.join(d, 'archive_p3_US', 'tried.jsonl'), encoding='utf-8').read()
        assert 'p3|1b|US|psr:1' in arch, '보관본이 덮였다'
        us = open(os.path.join(d, 'tried.US.jsonl'), encoding='utf-8').read()
        assert 'p3|1b|US|psr:1' not in us, '옛 판 줄이 원본에 되살아났다'
    finally:
        E.OUT = old_out
        E.use_shard(old_shard)
