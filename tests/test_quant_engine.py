"""quant_engine — 합성 패널로 체결·손절·불타기·노출·달력 확인 (2026-11-01)."""
import numpy as np
import pandas as pd
import quant_engine as Q


def _panel(prices, n_wk=None):
    d = pd.date_range('2020-01-06', periods=len(next(iter(prices.values()))), freq='W-MON')
    rows = []
    for s, px in prices.items():
        for t, p in zip(d, px):
            rows.append(dict(sym=s, name=s, market='US', date=t, open=p, high=p * 1.01, low=p * 0.99, close=p, volume=1e6,
                             marcap=1e10, per=10.0, pbr=1.0, psr=1.0, rev_yoy=10.0, op_yoy=10.0, op_turn=0, acc=0, sector='x'))
    return Q.Panel(pd.DataFrame(rows))


BASE = dict(start='2020-01-06', filters=[], rank=dict(field='marcap', desc=True), max_pos=1, max_w=1.0,
            exit=dict(signals=[]), cost=0.0)


def test_buy_and_hold_tracks_price():
    P = _panel({'A': list(np.linspace(100, 200, 30))})
    r = Q.run(P, BASE)
    # 첫 주 종가 판단 → 둘째 주 시가 매수(≈103.4) → 마지막 200
    assert abs(r['equity'].iloc[-1] - 200 / P.base('open').iloc[1, 0]) < 1e-6
    assert (r['trades'].구분 == '매수').sum() == 1


def test_stop_sells_at_level():
    px = [100] * 3 + [100, 80, 70, 60] + [60] * 5
    P = _panel({'A': px})
    r = Q.run(P, dict(BASE, exit=dict(stop=10, signals=[])))
    s = r['trades'][r['trades'].구분 == '매도']
    assert len(s) >= 1 and abs(s.iloc[0].가격 - 80) < 1e-6        # 갭으로 손절선(90) 아래 시가 → 시가 80 에 체결
    assert s.iloc[0].사유.startswith('손절')


def test_pyramid_adds_once_per_tier():
    P = _panel({'A': list(np.linspace(100, 300, 40))})
    r = Q.run(P, dict(BASE, entry=dict(init=0.5, pyramid=[[20, 0.25], [40, 0.25]])))
    assert (r['trades'].구분 == '불타기').sum() == 2


def test_calendar_months_off_means_cash():
    P = _panel({'A': list(np.linspace(100, 200, 60))})
    r = Q.run(P, dict(BASE, exposure=dict(months=[11, 12, 1, 2, 3, 4])))
    ex = r['exposure']
    summer = ex[(ex.index.month >= 6) & (ex.index.month <= 9)]
    assert (summer < 0.01).all()


def test_fields_dist_hi_never_positive():
    P = _panel({'A': list(np.linspace(100, 200, 60)), 'B': list(np.linspace(200, 100, 60))})
    assert (P.get('dist_hi:52').max().max() <= 0)


def test_logic_or_and_not():
    P = _panel({'A': list(np.linspace(100, 200, 30)), 'B': list(np.linspace(200, 100, 30))})
    c = [np.zeros((2, 2), bool), np.ones((2, 2), bool), np.ones((2, 2), bool)]
    assert eval(Q.parse_logic('1 OR 2', 3), {'__builtins__': {}}, {'c': c}).all()
    assert not eval(Q.parse_logic('1 AND 2', 3), {'__builtins__': {}}, {'c': c}).any()
    assert not eval(Q.parse_logic('NOT 2', 3), {'__builtins__': {}}, {'c': c}).any()
    for bad in ('1 AND 9', 'open(1)', '1 AND (2'):
        try:
            Q.parse_logic(bad, 3); assert False, bad
        except (ValueError, SyntaxError):
            pass
    # 오르는 A 만: ret:4 > 0 OR (없는 조건) — OR 로 B 가 섞이지 않는지
    r = Q.run(P, dict(BASE, max_pos=2, max_w=0.5, filters=[dict(field='ret:4', op='>', value=0), dict(field='per', op='>', value=99)],
                     logic='1 OR 2'))
    assert set(r['trades'].코드) == {'A'}


