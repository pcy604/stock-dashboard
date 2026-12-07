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


# ── weight='tier' — "최대비중 종목이 2~3개, 나머지는 더 낮은 비중" (2026-12-07 차니) ──
def _tier_panel(n=40):
    """10종목. marcap 으로 순위가 고정되게 시총을 다르게 준다(A 가 1위)."""
    d = pd.date_range('2020-01-06', periods=n, freq='W-MON')
    rows = []
    for i in range(10):
        s = chr(65 + i)
        for t, p in zip(d, np.linspace(100, 300, n)):
            rows.append(dict(sym=s, name=s, market='US', date=t, open=p, high=p * 1.01, low=p * 0.99,
                             close=p, volume=1e6, marcap=1e12 - i * 1e10, per=10.0, pbr=1.0, psr=1.0,
                             rev_yoy=10.0, op_yoy=10.0, op_turn=0, acc=0, sector='x'))
    return Q.Panel(pd.DataFrame(rows))


_TIERBASE = dict(start='2020-01-06', filters=[], rank=dict(field='marcap', desc=True),
                 max_pos=10, max_w=0.50, trim='cap', cost=0.0,
                 entry=dict(init=1.0, pyramid=[]), exit=dict(signals=[]))


def test_tier_gives_the_top_slots_the_big_weight():
    """상위 n 칸에 w 씩, 남은 몫을 나머지가 나눈다 — 균등이 아니다."""
    P = _tier_panel()
    r = Q.run(P, dict(_TIERBASE, weight='tier', tier={'n': 3, 'w': 0.20, 'by': 'arrive'}))
    buys = r['trades'][r['trades'].구분 == '매수'].sort_values('날짜')
    first = buys[buys.날짜 == buys.날짜.min()]
    w = sorted(first.금액비중.tolist(), reverse=True)
    assert len(w) == 10
    assert all(abs(x - 20.0) < 0.5 for x in w[:3]), w         # 큰 칸 3개 = 20%
    assert all(abs(x - 40.0 / 7) < 0.5 for x in w[3:]), w     # 남은 40% 를 7종목이 나눔
    assert abs(sum(w) - 100.0) < 1.0                          # 합은 노출 100%


def test_tier_is_not_equal_weight():
    """tier 와 equal 이 같은 수익률을 내면 tier 가 안 먹은 것이다.
    ⚠️ 종목이 전부 **똑같이** 움직이는 패널에서는 어떤 비중을 줘도 수익률이 같다 —
       그래서 1위(A)만 크게 오르는 패널로 본다. 그게 집중의 뜻이기도 하다."""
    n = 40
    d = pd.date_range('2020-01-06', periods=n, freq='W-MON')
    rows = []
    for i in range(10):
        s_ = chr(65 + i)
        px = list(np.linspace(100, 500, n)) if i < 2 else list(np.linspace(100, 110, n))
        for t, p in zip(d, px):
            rows.append(dict(sym=s_, name=s_, market='US', date=t, open=p, high=p * 1.01, low=p * 0.99,
                             close=p, volume=1e6, marcap=1e12 - i * 1e10, per=10.0, pbr=1.0, psr=1.0,
                             rev_yoy=10.0, op_yoy=10.0, op_turn=0, acc=0, sector='x'))
    P = Q.Panel(pd.DataFrame(rows))
    a = Q.run(P, dict(_TIERBASE, weight='equal'))['equity']
    b = Q.run(P, dict(_TIERBASE, weight='tier', tier={'n': 2, 'w': 0.30, 'by': 'arrive'}))['equity']
    assert not np.allclose(a.values, b.values)
    assert b.iloc[-1] > a.iloc[-1]                 # 1·2위만 오르는 패널이면 집중이 이긴다


def test_tier_by_gain_moves_the_winner_into_the_top_slot():
    """by='gain' = **이긴 종목**이 큰 칸으로 올라온다. A 만 오르고 나머지는 제자리인 패널."""
    n = 40
    d = pd.date_range('2020-01-06', periods=n, freq='W-MON')
    rows = []
    for i in range(5):
        s = chr(65 + i)
        px = list(np.linspace(100, 1000, n)) if i == 0 else [100.0] * n
        for t, p in zip(d, px):
            rows.append(dict(sym=s, name=s, market='US', date=t, open=p, high=p * 1.01, low=p * 0.99,
                             close=p, volume=1e6, marcap=1e12 - i * 1e10, per=10.0, pbr=1.0, psr=1.0,
                             rev_yoy=10.0, op_yoy=10.0, op_turn=0, acc=0, sector='x'))
    P = Q.Panel(pd.DataFrame(rows))
    sp = dict(_TIERBASE, max_pos=5, weight='tier', rebalance=1,
              tier={'n': 1, 'w': 0.50, 'by': 'gain', 'band': 0.2})
    r = Q.run(P, sp)
    H = r['holdings']
    assert float(H[H.코드 == 'A'].비중.iloc[0]) > float(H[H.코드 != 'A'].비중.max()) * 2
    # 재배치가 실제로 돌았다는 증거 — '재배치' 사유의 거래가 있다
    assert r['trades'].사유.str.contains('재배치').any()


