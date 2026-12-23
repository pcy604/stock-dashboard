# -*- coding: utf-8 -*-
"""미국 시장 내부 — 한국과 **같은 스키마**로 나오는가 (2026-12-01).

배경
  `us_internals()`(Yahoo 일봉 2,622종)가 **2026-10-22~11-27 판 26개 전부 빈 값**이었다.
  `try/except` 가 print 만 하고 `return {}` 도 조용해서 한 달 넘게 아무도 몰랐다.
  그 사이 미국판 쇼츠 1~2컷과 종합 탭 '오늘의 시장 — 미국'이 비어 있었다.

여기서 막는 것
  ① 산출물 판(`us_internals_from_artifacts`)이 한국 스키마의 **필수 키**를 빠뜨리는 것
  ② 쇼츠·화면이 쓰는 값(heatmap·breadth_all·sectors·featured)이 비는 것
  ③ **기준을 섞는 것** — 산출물 판은 주간(ret_1w)이다. `basis='w1'` 표시가 사라지면
     한국(일간)과 나란히 놓였을 때 거짓이 된다(2026-11-23 ui_home 분모 사고와 같은 종류)
"""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PERF = ROOT / 'results' / 'perf_latest.json'
pytestmark = pytest.mark.skipif(not PERF.exists(), reason='perf_latest.json 없음')

# 쇼츠 1~4컷과 종합 탭이 실제로 읽는 키 — 하나라도 빠지면 그림이 빈다
NEED = ('universe', 'breadth_all', 'breadth_up', 'sectors', 'heatmap',
        'featured', 'top', 'bottom', 'new_high_52w', 'breadth_hist', 'basis')


@pytest.fixture(scope='module')
def us():
    os.environ['MR_US_BREADTH_LOG'] = str(Path(tempfile.mkdtemp()) / 'us_bl.json')
    import market_internals as MI
    return MI.us_internals_from_artifacts()


def test_not_empty(us):
    assert us, 'perf_latest 가 있는데 미국 내부가 비었다'


@pytest.mark.parametrize('k', NEED)
def test_has_key_kr_also_has(k, us):
    assert k in us, f'{k} 가 없다 — 쇼츠/화면의 그 자리가 빈다'


def test_schema_matches_korea():
    """한국판이 내는 키 중 **미국에도 있어야 하는 것**이 다 있는가.

    themes_*(네이버 테마)·periods·breadth_hist_w/m 은 미국에 없는 재료라 제외한다 —
    없는 것을 있는 척하지 않는다.
    """
    rep = json.loads((ROOT / 'results' / 'market_report.json').read_text(encoding='utf-8'))
    kr = ((rep.get('latest_kr') or {}).get('facts') or {}).get('internals_kr') or {}
    if not kr:
        pytest.skip('한국 내부가 없는 판')
    os.environ['MR_US_BREADTH_LOG'] = str(Path(tempfile.mkdtemp()) / 'us_bl.json')
    import market_internals as MI
    skip = {'themes_top', 'themes_bottom', 'periods', 'breadth_hist_w', 'breadth_hist_m',
            'turnover_txt', 'turnover_top', 'megacaps', 'since', 'asof', 'k', 'big_n',
            'hist_universe', 'new_low_52w',
            'hilo_hist'}   # 2026-12-22 일별 신고가·신저가 추이 — 주간 산출물판(us_internals_from_artifacts)엔 일봉 고저가가 없다. 화면은 perf_latest 로 대신 그린다(dashboard._hilo_hist)
    missing = sorted(set(kr) - set(MI.us_internals_from_artifacts()) - skip)
    assert missing == [], f'한국엔 있고 미국엔 없는 키: {missing}'


def test_heatmap_rows_are_drawable(us):
    """히트맵 한 칸 = (이름·업종·시총·등락). 하나라도 없으면 그 칸이 안 그려진다."""
    hm = us['heatmap']
    assert len(hm) >= 100, f'히트맵 {len(hm)}종 — 너무 적다'
    for x in hm[:50]:
        assert x.get('name') and x.get('sec') and x.get('mc', 0) > 0 and x.get('ret') is not None, x


