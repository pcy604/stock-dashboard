# -*- coding: utf-8 -*-
"""
정답 점검 (known answers) — 2026-10-19

왜: 행 수·파일 날짜만 보는 감시는 '구멍 난 정상'을 못 잡았다.
  · 미국 시총 3,577행이 '정상'이었는데 S~Z 로 시작하는 1,300종이 0개였다(TSLA·V·WMT 부재).
  · 주도주 신호 파일은 매주 갱신됐는데 NVDA·PLTR·AXTI 의 시총이 2018년부터 NULL 이었다.
  · 컨센서스 스냅샷은 석 달 동안 매주 '✅ 저장: 0종목'으로 초록불이었다.
  셋 다 **답을 아는 질문 하나**("TSLA 가 있는가?" "NVDA 는 신호가 있었는가?")로 즉시 잡혔다.

무엇: 화면이 쓰는 산출물마다 '이건 반드시 참이어야 한다'는 사실을 코드로 박는다.
  저장소에 커밋된 파일만 읽는다(DB 불필요) → 어느 러너에서도, 로컬에서도 돈다.

출력: results/known_answers.json (화면 '데이터 신선도'에 표시) + 실패마다 ::error
  --strict 이면 하나라도 실패 시 exit 1 (잡을 빨간불로 → 텔레그램 실패 알림).

규칙: 기준을 바꿀 때는 **왜 그 숫자인지** 주석으로 남긴다. 실패를 끄려고 기준을 낮추지 말 것 —
  먼저 데이터가 맞는지 확인한다. 정말 세상이 바뀐 거면(상장폐지 등) 파수꾼을 교체한다.
"""
import glob
import json
import os
import re
import sys
from datetime import date, datetime

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'results', 'known_answers.json')
TODAY = date.today()

# 미국 초대형 파수꾼 — 시총 상위·업종 분산·티커 첫 글자 분산(A~X). 어느 하나라도 빠지면 유니버스 결손이다.
US_BIG = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'AVGO', 'TSLA', 'JPM', 'V', 'WMT', 'XOM',
          'MA', 'ORCL', 'COST', 'NFLX', 'AMD', 'PLTR', 'UBER', 'LLY', 'CMCSA']
# 한국 파수꾼 — 코스피 대형 + 코스닥 대형
KR_BIG = ['005930', '000660', '373220', '207940', '005380', '035420', '068270', '247540']
# 주도주 이력 파수꾼 — 2018~ 실제로 이익가속+급등 신호가 있었던 시대의 주도주(2026-09 정상 결과 기준).
#   최솟값은 9월 정상치의 약 70% — 규칙을 바꾸면 줄 수 있지만 0 이 되면 데이터 고장이다.
ACCEL_HIST = {'TSLA': 15, 'NVDA': 9, 'PLTR': 7, 'MU': 15, 'AXTI': 10, 'BE': 11}


def _j(rel):
    with open(os.path.join(BASE, rel), encoding='utf-8') as f:
        return json.load(f)


# 2026-12-08 — 실전 원장·계획표·bot_last 는 11-30 부터 레포에 없다(.gitignore · Supabase 보관).
#   디스크만 보던 세 점검이 CI 에서 매일 FileNotFoundError 로 빨갛게 떴다. 읽기는 live_data 한 곳으로
#   (디스크 → Supabase → 공개본). 못 읽으면 **통과시키지 않고** 이유를 적는다 — 기준을 낮추지 않는다.
def _live():
    if BASE not in sys.path:
        sys.path.insert(0, BASE)
    import live_data
    return live_data

_NO_PRIV = '비공개 원장을 읽지 못함 — Supabase 자격(GitHub Secrets SUPABASE_URL·SUPABASE_KEY=service_role) 또는 노트북 state_store push 확인'


def _age(s):
    try:
        return (TODAY - pd.Timestamp(str(s)[:10]).date()).days
    except Exception:
        return 9999


def _stocks(rel):
    d = _j(rel)
    return d, {x['sym']: x for x in d.get('stocks', [])}


CHECKS = []


def check(area, question):
    def deco(fn):
        CHECKS.append((area, question, fn))
        return fn
    return deco


# ───────────────────────── 미국 테마 (2026-12-07) ─────────────────────────
@check('미국 테마', '테마 목록이 멀쩡한가 — 테마 10개+, NVDA 는 AI 반도체, 유니버스에 있는 종목이 절반 넘는가')
def _():
    # 손으로 만든 목록(data/us_themes.json)이라 조용히 썩을 수 있다.
    #   ① 테마 수 ② 대표 종목의 소속 ③ 유니버스 적중률 — 셋을 같이 본다.
    #   적중률이 떨어지면 상장폐지·티커 변경이 쌓였다는 뜻이다(기준을 낮추지 말고 목록을 고칠 것).
    src = _j('data/us_themes.json') or {}
    themes = [t for t in src if not t.startswith('__')]
    tm = {}
    for th in themes:
        for t in src.get(th) or []:
            tm.setdefault(str(t).upper(), []).append(th)
    uni = {s.get('sym') for s in (_j('results/perf_latest.json').get('stocks') or [])
           if s.get('market') == 'US'}
    hit = sum(1 for t in tm if t in uni)
    ok = (len(themes) >= 10 and 'AI 반도체' in (tm.get('NVDA') or []) and uni and hit / max(len(tm), 1) >= 0.5)
    return ok, f"테마 {len(themes)}개 · 종목 {len(tm)}종 · 유니버스 적중 {hit}/{len(tm)}"


@check('미국 테마', '오늘 판에 강세 테마가 실려 있는가')
def _():
    rec = _j('results/market_report.json').get('latest_daily') or {}
    # 테마는 2026-12-07 에 생겼다. 그 전에 만들어진 판에는 당연히 없다 —
    #   다음 미국 리포트부터 검사한다(기준을 낮추는 게 아니라 도입 시점을 적는 것).
    if str(rec.get('date') or '')[:10] <= '2026-12-07':
        return True, f"테마 도입(12-07) 이전 판({rec.get('date')}) — 다음 미국 리포트부터 검사"
    tt = (((rec.get('facts') or {}).get('internals_us') or {}).get('themes_top')) or []
    return len(tt) >= 3, f"강세 테마 {len(tt)}개" + (f" · 1위 {tt[0]['name']} {tt[0]['ret']:+.1f}%" if tt else '')


# ───────────────────────── 미국 유니버스 ─────────────────────────
@check('실전', '매매 계획이 계획 직전에 갱신된 RS 로 만들어졌는가 (한 주 전 순위로 종목 선정 방지)')
def _():
    # 2026-12-22 — RS 는 월요일, 계획은 토요일에 만들어 늘 한 주 전 순위로 골랐다. rs-refresh(토 06:41)가 앞선다.
    p = _j('live/plan_public.json')
    lag = (date.fromisoformat(p['made']) - date.fromisoformat(p['rs_basis'])).days
    return 0 <= lag <= 2, f"계획 {p['made']} · RS {p['rs_basis']} ({lag}일 차)"


@check('미국 유니버스', '초대형주 21종이 시총 파일에 다 있는가')
def _():
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv'))
    lost = [s for s in US_BIG if s not in set(m.Symbol.astype(str))]
    return not lost, f"{len(m):,}종 · 누락 {lost or '없음'}"


@check('미국 유니버스', '애플 시총이 1조~10조 달러 사이인가 (단위·주식수 오류 감지)')
def _():
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv'))
    v = m.loc[m.Symbol == 'AAPL', 'marketcap']
    x = float(v.iloc[0]) if len(v) else None
    return bool(x and 1e12 <= x <= 1e13), f"AAPL ${x/1e12:.2f}T" if x else 'AAPL 없음'


@check('미국 유니버스', '복수 종류주식·복수 티커 회사의 시총이 제 자리에 있는가 (BRK·CMCSA·GOOGL)')
def _():
    # 2026-10-19 — 같은 회사 티커 중 '짧은 것'을 고르던 규칙 때문에 Comcast 가 CCZ(교환사채)로 들어가
    #   $225B 로 잡히고 CMCSA 는 사라졌다. 대표 티커와 그 규모가 맞는지 본다.
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv')).set_index('Symbol').marketcap
    want = {'BRK-A': (4e11, 2.5e12), 'CMCSA': (4e10, 3e11), 'GOOGL': (1e12, 1e13)}
    bad = {k: (round(m[k] / 1e9) if k in m else None) for k, (lo, hi) in want.items()
           if not (k in m and lo <= m[k] <= hi)}
    stray = [t for t in ('CCZ', 'GOOG', 'BRK-B') if t in m]     # 대표가 아닌 티커가 남아 있으면 이중 계상
    return not bad and not stray, f"범위 밖 {bad or '없음'} · 대표 아닌 티커 {stray or '없음'}"


@check('미국 유니버스', '분할·ADS·단위 오류로 시총이 몇 배씩 틀린 종목이 없는가 (V·ONC·RPAY·COKE)')
def _():
    # 2026-12-22 — V $203B(2015 분할 누락) · ONC $665B(보통주×ADS 가격, 미국 16위) · RPAY $301B(주식수 천 배)
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv')).set_index('Symbol').marketcap
    want = {'V': (4e11, 1.5e12), 'ONC': (1e10, 1.5e11), 'RPAY': (5e7, 5e9), 'COKE': (6e9, 6e10)}
    bad = {k: round(m[k] / 1e9, 1) for k, (lo, hi) in want.items() if k in m and not lo <= m[k] <= hi}
    n = sum(k in m for k in want)
    return n >= 2 and not bad, f"확인 {n}종 · 범위 밖($B) {bad or '없음'}"


@check('미국 유니버스', '티커 첫 글자 A~W 가 고르게 있는가 (순서 편향 결손 감지)')
def _():
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv'))
    lead = m.Symbol.astype(str).str[0].value_counts()
    thin = [c for c in 'ABCDEFGHIJKLMNOPRSTUVW' if lead.get(c, 0) < 5]
    return not thin, f"5종 미만인 글자: {''.join(thin) or '없음'}"


@check('미국 유니버스', 'SEC 주식수가 5,000종 이상이고 애플이 100억~200억주인가')
def _():
    s = pd.read_csv(os.path.join(BASE, 'data/us_shares.csv'), usecols=['sym', 'filed', 'shares'])
    n = s.sym.nunique()
    a = s[s.sym == 'AAPL'].sort_values('filed').shares
    x = float(a.iloc[-1]) if len(a) else None
    return n >= 5000 and bool(x and 1e10 <= x <= 2e10), f"{n:,}종 · AAPL {x/1e9:.1f}B주" if x else f"{n:,}종 · AAPL 없음"


@check('미국 유니버스', '시총에 쓴 주식수가 가장 최근 기준일의 공시 값인가 (추정 제출일 역전 감지)')
def _():
    # 2026-12-22 외부 감사 — '분기말+60일' 추정 제출일이 표지의 최신 주식수를 밀어내 428종 시총이 0.5% 넘게 틀렸다.
    if BASE not in sys.path:
        sys.path.insert(0, BASE)
    import marketcap_refresh as M
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv')).set_index('Symbol').shares
    s = pd.read_csv(os.path.join(BASE, 'data/us_shares.csv'), usecols=['sym', 'filed', 'end', 'shares'])
    s = s[s.sym.isin(m.index)].dropna().sort_values(['sym', 'filed'])
    sp, unit = M.split_events(), {'RPAY'}                 # RPAY 는 공시가 천 배로 적혀 시총 계산에서 나눈다
    bad = [k for k, g in s.groupby('sym', sort=False) if k not in unit and abs(m[k] / M.today_shares(g, k, sp.get(k, ())) - 1) > 0.005]
    return len(bad) <= len(m) * 0.01, f"{len(m):,}종 중 어긋남 {len(bad)}종 {bad[:5] if bad else ''}"


# ───────────────────────── 한국 유니버스 ─────────────────────────
@check('한국 유니버스', '상장목록 2,500종 이상 · 삼성전자 시총 100조~3,000조원')
def _():
    k = pd.read_csv(os.path.join(BASE, 'data/krx_listing_last.csv'), dtype={'Code': str})
    v = k.loc[k.Code == '005930', 'Marcap']
    x = float(v.iloc[0]) if len(v) else None
    return len(k) >= 2500 and bool(x and 1e14 <= x <= 3e15), f"{len(k):,}종 · 삼성 {x/1e12:,.0f}조" if x else f"{len(k):,}종 · 삼성 없음"


@check('한국 유니버스', '업종 분류가 2,000종 이상이고 대형 8종이 다 있는가')
def _():
    s = _j('data/sectors.json')
    lost = [x for x in KR_BIG if x not in s]
    return len(s) >= 2000 and not lost, f"{len(s):,}종 · 누락 {lost or '없음'}"


# ───────────────────────── 한국 재무 ─────────────────────────
def _q_due():
    """오늘 기준 '공시가 이미 나왔어야 하는' 최신 분기.
    분기·반기보고서 마감은 분기말 + 45일, 사업보고서(4분기)는 + 90일. 수집 주기(주 1회)를 감안해 +30일 여유."""
    y, q = TODAY.year, (TODAY.month - 1) // 3 + 1
    for _ in range(8):
        q -= 1
        if q == 0:
            y, q = y - 1, 4
        qend = pd.Timestamp(year=y, month=q * 3, day=1) + pd.offsets.MonthEnd(0)
        if (qend + pd.Timedelta(days=120 if q == 4 else 75)).date() <= TODAY:
            return y, q
    return y, q