def test_tier_relevel_crowds_out_the_pyramid():
    """⚠️ **길①(불타기)과 길②(tier 주간 재배치)는 같이 쓰면 안 된다** — 2026-12-07 실측.

    재배치(by='gain'/'rank')는 첫 리밸런싱 주에 모든 칸을 목표까지 **사서** 채운다.
    프로파일의 합이 1.0 이므로 현금이 0 이 되고, 그러면 불타기는 살 돈이 없어 한 건도 안 나간다.
    (S6 에서 tier 의 노출이 0.62 → 0.77 로 뛴 것이 같은 현상이다.)
    이걸 테스트로 못 박아 둔다 — '왜 불타기가 안 되지' 를 다시 디버깅하지 않게."""
    P = _tier_panel()
    pyr2 = dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]])
    on = Q.run(P, dict(_TIERBASE, weight='tier', rebalance=1, entry=dict(pyr2),
                       tier={'n': 3, 'w': 0.20, 'by': 'gain', 'band': 0.2}))
    off = Q.run(P, dict(_TIERBASE, weight='tier', rebalance=1, entry=dict(pyr2),
                        tier={'n': 3, 'w': 0.20, 'by': 'arrive'}))
    assert len(on['trades'][on['trades'].사유.str.startswith('불타기')]) == 0    # 재배치가 돈을 다 쓴다
    assert len(off['trades'][off['trades'].사유.str.startswith('불타기')]) > 0   # 재배치 없으면 계단이 산다
    assert on['exposure'].mean() > off['exposure'].mean()                      # 노출이 밀려 올라간다
    # 재배치는 불타기 단계(adds)를 먹지 않는다 — 사유로 구분된다
    assert on['trades'].사유.str.contains('재배치').any()


# ── entry.on — 불타기를 **언제** 하는가 (2026-12-07 차니) ──
def _on_panel(n=40):
    """A 는 계속 신고가로 오름 · B 는 올랐다가 꺾여 신고가가 아님."""
    d = pd.date_range('2020-01-06', periods=n, freq='W-MON')
    up = list(np.linspace(100, 400, n))
    hump = list(np.linspace(100, 200, 15)) + list(np.linspace(200, 130, n - 15))
    rows = []
    for s, px in (('A', up), ('B', hump)):
        for t, p in zip(d, px):
            rows.append(dict(sym=s, name=s, market='US', date=t, open=p, high=p, low=p,
                             close=p, volume=1e6, marcap=1e12, per=10.0, pbr=1.0, psr=1.0,
                             rev_yoy=10.0, op_yoy=10.0, op_turn=0, acc=0, sector='x'))
    return Q.Panel(pd.DataFrame(rows))


_ONBASE = dict(start='2020-01-06', filters=[], rank=dict(field='marcap', desc=True),
               max_pos=2, max_w=0.60, trim='cap', cost=0.0, weight='equal',
               entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25], [40, 0.25]]),
               exit=dict(stop=0, trail=[], signals=[]))


def test_entry_on_default_is_gain_and_unchanged():
    """기본값 on='gain' 은 예전과 똑같아야 한다."""
    P = _on_panel()
    a = Q.run(P, dict(_ONBASE))['equity']
    b = Q.run(P, dict(_ONBASE, entry=dict(_ONBASE['entry'], on='gain')))['equity']
    assert np.allclose(a.values, b.values)


def test_entry_on_nh_only_adds_at_a_52w_high():
    """on='nh' 는 그 주가 52주 신고가일 때만 더 산다 — 꺾인 B 는 불타기가 멈춘다."""
    P = _on_panel()
    g = Q.run(P, dict(_ONBASE))['trades']
    h = Q.run(P, dict(_ONBASE, entry=dict(_ONBASE['entry'], on='nh')))['trades']
    gb = g[(g.코드 == 'B') & g.사유.str.startswith('불타기')]
    hb = h[(h.코드 == 'B') & h.사유.str.startswith('불타기')]
    assert len(gb) > len(hb)                     # gain 은 B 에도 불타기, nh 는 덜(또는 안) 한다
    ha = h[(h.코드 == 'A') & h.사유.str.startswith('불타기')]
    assert len(ha) > 0                           # 계속 신고가인 A 는 그대로 불타기


