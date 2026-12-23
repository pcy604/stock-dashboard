# -*- coding: utf-8 -*-
"""데이터 지문이 바뀌었을 때 — 관문은 그대로 두고, 사람이 판정한 한 쌍만 통과한다 (2026-12-23).

차니 결정 ②: '기록 남기고 p3 이어가'. 그래서 중요한 것은 **무엇이 통과하지 않는가** 다.
자동 판정('차이가 작으면 통과')을 넣는 순간 관문은 장식이 된다.
"""
import io
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import research.exhaustive_search as E  # noqa: E402

SRC = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'research', 'exhaustive_search.py'), encoding='utf-8').read()


def test_지수_허용표도_정확한_한_쌍만_연다():
    assert E.IX_FP_OK, '비어 있으면 이 기능이 꺼진 것'
    for k, why in E.IX_FP_OK.items():
        assert isinstance(k, tuple) and len(k) == 2, f'열쇠는 (옛 지문, 새 지문): {k}'
        old, new = k
        assert old != new
        for fp in k:
            assert len(fp) == 16 and all(c in '0123456789abcdef' for c in fp), fp
        assert len(why) > 80 and 'docs/research/' in why, f'{k} 의 근거가 부실하다'
        assert (new, old) not in E.IX_FP_OK, '되돌리는 쪽까지 열어 두지 않는다'
    gate = SRC.split("got_ix = ix_fp(m['end'], ix)", 1)[1].split('m.setdefault(\'runs\'', 1)[0]
    assert "IX_FP_OK.get((m['index'], got_ix))" in gate, '정확한 쌍으로 찾지 않는다'
    assert 'bad.append' in gate, '허용되지 않은 지수 변화에서 멈추는 길이 사라졌다'
    assert 'index_log' in gate, '장부에 남기지 않는다'


def test_허용표는_정확한_세_쌍만_연다():
    assert E.DATA_FP_OK, '비어 있으면 이 기능이 꺼진 것 — 적어도 12-23 의 한 쌍은 있어야 한다'
    for k in E.DATA_FP_OK:
        assert isinstance(k, tuple) and len(k) == 3, f'열쇠는 (시장, 옛 지문, 새 지문) 이어야 한다: {k}'
        mk, old, new = k
        assert mk in E.MARKETS, mk
        assert old != new
        for fp in (old, new):
            assert len(fp) == 16 and all(c in '0123456789abcdef' for c in fp), f'지문 모양이 아니다: {fp}'


def test_허용에는_실측_근거가_붙는다():
    """근거 없이 통과시키면 그건 관문을 끈 것이다."""
    for k, why in E.DATA_FP_OK.items():
        assert isinstance(why, str) and len(why) > 80, f'{k} 의 근거가 너무 짧다'
        assert 'docs/research/' in why, f'{k} 의 근거 문서 경로가 없다'
        assert any(t in why for t in ('칸', '종')), f'{k} 에 실측 숫자가 없다'


def test_와일드카드도_자동판정도_없다():
    """🚨 '차이가 작으면 통과' 같은 자동 판정이 들어오면 모르는 변화까지 지나간다."""
    for name in ('DATA_FP_OK = {', 'IX_FP_OK = {'):
        blk = SRC.split(name, 1)[1].split('\n}\n', 1)[0]
        for ban in ("'*'", '"*"', 'None,', 'startswith', 'abs('):
            assert ban not in blk, f'{name} 에 {ban} 이 있다 — 정확한 쌍만 적어야 한다'
    gate = SRC.split("got = data_fp(P, m['end'])", 1)[1].split('elif not want:', 1)[0]
    assert 'DATA_FP_OK.get((mk, want, got))' in gate, '정확한 세 쌍으로 찾지 않는다'
    assert 'bad.append' in gate, '허용되지 않은 변화에서 멈추는 길이 사라졌다'


def test_모르는_변화는_그대로_멈춘다():
    """카나리 — 허용표에 없는 (시장, 옛, 새) 조합은 하나도 통과하면 안 된다."""
    assert ('KR', '0' * 16, '1' * 16) not in E.DATA_FP_OK
    for mk, old, new in list(E.DATA_FP_OK):
        assert (mk, new, old) not in E.DATA_FP_OK, '거꾸로 되돌리는 것까지 열어 두지 않는다'
        assert (mk, old, 'f' * 16) not in E.DATA_FP_OK


def test_화면이_바뀐_사실을_숨기지_않는다():
    ui = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              'ui_exhaustive.py'), encoding='utf-8').read()
    assert "m.get('data_was')" in ui, '화면이 data_was 를 읽지 않는다'
    assert "m.get('index_log')" in ui, '화면이 index_log 를 읽지 않는다'
    assert '지문이 바뀐 적이 있습니다' in ui, '화면에 알리는 문구가 없다'


def test_장부에_옛_지문과_근거가_남는다():
    gate = SRC.split("got = data_fp(P, m['end'])", 1)[1].split('elif not want:', 1)[0]
    for need in ("data_was", "old=want", "new=got", "why=why", "run=run_id"):
        assert need in gate, f'장부 기록에 {need} 가 없다'


@pytest.mark.parametrize('mk,old,new', list(E.DATA_FP_OK))
def test_허용된_쌍의_새_지문이_그_시장_지문과_이어진다(mk, old, new):
    """장부가 이미 새 지문으로 넘어갔다면 옛 지문이 data_was 에 남아 있어야 한다."""
    p = os.path.join(E.OUT, 'manifest.json')
    if not os.path.exists(p):
        pytest.skip('장부 없음')
    m = json.load(open(p, encoding='utf-8'))
    cur = (m.get('data') or {}).get(mk)
    if cur != new:
        pytest.skip(f'{mk} 는 아직 {cur} — 아직 넘어가지 않았다')
    was = [e.get('old') for e in (m.get('data_was') or {}).get(mk, [])]
    assert old in was, f'{mk} 가 {new} 로 넘어갔는데 옛 지문 {old} 이 data_was 에 없다'
