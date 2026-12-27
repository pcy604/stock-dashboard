"""12-24 — 미국 일봉에서 하루가 빠지면 이틀 치 변화를 하루 등락으로 내지 않는다."""
import datetime as dt

import pandas as pd
import pytest

import market_internals as MI
import market_report as MR
import us_days as U

D = lambda s: dt.date.fromisoformat(s)


def ser(vals, end='2026-12-23', drop=()):
    ix, d = [], D(end)
    while len(ix) < len(vals):
        if d.weekday() < 5 and d not in U.holidays(d.year):
            ix.append(pd.Timestamp(d))
        d -= dt.timedelta(days=1)
    s = pd.Series(vals, index=ix[::-1], dtype=float)
    return s.drop([pd.Timestamp(x) for x in drop])


def test_calendar():
    h = U.holidays(2026)
    for x in ('2026-01-01', '2026-01-19', '2026-02-16', '2026-04-03', '2026-05-25', '2026-06-19', '2026-07-03', '2026-09-07',
              '2026-11-26', '2026-12-25'):
        assert D(x) in h, x
    assert len(h) == 10
    assert U.sessions(D('2026-12-24'), D('2026-12-28')) == []           # 성탄 연휴는 빠진 날이 아니다
    assert U.sessions(D('2021-12-30'), D('2022-01-03')) == [D('2021-12-31')]


BASE = [7000.0] * 60 + [7301.33, 7349.16, 7318.07, 7378.44]


@pytest.mark.parametrize('fetch,prior,d1', [
    (lambda s: {D('2026-12-22'): 7318.07}, {}, 0.82),                                  # 다시 받아 메움
    (lambda s: {}, {'^GSPC': ('2026-12-22', 7318.07)}, 0.82),                           # 전날 리포트 값
    (lambda s: 1 / 0, {}, None),                                                        # 못 메우면 비운다(+0.4% 아님)
])
def test_index_d1(monkeypatch, fetch, prior, d1):
    s = ser(BASE, drop=['2026-12-22'])
    monkeypatch.setattr(MR, 'INDICES', [('^GSPC', 'S&P500')])
    monkeypatch.setattr(MR, '_download', lambda syms: pd.DataFrame({x: s for x in syms}))
    monkeypatch.setattr(MR, '_prior_us', lambda: prior)
    monkeypatch.setattr(MR, 'kr_pulse', lambda s: None)
    monkeypatch.setattr(MR, 'drop_open_bar', lambda s, sym, now=None: s)
    f0 = U.fill
    monkeypatch.setattr(MR._USD, 'fill', lambda s, sym, p=None: f0(s, sym, p, fetch=fetch))
    r = MR.index_facts()[0]
    assert r['d1'] == d1 and r['close'] == 7378.44
    assert MR.quote_facts([('NVDA', '엔비디아')], pd.DataFrame({'NVDA': s}), short=True)[0]['d1'] == (d1 if fetch('x') else None) if d1 and not prior else True


def test_full_series_is_untouched_and_not_refetched():
    s = ser(BASE)
    assert U.fill(s, '^GSPC', fetch=lambda x: 1 / 0) is s and U.prev_ok(s)


def test_internals_refill_or_refuse():
    full = pd.DataFrame({f'S{i}': ser(BASE) for i in range(10)})
    thin = full.copy(); thin.iloc[-2, 1:] = float('nan')                # 12-22 에 한 종목만 값이 있다(실물 모양)
    d = dict(Close=thin, High=thin, Low=thin, Volume=thin)
    ok = lambda syms, days: {k: full.iloc[-20:].copy() for k in d}
    _, c = MI._refill_us(d, MI._clean(thin), dl=ok)
    pd.testing.assert_frame_equal(c, full, check_freq=False)
    bad = lambda syms, days: {k: thin.iloc[-20:].copy() for k in d}
    assert MI._refill_us(d, MI._clean(thin), dl=bad)[1] is None
    assert MI._refill_us(d, full, dl=lambda *a, **k: 1 / 0)[1] is full  # 온전하면 다시 받지 않는다