def test_nl_validate_drops_unknown_and_remaps_logic():
    import quant_nl as N
    raw = dict(filters=[dict(field='marcap', op='>=', value=1e11), dict(field='foreign_flow', op='>', value=0),
                        dict(field='rs', op='>=', value=80), dict(field='per', op='between', value=[0, 15])],
               logic='1 AND (3 OR 4)', exit=dict(stop=12, signals=[dict(type='macd_neg'), dict(type='news_bad')]),
               unsupported=['외국인 수급'])
    spec, notes, dropped = N.validate(raw)
    assert [f['field'] for f in spec['filters']] == ['marcap', 'rs', 'per']
    assert spec['logic'] == '1 AND (2 OR 3)'
    assert any('foreign_flow' in d for d in dropped) and any('news_bad' in str(d) for d in dropped)
    assert spec['exit']['signals'] == [dict(type='macd_neg')]


def test_market_block_by_own_market():
    """소속 시장 지수 게이트 — 코스닥만 5주선 아래면 코스닥 종목만 막는다(2026-11-05)."""
    import numpy as np
    import pandas as pd
    import quant_engine as Q
    d = pd.date_range('2024-01-01', periods=8, freq='W-MON')
    long = pd.DataFrame([(s, t, 10.0) for s in ('A', 'B') for t in d], columns=['sym', 'date', 'close'])
    P = Q.Panel(long)
    sm = pd.DataFrame([(s, t, 'KOSPI' if s == 'A' else 'KOSDAQ') for s in ('A', 'B') for t in d], columns=['sym', 'date', 'market'])
    up = pd.Series(np.arange(1, 9, dtype=float), index=d)
    down = pd.Series(np.arange(8, 0, -1, dtype=float), index=d)
    blk = Q.market_block(P, sm, {'KOSPI': up, 'KOSDAQ': down}, ma=5)
    assert not blk[:, 0].any()                 # 코스피 종목: 지수 상승 → 안 막음
    assert blk[4:, 1].all() and not blk[:4, 1].any()   # 코스닥 종목: 5주 쌓인 뒤부터 막음


def test_halted_week_does_not_fill_stop_at_zero():
    """2026-11-20 — KRX 거래정지 주는 시가·고가·저가가 0. 저가 0 ≤ 스탑 → '가격 0' 손절(-100%)이 나던 버그."""
    d = pd.date_range('2020-01-06', periods=12, freq='W-MON')
    px = [100.0] * 12
    rows = [dict(sym='A', name='A', date=t, open=p, high=p, low=p, close=p, volume=1e6, marcap=1e10) for t, p in zip(d, px)]
    for i in (5, 6):                                            # 정지 2주: 시가·고가·저가 0, 종가는 직전 값 유지
        rows[i].update(open=0.0, high=0.0, low=0.0, volume=0)
    for i in range(7, 12):                                      # 재개 후 90
        rows[i].update(open=90.0, high=90.0, low=90.0, close=90.0)
    P = Q.Panel(pd.DataFrame(rows))
    r = Q.run(P, dict(BASE, exit=dict(stop=0, trail=[[0, 5]], signals=[])))
    s = r['trades'][r['trades'].구분 == '매도']
    assert len(s) == 1 and s.iloc[0].가격 == 90.0               # 재개 시가에 판다 — 0 이 아니다


# ── entry.cap — 매수로 도달 가능한 상한 ≠ max_w(익절 트림 상한) (2026-12-07 차니) ──
def _cap_panel():
    """10종목, 전부 같은 추세로 오름. 균등배분 목표 = 1/10 = 10%."""
    n = 40
    return _panel({chr(65 + i): list(np.linspace(100, 300, n)) for i in range(10)})


_CAPBASE = dict(start='2020-01-06', filters=[], rank=dict(field='marcap', desc=True),
                max_pos=10, max_w=0.30, trim='cap', cost=0.0,
                entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
                exit=dict(signals=[]))


