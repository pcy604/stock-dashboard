# -*- coding: utf-8 -*-
"""시장별 샤드 — KR/US 를 **동시에** 돌려도 서로의 결과를 지우지 않는가 (2026-12-22).

차니 지시로 KR/US 를 matrix 병렬로 돌린다. 위험은 충돌이 아니라 **조용한 소실**이다:
`save_all()` 은 tried.jsonl 을 통째로 다시 쓰고, 워크플로 재시도 줄은
`git pull --rebase -X theirs` 라서 한쪽이 **에러 없이** 사라진다.
그래서 쓰기는 시장별 샤드로 가르고, 읽기는 통짜+샤드를 합집합으로 읽는다.
"""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ex():
    sp = importlib.util.spec_from_file_location(
        '_ex_shard', os.path.join(ROOT, 'research', 'exhaustive_search.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


@pytest.fixture()
def E(tmp_path):
    m = _ex()
    m.OUT = str(tmp_path)
    m.use_shard('')
    return m


def _uid(mk, body):
    #   2026-12-23 — 판을 'p3' 로 못박지 않는다. 판은 **시장마다** 다를 수 있고
    #   (미국 시총 수리로 US 만 p4), load() 는 그 시장의 지금 판만 싣는다.
    return f'{_ex().plan_ver(mk)}|1b|{mk}|{body}'


def _row(mk, body, **kw):
    return dict(uid=_uid(mk, body), market=mk, stage=1, tag='1b',
                CAGR=1.0, MDD=-2.0, 매도=99, **kw)


def test_샤드_경로가_시장마다_갈린다(E):
    E.use_shard('KR')
    assert os.path.basename(E.TRIED) == 'tried.KR.jsonl'
    assert os.path.basename(E.CAND) == 'cand.KR.jsonl'
    assert os.path.basename(E.SUMMARY) == 'summary.KR.json'
    kr = (E.TRIED, E.CAND, E.JOURNAL, E.ALIAS, E.SUMMARY, E.REPORT)
    E.use_shard('US')
    us = (E.TRIED, E.CAND, E.JOURNAL, E.ALIAS, E.SUMMARY, E.REPORT)
    assert not (set(kr) & set(us)), '두 시장이 같은 파일을 쓴다 — 한쪽이 사라진다'
    E.use_shard('')
    assert os.path.basename(E.TRIED) == 'tried.jsonl', "'both' 면 통짜로 돌아와야 한다"


def test_한_시장을_저장해도_다른_시장이_남는다(E):
    """핵심 — US job 이 저장해도 KR 657칸이 사라지지 않아야 한다."""
    E.use_shard('KR')
    E.save_all({r['uid']: r for r in [_row('KR', 'per:3'), _row('KR', 'per:4')]})
    E.use_shard('US')
    E.save_all({r['uid']: r for r in [_row('US', 'psr:1')]})

    for mk in ('KR', 'US'):
        E.use_shard(mk)
        d = E.load()
        got = {k: sum(1 for r in d.values() if r.get('market') == k) for k in ('KR', 'US')}
        assert got == {'KR': 2, 'US': 1}, f'{mk} 샤드에서 본 장부가 {got}'


def test_샤드는_자기_시장_줄만_쓴다(E):
    """남의 시장 줄까지 적으면 같은 칸이 두 샤드에 들어가 저장소만 불린다."""
    E.use_shard('KR')
    E.save_all({r['uid']: r for r in [_row('KR', 'per:3'), _row('US', 'psr:1')]})
    rows = [json.loads(l) for l in open(E.TRIED, encoding='utf-8')]
    assert [r['uid'] for r in rows] == [_uid('KR', 'per:3')]


def test_옛_통짜_장부를_이어_읽는다(E):
    """병렬로 가르기 전의 tried.jsonl(KR 1단계 657칸)이 그대로 살아 있어야 한다."""
    with open(os.path.join(E.OUT, 'tried.jsonl'), 'w', encoding='utf-8') as f:
        f.write(json.dumps(_row('KR', 'per:9'), ensure_ascii=False) + '\n')
    E.use_shard('US')
    E.save_all({r['uid']: r for r in [_row('US', 'psr:1')]})
    d = E.load()
    assert _uid('KR', 'per:9') in d, '옛 통짜 장부를 잃었다'
    assert _uid('US', 'psr:1') in d


def test_워크플로가_matrix_로_돌고_합치기_job_이_있다():
    import yaml
    raw = open(os.path.join(ROOT, '.github', 'workflows', 'research-exhaustive.yml'),
               encoding='utf-8').read()
    w = yaml.safe_load(raw)
    assert w['jobs']['search']['strategy']['matrix']['market'] == ['KR', 'US']
    #   동시성 그룹이 갈려야 서로 막지 않는다
    assert '${{ matrix.market }}' in str(w['jobs']['search']['concurrency']['group'])
    assert w['jobs']['merge']['needs'] == 'search'
    #   합치기는 한쪽 job 이 실패해도 돌아야 한다(남은 시장 결과라도 합친다)
    assert str(w['jobs']['merge']['if']).strip() in ('always()', '${{ always() }}')
    #   정밀격자는 두 시장에서 같이 돌리면 fine.jsonl 을 서로 덮는다 — 합치기에서 한 번만
    assert 'factor_fine' not in str(w['jobs']['search']['steps'])
    assert 'factor_fine' in str(w['jobs']['merge']['steps'])
