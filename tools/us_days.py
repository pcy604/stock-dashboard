# -*- coding: utf-8 -*-
"""미국 거래일 — 일봉에서 **하루가 빠진 자리**를 찾아 메운다 (2026-12-24).

왜: 12-23 판에서 Yahoo 일봉에 12-22 가 비어 있었다. 바로 앞 봉이 12-21 이라 이틀 치 변화가 '하루 등락' 으로 나갔다
    (S&P500 +0.4%, 실제 +0.8% · 필라델피아 반도체 -2.9%, 실제 +1.7% · 엔비디아 -0.45%, 실제 +4.4%).
    한국 지수에는 거래일 달력으로 막는 장치가 있었지만 미국은 '영업일 3일 초과' 만 잡았다.
원칙: 다시 받는다 → 전날 리포트에 적어 둔 그날 종가를 쓴다 → 그래도 없으면 등락률을 비운다. 틀린 숫자보다 빈칸이 낫다.
⚠️ 예고 없는 휴장(국장일 등)은 달력이 모른다. 그날은 등락률이 비고 로그에 남는다.
"""
import datetime as dt


def _nth(y, m, wd, n):
    d = dt.date(y, m, 1)
    return d + dt.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))


def holidays(y: int) -> set:
    """뉴욕증권거래소 정기 휴장일."""
    from dateutil.easter import easter
    may = dt.date(y, 5, 31)
    out = {_nth(y, 1, 0, 3), _nth(y, 2, 0, 3), easter(y) - dt.timedelta(days=2), may - dt.timedelta(days=may.weekday()),
           _nth(y, 9, 0, 1), _nth(y, 11, 3, 4)}
    for m, d in ((1, 1), (6, 19), (7, 4), (12, 25)):
        x = dt.date(y, m, d)
        if x.weekday() == 6:
            x += dt.timedelta(days=1)
        elif x.weekday() == 5:
            if m == 1:
                continue                       # 1월 1일이 토요일이면 전날(전년 마지막 날)도 연다
            x -= dt.timedelta(days=1)
        out.add(x)
    return out


def sessions(a, b) -> list:
    """a < 날 < b 인 미국 거래일."""
    hol = set().union(*(holidays(y) for y in range(a.year, b.year + 1)))
    n = (b - a).days
    return [d for d in (a + dt.timedelta(days=i) for i in range(1, n)) if d.weekday() < 5 and d not in hol]


def missing(s, last_n: int = 25) -> list:
    """시계열 끝 last_n 봉 사이에 빠진 거래일."""
    ix = [x.date() for x in s.index[-last_n:]]
    return [d for a, b in zip(ix, ix[1:]) for d in sessions(a, b)]


def refetch(sym: str) -> dict:
    """{날짜: 종가} — 한 종목만 따로 받는다. 묶음으로 받을 때 빠진 날이 여기엔 있는 경우가 있다."""
    import requests
    r = requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(sym)}',
                     params=dict(range='3mo', interval='1d'), headers={'User-Agent': 'Mozilla/5.0'}, timeout=15)
    x = r.json()['chart']['result'][0]; off = x['meta'].get('gmtoffset', 0)
    return {dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date(): float(c)
            for t, c in zip(x['timestamp'], x['indicators']['quote'][0]['close']) if c is not None}


def fill(s, sym: str, prior: dict | None = None, fetch=refetch):
    """빠진 거래일을 채운 시계열. prior = 직전 리포트의 {sym: (날짜, 종가)}."""
    import pandas as pd
    if s is None or len(s) < 3 or not (miss := missing(s)):
        return s
    try:
        got = fetch(sym)
    except Exception as e:
        print(f'  [us_days] {sym} 다시 받기 실패: {type(e).__name__}'); got = {}
    pd_, pc = (prior or {}).get(sym) or (None, None)
    if pd_ and pc:
        got.setdefault(dt.date.fromisoformat(pd_), float(pc))
    add = {pd.Timestamp(d).tz_localize(s.index.tz): got[d] for d in miss if d in got}
    left = [str(d) for d in miss if d not in got]
    print(f'  [us_days] {sym} 빠진 날 {[str(d) for d in miss]} → {len(add)}일 채움' + (f' · 못 채움 {left}' if left else ''))
    return pd.concat([s, pd.Series(add, dtype=float)]).sort_index() if add else s


def prev_ok(s) -> bool:
    """마지막 두 봉이 이웃한 거래일인가. 아니면 '하루 등락' 을 내지 않는다."""
    return not sessions(s.index[-2].date(), s.index[-1].date())
