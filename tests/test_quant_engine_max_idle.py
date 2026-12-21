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


# ───────── exit.trail_mode='band' — 수익 구간이 오르면 손절선을 풀어 준다 (2026-12-21 차니) ─────────
def _stop_path(r):
    return r['trades']


def test_ratchet_never_loosens_even_if_the_bands_say_so():
    """기본 'ratchet' 은 맞는 문턱을 전부 적용하고 max — [[0,10],[30,20]] 을 줘도 -10% 가 이긴다.
    (차니가 원한 '완화'가 예전 엔진에서 안 되던 이유를 고정해 둔다.)"""
    px = [100, 100, 150, 140, 133, 120]                    # 고점 150 → -10% 선 135 에서 걸려야 한다
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, entry=dict(init=1.0),
                      exit=dict(signals=[], trail=[[0, 10], [30, 20]])))
    s = _sells(r)
    assert len(s) >= 1
    assert s.iloc[0].가격 > 125, f'조이기 모드인데 -20% 선까지 버텼다: {s.iloc[0].가격}'


def test_band_mode_loosens_once_the_gain_band_is_reached():
    """'band' 는 +30% 를 넘기면 -10% 가 아니라 -20% 선을 쓴다 — 같은 가격 경로에서 안 팔린다."""
    px = [100, 100, 150, 140, 133, 131]                    # 고점 150 · -20% 선 120 → 안 팔림
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, entry=dict(init=1.0),
                      exit=dict(signals=[], trail=[[0, 10], [30, 20]], trail_mode='band')))
    assert len(_sells(r)) == 0, '완화됐는데도 팔렸다'


def test_band_mode_still_protects_the_principal_early():
    """오르기 전(수익 구간 0)에는 -10% 그대로 — 초반 타이트가 핵심이다."""
    px = [100, 100, 100, 88, 85, 85]
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, entry=dict(init=1.0),
                      exit=dict(signals=[], trail=[[0, 10], [30, 20]], trail_mode='band')))
    s = _sells(r)
    assert len(s) >= 1 and s.iloc[0].가격 >= 88 * 0.999


def test_the_fixed_stop_is_a_floor_that_band_mode_cannot_undo():
    """exit.stop(진입가 기준 고정 손절)은 바닥이라, band 가 그 아래로는 못 푼다."""
    P = _panel({'A': list(np.linspace(100, 300, 30))})
    r = Q.run(P, dict(BASE, entry=dict(init=1.0),
                      exit=dict(signals=[], stop=10, trail=[[0, 10], [30, 50]], trail_mode='band')))
    assert len(_sells(r)) == 0                              # 계속 오르니 안 팔리는 게 정상


# ───────── evict — '퇴출용 정원사' (2026-12-21 차니) ─────────
def test_the_gardener_frees_an_old_probe_seat_for_a_waiting_candidate():
    """칸이 다 찼고 후보가 기다리면, 가장 오래된 맛보기 자리를 비워 새 후보를 들인다."""
    #  A 는 1주차부터 쭉 횡보(가장 오래된 맛보기) · B 는 뒤늦게 올라와 후보가 된다
    P = _panel({'A': [100] * 14, 'B': [50] * 6 + [60, 70, 80, 90, 100, 110, 120, 130]})
    base = dict(BASE, max_pos=1, rank=dict(field='ret:4', desc=True), entry=dict(init=1.0))
    r0 = Q.run(P, base)
    r1 = Q.run(P, dict(base, evict=1))
    assert not any('자리 양보' in str(x) for x in r0['trades'].사유), '정원사를 안 켰는데 비웠다'
    assert any('자리 양보' in str(x) for x in r1['trades'].사유), '칸이 찼는데 자리를 안 비웠다'


def test_the_gardener_never_touches_a_position_that_pyramided():
    """불타기를 한 종목은 자리를 비우지 않는다 — 정원사는 승자를 자르지 않는다."""
    P = _panel({'A': list(np.linspace(100, 400, 14)),          # 계속 올라 불타기함
                'B': [50] * 6 + [60, 70, 80, 90, 100, 110, 120, 130]})
    r = Q.run(P, dict(BASE, max_pos=1, rank=dict(field='ret:4', desc=True),
                      entry=dict(init=0.5, pyramid=[[10, 0.5]]), evict=1))
    t = r['trades']
    assert (t.구분 == '불타기').sum() >= 1
    yielded = t[t.사유.astype(str).str.contains('자리 양보')]
    assert len(yielded) == 0 or all(x != 'A' for x in yielded.종목)