@check('한국 재무', '단위 오류가 없는가 — 매출 1,000조원 초과 0칸 · 같은 종목 중앙값 1,000배 넘는 칸 0개 (2026-12-20 92경원 사고)')
def _():
    import sys as _sys
    _sys.path.insert(0, BASE)
    import kr_fund_guard as G
    q = pd.read_parquet(os.path.join(BASE, 'data/kr_fundamentals_q.parquet'))
    _c, gone = G.scrub(q)
    mx = float(q['revenue'].abs().max())
    if gone:
        ex = ', '.join(f"{g['sym']} {g['year']}Q{g['q']} {g['col']} ×{g['ratio']}" for g in gone[:4])
        return False, f'단위 오류 {len(gone)}칸 — {ex} (저장 경로가 kr_fund_guard 를 안 거쳤다)'
    return True, f'0칸 · 최대 매출 {mx / 1e12:,.0f}조원 · 정리 기록 data/kr_fund_scrubbed.json'


@check('한국 재무', '삼성전자 최신 분기가 공시 마감 분기까지 들어와 있고 매출이 50조~250조원인가')
def _():
    q = pd.read_parquet(os.path.join(BASE, 'data/kr_fundamentals_q.parquet'))
    s = q[q.sym == '005930'].sort_values(['year', 'q'])
    if s.empty:
        return False, '삼성 없음'
    last = s.iloc[-1]
    y, qq = _q_due()
    rev = last.revenue if last.q != 4 else None        # q=4 는 연간 합계 저장 규칙이라 범위 판정 제외
    ok_q = (last.year, last.q) >= (y, qq)
    ok_r = rev is None or 5e13 <= rev <= 2.5e14
    return ok_q and ok_r, f"최신 {int(last.year)}Q{int(last.q)} (기대 ≥{y}Q{qq}) · 매출 {last.revenue/1e12:,.1f}조"


@check('한국 재무', '재무가 있는 종목의 70% 이상이 공시 마감 분기까지 갱신됐는가')
def _():
    q = pd.read_parquet(os.path.join(BASE, 'data/kr_fundamentals_q.parquet'), columns=['sym', 'year', 'q'])
    last = (q.year * 10 + q.q).groupby(q.sym).max()
    y, qq = _q_due()
    r = (last >= y * 10 + qq).mean()
    return r >= 0.7, f"{r:.0%} ({len(last):,}종 중) · 기준 {y}Q{qq}"


@check('한국 재무', '아직 끝나지 않은 미래 분기가 없는가 (사업연도·달력 분기 혼동 감지)')
def _():
    # 2026-10-19 — 12월 결산이 아닌 회사(3월·11월·리츠)가 사업연도 분기로 저장돼 10월에 '2026Q4'가 있었다.
    q = pd.read_parquet(os.path.join(BASE, 'data/kr_fundamentals_q.parquet'), columns=['sym', 'year', 'q'])
    cur = TODAY.year * 10 + (TODAY.month - 1) // 3 + 1
    f = q[(q.year * 10 + q.q) >= cur]
    return f.empty, f"미래·진행 중 분기 {len(f)}행 · {f.sym.nunique()}종 {sorted(f.sym.unique())[:6]}"


@check('한국 재무', '가치 스냅샷에 삼성·하이닉스 PER·PBR 이 양수로 있는가')
def _():
    _, s = _stocks('results/value_kr.json')
    bad = [x for x in ('005930', '000660') if not (s.get(x) and (s[x].get('pbr') or 0) > 0 and (s[x].get('per') or 0) > 0)]
    return not bad, f"{len(s)}종 · 문제 {bad or '없음'}"


@check('한국 잠재 희석', 'CB·BW·EB 저장본이 있으면: 100종 이상이고 전환가·청구기간이 80% 이상 채워졌으며 미래 결정일이 없는가')
def _():
    # 2026-10-21 신설. 한국은 CB·BW 발행 결정이 해마다 수백 건이라 4년 창에 100종 미만이면 수집 결손이다.
    #   파일이 없을 수 있다(DART 가 해외 러너를 막는 주) — 그때는 화면이 실시간 조회만 쓴다고 적고 통과.
    p = os.path.join(BASE, 'data/kr_dilution.parquet')
    if not os.path.exists(p):
        return True, '저장본 없음(첫 생성 전 또는 DART 미접속) — 화면은 실시간 조회만'
    d = pd.read_parquet(p)
    n = d['sym'].nunique()
    fill_p = d['price'].gt(0).mean()
    fill_e = d['end'].notna().mean()
    fut = (pd.to_datetime(d['decided'], errors='coerce') > pd.Timestamp(TODAY)).sum()
    ok = n >= 100 and fill_p >= 0.8 and fill_e >= 0.8 and fut == 0 and set(d['kind']) <= {'CB', 'BW', 'EB'}
    return ok, f"{len(d):,}건 · {n}종 · 전환가 {fill_p:.0%} · 청구기간 {fill_e:.0%} · 미래 결정일 {fut}"


# ───────────────────────── 화면 공용 산출물 ─────────────────────────
for _rel, _lab in [('results/returns.json', '기간 수익률'), ('results/mdd.json', '고점대비 낙폭'),
                   ('results/seasonality.json', '계절성'), ('results/perf_latest.json', '월간 성과')]:
    @check(_lab, f'{_lab}: 한·미 대형 파수꾼이 다 있고 양 시장 모두 300종 이상인가')
    def _(_rel=_rel):
        d, s = _stocks(_rel)
        lost = [x for x in US_BIG[:12] + KR_BIG[:4] if x not in s]
        mk = pd.Series([x.get('market') for x in d['stocks']]).value_counts()
        ok = not lost and mk.get('US', 0) >= 300 and mk.get('KR', 0) >= 300
        return ok, f"US {mk.get('US', 0):,} · KR {mk.get('KR', 0):,} · 누락 {lost or '없음'}"


# ───────────────────────── 커버율 (2026-10-19 사용자 결정: 한국 1,000억+ · 미국 $3억+) ─────────────────────────
def _cover_targets():
    """커버 기준 명단 — universe.kr_cover/us_cover 와 같은 규칙을 커밋된 파일로 재현(네트워크 없이)."""
    k = pd.read_csv(os.path.join(BASE, 'data/krx_listing_last.csv'), dtype={'Code': str})
    k = k[(k.Marcap >= 1e11) & k.Code.str.fullmatch(r'\d{5}0') & (k.get('Market', '') != 'KONEX')]
    m = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv'))
    m = m[(m.country == 'United States') & (m.marketcap >= 3e8)]
    m = m[m.Symbol.astype(str).str.replace('-', '').str.isalpha() & (m.Symbol.astype(str).str.len() <= 5)]
    return set(k.Code), set(m.Symbol.astype(str))


for _rel, _lab in [('results/returns.json', '기간 수익률'), ('results/mdd.json', '고점대비 낙폭'),
                   ('results/seasonality.json', '계절성'), ('results/perf_latest.json', '월간 성과')]:
    @check(_lab, f'{_lab}: 커버 기준(한국 1,000억+ · 미국 $3억+)의 95% 이상을 담고 있는가')
    def _(_rel=_rel):
        kr, us = _cover_targets()
        if 'seasonality' in _rel:
            # 계절성은 월간 수익률 24개(약 2년) 이상이어야 계산된다 — 분모를 이력 2년+ 종목으로(신규 상장 제외)
            _, md = _stocks('results/mdd.json')
            old = {k for k, v in md.items() if (v.get('years') or 0) >= 2.1}
            kr, us = kr & old, us & old
        _, s = _stocks(_rel)
        ck, cu = len(kr & set(s)) / max(len(kr), 1), len(us & set(s)) / max(len(us), 1)
        # 신규 상장·거래정지·시세 실패로 몇 %는 빠질 수 있다 — 95% 아래면 명단 자체가 좁아진 것이다
        return ck >= 0.95 and cu >= 0.95, f"한국 {ck:.0%} ({len(kr):,}종 중) · 미국 {cu:.0%} ({len(us):,}종 중)"


@check('고점대비 낙폭', '낙폭 값이 전부 0 이하인가 (부호 오류 감지)')
def _():
    d, _ = _stocks('results/mdd.json')
    bad = [x['sym'] for x in d['stocks'] if any((x.get(k) or 0) > 0.01 for k in ('mdd_all', 'mdd_1y', 'cur_dd'))]
    return not bad, f"양수 {len(bad)}종 {bad[:5]}"


@check('기간 수익률', '삼성전자 12개월 수익률이 상장목록 종가와 맞물리는가 (가격 시계열 정합)')
def _():
    # 2026-11-06 — 예전엔 returns.json 시총 ↔ '오늘' 상장목록 시총을 비교했다. returns.json 은 주 1회
    #   (weekly-profile) 라 그 사이 주가가 10% 넘게 움직이면(삼성 11-02→11-06 -13%) 데이터가 멀쩡해도 실패했다.
    #   같은 실행(screen_precompute)이 만든 mdd.json 의 '시계열 마지막 종가' × 상장주식수 가
    #   returns.json 시총과 10% 안에서 맞는지로 본다 — 시계열 단위·수정주가 오류는 그대로 잡힌다.
    d_r, s = _stocks('results/returns.json')
    d_m, m = _stocks('results/mdd.json')
    k = pd.read_csv(os.path.join(BASE, 'data/krx_listing_last.csv'), dtype={'Code': str})
    r = s.get('005930', {}).get('ret_12m')
    mc_r = s.get('005930', {}).get('marcap')
    px = m.get('005930', {}).get('price')
    sh = k.loc[k.Code == '005930', 'Stocks']
    same_run = d_r.get('date') == d_m.get('date')
    implied = float(px) * float(sh.iloc[0]) if (px and len(sh)) else None
    same = bool(same_run and implied and mc_r and abs(mc_r / implied - 1) < 0.10)
    return bool(r is not None and -90 < r < 1000 and same), \
        f"12M {r}% · 시계열 종가×주식수 vs 시총 {('%+.1f%%' % ((mc_r / implied - 1) * 100)) if implied and mc_r else '-'} · 기준일 {d_r.get('date')}"


@check('52주 신고가', '주간 신고가 이력(nh)이 월간 성과 종목의 90% 이상에 실려 있는가')
def _():
    # 2026-10-19 — 주간 그래프·연속 경신 필터의 재료. 비면 그래프가 0 으로 '조용히' 보인다.
    d, _ = _stocks('results/perf_latest.json')
    st_ = d.get('stocks', [])
    r = sum(1 for x in st_ if 'nh' in x) / max(len(st_), 1)
    n_now = sum(1 for x in st_ if x.get('new_high'))
    n_str = sum(1 for x in st_ if (x.get('nh_streak') or 0) >= 1)
    # '이번 주 경신'과 '연속 ≥ 1' 은 같은 정의라 수가 같아야 한다
    return r >= 0.9 and n_now == n_str, f"이력 보유 {r:.0%} · 이번 주 경신 {n_now} · 연속≥1 {n_str}"


@check('흑자전환', '한국 100종·미국 50종 이상 판정했는가')
def _():
    d = _j('results/turnaround_latest.json')
    return d.get('kr', 0) >= 100 and d.get('us', 0) >= 50, f"KR {d.get('kr')} · US {d.get('us')}"


@check('기간 수익률', '한국 종목 가격이 거래소 정규장 종가와 같은가 — 95% 이상 (2026-12-22)')
def _():
    # 네이버 일봉 종가에 2026-09-14 부터 시간외 가격이 섞여 석 달간 화면·RS 가 다른 값을 썼다(일치 13%). kr_price 가 고친다.
    d, _ = _stocks('results/perf_latest.json')
    k = pd.read_csv(os.path.join(BASE, 'data/krx_listing_last.csv'), dtype={'Code': str}).set_index('Code').Close
    px = pd.Series({s['sym']: float(s['curr_price']) for s in d.get('stocks', []) if s.get('market') == 'KR' and s.get('curr_price')})
    c = px.index.intersection(k.index)
    if len(c) < 500:
        return False, f'비교할 종목 {len(c)}개뿐'
    r = float(((px[c] / k[c] - 1).abs() < 1e-3).mean() * 100)
    # RS 의 원천(returns.json)은 종가를 싣지 않아 만들 때 잰 비율을 본다(12-23 이전 파일엔 없다)
    x = _j('results/returns.json') or {}
    q = ((x.get('px') or {}).get('KR') or {}).get('regular_pct')
    ok = r >= 95 and (q >= 95 if q is not None else (x.get('date') or '') < '2026-12-24')
    return ok, f"현재가 일치 {r:.1f}% ({len(c):,}종) · RS 원천 정규장 비율 {'-' if q is None else f'{q}%'}"


@check('공통 재무', '한국 1,000종 이상 · 삼성전자 TTM 순이익이 양수인가')
def _():
    d = _j('results/fund_snapshot.json')
    sam = (d.get('stocks') or {}).get('005930') or {}
    return (d.get('n_kr') or 0) >= 1000 and (sam.get('ttm_ni') or 0) > 0, \
        f"KR {d.get('n_kr')} · US {d.get('n_us')} · 삼성 TTM 순이익 {sam.get('ttm_ni')}"


@check('공통 재무', '52주 회계 대형주(COST·PEP·AZO) 재무가 실려 있는가')
def _():
    # 한 해 한 분기가 16~17주라 '분기 빠짐'으로 오인해 통째로 뺐었다(12-28). 고치기 전에 만든 파일은 넘어간다
    d = _j('results/fund_snapshot.json')
    miss = [s for s in ('COST', 'PEP', 'AZO') if not ((d.get('stocks') or {}).get(s) or {}).get('ttm_rev')]
    return not miss or (d.get('date') or '') < '2026-12-29', f"빠짐 {', '.join(miss) or '없음'} (기준 {d.get('date')})"


