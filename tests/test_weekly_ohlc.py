# -*- coding: utf-8 -*-
"""주봉 OHLC — 고가·저가·거래량이 **주 전체**인가, 월요일 하루치인가 (2026-11-30).

왜 이 테스트가 생겼나
  `docs/현황.md` 283행(2026-11-23 기록)에 의심이 열려 있었다:
    "지금 `us()` 의 merge 가 `date`=주 월요일이라 `open·high·low` 가 '주봉 OHLC'가 아니라
     **월요일 하루치**일 수 있다. 사실이면 고가·저가 기반 규칙(스탑·트레일)이 전부 영향권이다"
  저장소 문서끼리도 어긋나 있었다 — `price_store.py` 는 "주봉 가격의 단일 보관소"라 하고,
  `docs/changelog.md`(11-22) 는 같은 표를 "prices 일봉"이라 부른다.

결론(2026-11-30 확인): **의심은 사실이 아니다.**
  · `prices` 에 쓰는 코드는 `price_store.put()` 하나뿐이고(`db.upsert_prices` 는 호출자가 없다),
    거기 들어가는 것은 `leaders_build.to_weekly()` 의 결과 = 주봉이다.
  · `factor_weekly.as_of` 는 같은 주봉 인덱스를 그대로 쓴다 → merge 는 주↔주로 정렬된다.
  이 파일은 그 결론을 **말이 아니라 실행으로** 고정한다. 다시 의심이 올라오면 여기를 돌리면 된다.

같이 지키는 것
  · 월요일 라벨 규약(leaders_build) vs 금요일 라벨 규약(live/plan.py) — 섞으면 4일 어긋난다.
  · 미완성 주봉은 버린다.
  · `prices` 에 일봉을 넣는 새 코드가 생기면 잡는다(그게 생기면 위 의심이 **진짜가 된다**).
"""
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def daily(start='2026-11-02', end='2026-11-20'):
    """평일 일봉. 값으로 어느 날인지 알아볼 수 있게 만든다."""
    idx = pd.bdate_range(start, end)
    n = len(idx)
    return pd.DataFrame({
        'Open': [100 + i for i in range(n)],
        'High': [100 + i + (50 if idx[i].weekday() == 2 else 1) for i in range(n)],   # 수요일에 고가
        'Low': [100 + i - (40 if idx[i].weekday() == 3 else 1) for i in range(n)],    # 목요일에 저가
        'Close': [100 + i for i in range(n)],
        'Volume': [1000] * n,
    }, index=idx)


# ── ① 집계 자체 ─────────────────────────────────────────────────────────────
def test_weekly_bar_covers_the_whole_week():
    """고가=주중 최고 · 저가=주중 최저 · 거래량=주중 합. **월요일 하루치가 아니다.**"""
    import leaders_build as LB
    d = daily()
    w = LB.to_weekly(d)
    assert len(w) == 3, f'3주가 나와야 한다: {list(w.index)}'
    for monday, row in w.iterrows():
        days = d[(d.index >= monday) & (d.index < monday + pd.Timedelta(days=7))]
        assert len(days) == 5, f'{monday:%F} 주에 {len(days)}일'
        assert row.High == days.High.max(), f'{monday:%F} 고가가 주 최고가 아니다'
        assert row.Low == days.Low.min(), f'{monday:%F} 저가가 주 최저가 아니다'
        assert row.Volume == days.Volume.sum(), f'{monday:%F} 거래량이 합이 아니다'
        assert row.Open == days.Open.iloc[0] and row.Close == days.Close.iloc[-1]
        # 의심이 사실이었다면 아래가 성립했을 것이다 — 성립하면 안 된다
        mon = days.iloc[0]
        assert not (row.High == mon.High and row.Low == mon.Low), f'{monday:%F} 가 월요일 하루치다'


def test_label_is_the_monday_that_starts_the_week():
    """라벨 = 주의 **시작(월)**. live/plan.py 의 W-FRI(주의 끝)와 섞으면 4일 어긋난다."""
    import leaders_build as LB
    w = LB.to_weekly(daily())
    assert all(t.weekday() == 0 for t in w.index), [str(t) for t in w.index]
    assert str(w.index[0].date()) == '2026-11-02'


