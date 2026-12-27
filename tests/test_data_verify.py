"""전 종목 데이터 대조 — 틀린 값을 잡는가, 못 본 것을 통과로 세지 않는가, 대장이 날짜를 잇는가 (2026-12-24)."""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
import data_verify as V      # noqa: E402
import ops_report as R       # noqa: E402

DAY = dt.date(2026, 12, 24)


@pytest.fixture(scope='module')
def D():
    return V.Data(V.load())


def row(r, cid):
    return next(c for c in r['checks'] if c['id'] == cid)


def test_점검마다_카나리를_잡는다(D):
    """커밋된 실제 자료로 — 비교 못 하는 날(기준일 차이)은 None 이어도 되지만 False 는 안 된다."""
    got = {c['id']: V.canary(D, c) for c in V.CHECKS}
    assert not {k: v for k, v in got.items() if v[0] is False}
    assert sum(v[0] is True for v in got.values()) >= 8


def test_카나리를_못_잡으면_점검_고장이다(D, monkeypatch):
    c = next(c for c in V.CHECKS if c['id'] == 'rev_field')
    monkeypatch.setattr(V, 'CHECKS', [{**c, 'fn': lambda D: []}])
    r = V.scan(D, {}, DAY, set(), {})
    assert r['checks'][0]['state'] == '점검 고장' and r['n_blind'] == 1


def test_파일이_없으면_비교_못_함이고_지난_목록을_잇는다(D):
    X = V.Data({**dict(D), 'fund': V.Skip('fund 읽기 실패')})
    prev = {'checks': [dict(id='rev_field', state='불일치', n=1, since={'OSCR': '2026-12-20'})]}
    c = row(V.scan(X, prev, DAY, set(), {}), 'rev_field')
    assert c['state'] == '비교 못 함' and c['since'] == {'OSCR': '2026-12-20'}


def _one(monkeypatch, hits):
    monkeypatch.setattr(V, 'CHECKS', [dict(id='x', cause='c', title='t', fn=lambda D: hits, poison=None)])
    monkeypatch.setattr(V, 'canary', lambda D, c: (True, ''))


def test_대장은_처음_날짜를_잇고_새것과_풀린_것을_가른다(monkeypatch):
    _one(monkeypatch, [('A', '1'), ('B', '2')])
    prev = {'checks': [dict(id='x', since={'A': '2026-12-01', 'C': '2026-12-01'})]}
    c = V.scan(V.Data({}), prev, DAY, {'B'}, {})['checks'][0]
    assert c['since'] == {'B': '2026-12-24', 'A': '2026-12-01'}         # 실전 종목이 먼저
    assert c['new'] == ['B'] and c['solved'] == ['C'] and c['live'] == ['B']


def test_첫_실행은_전부를_새것으로_떠들지_않는다(monkeypatch):
    _one(monkeypatch, [('A', '1')])
    assert V.scan(V.Data({}), {}, DAY, set(), {})['checks'][0]['new'] == []


def test_예외는_이유와_만료일이_있어야_먹는다(monkeypatch, tmp_path):
    f = tmp_path / 'k.json'
    f.write_text(json.dumps({'x:A': {'why': '근거', 'until': '2027-01-01'}, 'x:B': {'why': '근거', 'until': '2026-12-01'},
                             'x:C': {'until': '2027-01-01'}}), encoding='utf-8')
    monkeypatch.setattr(V, 'KNOWN', f)
    _one(monkeypatch, [(s, '1') for s in 'ABC'])
    c = V.scan(V.Data({}), {}, DAY, set())['checks'][0]
    assert sorted(c['since']) == ['B', 'C'] and c['muted'] == 1


def test_고쳐진_칸은_옛_불일치_목록에서_빠진다(D):
    X = V.Data(copy.deepcopy(dict(D)))
    y, q, rev = V._samsung(X)
    X['mismatch'] = [dict(sym='005930', year=y, q=q, revenue=rev / 1400, revenue_n=rev)]     # 그 뒤 rev 로 고쳐졌다
    fn = next(c['fn'] for c in V.CHECKS if c['id'] == 'kr_vs_naver')
    assert fn(X) == []


def test_일보에는_몇_줄만_오르고_실전_종목은_중대다():
    chk = dict(id='x', cause='단위·통화', title='t(설명)', state='불일치', n=2, new=['B'], live=['A'],
               items=[dict(sym='A', name='가'), dict(sym='B', name='나')])
    v = dict(generated='2026-12-24 06:50', n_bad=2, checks=[chk, dict(id='y', title='z', state='비교 못 함', why='기준일')])
    bits, iss = R.judge_verify(DAY, v)
    lv = {x['key']: x['level'] for x in iss}
    assert lv == {'verify:live': '중대', 'verify:new': '주의', 'verify:blind': '주의', 'verify:open': '주의'}
    assert '가(단위·통화)' in next(x['detail'] for x in iss if x['key'] == 'verify:live')
    assert R.judge_verify(DAY + dt.timedelta(9), v)[1][0]['key'] == 'verify:old'
    assert R.judge_verify(DAY, dict(generated='2026-12-24', n_bad=0, checks=[]))[1] == []


def test_주말에_만든_화면_파일도_비교한다():
    """화면 파일 날짜 = 만든 날(토요일). 값이 거의 같으면 같은 거래일이고, 대부분 어긋나면 다른 날일 수 있어 판정하지 않는다."""
    def data(n_off, day):
        perf = {f'{i:06d}': dict(market='KR', curr_price=110.0 if i < n_off else 100.0) for i in range(1200)}
        return V.Data(perf=perf, krx={s: dict(Close=100.0) for s in perf}, perf_date=day, krx_date='2026-12-24')
    go = lambda d: V._kr_same_day(d, 'curr_price', 'Close', '한국 종가', 0.005)
    assert len(go(data(3, '2026-12-26'))) == 3
    with pytest.raises(V.Skip):
        go(data(600, '2026-12-26'))
    assert len(go(data(600, '2026-12-24'))) == 600, '같은 날이면 아무리 많아도 불일치로 센다'