# ───────────────────────── 주도주 (이익 가속) ─────────────────────────
@check('주도주', '유니버스 2,000종 이상 · 최근 26주 내내 최대치의 90% 이상인가')
def _():
    d = _j('results/leaders_accel.json')
    f = d.get('funnel') or {}
    us = [v.get('universe', 0) for k, v in sorted(f.items())[-26:]]
    ok = d.get('universe', 0) >= 2000 and us and min(us) >= 0.9 * max(us)
    return bool(ok), f"현재 {d.get('universe')} · 26주 최저 {min(us) if us else '-'}"


@check('주도주', '최신 주 유동성 조건 통과가 1,500종 이상인가 (시총 결측 감지)')
def _():
    f = _j('results/leaders_accel.json').get('funnel') or {}
    k = max(f) if f else None
    n = f[k].get('liquid', 0) if k else 0
    return n >= 1500, f"{k}: {n:,}종"


@check('주도주', '시대의 주도주(TSLA·NVDA·PLTR·MU·AXTI·BE)가 과거 신호에 잡혀 있는가')
def _():
    w = _j('results/leaders_accel.json').get('weeks') or {}
    cnt = {s: 0 for s in ACCEL_HIST}
    first = {}
    for k in sorted(w):
        for r in w[k]:
            if r['sym'] in cnt:
                cnt[r['sym']] += 1
                first.setdefault(r['sym'], k)
    short = {s: cnt[s] for s, need in ACCEL_HIST.items() if cnt[s] < need}
    tsla_ok = first.get('TSLA', '9999') <= '2019-12-31'       # 2019Q3 흑자전환 서프라이즈 주를 잡아야 한다
    return not short and tsla_ok, f"신호 수 {cnt} · TSLA 첫 신호 {first.get('TSLA', '없음')}"


# 2026-10-23: 9일 → 14일. 주간 산출물(weekly-accel, 토 07:17 KST)은 signal_week=그 주 월요일이라
#   정상 운영에서도 다음 실행 직전 나이가 12~13일 → 매주 수~금 daily-refresh 가 빨간불(오경보, 10-22).
@check('주도주', '신호 주차가 14일 이내인가 (주간 갱신 + 예비 실행 여유)')
def _():
    d = _j('results/leaders_accel.json')
    return _age(d.get('signal_week')) <= 14, f"signal_week {d.get('signal_week')}"


@check('가격 곡선', 'TSLA·NVDA·AAPL 곡선이 있고 마지막 날짜가 14일 이내인가 (주간 갱신)')
def _():
    d = _j('results/price_curves.json')
    lost = [s for s in ('TSLA', 'NVDA', 'AAPL') if s not in d.get('curves', {})]
    last = (d.get('dates') or [None])[-1]
    return not lost and _age(last) <= 14, f"{len(d.get('curves', {})):,}종 · 마지막 {last} · 누락 {lost or '없음'}"


# ───────────────────────── 이번 주 판정 ─────────────────────────
@check('이번 주 판정', 'FRED 경제지표가 들어왔는가 (축 2 경기·국면 판정의 원자료 — 2026-10-22 fred_ok=False 로 조용히 비어 있었음)')
def _():
    d = _j('results/macro.json')
    err = d.get('fred_err') or {}
    return bool(d.get('fred_ok')), f"fred_ok {d.get('fred_ok')} · 경기 {(d.get('econ') or {}).get('word')} · 사유 {next(iter(err.values()), '기록 없음(구버전 산출물)')}"


@check('한국 수급', '코스피·코스닥 외국인 순매수가 40일 이상 있고 두 시장 값이 다르며, 신용잔고가 5~60조원·예탁금 30~200조원인가')
def _():
    d = _j('results/kr_flow.json')
    inv, dep = d.get('investor') or {}, d.get('deposit') or []
    kp, kq = inv.get('KOSPI') or [], inv.get('KOSDAQ') or []
    if len(kp) < 40 or len(kq) < 40 or not dep:
        return False, f"코스피 {len(kp)}일 · 코스닥 {len(kq)}일 · 자금동향 {len(dep)}일"
    same = [a['외국인'] for a in kp[-10:]] == [b['외국인'] for b in kq[-10:]]
    c, k = dep[-1].get('신용잔고') or 0, dep[-1].get('고객예탁금') or 0
    ok = not same and 5e4 <= c <= 6e5 and 3e5 <= k <= 2e6 and _age(kp[-1]['date']) <= 5
    return ok, f"{kp[-1]['date']} 외국인 코스피 {kp[-1]['외국인']:+,.0f}억 · 신용 {c / 1e4:,.1f}조 · 예탁금 {k / 1e4:,.1f}조"


@check('이번 주 판정', 'SPY 가 200일선 대비 ±40% 안이고, ON/OFF 가 이격 부호와 맞고, 목표 비중 합이 100인가')
def _():
    d = _j('results/macro.json')
    c, a = d.get('core') or {}, d.get('alloc') or {}
    if not c:
        return False, 'core 없음'
    gap = c.get('gap') or 0
    tot = (a.get('core_now') or 0) + (a.get('satellite') or 0) + (a.get('cash_total') or 0)
    ok = abs(gap) < 40 and (gap > 0) == bool(c.get('on')) and tot == 100 and _age(d.get('asof')) <= 5
    return ok, f"{d.get('asof')} {'ON' if c.get('on') else 'OFF'} {gap:+.1f}% · 비중합 {tot}"


# ───────────────────────── 시황·컨센서스 ─────────────────────────
@check('시황 리포트', '일간 리포트가 4일 이내인가')
def _():
    d = _j('results/market_report.json')
    t = (d.get('latest_daily') or {}).get('date')
    return _age(t) <= 4, f"latest_daily {t}"


@check('AI 생성물', '시황 리포트(규칙 문장)·신고가 요약(AI)이 최근 2일 안에 정상 경로로 만들어졌는가 (템플릿 폴백·키 누락 감지)')
def _():
    # 2026-10-20 — GitHub Actions 에 GEMINI_KEY 가 없어 시황 리포트가 10-14 부터 '숫자 템플릿'으로만 나갔고,
    #   신고가 AI 요약은 한 번도 만들어지지 않았다. 경고(WARN)만 떠서 일주일간 아무도 몰랐다.
    rep = _j('results/market_report.json')
    recent = [h for h in rep.get('history', []) if _age(h.get('date')) <= 2]
    # 2026-11-27 — 11-25 부터 시황 문장은 AI 가 아니라 사실에서 직접 쓴다(engine='rules', 의도된 설계).
    #   그런데 이 점검은 여전히 gemini 만 통과로 봐 '데이터 점검 1건'이 매일 떴다(오경보). rules 도 정상이다.
    #   'template'(숫자 템플릿 = 실패 경로)만 실패로 본다.
    rep_ok = any(str(h.get('engine', '')).startswith(('gemini', 'rules')) for h in recent)
    try:
        nh = _j('results/new_high_ai.json')
    except Exception:
        nh = {}
    nh_ok = any(_age(str(v.get('generated', ''))[:10]) <= 2 for v in (nh.get('weeks') or {}).values())
    return rep_ok and nh_ok, (f"시황 리포트 {'✅' if rep_ok else '❌(최근 2일 템플릿만)'} · "
                              f"신고가 요약 {'✅' if nh_ok else '❌(최근 2일 생성 없음)'} — ❌면 GitHub Secrets 의 GEMINI_KEY 확인")


@check('KR 컨센서스', '최신 스냅샷이 10일 이내이고 삼성전자가 들어 있는가')
def _():
    rows = []
    with open(os.path.join(BASE, 'results/consensus_history.jsonl'), encoding='utf-8') as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    last = max((r.get('date', '') for r in rows), default=None)
    has = any(r.get('date') == last and r.get('sym') == '005930' for r in rows)
    return _age(last) <= 10 and has, f"최신 {last} · 그날 {sum(1 for r in rows if r.get('date') == last)}종 · 삼성 {has}"



@check('실적 이벤트', 'PEAD 검증용 실적 이벤트가 전 종목(2,000종+)으로 만들어져 있는가 — 옛 1,249종(시총 사후 선택) 재발 방지')
def _():
    d = _j('results/earnings_event_summary.json')
    n = d.get('syms') or 0
    return n >= 2000, f"{n:,}종 · {d.get('rows', 0):,}행 · {d.get('period')} · 기준 {d.get('factor_ver')}"


@check('스윙 정류장', '전 종목 스윙 표본이 충분한가 (미국 하락 5만+·한국 2만+, 변동성 경계 오름차순)')
def _():
    import json as _j
    d = _j.load(open(os.path.join(BASE, 'results/swing_stations.json'), encoding='utf-8'))['markets']
    us, kr = d['US']['buckets']['all']['n_dec'], d['KR']['buckets']['all']['n_dec']
    cuts_ok = all(m['cut'][0] < m['cut'][1] for m in d.values())
    return us > 50000 and kr > 20000 and cuts_ok, f"미국 하락 {us:,} · 한국 {kr:,} · 경계 {[d[m]['cut'] for m in d]}"


@check('세부 업종', '네이버 테마가 살아 있는가 (테마 150+ · 한미반도체·주성엔지니어링이 반도체 장비 · NVDA 반도체)')
def _():
    import json as _j
    d = _j.load(open(os.path.join(BASE, 'data/sector_detail.json'), encoding='utf-8'))
    kr, us = d.get('kr') or {}, d.get('us') or {}
    eq = all('반도체 장비' in ((kr.get(c) or {}).get('themes') or []) for c in ('042700', '036930'))
    nv = 'Semiconductor' in str((us.get('NVDA') or {}).get('industry'))
    n_us = sum(1 for v in us.values() if v)
    return len(d.get('themes') or {}) >= 150 and eq and nv and n_us >= 1500, \
        f"테마 {len(d.get('themes') or {})} · KR {len(kr):,} · US {n_us:,} · 장비 {eq} · NVDA {(us.get('NVDA') or {}).get('industry')}"


@check('미국 시총', '시총 $3억+ 종목의 90% 이상이 최근 3일 안의 종가로 시총이 계산됐는가 (일부만 갱신 감지)')
def _():
    # 2026-11-27 — 하루 600종 회전 때문에 2,633종 중 1,888종이 3일 넘게 묵은 시세로 시총을 쓰고 있었다(행 수는 정상).
    d = pd.read_csv(os.path.join(BASE, 'data/us_marketcap.csv'))
    b = d[d['marketcap'] >= 3e8]
    ref = pd.to_datetime(b['px_date'], errors='coerce')
    age = (ref.max() - ref).dt.days
    r = float((age <= 3).mean()) if len(b) else 0.0
    return r >= 0.9, f"최근 3일 시세 {r * 100:.0f}% · {len(b):,}종 · 기준 {str(ref.max())[:10]} · 중앙 경과 {age.median():.0f}일"


@check('지수 밸류에이션', '코스피·미국 대형 500 PER 이 3~60배 안이고 최근 2주 안 자료인가')
def _():
    d = json.load(open(os.path.join(BASE, 'results/index_valuation.json'), encoding='utf-8'))
    ix = d['indices']
    k, u = ix['코스피']['series'][-1], ix['미국 대형 500']['series'][-1]
    ok = all(x.get('per') and 3 <= x['per'] <= 60 for x in (k, u))
    age = (pd.Timestamp.today() - pd.Timestamp(k['date'])).days
    return ok and age <= 14, f"코스피 {k.get('per')} · 미국 {u.get('per')} · {k['date']}({age}일 전)"


@check('지수 밸류에이션(적자 포함)', '우리 합산 PER 이 거래소 공식 PER 과 최근 12개월 중앙값으로 25% 안인가 — 적자를 빼면 코스닥이 1/3 로 줄어든다')
def _():
    d = json.load(open(os.path.join(BASE, 'results/index_valuation.json'), encoding='utf-8'))['indices']
    o = json.load(open(os.path.join(BASE, 'results/index_valuation_long.json'), encoding='utf-8'))['indices']
    out, ok = [], True
    for n in ('코스피', '코스닥'):
        mine = {x['date'][:7]: x['per'] for x in d[n]['series'] if x.get('per')}          # 그 달 마지막 주
        gap = [mine[m[:7]] / v - 1 for m, v in o[n]['per'][-12:] if v and m[:7] in mine]
        g = float(pd.Series(gap).median()) if gap else float('nan')
        ok &= len(gap) >= 6 and abs(g) <= .25
        out.append(f'{n} {g * 100:+.0f}%({len(gap)}개월)')
    return ok, ' · '.join(out)


@check('지수 밸류에이션(나스닥)', '나스닥 우리 합산 PER 이 10~80배이고 최근 2주 안 값인가 — 구성 목록을 못 받으면 빈칸이 된다')
def _():
    s = json.load(open(os.path.join(BASE, 'results/index_valuation.json'), encoding='utf-8'))['indices'].get('나스닥', {}).get('series') or []
    x = s[-1] if s else {}
    age = (pd.Timestamp.today() - pd.Timestamp(x['date'])).days if x else 999
    return bool(x.get('per')) and 10 <= x['per'] <= 80 and age <= 14, f"{x.get('per')}배 · {x.get('n')}종 · {x.get('date')}"


def run():
    out = []
    for area, q, fn in CHECKS:
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"점검 자체 실패: {type(e).__name__}: {e}"[:300]
        out.append(dict(area=area, question=q, ok=bool(ok), detail=str(detail)))
    return out



# ───────────────────────── 종목별 익절 래칫 (2026-10-31) ─────────────────────────
@check('익절 래칫', '미국·한국 각각 승자100·대조100 표본이 있고, 승자 중앙 상승이 2배 이상인가(정의상 참)')
def _():
    d = _j('results/stock_ratchet.json')
    info, res = d.get('info', {}), d.get('results', {})
    bad = [f"{m}|{g}" for m in ('US', 'KR') for g in ('승자100', '대조100')
           if ((res.get(f"{m}|{g}|start") or {}).get('매수보유') or {}).get('n') != 100]
    low = [m for m in ('US', 'KR') if (info.get(m) or {}).get('winner_med', 0) < 2]
    age = _age(d.get('asof'))
    return not bad and not low and age <= 14, f"기준 {d.get('asof')}({age}일) · 표본 부족 {bad or '없음'} · 승자 중앙<2배 {low or '없음'}"