def test_unfinished_week_is_dropped():
    """수요일까지만 있는 주는 버린다(금요일 종가가 규칙의 기준이다)."""
    import leaders_build as LB
    full = LB.to_weekly(daily('2026-11-02', '2026-11-20'))
    part = LB.to_weekly(daily('2026-11-02', '2026-11-18'), now='2026-11-18 12:00')   # 마지막 주가 월~수, 지금 수요일
    assert len(full) == 3 and len(part) == 2
    assert str(part.index[-1].date()) == '2026-11-09'


def test_holiday_short_last_week_counted_once_week_is_over():
    """2026-12-30 — 금요일 휴장 주(12-21~24)가 **마지막 주**여도, 토요일이 지났으면 버리지 않는다."""
    import leaders_build as LB
    d = daily('2026-12-07', '2026-12-24')
    assert str(LB.to_weekly(d, now='2026-12-27').index[-1].date()) == '2026-12-21'
    assert str(LB.to_weekly(d, now='2026-12-24 12:00').index[-1].date()) == '2026-12-14'   # 아직 그 주 안
    for thu, sat, mon in (('2026-12-31', '2027-01-02', '2026-12-28'), ('2027-03-25', '2027-03-27', '2027-03-22'),      # 신정 · 성금요일
                          ('2027-06-17', '2027-06-19', '2027-06-14'), ('2027-12-23', '2027-12-25', '2027-12-20')):    # 노예해방일·성탄절이 토요일 → 금요일 대체 휴장
        assert str(LB.to_weekly(daily('2026-12-07', thu), now=sat).index[-1].date()) == mon
    n = daily('2026-11-02', '2026-11-19')                         # 보통 주에 금요일 봉만 안 왔다 — 여전히 버린다
    assert str(LB.to_weekly(n, now='2026-11-21').index[-1].date()) == '2026-11-09'


def test_holiday_short_week_still_counted_when_not_last():
    """금요일이 휴장이어도 **마지막 주가 아니면** 버리지 않는다(과거 주차가 사라지면 안 된다)."""
    import leaders_build as LB
    idx = [t for t in pd.bdate_range('2026-11-02', '2026-11-20') if str(t.date()) != '2026-11-06']
    d = daily().loc[idx]
    w = LB.to_weekly(d)
    assert len(w) == 3 and w.loc['2026-11-02'].Volume == 4000      # 월~목 4일


# ── ② 표에 실제로 들어가는 것 ────────────────────────────────────────────────
def test_prices_table_has_exactly_one_writer():
    """`prices` 에 일봉을 넣는 코드가 생기면 위 의심이 **진짜가 된다** — 미리 잡는다."""
    out = subprocess.run(['git', '-C', str(ROOT), 'grep', '-n', '-E',
                          r'INSERT (OR REPLACE )?INTO prices|to_sql\(.prices.',
                          '--', '*.py'], capture_output=True, text=True).stdout
    writers = [l for l in out.splitlines() if not l.startswith('tests/')]
    assert len(writers) == 2, f'prices 에 쓰는 곳이 바뀌었다 — 주봉인지 확인할 것:\n{out}'
    assert any('price_store.py' in w for w in writers)
    assert any('db.py' in w for w in writers)
    # db.upsert_prices 는 호출자가 없다(문서에만 등장) — 생기면 그쪽이 주봉인지 봐야 한다
    callers = subprocess.run(['git', '-C', str(ROOT), 'grep', '-n', 'upsert_prices', '--', '*.py'],
                             capture_output=True, text=True).stdout.splitlines()
    # 2026-12-01 — 이 테스트 **자기 자신**이 걸렸다(주석에 함수 이름을 적었으니까).
    #   커밋 전에는 git grep 에 안 잡혀 통과하다가, 커밋되자 실패했다. tests/ 는 뺀다.
    real = [c for c in callers if 'def upsert_prices' not in c
            and not c.startswith('db.py:13') and not c.startswith('tests/')]
    assert real == [], f'db.upsert_prices 에 호출자가 생겼다 — 일봉이면 prices 가 섞인다:\n{real}'