def test_entry_on_last_measures_gain_from_the_previous_buy():
    """on='last' 는 **직전 매수가** 대비다 — 같은 상승폭이면 계단이 더 느리게 올라간다."""
    P = _on_panel()
    g = Q.run(P, dict(_ONBASE))['trades']
    l = Q.run(P, dict(_ONBASE, entry=dict(_ONBASE['entry'], on='last')))['trades']
    ga = g[(g.코드 == 'A') & g.사유.str.startswith('불타기')]
    la = l[(l.코드 == 'A') & l.사유.str.startswith('불타기')]
    assert len(la) <= len(ga)
    assert la.날짜.min() >= ga.날짜.min()         # 첫 불타기가 더 늦거나 같다


def test_pct_filter_ranks_within_the_other_conditions_not_all_listings():
    """분위 조건의 모수 = **다른 조건을 전부 통과한 종목들**.

    2026-12-07 차니: 'PSR 1.681 이하'는 시장마다·시간마다 뜻이 다르다(한국 하위 30% ≈ 미국 하위 3%).
    'PSR 하위 30%'로 걸어야 중립인데, **누구들 사이의 30%인가**가 결과를 가른다. 전 상장종목
    기준이면 유동성 미달 소형주가 모수를 채워 하위 30%가 엉뚱한 자리가 된다.
    """
    import pandas as pd
    import quant_engine as Q
    idx = pd.date_range('2020-01-03', periods=3, freq='W-FRI')
    # A~D 중 시총이 되는 건 A·B 뿐. psr 은 A=1 B=2 C=3 D=4.
    psr = pd.DataFrame([[1.0, 2.0, 3.0, 4.0]] * 3, index=idx, columns=list('ABCD'))
    big = np.array([[True, True, False, False]] * 3)
    # 모수를 A·B 로 좁히면 하위 50% = A 하나. 전 종목(A~D) 이었다면 A·B 둘 다 들어온다.
    got = Q._pct_cond(psr, 'pct<=', 0.5, big)
    assert list(got.iloc[0]) == [True, False, False, False]
    allfour = np.ones((3, 4), bool)
    got2 = Q._pct_cond(psr, 'pct<=', 0.5, allfour)
    assert list(got2.iloc[0]) == [True, True, False, False]


def test_pct_filter_refuses_a_week_with_too_few_names():
    """모수가 2종목 미만인 주는 전부 False — 1종목 중 '하위 30%' 는 뜻이 없다."""
    import pandas as pd
    import quant_engine as Q
    idx = pd.date_range('2020-01-03', periods=2, freq='W-FRI')
    psr = pd.DataFrame([[1.0, 2.0], [1.0, np.nan]], index=idx, columns=list('AB'))
    got = Q._pct_cond(psr, 'pct<=', 0.5, np.ones((2, 2), bool))
    assert list(got.iloc[0]) == [True, False]
    assert list(got.iloc[1]) == [False, False]      # 둘째 주는 A 혼자 → 아무도 안 뽑는다


def test_pct_band_is_two_sided():
    """x1 < per < x2 를 분위로 — 비단조 팩터(가치 함정: PER 이 너무 낮으면 망해가는 회사)를
    한쪽만 거는 필터로는 표현할 수 없다(2026-12-07 차니)."""
    import pandas as pd
    import quant_engine as Q
    idx = pd.date_range('2020-01-03', periods=1, freq='W-FRI')
    per = pd.DataFrame([[1.0, 2.0, 3.0, 4.0, 5.0]], index=idx, columns=list('ABCDE'))
    got = Q._pct_cond(per, 'pct_between', [0.3, 0.7], np.ones((1, 5), bool))
    assert list(got.iloc[0]) == [False, True, True, False, False]    # 분위 0.2/0.4/0.6/0.8/1.0 → B·C
    # 양쪽 끝을 다 자른다 — 한쪽만 거는 pct<= 0.7 이면 A 까지 들어온다(가치 함정이 섞인다)
    one = Q._pct_cond(per, 'pct<=', 0.7, np.ones((1, 5), bool))
    assert list(one.iloc[0]) == [True, True, True, False, False]