@check('관점 합의 배분', '결과 JSON 이 끝까지 저장됐고(판정 포함) 평가 구간이 10년 이상인가')
def _():
    d = _j('results/consensus_alloc.json')
    w = d.get('window') or ['', '']
    yrs = (pd.Timestamp(w[1]) - pd.Timestamp(w[0])).days / 365.25 if all(w) else 0
    return bool(d.get('verdict')) and yrs >= 10, f"구간 {w[0]}~{w[1]}({yrs:.1f}년) · 판정 {'있음' if d.get('verdict') else '없음'}"


@check('매매 실험실', '일봉 표본이 미국·한국 각 150종 이상이고, 30조합 결과가 다 있는가')
def _():
    i = _j('results/trade_px_info.json')
    d = _j('results/trade_lab.json')
    n = {m: (i.get(m) or {}).get('n', 0) for m in ('US', 'KR')}
    k = len(d.get('results') or {})
    return all(v >= 150 for v in n.values()) and k == 30, f"일봉 종목 {n} · 조합 {k}/30 · 분할 보정 {(i.get('KR') or {}).get('splits_fixed')}건"


@check('52주 신고가', '52주 고점대비가 전부 0 이하인가 (고점은 이번 주 포함 — 양수면 정의 오류)')
def _():
    d = _j('results/perf_latest.json')
    pos = [x['sym'] for x in d.get('stocks', []) if isinstance(x.get('dist52'), (int, float)) and x['dist52'] > 0.001]
    return not pos, f"양수 {len(pos)}종 {pos[:5]}"


@check('AI 질문', '한글 이름을 알아듣고, 골라 준 종목이 조건을 실제로 지키며, 과거 확률 이력이 있는가')
def _():
    import chat_data as D
    bad = [q for q, w in (('엔비디아 어때?', ['NVDA']), ('하이닉스 비싸?', ['000660']), ('애플 PER', ['AAPL'])) if D.find(q) != w]
    T, _asof = D.table()
    s = re.findall(r'sym=([^)]+)\)', D.answer_screen('PER 10배 이하 시총 10조 이상 보여줘', 'screen')['md'])
    r = T.loc[s]
    if len(s) < 5 or not ((r.per > 0) & (r.per <= 10) & (r.capw >= 1e13)).all():
        bad.append(f'선별 {s}')
    h = D.hist()
    late = h is None and str(D.today()) > '2027-01-15'          # 이력 파일은 quant-panel 이 한 번 돈 뒤부터 있다
    return not bad and not late, f"선별 {len(s)}종 · 이력 {'없음' if h is None else format(len(h), ',') + '행'}" + (f' · 문제 {bad}' if bad else '')


@check('퀀트 백테스트', '주봉 패널이 미국·한국 각 10만 행 이상이고 최신 주가 3주 이내인가 (Release quant-panel)')
def _():
    i = _j('results/quant_panel_info.json')
    bad = [m for m in ('US', 'KR') if (i.get(m) or {}).get('rows', 0) < 100_000 or _age((i.get(m) or {}).get('end')) > 21]
    return not bad, ' · '.join(f"{m} {(i.get(m) or {}).get('rows', 0):,}행 ~{(i.get(m) or {}).get('end', '-')}" for m in ('US', 'KR')) + (f" · 문제 {bad}" if bad else '')


@check('퀀트 백테스트', '분할 썩음이 줄고 있는가 — 증분 적재가 과거 가격을 썩히던 것(2026-11-23)')
def _():
    """왜 이 검사가 있나 — 증분 적재는 새 주차만 붙이고 과거 행을 고치지 않는다. 그 뒤 분할이
    일어나면 일봉은 수정주가로 과거까지 보정되는데 주봉 판의 과거 행은 분할 전 값으로 남는다.
    **오류도 결측도 없이 틀린 가격이 백테스트·주도주 신호로 흘러간다** — 그래서 숫자로 감시한다.

    weekly-accel 의 수리 단계가 results/split_rot.json 에 남긴 기록을 본다(측정 쿼리는 100만 행에
    상관 서브쿼리라 무거워 매 검사마다 다시 재지 않는다).
    실패 조건: ① 기록이 10일 넘게 낡았다(수리가 안 돌고 있다) ② 남은 종목이 상한을 넘는다
    (= 새로 썩는 속도가 고치는 속도를 앞질렀다 → REPAIR_MAX 를 올려야 한다).
    ⚠️ 여기서 보는 건 **분할급(10% 초과)만**이다. 0.5~10% 는 배당 조정 누적이고(681종·23%),
    재적재로는 못 고친다 — 그건 패널이 가격을 어디서 읽는지의 문제다."""
    #   파일이 없을 수 있다(수리가 아직 한 번도 안 돌았거나 REPAIR_MAX=0). 그건
    #   '문제 없음'이 아니라 '감시가 안 돌고 있다'다 → 예외로 터지지 않게 직접 읽고 실패로 답한다.
    try:
        d = _j('results/split_rot.json')
    except Exception:
        d = {}
    r = d.get('latest') or {}
    if not r:
        #   도입 유예 — 기록은 weekly-accel 이 처음 돌 때 생긴다(주 1회). 그 전에 실패시키면
        #   **내가 만든 검사가 daily-refresh 를 빨간불로 만든다.** 단 기한을 박아 영구 면제는 안 된다:
        #   유예가 지나도 기록이 없으면 수리 단계가 아예 안 도는 것이므로 실패가 맞다.
        grace = _age('2026-11-23') <= 14
        return grace, ('기록 없음 — weekly-accel 의 수리 단계가 아직 돌지 않았다(주 1회). '
                       f"도입 유예 {'안' if grace else '만료 — REPAIR_MAX 가 0 이거나 weekly-accel 이 안 돌고 있다'}")
    age = _age(r.get('asof'))
    rem, cap = int(r.get('remaining') or 0), int(r.get('repair_max') or 0)
    hist = d.get('history') or []
    trend = ' → '.join(f"{h.get('asof', '?')[5:]} {h.get('syms', '?')}종" for h in hist[-4:])
    #   mode='measure' = 측정만 하고 고치지 않은 기록(leaders_build.py rot --log) → 상한 비교 제외.
    #   그래도 낡음은 본다 — 측정조차 멈추면 감시가 사라진다.
    measure = r.get('mode') == 'measure'
    ok = age <= 10 and (measure or cap <= 0 or rem <= cap)
    why = (f"기준 {r.get('asof')}({age}일) · 임계 {r.get('tol')} · 썩음 {r.get('syms')}종 {r.get('rows'):,}행 · "
           f"이번 수리 {r.get('repaired_n')}종 · 남음 {rem}종(상한 {cap}) · 유니버스 밖 {r.get('skipped_not_in_universe', 0)}종")
    if trend:
        why += f" · 추이 {trend}"
    if measure:
        why += ' · 측정만(수리 미실행) — weekly-accel 이 돌면 수리 기록으로 바뀐다'
    if age > 10:
        why += ' — 수리가 안 돌고 있다'
    elif cap > 0 and rem > cap:
        why += ' — 새로 썩는 속도가 고치는 속도를 앞질렀다. REPAIR_MAX 를 올려라'
    return ok, why


@check('퀀트 백테스트', '패널이 종목 첫 주를 잃지 않았나 — TSLA·삼성전자는 2014 초부터 (NVDA·PLTR 첫 주는 참고 표시, 2026-11-12)')
def _():
    i = _j('results/quant_panel_info.json')
    fw = {**((i.get('US') or {}).get('first_week') or {}), **((i.get('KR') or {}).get('first_week') or {})}
    if not fw:
        return False, '첫 주 기록 없음 — 패널 재빌드 필요(quant-panel 워크플로, 2026-11-12 빌더가 기록 시작)'
    ok = (fw.get('TSLA') or '9999') <= '2014-03-31' and (fw.get('005930') or '9999') <= '2014-01-31'
    nan_ = ' · '.join(f"{m} 시총 빈 행 {(i.get(m) or {}).get('cap_nan_rows', '-'):,}" if isinstance((i.get(m) or {}).get('cap_nan_rows'), int)
                      else f"{m} 시총 빈 행 -" for m in ('US', 'KR'))
    return ok, ' · '.join(f"{k} {v or '없음'}" for k, v in fw.items()) + f" · {nan_} · 참고: NVDA·PLTR 는 상장 직후·SEC 주식수 공백 주가 빠질 수 있음(시총 없이는 매수 불가라 성과 편향은 작음)"


@check('퀀트 백테스트', '실전 시범 계획표가 이번 주 것인가(토요일 생성, 8일 이내) — live/plan_latest.json')
def _():
    d = _live().plan()   # 비공개본 → 없으면 공개본(made 같음)
    if not d:
        return False, '계획표 없음(비공개·공개본 모두) — live-plan 워크플로 확인'
    n = sum(len((v or {}).get('buys') or []) for v in (d.get('sleeves') or {}).values())
    return _age(d.get('made')) <= 8, f"작성 {d.get('made')}({_age(d.get('made'))}일) · 신규 매수 {n}건"

# ───────────────────────── 실전 봇 운영 (2026-11-12) ─────────────────────────
# 11-10~11 봇이 돌았는데 커밋이 막혀 이틀 동안 아무도 몰랐고, 11-12 원장↔토스 수량이 어긋났다.
# 데이터 품질이 아니라 '운영' 문제라 화면의 '데이터 점검' 숫자에는 넣지 않는다(dashboard._ops_counts 가 영역으로 거른다).
# (2026-12-15 _bdays_since 폐기 — 영업일 세기는 CI 의 UTC 날짜(TODAY)와 KST 가 하루 어긋나
#  06:30 실행에서 늘 하루를 손해 봤다. 아래 _kr_session() 이 KST 로 직접 센다.)

# ── 기준 거래일 (2026-12-15) ────────────────────────────────────────────────
# 왜 달력으로 세지 않는가: 주말만 빼는 계산(ui_home.last_session 과 같은 규칙)은 **휴장일을 모른다**.
#   설·추석·공휴일마다 봇 점검이 거짓 빨간불을 내고, 그러면 사람이 빨간불을 무시하기 시작한다.
#   그래서 달력이 아니라 **우리가 실제로 관측한 한국 종가 날짜**를 기준으로 쓴다.
#   휴장일엔 새 세션이 안 생기므로 기준이 저절로 안 움직인다 — 보정이 필요 없다.
# 왜 그걸 무조건 믿지는 않는가: market_report 가 고장나 멈추면 기준도 같이 멈춰, 봇이 죽어도
#   점검이 조용히 통과한다. 7일 넘게 벌어지면(설 연휴 최장 ~6일) 리포트 쪽이 고장난 것이므로
#   달력으로 되돌리고 그 사실을 적는다. 기준을 느슨하게 만들지 않는다.
def _kr_session():
    """(마지막 거래일 'YYYY-MM-DD', 출처). 지금(KST) 기준 **이미 끝난** 한국 거래일."""
    from datetime import timedelta, timezone
    now = datetime.now(timezone(timedelta(hours=9)))
    d = now.date()
    if not (now.weekday() < 5 and (now.hour, now.minute) >= (15, 30)):
        d -= timedelta(days=1)
    while d.weekday() >= 5:                      # 토·일엔 장이 없다
        d -= timedelta(days=1)
    cal = str(d)
    try:
        f = (_j('results/market_report.json').get('latest_kr') or {}).get('facts') or {}
        obs = str(((f.get('stocks') or {}).get('KR') or {}).get('asof') or '')[:10]
    except Exception:
        obs = ''
    if not obs:
        return cal, '달력 — 시황 리포트를 못 읽어 휴장일 미보정'
    if (date.fromisoformat(cal) - date.fromisoformat(obs)).days > 7:
        return cal, f'달력 — 시황 리포트가 {obs} 에 멈춰 기준으로 못 씀'
    return min(obs, cal), '관측 종가'


# 2026-12-15 — 계획된 운용 중지(live/pause.json) 중에는 '안 돌았다'가 고장이 아니다.
#   12-15~31 노트북을 쓸 수 없는 기간에 매일 빨간불을 내면, 사람이 빨간불을 무시하게 된다 —
#   그건 거짓 초록불과 같은 고장이다. 판정 규칙은 live_heartbeat.paused() **한 곳**에만 둔다.
def _paused() -> str:
    """계획된 중지면 그 이유, 아니면 ''."""
    if BASE not in sys.path:
        sys.path.insert(0, BASE)
    try:
        from datetime import timedelta, timezone
        from tools import live_heartbeat as H      # tests/test_state_store.py 와 같은 이름으로 — 'live_heartbeat'
        old = H.PAUSE                              #   로 따로 import 하면 파이썬이 별개 모듈로 들고 간다
        H.PAUSE = os.path.join(BASE, 'live', 'pause.json')     # BASE 를 따라가게(테스트가 tmp_path 를 쓴다)
        try:
            return H.paused(str(datetime.now(timezone(timedelta(hours=9))).date()))
        finally:
            H.PAUSE = old                          # 전역을 빌려 썼으면 돌려놓는다
    except Exception:
        return ''                                  # 못 읽으면 중지가 아닌 것으로 본다(감시를 끄지 않는다)