def test_sectors_are_cap_weighted_and_sorted(us):
    sec = us['sectors']
    assert len(sec) >= 5
    assert [s['ret'] for s in sec] == sorted((s['ret'] for s in sec), reverse=True), '정렬이 안 됐다'
    assert all(s['n'] >= 3 for s in sec), '3종 미만 업종이 섞였다(평균이 한 종목에 끌린다)'


def test_featured_are_movers_not_just_megacaps(us):
    """특징주가 시총 상위면 AAPL·MSFT 가 매일 나와 '특징'이 아니다(2026-12-01)."""
    names = [x['name'] for x in us['featured']]
    assert 'AAPL' not in names[:3] or us['featured'][0]['ret'] > 10, names
    assert all('위' in (x.get('tag') or '') for x in us['featured'])


def test_basis_is_labelled_weekly(us):
    """산출물 판은 **주간** 수익률이다 — 표시가 사라지면 한국(일간)과 섞인다."""
    assert us['basis'] == 'w1' and us.get('source') == 'artifacts'


def test_breadth_log_appends_and_dedupes(tmp_path):
    import market_internals as MI
    os.environ['MR_US_BREADTH_LOG'] = str(tmp_path / 'log.json')
    MI.breadth_log_us('2026-12-01', 10, 5, 1)
    MI.breadth_log_us('2026-12-02', 20, 3, 0)
    out = MI.breadth_log_us('2026-12-02', 21, 2, 0)       # 같은 날 → 덮어쓴다
    assert [r['date'] for r in out] == ['2026-12-01', '2026-12-02']
    assert out[-1]['up'] == 21


def test_breadth_counts_add_up(us):
    b = us['breadth_all']
    assert b['up'] + b['down'] + b['flat'] == us['universe']


# ── 야간장(2026-12-06~) — 진행 중인 봉을 종가로 쓰지 않는가 ──────────────────
def test_overnight_session_does_not_leak_a_live_bar_into_the_close():
    """나스닥·NYSE Arca 가 2026-12-06 부터 21:00~04:00 ET 에도 거래한다.

    그 전에는 한국 낮 시간에 미국 거래가 없어 '진행 중인 봉' 이 생길 수 없었다. 이제는 생긴다.
    공식 종가는 여전히 16:00 ET — 그 전에 받은 오늘 봉을 종가로 쓰면 등락률·신고가·시장 폭이
    **조용히** 틀린다. 정기 실행(16:30 ET)은 원래 안전하고, 이 검사는 미리보기·수동 실행용이다.
    """
    import datetime as dt
    from zoneinfo import ZoneInfo

    import pandas as pd

    import market_internals as MI
    idx = pd.to_datetime(['2026-12-04', '2026-12-07'])
    mk = lambda: {k: pd.DataFrame({'AAPL': [1.0, 2.0], 'NVDA': [3.0, 4.0]}, index=idx)
                  for k in ('Close', 'High', 'Low', 'Volume')}
    et = lambda h, m: dt.datetime(2026, 12, 7, h, m, tzinfo=ZoneInfo('America/New_York'))

    # 야간장 한복판(한국 15:50) · 정규장 장중 — 둘 다 오늘 봉은 종가가 아니다
    for h, m in ((1, 50), (10, 0)):
        f = mk()
        assert MI._drop_live_bar(f, now=et(h, m)), f'{h}:{m} ET 에 진행 중 봉을 안 뺐다'
        for k, v in f.items():
            assert str(v.index[-1].date()) == '2026-12-04', f'{k} 가 아직 오늘 봉을 들고 있다'

    # 마감 뒤(정기 실행 16:30) — 오늘이 곧 종가다. 빼면 하루 늦은 리포트가 나간다
    f = mk()
    assert not MI._drop_live_bar(f, now=et(16, 30))
    assert str(f['Close'].index[-1].date()) == '2026-12-07'

    # 오늘 봉이 애초에 없으면 건드리지 않는다
    f = mk()
    f = {k: v.iloc[:-1] for k, v in f.items()}
    assert not MI._drop_live_bar(f, now=et(1, 50))
    assert len(f['Close']) == 1


