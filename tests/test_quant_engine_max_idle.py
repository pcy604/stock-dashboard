"""quant_engine exit.max_idle — '맛보기로 사 두고 불타기 신호가 안 오면 자리를 비운다' (2026-12-21 차니).

차니 설계: 맛보기 비중으로 판을 벌리되, 최근 n주 내 신호(=불타기)가 없는 자리는 비워 새 후보에 넘긴다.
  idle_scope='probe'(기본) — 아직 한 번도 불타기 못 한 종목만. 불타기를 한 종목은 손절까지 보유.
  idle_scope='all'       — 마지막 매수 후 n주가 지나면 누구든(승자 포함).
불타기를 하면 시계(t_buy)가 되감긴다.
"""
import numpy as np
import pandas as pd
import quant_engine as Q


def _panel(prices):
    d = pd.date_range('2020-01-06', periods=len(next(iter(prices.values()))), freq='W-MON')
    rows = []
    for s, px in prices.items():
        for t, p in zip(d, px):
            rows.append(dict(sym=s, name=s, market='US', date=t, open=p, high=p * 1.01, low=p * 0.99, close=p,
                             volume=1e6, marcap=1e10, per=10.0, pbr=1.0, psr=1.0, rev_yoy=10.0, op_yoy=10.0,
                             op_turn=0, acc=0, sector='x'))
    return Q.Panel(pd.DataFrame(rows))


BASE = dict(start='2020-01-06', filters=[], rank=dict(field='marcap', desc=True), max_pos=1, max_w=1.0,
            exit=dict(signals=[]), cost=0.0)


def _sells(r):
    t = r['trades']
    return t[t.구분 == '매도']


def test_a_flat_probe_is_let_go_after_the_idle_weeks():
    """불타기가 한 번도 안 뜨는 횡보 종목은 4주 뒤 자리를 비운다."""
    P = _panel({'A': [100] * 12})
    r = Q.run(P, dict(BASE, entry=dict(init=1.0, pyramid=[[10, 0.0]]),
                      exit=dict(signals=[], max_idle=4)))
    s = _sells(r)
    assert len(s) >= 1, '횡보 맛보기가 끝까지 남았다'
    assert '무신호' in s.iloc[0].사유


def test_nothing_is_let_go_when_the_rule_is_off():
    """max_idle 을 안 주면(기본 0) 예전과 똑같이 아무도 내보내지 않는다."""
    P = _panel({'A': [100] * 12})
    r = Q.run(P, dict(BASE, entry=dict(init=1.0, pyramid=[[10, 0.0]]), exit=dict(signals=[])))
    assert len(_sells(r)) == 0


def test_a_winner_that_pyramided_is_exempt_under_probe_scope():
    """불타기를 한 종목은 그 뒤 오래 조용해도 'probe' 범위에서는 안 내보낸다 — '올랐다고 팔지 않는다'."""
    px = [100, 100, 130] + [130] * 14                      # 3주차에 +30% → 불타기, 그 뒤 14주 횡보
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, entry=dict(init=0.5, pyramid=[[10, 0.5]]),
                      exit=dict(signals=[], max_idle=4, idle_scope='probe')))
    t = r['trades']
    assert (t.구분 == '불타기').sum() >= 1, '불타기가 안 일어나 전제가 깨졌다'
    assert not any('무신호' in str(x) for x in _sells(r).사유)


def test_the_same_winner_is_let_go_under_all_scope():
    """'all' 범위에서는 마지막 매수 후 n주가 지나면 승자도 내보낸다 — probe 와의 차이를 고정한다."""
    px = [100, 100, 130] + [130] * 14
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, entry=dict(init=0.5, pyramid=[[10, 0.5]]),
                      exit=dict(signals=[], max_idle=4, idle_scope='all')))
    assert any('무신호' in str(x) for x in _sells(r).사유)


def test_a_pyramid_rewinds_the_clock():
    """불타기를 하면 시계가 되감긴다 — 'all' 범위에서 불타기 주에는 퇴출되지 않는다."""
    px = list(np.linspace(100, 200, 20))                    # 매주 꾸준히 올라 계속 불타기
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, entry=dict(init=0.34, pyramid=[[10, 0.33], [10, 0.33]]),
                      exit=dict(signals=[], max_idle=4, idle_scope='all')))
    t = r['trades']
    first_add = t[t.구분 == '불타기']
    assert len(first_add) >= 1
    out = _sells(r)
    idle_out = out[out.사유.astype(str).str.contains('무신호')]
    if len(idle_out):                                        # 올라가는 동안에는 안 잘려야 한다
        assert idle_out.iloc[0].날짜 > first_add.iloc[-1].날짜