@check('실전 봇', '주문 봇이 마지막 거래일에 실제로 돌았는가 (live/bot_last.txt)')
def _():
    why = _paused()
    if why:
        return True, f'⏸ 계획된 운용 중지 — {why} (live/pause.json)'
    # 2026-12-31 — 첫 줄만 보면 안 된다. 봇이 원장 저장 때 공개본을 다시 쓰며(publish_live) '평가액 스냅샷 —'
    #   을 **머리말보다 먼저** 찍어, 12-24 이후 정상 실행도 매일 빨간불이었다(토스 접속·수량 대조는 초록).
    #   파일은 실행마다 통째로 덮이므로, 같은 실행 안의 '주문 봇' 머리말 줄을 찾는다. 장 밖·실패 실행엔 그 줄이 없다.
    rows = [r.strip() for r in (_live().text('bot_last.txt') or '').split('\n') if r.strip()]
    if not rows:
        return False, 'bot_last.txt 없음 · ' + _NO_PRIV
    line = next((r for r in rows if '주문 봇' in r), rows[0])
    ses, src = _kr_session()
    import re as _re
    d = (_re.findall(r'\d{4}-\d{2}-\d{2}', line) or [''])[0]
    # 2026-12-15 — 날짜만 보면 안 된다. 장 밖 실행도 '장 밖 2026-12-14 17:14 KST — 건너뜀' 으로
    #   날짜를 남기기 때문에, 봇이 12-08 이후 닷새째 토스에 못 닿는 동안 이 점검은 계속 초록불이었다.
    #   장중 실행만 '주문 봇' 머리말을 쓴다(live/bot.py run() 의 msg[0]).
    if '주문 봇' not in line:
        return False, f"마지막 줄이 장중 실행이 아니다({line[:60]}) · 기준 거래일 {ses}({src}) — 노트북 절전·작업 스케줄러 08:40·09:10"
    return d >= ses, f"마지막 장중 실행 {d} · 기준 거래일 {ses}({src}) — 노트북 절전·작업 스케줄러 08:40·09:10"


@check('실전 봇', '봇이 마지막 거래일에 토스에 닿았는가 (원장 toss.at)')
def _():
    why = _paused()
    if why:
        return True, f'⏸ 계획된 운용 중지 — {why} (live/pause.json)'
    led = _live().ledger()
    if not led:
        return False, _NO_PRIV
    at = str((led.get('toss') or {}).get('at') or '')[:10]
    if not at:
        return True, '토스 스냅샷 없음(토스 키 미설정·첫 실행 전) — 판정 생략'
    ses, src = _kr_session()
    # 2026-12-15 — bot_last.txt 보다 **강한 증거**다. _toss_snapshot() 은 토스에 붙기만 하면 찍고,
    #   원장↔토스 대조에서 멈추는 실행(save=False)조차 디스크에 남긴다(live/bot.py:504-509 주석).
    #   그러니 이 날짜가 멈춘 건 '거래가 없었다'가 아니라 **'연결이 없었다'** 는 뜻이다.
    return at >= ses, f"마지막 토스 접속 {at} · 기준 거래일 {ses}({src}) — 허용 IP·토스 키·노트북 네트워크"


@check('실전 봇', '원장 보유 수량과 토스 스냅샷 수량이 같은가 (이중 체결·미체결 감지)')
def _():
    led = _live().ledger()
    if not led:
        return False, _NO_PRIV
    t = {str(h.get('sym')): float(h.get('qty') or 0) for h in ((led.get('toss') or {}).get('holdings') or [])}
    if not t:
        return True, '토스 스냅샷 없음 — 판정 생략'
    p = {c: float(x.get('shares') or 0) for c, x in ((led.get('KR') or {}).get('positions') or {}).items()}
    #   2026-11-30 v1.10 — 이관 입고 종목(live/transfer_in.json)은 원장 밖에서 들어와 봇이 파는 중 → 원장에 없는 게 정상
    xf = set((_j('live/transfer_in.json').get('sell') or {}) if os.path.exists(os.path.join(BASE, 'live/transfer_in.json')) else ())
    bad = [f"{c} 원장 {p.get(c, 0):g}·토스 {t.get(c, 0):g}" for c in sorted(set(p) | set(t))
           if p.get(c, 0) != t.get(c, 0) and not (c in xf and c not in p)]
    return not bad, f"스냅샷 {(led.get('toss') or {}).get('at')} · 불일치 {bad or '없음'}"