def test_entry_cap_absent_keeps_old_behaviour():
    """cap 을 주지 않으면 예전과 똑같아야 한다 — 기본값이 동작을 바꾸면 안 된다."""
    P = _cap_panel()
    a = Q.run(P, dict(_CAPBASE))
    b = Q.run(P, dict(_CAPBASE, entry=dict(_CAPBASE['entry'], cap=None)))
    assert abs(a['equity'].iloc[-1] - b['equity'].iloc[-1]) < 1e-9


def test_entry_cap_sets_the_first_buy_size():
    """첫 매수 = cap × init. cap 없으면 목표 비중(10%) × init = 5%."""
    P = _cap_panel()
    no = Q.run(P, dict(_CAPBASE))['trades']
    yes = Q.run(P, dict(_CAPBASE, entry=dict(_CAPBASE['entry'], cap=0.20)))['trades']
    w0 = no[no.구분 == '매수'].금액비중.iloc[0]
    w1 = yes[yes.구분 == '매수'].금액비중.iloc[0]
    assert abs(w0 - 5.0) < 0.6, w0           # 10% × 0.5
    assert abs(w1 - 10.0) < 0.6, w1          # 20% × 0.5 — 두 배
    assert w1 > w0 * 1.8


def test_entry_cap_is_a_ceiling_on_buying_not_on_price_gains():
    """cap 은 매수를 묶고, max_w 는 **주가가 올려놓은** 비중을 덜어낸다 — 서로 다른 일이다.

    A 만 10배 가고 B 는 가만히 있는 패널. cap 10% 로 매수는 10% 에서 멈추지만,
    A 의 평가 비중은 저절로 max_w(20%) 를 넘어가므로 트림(익절)은 걸려야 한다.
    """
    n = 40
    P = _panel({'A': list(np.linspace(100, 1000, n)), 'B': [100] * n})
    sp = dict(start='2020-01-06', filters=[], rank=dict(field='marcap', desc=True),
              max_pos=2, max_w=0.20, trim='cap', cost=0.0,
              entry=dict(init=1.0, pyramid=[[10, 0.25], [20, 0.25]], cap=0.10),
              exit=dict(signals=[]))
    r = Q.run(P, sp)
    t, H = r['trades'], r['holdings']
    # 매수 한 번이 cap 을 넘지 않는다. (금액비중의 '합' 으로는 못 본다 — 비중이 내려가면
    #  '노출 복원' 으로 다시 사기 때문에 누적은 cap 을 넘을 수 있다. 그건 cap 위반이 아니다.)
    buys = t[t.구분.isin(['매수', '불타기'])]
    assert buys.금액비중.max() <= 10.0 + 0.5, buys.금액비중.max()
    # A 는 10배 가면서 평가 비중이 저절로 max_w(20%) 를 넘어간다 — 매수가 아니라 주가가 올린 것.
    # 매수는 한 번에 최대 10%(cap)였으므로, 20% 초과 트림이 걸렸다는 것 자체가 그 증거다.
    trim = t[t.사유.astype(str).str.contains('초과')]
    assert len(trim) >= 1, '주가가 올려놓은 비중은 max_w 에서 덜어내야 한다'
    assert (trim.코드 == 'A').all()
    assert '20%' in str(trim.사유.iloc[0])                                # cap 10% 가 아니라 max_w 20% 기준
    assert float(H[H.코드 == 'A'].비중.iloc[0]) > 10.0                    # 마지막 주 비중도 cap 위


def test_entry_cap_above_max_w_is_clamped():
    """cap > max_w 는 말이 안 된다 — max_w 로 눌린다."""
    P = _cap_panel()
    t = Q.run(P, dict(_CAPBASE, max_w=0.12, entry=dict(_CAPBASE['entry'], cap=0.50)))['trades']
    first = t[t.구분 == '매수'].금액비중.iloc[0]
    assert first <= 12.0 * 0.5 + 0.6, first          # min(cap, max_w) × init
