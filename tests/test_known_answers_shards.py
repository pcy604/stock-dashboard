# -*- coding: utf-8 -*-
"""정답 점검이 **시장별 샤드까지** 보는가 (2026-12-24)

사고 — 전수 백테스트 장부는 시장별 샤드(`tried.KR.jsonl`·`tried.US.jsonl`)로 갈라졌는데
`tools/known_answers.py` 는 통짜 `tried.jsonl` 하나만 읽었다. 통짜 파일은 `save_all()` 이
**살아 있는 판만** 다시 쓰므로, 한국 판이 p5 로 올라간 날 통짜에서 한국이 0칸이 됐고
점검은 미국 91,936칸만 보고 **✅ 로 지나갔다**(실제 장부 155,231칸). 한국에 구간이 빠지든
오류가 터지든 아무도 모르는 상태였다.

여기서 검사하는 것 — ① 샤드를 읽는가 ② 겹친 줄을 한 번만 세는가 ③ 판마다 그 판의 눈금을
쓰는가 ④ 한국 구간이 빠지면 **실패하는가** ⑤ 한 번 잰 시장이 사라지면 잡는가.
"""
import json
import os
import sys

import pytest

import tools.known_answers as K

sys.path.insert(0, os.path.join(K.BASE, 'research'))
from exhaustive_search import bins_of                      # noqa: E402


def _one(question_part):
    for _area, q, fn in K.CHECKS:
        if question_part in q:
            return fn()
    raise KeyError(question_part)


def _row(plan, tag, mk, body, **kw):
    r = {'uid': f'{plan}|{tag}|{mk}|{body}', '매도': 50, 'CAGR': 10.0, 'MDD': -20.0}
    r.update(kw)
    return r


def _full_1b(plan, mk, field='roe'):
    """그 판·시장의 1b 띠를 **빠짐없이** 만든다 — 빠지면 점검이 '구간 빠짐'으로 잡아야 한다."""
    return [_row(plan, '1b', mk, f'{field}:{i}') for i in range(len(bins_of(field, plan=plan)))]


def _write(d, name, rows):
    with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


@pytest.fixture
def led(tmp_path, monkeypatch):
    """통짜에 US, 샤드에 KR — 12-24 의 실제 모양."""
    d = tmp_path / 'results' / 'exhaustive'
    d.mkdir(parents=True)
    monkeypatch.setattr(K, 'BASE', str(tmp_path))
    return str(d)


def test_샤드의_시장도_본다(led):
    _write(led, 'tried.jsonl', _full_1b('p4', 'US'))          # 통짜 = 살아 있는 판(미국)만
    _write(led, 'tried.US.jsonl', _full_1b('p4', 'US'))
    _write(led, 'tried.KR.jsonl', _full_1b('p3', 'KR'))        # 한국은 샤드에만 남아 있다
    ok, detail = _one('계획표가 깨지지 않았는가')
    assert ok, detail
    #   ⚠️ 고침 전에는 여기서 'KR' 이 아예 나오지 않았다 — 통짜만 읽어 미국만 셌다.
    assert 'p3/KR' in detail and 'p4/US' in detail, detail


def test_겹친_줄은_한_번만_센다(led):
    us = _full_1b('p4', 'US')
    _write(led, 'tried.jsonl', us)                             # 같은 줄이 통짜와 샤드에 둘 다 있다
    _write(led, 'tried.US.jsonl', us)
    ok, detail = _one('계획표가 깨지지 않았는가')
    assert ok, detail
    assert f'{len(us):,}칸' in detail, detail                  # 두 배(2×)로 세면 실패한다


def test_판마다_그_판의_눈금을_쓴다(led, monkeypatch):
    """판이 둘이고 눈금이 다르면, 섞어 세는 코드는 **다른 판의 칸으로 빈자리를 메운다.**"""
    real = bins_of

    def fake(field, plan=None):
        b = real(field, plan=plan)
        return b if plan == 'pA' else b[:3]        # pB 의 눈금은 3칸뿐이라고 치자

    import exhaustive_search as X
    monkeypatch.setattr(X, 'bins_of', fake)
    _write(led, 'tried.KR.jsonl', [_row('pA', '1b', 'KR', f'roe:{i}')
                                   for i in range(len(real('roe', plan='pA')))])
    _write(led, 'tried.US.jsonl', [_row('pB', '1b', 'US', f'roe:{i}') for i in range(3)])
    ok, detail = _one('계획표가 깨지지 않았는가')
    assert ok, detail                              # 판마다 제 눈금을 쓰면 둘 다 완주다
    assert 'pA/KR' in detail and 'pB/US' in detail, detail


def test_한국_구간이_빠지면_실패한다(led):
    """장식 방지 — 한국을 보기만 하는 게 아니라 **한국의 결손으로 실패해야** 한다."""
    _write(led, 'tried.jsonl', _full_1b('p4', 'US'))
    kr = _full_1b('p3', 'KR')
    _write(led, 'tried.KR.jsonl', kr[:-2])                     # 한국 띠에서 두 칸을 뺀다
    ok, detail = _one('계획표가 깨지지 않았는가')
    assert not ok, detail
    assert 'p3/KR/roe' in detail, detail


def test_한_번_잰_시장이_장부에서_사라지면_잡는다(led):
    """12-24 사고 그대로 — 보관본에는 있는데 지금 읽기로는 0칸."""
    arch = os.path.join(led, 'archive_p3_KR')
    os.makedirs(arch)
    _write(arch, 'tried.KR.jsonl', _full_1b('p3', 'KR'))        # 보관본에 한국이 있다
    _write(led, 'tried.jsonl', _full_1b('p4', 'US'))            # 살아 있는 장부에는 미국뿐
    ok, detail = _one('계획표가 깨지지 않았는가')
    assert not ok, detail
    assert '사라진 시장' in detail and 'KR' in detail, detail