def test_price_store_put_roundtrip_is_weekly(tmp_path):
    """put→get 왕복해도 주봉 그대로. 실제 DB 스키마로 돌린다."""
    import leaders_build as LB
    import price_store as PS
    db = str(tmp_path / 'm.db')
    w = LB.to_weekly(daily())
    PS.ensure(db)
    assert PS.put('TEST', w, 'US', db=db) == len(w)
    got = PS.get('TEST', 'US', db=db)
    assert len(got) == len(w)
    assert got['high'].tolist() if 'high' in got else True
    g = got.rename(columns=str.lower)
    assert float(g.iloc[0]['high']) == float(w.iloc[0].High)
    assert int(g.iloc[0]['volume']) == int(w.iloc[0].Volume) == 5000


# ── ③ quant_panel 의 merge 가 주↔주로 붙는가 ────────────────────────────────
def test_us_merge_joins_week_to_week(tmp_path):
    """factor_weekly.as_of(월) ↔ prices.date(월) — 같은 주봉끼리 붙는다.

    의심대로라면 high/low 가 월요일 하루치여야 한다. 실제 집계 결과와 대조한다.
    """
    import leaders_build as LB
    d = daily()
    w = LB.to_weekly(d)
    con = sqlite3.connect(str(tmp_path / 'm.db'))
    con.execute('CREATE TABLE prices (sym TEXT, market TEXT, date TEXT, open REAL, high REAL,'
                ' low REAL, close REAL, volume INTEGER, PRIMARY KEY (sym, market, date))')
    # numpy 정수를 그대로 넣으면 sqlite 가 BLOB 으로 저장한다 — float/int 로 바꿔서 넣는다
    con.executemany('INSERT INTO prices VALUES (?,?,?,?,?,?,?,?)',
                    [('TEST', 'US', str(t.date()), float(r.Open), float(r.High), float(r.Low),
                      float(r.Close), int(r.Volume)) for t, r in w.iterrows()])
    con.commit()
    # factor_weekly 쪽은 as_of = 같은 주봉 인덱스(leaders_build 가 그렇게 쓴다)
    fw = pd.DataFrame({'as_of': [str(t.date()) for t in w.index], 'sym': 'TEST',
                       'close': w.Close.values})
    px = pd.read_sql('SELECT sym, date, open, high, low, volume FROM prices', con)
    px['date'] = pd.to_datetime(px.date)
    fw['as_of'] = pd.to_datetime(fw.as_of)
    m = fw.rename(columns={'as_of': 'date'}).merge(px, on=['sym', 'date'], how='left')
    assert len(m) == len(w) and m.high.notna().all(), '주↔주로 안 붙었다'
    for i, (monday, row) in enumerate(w.iterrows()):
        days = d[(d.index >= monday) & (d.index < monday + pd.Timedelta(days=7))]
        assert float(m.high.iloc[i]) == float(days.High.max()), '고가가 주 최고가 아니다'
        assert float(m.low.iloc[i]) == float(days.Low.min()), '저가가 주 최저가 아니다'
        assert float(m.high.iloc[i]) != float(days.High.iloc[0]), '월요일 하루치가 붙었다 — 의심이 사실이 된다'
    con.close()


def test_quant_panel_reads_prices_not_a_daily_table():
    """quant_panel.us() 가 읽는 표가 prices(주봉) 그대로인지 — 다른 표로 바뀌면 재확인이 필요하다."""
    src = (ROOT / 'research' / 'quant_panel.py').read_text(encoding='utf-8')
    m = re.search(r'px = pd\.read_sql\("([^"]+)"', src)
    assert m, 'us() 의 px 질의를 못 찾았다 — 테스트를 코드에 맞춰 고칠 것'
    assert 'FROM prices' in m.group(1) and "market='US'" in m.group(1), m.group(1)


def test_kr_weekly_aggregation_is_also_whole_week():
    """한국 패널(_kr)도 groupby 로 주 전체를 집계한다 — 같은 규약인지 코드로 확인."""
    src = (ROOT / 'research' / 'quant_panel.py').read_text(encoding='utf-8')
    assert 'd["week"] = d.Date - pd.to_timedelta(d.Date.dt.weekday, unit="D")' in src, '월요일 라벨이 바뀌었다'
    agg = re.search(r'return d\.groupby\(\["Code", "week"\]\)\.agg\((.*?)\)\.reset_index\(\)', src, re.S)
    assert agg, 'KR 집계를 못 찾았다'
    for need in ('high=("High", "max")', 'low=("Low", "min")', 'volume=("Volume", "sum")'):
        assert need in agg.group(1), f'KR 주봉에 {need} 가 없다 — 하루치가 들어간다'