def test_overnight_caption_follows_the_real_session_calendar():
    """🌙 야간장 표시 — 한 주의 첫 세션은 **일요일 밤 21:00 ET**, 금요일 밤장은 **없다**.

    (2026-12-07) 처음 만들 때 일요일 밤을 빠뜨렸다. 그러면 한국 월요일 낮 전체가 표시 없이
    지나간다 — 한국 사용자가 야간장을 처음 만나는 바로 그 시간이다.
    """
    import datetime as dt
    from zoneinfo import ZoneInfo

    import ui_home as U
    et = lambda d, h: dt.datetime(2026, 12, d, h, 0, tzinfo=ZoneInfo('America/New_York'))
    for d, h, want, why in (
        (6, 23, True, '일 23시 ET = 한국 월 13시 — 한 주의 첫 세션'),
        (7, 1, True, '월 01시 ET = 한국 월 15시'),
        (7, 22, True, '월 22시 ET = 한국 화 12시'),
        (11, 2, True, '금 02시 ET = 목요일 밤장'),
        (7, 10, False, '월 10시 ET — 정규장 전, 야간장은 끝났다'),
        (4, 22, False, '금 22시 ET — 금요일 밤장은 없다'),
        (5, 1, False, '토 01시 ET — 마찬가지로 없다'),
        (5, 12, False, '토 낮'),
    ):
        assert bool(U._overnight_note(et(d, h))) is want, why


def test_a_frozen_quote_cannot_become_the_days_top_gainer():
    """⭐ 2026-12-15 — 바이오비쥬(489460)가 엿새째 '상승 상위 1위'로 나갔다(+45.6%).

    실제 등락은 +2.09% 였다. `market_internals` 가 읽는 야후 시세가 12-03~12-14 내내
    13,170 에 멈춰 있다가 12-15 에 19,180 으로 뛴 탓이다(19,180/13,170-1 = +45.6%).
    옛 상한 `_LIM[1]=60` 은 한국 가격제한폭(±30%)의 두 배여서 그대로 통과시켰다.

    ⚠️ 순위는 시장의 **양 끝**을 고른다. 그래서 망가진 시세 한 종목이 반드시 1위 자리로
    올라온다 — '한 종목뿐'이라서 작은 문제인 게 아니라, 가장 잘 보이는 자리를 차지한다.
    """
    import numpy as np
    import pandas as pd
    import market_internals as MI

    idx = pd.date_range('2026-11-10', periods=30, freq='B')
    n = len(idx)
    rng = np.random.default_rng(7)
    data = {f'N{i:03d}': np.linspace(100, 110 + i, n) for i in range(60)}
    data['BIO'] = [13000] * (n - 13) + [13170] * 12 + [19180]       # 야후 멈춤 재현
    up = list(1000 + rng.integers(-30, 30, n - 1).astype(float))
    data['UP30'] = up + [up[-1] * 1.299]                            # 진짜 상한가 +29.9%
    data['US45'] = list(np.linspace(50, 60, n - 1)) + [87.0]        # 미국엔 제한폭이 없다
    c = pd.DataFrame(data, index=idx)

    kr = MI._common(c, MI._LIM_KR)
    assert 'BIO' not in kr, '멈춘 시세가 한국 순위에 남았다'
    assert 'UP30' in kr, '진짜 상한가(+29.9%)까지 떨어뜨리면 안 된다'
    assert 'US45' not in kr, '한국에서 +45% 는 체결될 수 없다'

    us = MI._common(c, MI._LIM)
    assert 'US45' in us, '미국은 가격제한폭이 없다 — 12-14 SFIX +55.4% 는 진짜였다'
    assert 'BIO' not in us, '멈췄다 뛰는 모양은 시장과 무관하게 수집 결손이다'