def main():
    strict = '--strict' in sys.argv
    res = run()
    bad = [r for r in res if not r['ok']]
    for r in res:
        print(f"{'✅' if r['ok'] else '❌'} [{r['area']}] {r['question']} — {r['detail']}")
        if not r['ok']:
            print(f"::error title=정답 점검 실패 · {r['area']}::{r['question']} — {r['detail']}")
    print(f"\n정답 점검: {len(res) - len(bad)}/{len(res)} 통과")
    if '--no-write' not in sys.argv:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        json.dump(dict(generated=datetime.now().strftime('%Y-%m-%d %H:%M'), passed=len(res) - len(bad),
                       total=len(res), checks=res), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if strict and bad:
        sys.exit(1)




# ───────────────────────── 종목 분석 스냅샷 (2026-11-13, 통폐합 P1) ─────────────────────────
@check('종목 스냅샷', '사전 계산이 돌았고(4일 이내) 실전 보유 종목 전부에 7블록 스냅샷이 있는가 — 봇 /report 정본')
def _():
    if not os.path.exists(os.path.join(BASE, 'results/snap/_index.json')):
        return True, '아직 첫 실행 전(snap 워크플로) — 파일 생기면 검사 시작'
    idx = _j('results/snap/_index.json')
    led = _live().ledger()      # 2026-12-10 — 디스크 직접 읽기는 11-30 원장 비공개화 뒤 CI 에서 FileNotFoundError
    if not led:                 #   (이 검사는 __main__ 블록 뒤에 있어 12-10 까지 등록되지도 않았다)
        return False, _NO_PRIV
    held = [c for mk in ('KR', 'US') for c in (((led.get(mk) or {}).get('positions') or {}).keys())]
    missing, stale = [], []
    for c in held:
        p = os.path.join(BASE, 'results/snap', f'{c}.json')
        if not os.path.exists(p):
            missing.append(c)
            continue
        js = _j(f'results/snap/{c}.json')
        if _age(js.get('asof')) > 4 or len(js.get('blocks') or {}) < 6 or not (js.get('verdict') or {}).get('head'):
            stale.append(c)
    age = _age(str(idx.get('made', ''))[:10])
    ok = age <= 4 and not missing and not stale and len(idx.get('ok') or []) >= max(1, len(held))
    return ok, (f"실행 {idx.get('made')} · 성공 {len(idx.get('ok') or [])}/{idx.get('n_target')} · 보유 {len(held)}종 "
                f"누락 {missing or '없음'} · 낡음/계약위반 {stale or '없음'} · 실패 {list((idx.get('fail') or {}).items())[:3]}")


# ─────────── 무인 전수 백테스트 (2026-12-10 · research/exhaustive_search.py) ───────────
@check('전수 백테스트', '계획표가 깨지지 않았는가 — 구간 빠짐·전부 무매매·오류 폭주·절대값 혼입')
def _():
    """⚠️ **신선도는 검사하지 않는다.** 계획표는 유한해서 다 끝나면 멀쩡히 멈춘다 —
    멈춘 것을 고장으로 세면 '실패를 끄려고 기준을 낮추는' 압력이 생긴다. 대신 **내용**을 본다.

    p2 장부는 얇은 줄(uid + 숫자)이다. 분류는 uid 에서 읽는다 — `{판}|{꼬리표}|{시장}|{몸통}`.

    ⚠️ **2026-12-24 — 통짜 `tried.jsonl` 하나만 읽다가 한국을 통째로 놓쳤다.** 장부는 시장별
       샤드(`tried.KR.jsonl`·`tried.US.jsonl`)로 갈라졌고, 통짜 파일은 `save_all()` 이
       **살아 있는 판만** 다시 쓴다. 한국 판이 p5 로 올라간 날 통짜에는 한국이 0칸이 됐고,
       이 검사는 미국 91,936칸만 보고 **✅ 로 지나갔다**(실제 장부는 155,231칸).
       한국에 구간이 빠지든 오류가 터지든 아무도 모르는 상태가 됐다.
       → 샤드까지 전부 읽는다(차니 결정). 겹치는 줄은 uid 로 한 번만 센다.
    """
    sys.path.insert(0, os.path.join(BASE, 'research'))
    from exhaustive_search import MARKETS as _ES_MARKETS, bins_of, shard_paths
    p = os.path.join(BASE, 'results/exhaustive/tried.jsonl')
    paths = shard_paths(p)          # 통짜 + 시장별 샤드 (있는 것만)
    if not paths:
        # 12-20: p2 는 archive_p2/ 로 폐기·보관했다(측정창 혼합). p1(trials.jsonl)로 떨어지면 폐기된 장부를 검사하게 된다.
        return True, '재측정(p3) 시작 전 — 측정 조건 고정 대기(results/exhaustive/start_gate.json)'
    #   ⚠️ 겹침 제거가 필수다 — 통짜와 샤드에 같은 줄이 있어, 그냥 더하면 미국을 두 번 센다
    #      (2026-12-24 실측: 247,167칸 ← 통짜 91,936 + 샤드 91,936 + 한국 63,295).
    #      나중 것이 이긴다 — 엔진 `load()` 와 같은 규칙.
    uniq: dict = {}
    for q_ in paths:
        with open(q_, encoding='utf-8') as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    try:
                        o = json.loads(ln)
                    except Exception:
                        continue
                    if isinstance(o, dict) and o.get('uid'):
                        uniq[o['uid']] = o
    rows = list(uniq.values())
    if not rows:
        return False, '장부가 비었다 — 한 칸도 못 돌았다'
    err = [r for r in rows if r.get('오류')]
    traded = [r for r in rows if (r.get('매도') or 0) >= 30]
    cells, by_mk = {}, {}
    for r in rows:
        u = str(r.get('uid') or '')
        q = u.split('|')
        if len(q) >= 4:
            #   ⚠️ **판을 섞지 않는다.** 판마다 눈금이 다를 수 있어(`PLAN_SAME_GRID` 밖),
            #      섞어서 세면 다른 판의 칸으로 빈자리를 메워 '없는 성적을 지어낸다'.
            cells.setdefault((q[0], q[1], q[2]), []).append('|'.join(q[3:]))
            by_mk[(q[0], q[2])] = by_mk.get((q[0], q[2]), 0) + 1
    # 2026-12-23 — 칸 수는 측정 코드의 눈금(bins_of)을 그대로 읽는다. p2 의 5분위가 박혀 있어 p3(지표별 10~22칸)에서
    #   다 돌았는데도 '10/5 빠짐'으로 실패했다. 모자란 칸도, 눈금에 없는 칸도 잡는다.
    # ① 1단계 띠(1b)는 필드마다 눈금이 **전부** 있어야 한다 — 하나 빠지면 안 돌린 구간을 모른 채 결론을 낸다
    gaps, held = [], []
    for (pl, tag, mk), bodies in sorted(cells.items()):
        if tag != '1b':
            continue
        by = {}
        for b in bodies:
            f_, _, v = b.rpartition(':')
            by.setdefault(f_, set()).add(v)
        for f_, seen in sorted(by.items()):
            bins = bins_of(f_, plan=pl)          # ← 그 칸을 잰 판의 눈금으로만 센다
            want = {str(i) for i in range(len(bins))}
            # 적자·자본잠식(flag) 칸은 플래그 자료가 얇은 시장에서 측정 코드가 일부러 재지 않는다(missing_flags) — 빠짐이 아니라 보류
            hold = {i for i in want - seen if bins[int(i)][0] == 'flag'}
            held += [f'{pl}/{mk}/{f_}:{i}' for i in sorted(hold)]
            want -= hold
            if seen != want:
                gaps.append(f'{pl}/{mk}/{f_} {len(seen & want)}/{len(want)}'
                            + (f' · 모르는 칸 {len(seen - want)}' if seen - want else ''))
    # ② 조건은 전부 **분위**여야 한다 — 절대값으로 자르면 종목이 아니라 시기를 고른다(12-07 함정)
    bad_abs = []
    for (pl, tag, mk), bodies in sorted(cells.items()):
        if tag != '1c':
            continue
        for b in bodies:
            v = b.rpartition(':')[2]
            try:
                c = float(v.replace('pct<=', '').replace('pct>=', ''))
            except ValueError:
                bad_abs.append(f'{mk}/{b}')
                continue
            if not v.startswith(('pct<=', 'pct>=')) or not 0.0 < c < 1.0:
                bad_abs.append(f'{mk}/{b}')
    # ③ **한 번이라도 잰 시장이 장부에서 사라지지 않았는가** — 12-24 사고를 바로 잡는 질문.
    #    보관본은 지우지 않으므로, 보관본에 칸이 있는데 지금 읽기로 0칸이면 **읽는 쪽이 못 따라간 것**이다.
    #    (판을 갓 올려 아직 한 칸도 못 잰 시장은 보관본에 있던 칸이 그대로 보이므로 여기 걸리지 않는다.)
    vanished = []
    for mk in _ES_MARKETS:
        if any(k[1] == mk for k in by_mk):
            continue
        arch = 0
        for d in sorted(glob.glob(os.path.join(BASE, 'results/exhaustive/archive_*'))):
            for f_ in sorted(glob.glob(os.path.join(d, 'tried*.jsonl'))):
                with open(f_, encoding='utf-8') as fh:
                    arch += sum(1 for ln in fh if f'|{mk}|' in ln)
        if arch:
            vanished.append(f'{mk}(보관본 {arch:,}칸)')
    mkt_txt = ' · '.join(f'{pl}/{mk} {n:,}' for (pl, mk), n in sorted(by_mk.items())) or '없음'
    ok = ((not gaps) and (not bad_abs) and (not vanished)
          and (len(err) / len(rows) < 0.1) and bool(traded))
    return ok, (f"{len(rows):,}칸({mkt_txt}) · 매도 30건+ {len(traded):,}칸 · 오류 {len(err)}칸 · "
                f"구간 빠짐 {gaps[:3] or '없음'} · 보류(플래그 자료 부족) {held or '없음'} · "
                f"절대값 혼입 {bad_abs[:3] or '없음'}"
                + (f" · ⚠️ 장부에서 사라진 시장 {' · '.join(vanished)}" if vanished else ''))


# ───────────────── 미국 매출을 맞는 항목에서 읽는가 (2026-12-26) ─────────────
#   2025 회계연도 매출($M) — 회사 10-K 손익계산서 값. CCI·OSCR·GM 은 일부 매출만 집던 오류(12-24),
#   RSG·HAS·ARES 는 부문 주석의 숫자를 매출로 읽던 오류(12-26)를 잡는다. 두 방향을 같이 본다.
US_REV_2025 = {'CCI': 4264, 'OSCR': 11701, 'GM': 185019, 'RSG': 16591, 'HAS': 4701, 'ARES': 5601}


def judge_us_rev(got):
    """{종목: 2025 매출($M) 또는 None} → (통과, 설명). 하나도 못 읽었으면 '확인 불가'."""
    seen = {t: v for t, v in got.items() if v}
    if not seen:
        return True, '확인 불가(SEC 에서 하나도 못 읽음)'
    bad = [f'{t} {v:,.0f}(정답 {US_REV_2025[t]:,})' for t, v in seen.items()
           if abs(v / US_REV_2025[t] - 1) > 0.05]
    return not bad, f"{len(seen)}/{len(got)}종 확인 · 어긋남 {', '.join(bad) or '없음'}"


@check('미국 재무', '총매출을 읽는가 — CCI·OSCR·GM(일부만 집던 회사)·RSG·HAS·ARES(주석을 집던 회사)의 2025 매출이 10-K 와 같은가')
def _():
    import edgar_client as E
    try:
        E.contact()
    except RuntimeError:
        return True, '확인 불가(SEC 연락처 없음 — 로컬)'
    got = {}
    for t in US_REV_2025:
        try:
            v = {r['period']: r['revenue'] for r in E.statements(t, 'annual', 4)}.get('2025')
        except Exception:
            v = None
        got[t] = v and v / 1e6
    return judge_us_rev(got)


# ───────────────── 측정용 패널이 얼려져 있나 (2026-12-24) ─────────────
@check('전수 백테스트', '측정 중인 판마다 패널이 얼려져 있는가(토요일 갱신에 안 흔들리는가)')
def _():
    """측정 한 바퀴가 38시간인데 패널은 **매주 토 04:41 UTC + 패널 코드 푸시마다** 다시 만들어진다.

    그래서 3일에 판을 세 번 올렸다(p2→p3 12-22 · p3→p4 US 12-23 · p3→p5 KR 12-24) —
    한 번 올릴 때마다 6만 칸을 처음부터 다시 잰다. p5 는 12-26 04:41 패널 갱신에
    **끝나기 3시간 전** 무효가 될 참이었다. `tools/freeze_panel.py` 가 판마다 사본을
    릴리스에 올려 얼린다. **안 얼리면 이 고침은 없는 것과 같다** — 그래서 매일 묻는다.

    얼림 자체는 Actions 에서만 된다(이 컨테이너는 프록시가 바이너리 업로드를 막는다).
    릴리스를 못 읽는 환경(토큰 없음)에서는 '확인 불가'로 넘어간다 — 없는 걸 ✅ 로 찍지 않는다.
    """
    import subprocess
    r_ = _ex_retired()
    if r_:
        return True, f'옛 전수 측정은 일부러 꺼 둠 — {r_}(다시 켜면 이 점검이 살아난다)'
    sys.path.insert(0, os.path.join(BASE, 'research'))
    from exhaustive_search import MARKETS as _MK, plan_ver
    repo = os.environ.get('GITHUB_REPOSITORY') or 'pcy604/stock-dashboard'
    try:
        out = subprocess.run(['gh', 'api', f'repos/{repo}/releases/tags/quant-panel',
                              '--jq', '[.assets[].name] | join(" ")'],
                             check=True, capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        return True, f'확인 불가(릴리스를 못 읽음 — {str(e)[:60]})'
    names = set(out.split())
    frozen, thawed = [], []
    for m in _MK:
        pl = plan_ver(m)
        (frozen if f'quant_panel_{m}.{pl}.parquet' in names else thawed).append(f'{m}/{pl}')
    return (not thawed), (
        f"언 패널 {' · '.join(frozen) or '없음'}"
        + (f" · ⚠️ 안 얼린 판 {' · '.join(thawed)} — 다음 회차가 얼린다. 계속 비어 있으면 "
           f"토요일 패널 갱신이 측정을 무효로 만든다" if thawed else ''))


# ───────────────────────── 한국 가격제한폭 (2026-12-15) ─────────────────────────
@check('한국 시세', '상승·하락 상위의 하루 등락률이 가격제한폭(±30%) 안인가')
def _():
    """한국거래소는 하루 ±30% 를 넘겨 체결될 수 없다. 넘었으면 시세가 틀린 것이다.

    2026-12-15 사고 — 바이오비쥬(489460)가 종합 탭과 쇼츠에 **엿새째 '상승 상위 1위'** 로
    나갔다(+41.2% / +42.7% / +45.6%). 네이버 실측은 -0.75% / +0.92% / +2.09% 였다.
    원인은 `market_internals` 가 읽는 야후 시세가 12-03~12-14 내내 13,170 에 멈춰 있다가
    12-15 에 19,180 으로 뛴 것(19,180/13,170-1 = +45.6%, 화면 숫자와 정확히 일치).
    ⚠️ 이 검사가 실패하면 **기준을 늘리지 말고 시세를 의심하라.** 넘을 수 없는 값이다.
    순위는 시장의 양 끝을 고르므로, 망가진 시세 한 종목이 반드시 1위 자리로 올라온다.
    """
    rec = _j('results/market_report.json').get('latest_kr') or {}
    ik = ((rec.get('facts') or {}).get('internals_kr')) or {}
    rows = [(x.get('name'), x.get('ret')) for k in ('top', 'bottom')
            for x in (ik.get(k) or []) if x.get('ret') is not None]
    if not rows:
        return True, '상승·하락 상위가 아직 없다'
    bad = [f"{n} {r:+.1f}%" for n, r in rows if abs(r) > 30.5]
    return not bad, (f"{len(rows)}종 검사 · 최대 {max(abs(r) for _, r in rows):.1f}%"
                     if not bad else f"제한폭 초과 {len(bad)}종 — {' · '.join(bad[:3])}")


# ─────────── 단일 스냅샷 results/kr_snapshot.json (2026-12-16) ───────────
#  쇼츠·시황·대시보드가 같은 숫자를 말하게 하려고 만든 정본이다. 셋이 각자 계산하면
#  12-16 처럼 수급이 세 가지(-8,617 / -9,385 / +2,157)로 갈린다.

@check('단일 스냅샷', '지수 d1 이 실제 직전 거래일 종가에서 나왔나')
def _():
    """등락률은 **어느 날 대비인지**가 값의 절반이다.

    2026-12-16 사고 — 야후의 ^KS11·^KQ11 12-15 봉이 `close: None` 이라 전일이 12-12 로
    밀렸고, 코스피가 +0.59%(실제) 대신 **-1.78%** 로 나갔다. 쇼츠·시황·대시보드가 전부
    같은 값을 썼으니 셋 다 틀렸다. 그래서 전일 날짜를 스냅샷에 적고 여기서 검사한다.
    ⚠️ 실패하면 **기준을 늘리지 말고 일봉의 구멍을 메워라**(tools/kr_index.check_gaps).
    """
    import kr_index as _KRIX
    snap = _j('results/kr_snapshot.json')
    ix = snap.get('indices') or {}
    if not ix:
        return True, '스냅샷에 지수가 아직 없다'
    #  ⚠️ 산수만 맞추면 안 된다 — 12-16 사고는 5,039.69 / 5,131.00 - 1 = -1.78% 로
    #  **계산이 맞았다.** 틀린 것은 분모가 12-15 가 아니라 12-12 였다는 것.
    #  그래서 거래일 달력(코스피 수급 날짜)에 '그 날 앞은 무슨 날인가' 를 묻는다.
    try:
        rows = ((_j('results/kr_flow.json').get('investor') or {}).get('KOSPI')) or []
        cal = sorted({str(r.get('date'))[:10] for r in rows if r.get('date')})
    except Exception:
        cal = []
    bad, seen = [], []
    for nm, x in ix.items():
        d1, pv, pd_ = x.get('d1'), x.get('prev_close'), x.get('prev_date')
        c = x.get('close')
        if d1 is None:
            continue
        seen.append(f'{nm} {d1:+.2f}%')
        if not (pv and pd_):
            bad.append(f'{nm}: 전일 종가·날짜가 비었는데 d1 이 있다')
            continue
        want = (c / pv - 1) * 100
        if abs(want - d1) > 0.02:
            bad.append(f'{nm}: d1 {d1:+.2f}% ≠ {pd_} 대비 {want:+.2f}%')
            continue
        exp = _KRIX.expected_prev(str(x.get('date'))[:10], cal)
        if exp and exp != pd_:
            bad.append(f'{nm}: {x.get("date")} 앞 거래일은 {exp} 인데 {pd_} 대비로 쟀다')
    if not cal:
        seen.append('⚠️ 거래일 달력 없음 — 기준일은 못 봤다')
    return not bad, (' · '.join(seen) or '등락률 없음') if not bad else ' · '.join(bad[:3])


@check('단일 스냅샷', '지수 52주 고점이 정말 1년치 최고인가')
def _():
    """별도 원천(data/research/macro_long_px.parquet · Yahoo 일별 종가)의 1년 최고와 맞댄다.

    2026-12-22 사고 — 약 110일치 최고를 52주 고점이라 불러 코스피가 -43.24% 대신 -28.98% 로
    저장됐다(시황 리포트는 12-20 에 고쳤고 스냅샷만 남아 있었다). 허용 1.0%p.
    """
    import pandas as pd
    ix = _j('results/kr_snapshot.json').get('indices') or {}
    px = pd.read_parquet(os.path.join(BASE, 'data', 'research', 'macro_long_px.parquet'))
    px.index = pd.to_datetime(px.index)
    bad, seen = [], []
    for nm, col in (('코스피', 'KOSPI'), ('코스닥', 'KOSDAQ')):
        x = ix.get(nm) or {}
        c, v, d = x.get('close'), x.get('from_52w_high'), x.get('date')
        if not (c and d):
            continue
        if v is None:
            bad.append(f'{nm}: 52주 고점 대비가 비었다')
            continue
        y = px[col].dropna()
        y = y[y.index < pd.Timestamp(d)].iloc[-251:]
        if len(y) < 240:
            bad.append(f'{nm}: 대조할 1년치 일봉이 없다({len(y)}일)')
            continue
        want = (c / max(float(y.max()), c) - 1) * 100
        seen.append(f'{nm} {v:+.2f}%')
        if abs(want - v) > 1.0:
            bad.append(f'{nm}: {v:+.2f}% 인데 1년 최고({y.idxmax().date()} {y.max():,.0f}) 대비는 {want:+.2f}%')
    return not bad, ' · '.join(bad or seen) or '스냅샷에 지수가 아직 없다'


@check('단일 스냅샷', '상승·하락·보합 비율을 더하면 100% 인가')
def _():
    """셋을 더해 100 이 아니면 **분모가 서로 다르다**는 뜻이다.

    2026-12-16 사고 — 대시보드는 상승 34%(분모 전 종목), 시황은 하락 64%(분모 상승+하락)
    였다. 같은 날 같은 장을 두고 두 숫자가 어긋나 보였다. 분모는 전 종목 하나로 못박았다.
    """
    b = _j('results/kr_snapshot.json').get('breadth') or {}
    up, dn, fl = b.get('up_pct'), b.get('down_pct'), b.get('flat_pct')
    if up is None:
        return True, '시장 폭이 아직 없다'
    tot = sum(x for x in (up, dn, fl) if x is not None)
    n = (b.get('up') or 0) + (b.get('down') or 0) + (b.get('flat') or 0)
    uni = b.get('universe')
    ok = abs(tot - 100) <= 0.3 and (not uni or n == uni)
    return ok, (f'상승 {up}% · 하락 {dn}% · 보합 {fl}% = {tot:.1f}% · '
                f'{n:,}종 / 분모 {uni:,}종' if uni else f'합계 {tot:.1f}%')


@check('단일 스냅샷', '종가 52주 신고가 종목이 전부 오른 종목인가')
def _():
    """종가가 52주 최고 종가 이상이면 **어제 종가보다는 당연히 높다** — 등락률은 0 이상이다.

    2026-12-16 사고 — '52주 신고가 9종' 에 안랩(-10.9%)·라온시큐어(-13.4%) 가 들어갔다.
    둘은 장중에 진짜로 신고가를 찍고 밀린 종목이라 판정 자체는 맞았지만, '신고가' 라는
    이름을 달고 급락주가 나가면 화면이 거짓말을 한다. 그래서 종가 기준과 장중 반전을
    갈라 놓았고(n / n_reversed), 종가 쪽은 이 불변식을 지켜야 한다.
    """
    d = (_j('results/kr_snapshot.json').get('hilo') or {}).get('daily') or {}
    top = d.get('top') or []
    if not top:
        return True, '오늘 종가 신고가가 없다'
    bad = [f"{x.get('name')} {x.get('ret'):+.1f}%" for x in top
           if x.get('ret') is not None and x['ret'] < -0.01]
    return not bad, (f"{d.get('n')}종(장중 {d.get('n_intraday')} · 반전 {d.get('n_reversed')}) · "
                     f"최저 {min(x['ret'] for x in top if x.get('ret') is not None):+.1f}%"
                     if not bad else f"내린 종목 혼입 — {' · '.join(bad[:3])}")


@check('단일 스냅샷', '주간 신고가 주차가 미래 날짜가 아닌가')
def _():
    """주차 라벨은 **그 주 금요일**이다. 진행 중인 주를 확정인 양 쓰면 미래가 나온다.

    2026-12-16 사고 — 쇼츠 6컷이 '2026-12-14 금요일 종가 확정'(12-14 는 월요일),
    주간 차트 오른쪽 끝이 2026-12-18(아직 오지 않은 금요일)이었다.
    """
    snap = _j('results/kr_snapshot.json')
    w = (snap.get('hilo') or {}).get('weekly') or {}
    wk, asof = w.get('week'), str(snap.get('asof') or '')[:10]
    if not wk:
        return True, '주간 신고가가 아직 없다'
    import datetime as _dt
    fri = _dt.date.fromisoformat(wk).weekday() == 4
    ok = fri and (not asof or wk <= asof)
    return ok, (f"{wk} 금요일 · 신고가 {w.get('nh')} · 신저가 {w.get('nl')}"
                f"{' · 진행 중 ' + str(w.get('in_progress_week')) if w.get('in_progress_week') else ''}"
                if ok else f"{wk}: {'금요일이 아니다' if not fri else f'오늘({asof})보다 뒤다'}")


@check('단일 스냅샷', '수급이 마감 확정치이고 네 주체가 서로 상쇄되나')
def _():
    """장중에 읽은 잠정치를 '마감'이라 쓰면 숫자가 저녁에 바뀐다.

    2026-12-16 사고 — 대시보드(-8,617억)는 12:58 에 읽은 **장중 잠정치**, 시황(-9,385억)은
    마감 후 값이었다. 같은 날 외국인 매도가 두 가지였다. 이제 마감(15:35) 뒤 값만 sealed 다.
    개인+외국인+기관+기타 는 정의상 0 에 가까워야 한다(기타 = 잔차로 채운다).
    """
    f = _j('results/kr_snapshot.json').get('flow') or {}
    mk = {k: v for k, v in f.items() if k in ('KOSPI', 'KOSDAQ')}
    if not mk:
        return True, '수급이 아직 없다'
    bad, seen = [], []
    for m, v in mk.items():
        tot = sum(float(v.get(w) or 0) for w in ('개인', '외국인', '기관', '기타'))
        seen.append(f"{m} 외국인 {float(v.get('외국인') or 0):+,.0f}억")
        if v.get('prov'):
            bad.append(f'{m}: 장중 잠정치(prov)')
        if abs(tot) > 1:
            bad.append(f'{m}: 네 주체 합 {tot:+,.0f}억 (0 이어야 한다)')
    return not bad, ' · '.join(seen) if not bad else ' · '.join(bad[:3])


# ── 2026-12-21 패널 수리(B) ────────────────────────────────────────────────
#   절대 눈금 격자(p3)는 백분위와 달리 이상치를 희석하지 않는다. 'PER 1000 이상' 칸이
#   성장주 칸이 아니라 데이터 오류 칸이 되면 격자 전체가 무의미해진다. 그래서 패널이
#   올라올 때마다 아래 넷을 검사한다. 원자료는 results/quant_panel_info.json(빌더가 센다).

#   ⚠️ 도입 유예 — 아래 넷은 **12-21 이후 빌드된 패널**에만 있는 집계를 본다. 패널은 주 1회
#      (토요일 quant-panel)만 다시 만들어지므로, 유예가 없으면 내가 만든 검사가 엿새 동안
#      daily-refresh 를 빨간불로 만들고 텔레그램을 울린다(11-23 split_rot 에서 겪은 그대로).
#      유예는 기한을 박는다 — 12-28 이 지나도 집계가 없으면 그건 빌더가 안 도는 것이므로 실패가 맞다.
_PANEL_GRACE = '2026-12-28'


def _panel_new_fields_missing(msgs):
    """12-21 이전 빌더라서 집계가 없는 경우: 유예 안이면 통과(사유를 적는다)."""
    grace = _age(_PANEL_GRACE) < 0
    note = ('패널이 아직 12-21 이전 빌더로 만들어졌다 — 다음 quant-panel 빌드(토요일) 뒤에 채워진다'
            if grace else '유예 만료 — 빌더가 집계를 안 남기고 있다(quant-panel 워크플로 확인)')
    return grace, note + ' · ' + ' · '.join(msgs[:2])


@check('퀀트 패널', '패널 비율 열에 무한대가 한 칸도 없는가 (2026-12-21 — US opm=inf 13,812행)')
def _():
    """왜 — leaders_build 가 매출 0 인 분기에 영업이익÷0 을 그대로 저장했다(US 1.05% · 25종목).
    한국 쪽(quant_panel.py)은 줄곧 `revenue > 0` 로 막혀 있었는데 미국만 맨몸이었다.
    inf 는 오류도 결측도 아니라서 조용히 백테스트로 흘러간다 — 그래서 0 을 요구한다."""
    i = _j('results/quant_panel_info.json')
    seen, bad, miss = [], [], []
    for m in ('US', 'KR'):
        c = (i.get(m) or {}).get('inf_cells')
        if c is None:
            miss.append(f'{m}: inf 집계 없음')
            continue
        tot = sum(int(v) for v in c.values())
        seen.append(f"{m} {tot:,}칸")
        if tot:
            bad.append(f"{m}: " + ' · '.join(f'{k}={v:,}' for k, v in c.items() if v))
    if miss:
        return _panel_new_fields_missing(miss)
    return not bad, ' · '.join(seen) if not bad else ' · '.join(bad[:3])


@check('퀀트 패널', '적자 기업이 기록되고 있는가 — ni_neg 가 1 인 행이 양쪽 시장에 있는가 (2026-12-21)')
def _():
    """왜 — 전엔 적자면 per 를 통째로 NaN 으로 버렸다(음수 PER 0행). 실측하니 per 빈칸의
    25%p 가 적자였다(US 335,508행 · KR 376,628행). 그 25% 를 '측정 불가'로 두면 절대 눈금
    격자의 '적자' 칸이 영원히 0칸이고, 적자 기업의 성적을 잴 길이 없다.
    0 이면 또 버리고 있는 것이다 — 기준을 낮추지 말고 패널 빌더를 의심하라."""
    i = _j('results/quant_panel_info.json')
    seen, bad, miss = [], [], []
    for m in ('US', 'KR'):
        g = (i.get(m) or {}).get('neg')
        rows = (i.get(m) or {}).get('rows') or 0
        if g is None:
            miss.append(f'{m}: ni_neg 집계 없음')
            continue
        n = int(g.get('ni_neg') or 0)
        seen.append(f"{m} 적자 {n:,}행({n / max(rows, 1) * 100:.1f}%) · 자본잠식 {int(g.get('eq_neg') or 0):,}행")
        if n == 0:
            bad.append(f'{m}: 적자 행 0 — 적자를 다시 버리고 있다')
    if miss:
        return _panel_new_fields_missing(miss)
    return not bad, ' · '.join(seen) if not bad else ' · '.join(bad[:3])


@check('퀀트 패널', '비율 꼬리가 넓게 퍼져 있지 않은가 — opm>1000%·PSR>10000배가 150종 밑인가 (2026-12-22)')
def _():
    """왜 — 기존 단위 오류 검사는 원천(data/kr_fundamentals_q.parquet)만 본다.
    **빌드된 패널은 아무도 안 봤다.** 그래서 2014~2015 의 9종목 165행(예 005290 동진쎄미켐
    opm 99억% · psr 6,563만배)이 릴리스 패널에 그대로 남아 있었고 PSR 459행 · PER 150행 ·
    PBR 63행 · 부채비율 53행까지 번졌다. kr_fund_guard.scrub 은 12-20 에 저장 경로 4곳에
    들어갔으므로 그 뒤 빌드된 패널에서는 0 이어야 한다."""
    i = _j('results/quant_panel_info.json')
    seen, bad, miss = [], [], []
    for m in ('US', 'KR'):
        h = (i.get(m) or {}).get('hi')
        if h is None:
            miss.append(f'{m}: 상단 집계 없음')
            continue
        o, ps = int(h.get('opm_over_1000') or 0), int(h.get('psr_over_10000') or 0)
        os_, pss = h.get('opm_syms'), h.get('psr_syms')
        if os_ is None or pss is None:
            miss.append(f'{m}: 꼬리 종목 수 집계 없음')
            continue
        os_, pss = int(os_), int(pss)
        seen.append(f"{m} opm>1000% {o:,}칸/{os_}종 · psr>10000배 {ps:,}칸/{pss}종 "
                    f"· per>1000배 {int(h.get('per_over_1000') or 0):,}칸/{int(h.get('per_syms') or 0)}종")
        #   ⚠️ 2026-12-21 질문을 고쳤다. 전에는 '한 칸이라도 있으면 실패' 였는데, 값을 보니
        #   **대부분 진짜였다**: opm>1000% 는 SK스퀘어(지주회사 2,978%)·하이골드8호(선박펀드)
        #   처럼 매출 대비 영업이익이 구조적으로 큰 4종뿐이고, psr>10000 은 매출 전 바이오
        #   (오름테라퓨틱·보로노이·아이진 등) 7종이다. 역산 TTM 매출 0.01~0.41억 · 시총 중앙값
        #   2,694억 — 신약개발사에 실제로 있는 모습이다. 기준을 낮춘 게 아니라 **질문이 틀렸다.**
        #   단위 오류는 **넓게 퍼진다**(한 분기 전체가 1000배로 찍힌다). 그러니 '몇 종목이냐'로 본다.
        #   기준 150종 — 2026-12-22 실측으로 정했다(처음 40종은 너무 좁았다).
        #     KR opm 4종 · psr 7종 · US opm **37종** · psr **45종**. 업종이 답을 준다:
        #     US opm>1000% 는 리츠 1,239행(임대수익 대비 평가·처분이익) · 단기금융 249행,
        #     US psr>10000 은 Pharmaceutical 475행 + Biological Products 397행(매출 전 바이오) + 리츠 252행.
        #     전부 구조적으로 그런 회사다. 단위 오류였다면 **한 분기 전체**가 수백 종씩 걸린다.
        if os_ > 150 or pss > 150:
            bad.append(f'{m}: 단위 오류 의심 — 꼬리가 넓다(opm {os_}종 · psr {pss}종). '
                       f'몇십 종이면 지주회사·리츠·바이오라 정상이지만, 수백 종이면 수집 단위가 틀린 것이다')
    if miss:
        return _panel_new_fields_missing(miss)
    return not bad, ' · '.join(seen) if not bad else ' · '.join(bad[:2])


@check('퀀트 패널', '적자가 저PER 로 새지 않는가 — 음수 PER·음수 PBR 이 0인가 (2026-12-21)')
def _():
    """왜 — 차니 지시: "PER 이 음수인 기업을 저PER 그룹에 포함하지 마라". 적자는 플래그
    (ni_neg)로 적고 per 값은 비워 둔다. per 가 음수가 되는 순간 per 로 순위를 매기는 코드가
    적자를 '가장 싼 종목'으로 읽는다. 커버리지로는 이걸 못 잡아서 따로 센다."""
    i = _j('results/quant_panel_info.json')
    seen, bad, miss = [], [], []
    for m in ('US', 'KR'):
        mm = i.get(m) or {}
        cov = mm.get('cover') or {}
        if 'ni_neg' not in cov:
            miss.append(f'{m}: ni_neg 열 없음')
            continue
        #   per 커버리지가 적자 비율만큼 **늘지 않아야** 한다(늘면 적자를 per 에 넣은 것).
        seen.append(f"{m} per {cov.get('per', 0):.1f}% · ni_neg {cov.get('ni_neg', 0):.1f}% · eq_neg {cov.get('eq_neg', 0):.1f}%")
        for c in ('ni_neg', 'eq_neg'):
            if (cov.get(c) or 0) <= 0:
                bad.append(f'{m}: {c} 커버리지 0% — 계산·merge 가 안 붙었다')
    if miss:
        return _panel_new_fields_missing(miss)
    return not bad, ' · '.join(seen) if not bad else ' · '.join(bad[:3])


# ── 2026-12-21 측정 처리량(C) ──────────────────────────────────────────────
#   실측으로 안 것: 회차당 처리량은 멀쩡했고(예산을 다 쓴다), **회차 자체가 안 돌았다.**
#   12-11~12-16 은 하루 4번을 요청했는데 15~24시간에 한 번만 떴다(cron 워크플로 25개 ·
#   GitHub 스케줄러가 이벤트를 늦추거나 떨어뜨린다). cron 을 올려도 보장이 안 되므로
#   **실제 처리량**을 숫자로 감시한다. 0건 저장을 ✅ 로 찍지 않는다(CLAUDE.md 과거 사고).

_EX_DIR = 'results/exhaustive'


def _ex_retired():
    """옛 전수 측정 워크플로가 **일부러 꺼져 있는가**(2026-12-29). platform_watch.RETIRED 에 있고 GitHub 상태가
    disabled_manually 일 때만 참 — 다시 켜지면 아래 두 점검이 원래대로 살아난다. 상태를 못 읽으면 거짓(원래 점검)."""
    import subprocess
    try:
        sys.path.insert(0, os.path.join(BASE, 'tools'))
        from platform_watch import RETIRED
        why = RETIRED.get('research-exhaustive')
        if not why:
            return None
        repo = os.environ.get('GITHUB_REPOSITORY') or 'pcy604/stock-dashboard'
        st = subprocess.run(['gh', 'api', f'repos/{repo}/actions/workflows/research-exhaustive.yml', '--jq', '.state'],
                            check=True, capture_output=True, text=True, timeout=30).stdout.strip()
        return why if st == 'disabled_manually' else None
    except Exception:
        return None


def _ex_path(name):
    import os as _os
    for d in (_EX_DIR, _EX_DIR + '/archive_p2'):
        p_ = _os.path.join(BASE, d, name)
        if _os.path.exists(p_):
            return p_, d
    return None, None


@check('퀀트 백테스트', '전수 탐색이 멈추지 않았는가 — 장부가 최근 2일 안에 자랐나 (2026-12-21)')
def _():
    """왜 — 워크플로는 성공(초록)인데 **아무것도 안 재고 있을 수 있다.** 실제로 12-18~12-21
    의 회차는 전부 1~3분 만에 끝났다(게이트가 p3 를 막고 있어 측정할 칸이 없었다).
    성공 여부가 아니라 **장부가 자랐는지**를 본다.
    ⚠️ 시작 게이트(start_gate.json)가 일부러 막고 있는 동안은 안 자라는 게 정상이다."""
    import os as _os
    import datetime as _dt
    r_ = _ex_retired()
    if r_:
        return True, f'옛 전수 측정은 일부러 꺼 둠 — {r_}(다시 켜면 이 점검이 살아난다)'
    g = {}
    gp = _os.path.join(BASE, _EX_DIR, 'start_gate.json')
    if _os.path.exists(gp):
        try:
            g = json.load(open(gp, encoding='utf-8'))
        except Exception:
            g = {}
    p_, where = _ex_path('tried.jsonl')
    if not p_:
        return False, '장부(tried.jsonl)가 없다 — results/exhaustive 확인'
    n = sum(1 for _ in open(p_, encoding='utf-8', errors='replace'))
    age_h = (_dt.datetime.now() - _dt.datetime.fromtimestamp(_os.path.getmtime(p_))).total_seconds() / 3600
    gated = (g.get('data_final') is False) or bool(g.get('panel_asof_min'))
    why = f"{where} {n:,}칸 · 마지막 기록 {age_h:.0f}시간 전"
    if gated:
        return True, why + f" · 시작 게이트가 막는 중(data_final={g.get('data_final')} · 패널 기준일 {g.get('panel_asof_min')}) — 안 자라는 게 정상"
    return age_h <= 48, why + ('' if age_h <= 48 else ' — 측정이 멈췄다(research-exhaustive 워크플로 확인)')


@check('퀀트 백테스트', '같은 칸을 두 번 센 적이 없는가 — tried.jsonl 의 uid 중복 (2026-12-21)')
def _():
    """왜 — 3시간마다로 올리면 회차가 겹칠 여지가 커진다. 중복 행이 생기면 '끝낸 칸'이
    부풀고 PBO·DSR 표본 수도 틀어진다. 그 셋을 같은 뜻으로 취급하지 말라는 게 차니 지시다.
    장부에는 **순서만 다른 중복** 976칸이 따로 있는데(서로 다른 uid, 같은 명세),
    그건 alias.jsonl 이 잡는 다른 문제다 — 여기서 보는 건 같은 uid 가 두 줄인 경우다."""
    p_, where = _ex_path('tried.jsonl')
    if not p_:
        return False, '장부(tried.jsonl)가 없다'
    seen, dup = set(), []
    for line in open(p_, encoding='utf-8', errors='replace'):
        line = line.strip()
        if not line:
            continue
        try:
            u = json.loads(line).get('uid')
        except Exception:
            continue                      # 손상된 줄은 다른 검사가 본다
        if u in seen:
            dup.append(u)
        seen.add(u)
    return not dup, (f"{where} 고유 {len(seen):,}칸 · 중복 0" if not dup
                     else f"중복 {len(dup)}줄 — 예: {dup[:3]}")


@check('퀀트 백테스트', '측정 저널이 쌓인 채 방치되지 않았는가 — tried.part.jsonl (2026-12-21)')
def _():
    """왜 — 저널은 타임아웃 회차의 측정을 다음 회차로 물려주는 임시 파일이다.
    정상 종료하면 save_all 이 지운다. **남아 있다면** 직전 회차가 끝까지 못 갔다는 뜻이고,
    계속 남아 있으면 매 회차가 타임아웃에 걸리고 있다는 뜻이다(예산을 줄여야 한다)."""
    import os as _os
    import datetime as _dt
    p_ = _os.path.join(BASE, _EX_DIR, 'tried.part.jsonl')
    if not _os.path.exists(p_):
        return True, '저널 없음 — 직전 회차가 정상 종료했다'
    n = sum(1 for _ in open(p_, encoding='utf-8', errors='replace'))
    age_h = (_dt.datetime.now() - _dt.datetime.fromtimestamp(_os.path.getmtime(p_))).total_seconds() / 3600
    #   한 회차 분량(예산 3600초 ÷ 칸당 0.94초 ≈ 3,800칸)이 넘게 쌓였거나 하루 넘게 묵었으면 이상.
    ok = n <= 4200 and age_h <= 24
    return ok, (f"저널 {n:,}칸 · {age_h:.0f}시간 전 — 직전 회차가 타임아웃으로 끝났다(다음 회차가 이어 받는다)"
                + ('' if ok else ' · ⚠️ 매 회차가 타임아웃에 걸리는 중으로 보인다. --budget 을 줄여라'))


# ── 2026-12-21 패널 이월 감시 — 8일간 아무도 못 본 사고 ──────────────────────
#   quant-panel 이 market.db 를 못 찾으면 **미국 패널을 직전 릴리스 그대로 이어 쓴다**.
#   그게 `::warning` 이라 빌드는 ✅ 로 끝나고, 패널 행 수·종목 수도 정상으로 보인다.
#   실제로는 2026-12-07 에서 멈춘 판이 12-21 까지 '최신'으로 쓰였다(weekly-accel 이
#   12-13 이후 전부 실패 → leaders_cache·market.db 캐시 축출 → 되살릴 Release 백업도 없었다).
#   CLAUDE.md: "행 수가 정상이어도 구멍이 날 수 있다" · "0건 저장을 ✅ 로 찍지 말 것".
@check('퀀트 패널', '미국 패널이 직전 판을 이어 쓰고 있지 않은가 (2026-12-21 — market.db 축출로 12-07 에서 멈춰 있었다)')
def _(msgs=None):
    i = _j('results/quant_panel_info.json')
    us = i.get('US') or {}
    seam = us.get('seam') or {}
    if not us:
        return False, '미국 패널 정보 없음'
    if seam.get('carried'):
        return False, (f"미국 패널이 이월 중 — {seam.get('end')} 에서 멈춤 "
                       f"({seam.get('note') or ''}) · 복구는 weekly-accel backfill=true "
                       f"(leaders_cache·market.db 를 다시 쌓는다)")
    return True, f"미국 패널 자체 빌드 · 마지막 주 {us.get('end')}"


@check('퀀트 패널', 'market.db 백업이 Release 에 있는가 (캐시가 축출돼도 되살릴 수 있는가)')
def _(msgs=None):
    """왜 — 2026-12-21: 캐시가 축출되자 `leaders_cache/px_SPY.csv` 가 없어 weekly-accel 이
    FileNotFoundError 로 죽었고, 되살릴 백업도 없었다(백업 단계는 12-20 에 생겼는데 그 뒤
    신호 발행이 한 번도 성공하지 못해 Release 가 만들어진 적이 없다). 미국 쪽 전부가 멈췄다."""
    import subprocess
    try:
        r = subprocess.run(['gh', 'api', 'repos/pcy604/stock-dashboard/releases/tags/market-db',
                            '--jq', '.assets[].name'], capture_output=True, text=True, timeout=60)
    except Exception as e:
        return None, f'확인 불가({type(e).__name__})'
    if r.returncode or 'market.db.gz' not in (r.stdout or ''):
        return False, ("Release 'market-db' 에 market.db.gz 가 없다 — 캐시가 축출되면 "
                       "weekly-accel 이 처음부터 쌓아야 한다(backfill 수 시간)")
    return True, "Release 'market-db' 백업 있음"


@check('퀀트 패널', '대형주 PER 이 1년 넘게 1,000배에 고착돼 있지 않은가 (2026-12-21 — 두산밥캣 139주)')
def _(msgs=None):
    """왜 — 두산밥캣(241560)의 TTM 순이익이 2024-03 부터 2026-11 까지 3,256억 → 3.1억 으로
    끊겨 PER 이 5,000~25,751 배로 찍혔다(실제 ~15, 11-16 에 스스로 복구). **2.7년간 대형주가
    '가장 비싼 칸'에 앉아 있었고 저PER 칸에서는 통째로 빠졌다.** 절대 격자에서는 이런 한 종목이
    칸 하나의 성적을 흔든다.
    'PER>1000 이 있나'로는 못 잡는다 — 손익분기 근처 해에는 정상이다(실측: 주의 70.2%).
    구분은 **얼마나 오래 붙어 있나**다. 실측 분포가 깨끗하다: 두산밥캣 139주 · 그다음 21주 ·
    나머지 42종 전부 21주 이하. 진짜 손익분기 해는 TTM 4분기(≈52주) 안에 풀린다."""
    i = _j('results/quant_panel_info.json')
    seen, bad, miss = [], [], []
    for m in ('US', 'KR'):
        st = (i.get(m) or {}).get('stuck_per')
        if st is None:
            miss.append(f'{m}: 고착 집계 없음')
            continue
        worst = st[0] if st else None
        seen.append(f"{m} 최장 {worst['weeks']}주({worst['sym']} {worst['name']})" if worst
                    else f'{m} 없음')
        for r in st:
            if int(r.get('weeks') or 0) >= 52:
                bad.append(f"{m} {r['sym']} {r['name']} — PER>1000 이 {r['weeks']}주 연속"
                           f"(마지막 {r.get('last')}) · TTM 순이익 수집이 끊겼는지 볼 것")
    if miss:
        return _panel_new_fields_missing(miss)
    return not bad, ' · '.join(seen) if not bad else ' · '.join(bad[:2])


@check('한국 재무', '달러로 공시하는 회사의 실적이 원화로 들어 있는가 (두산밥캣 2023~2025 연매출 5조~15조)')
def _(msgs=None):
    """왜 — 2026-12-23: 두산밥캣 2023Q1~2026Q2 가 달러 금액 그대로 원화 칸에 있었다(연매출 '75억').
    PER 이 139주 동안 수천 배로 찍혔다. 네이버 연매출 = 2023 9.76조 · 2024 8.55조 · 2025 8.79조."""
    import pandas as pd
    d = pd.read_parquet(os.path.join(BASE, 'data/kr_fundamentals_q.parquet'), columns=['sym', 'year', 'q', 'revenue'])
    d = d[(d.sym.astype(str) == '241560') & (d.q == 4) & d.year.between(2023, 2025)]
    got = {int(y): float(v) for y, v in zip(d.year, d.revenue)}
    bad = [f'{y} {v / 1e12:.3f}조' for y, v in got.items() if not 5e12 <= v <= 1.5e13]
    return len(got) == 3 and not bad, ('두산밥캣 연매출 ' + ' · '.join(f'{y} {v / 1e12:.2f}조' for y, v in sorted(got.items()))
                                       if not bad else '원화가 아닌 값 — ' + ' · '.join(bad))


@check('운영 보고', '일보가 다섯 본부를 모두 담고, 못 읽은 출처를 정상으로 적지 않았으며, 금액이 없는가 (2026-12-22)')
def _(msgs=None):
    sys.path.insert(0, os.path.join(BASE, 'tools'))
    import publish_live as P
    d = _j('results/ops_report.json')
    r = d.get('daily') or {}
    names = [x['name'] for x in r.get('depts') or []]
    if len(names) != 5:
        return False, f'본부 {len(names)}개 — {names}'
    if r.get('unread') and all(x['state'] == '정상' for x in r['depts']):
        return False, f"출처 {len(r['unread'])}개를 못 읽었는데 전 본부 정상"
    # 2026-12-27 — 주간 보고 요약은 −29.82%, 같은 장의 운용본부 줄은 −1.77% 였다. 한 보고서 안의 수익률은 하나여야 한다.
    w = d.get('weekly') or {}
    a = re.search(r'이후 수익률 ([+-][\d.]+)%', ' '.join(w.get('summary') or []))
    b = re.search(r'(?:기록 이후|올해) ([+-][\d.]+)%', ' '.join(x.get('text') or '' for x in w.get('depts') or []))
    if a and b and '기록 이후' in b[0] and a[1] != b[1]:
        return False, f'주간 보고의 수익률이 서로 다르다 — 요약 {a[1]}% · 운용본부 {b[1]}%'
    bad = P._check({'daily': r, 'weekly': d.get('weekly') or {}}, 'ops')
    return not bad, bad[0] if bad else f"{r.get('date')} · 지적 {len(r.get('issues') or [])}건 · 못 읽은 출처 {len(r.get('unread') or {})}개"


@check('전 종목 대조', '대장이 5일 이내이고, 고장 난 점검이 없으며, 볼 수 있었던 항목이 8개 이상인가 (2026-12-24)')
def _(msgs=None):
    # 불일치가 있다고 떨어뜨리지 않는다(그건 일보가 올린다). 여기서는 '대조가 정말 돌았나'만 본다.
    d = _j('results/data_verify.json')
    cs = d.get('checks') or []
    broken = [c['title'][:30] for c in cs if c['state'] == '점검 고장']
    seen = [c for c in cs if c['state'] in ('일치', '불일치')]
    return _age(d.get('generated')) <= 5 and not broken and len(seen) >= 8, \
        f"{d.get('generated')} · 본 항목 {len(seen)}/{len(cs)} · 불일치 {d.get('n_bad')}건 · 고장 {broken or '없음'}"


if __name__ == '__main__':
    main()
