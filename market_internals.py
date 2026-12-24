# -*- coding: utf-8 -*-
"""시장 내부(폭·업종·신고가·돈이 몰린 종목) — 미국 전 종목 + 한국 주간·월간 + 대형주 상승 비율 추이. 2026-11-14 신설.

왜: 종합 탭 '오늘의 시장'은 한국만 있었다(한국 = KRX 전 종목 목록 한 장으로 계산). 미국은 같은 목록이 없어
   **시총 상위 500(perf_latest, ≈ S&P500)** 의 1년 일봉을 Yahoo 에서 받아 같은 모양으로 만든다.
   상승 비율 추이는 한국 로그(kr_breadth_log)가 2026-11-12 부터라 이틀뿐이었다 → **일봉에서 바로 30거래일**을 계산한다
   (한국은 시총 1조+ 대형주, 미국은 시총 상위 500 — 두 시장 모두 '대형주' 기준으로 맞춤).

market_report.facts('daily') 가 부른다(CI). 화면은 결과 JSON 만 읽는다. 실패하면 빈 dict — 지어내지 않는다.
"""
from __future__ import annotations

import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))

# Yahoo 업종(industry) → 한국어. 상위 500에 자주 나오는 것만 — 없는 건 영문 그대로(지어내지 않는다).
IND_KO = {
    'Auto & Truck Dealerships': '자동차 판매', 'Business Equipment & Supplies': '사무기기', 'Coking Coal': '제철용 석탄',
    'Farm Products': '농산물', 'Financial Conglomerates': '금융 복합기업', 'Gambling': '도박·베팅',
    'Insurance - Specialty': '특수 보험', 'Other Precious Metals & Mining': '귀금속 채굴', 'REIT - Diversified': '종합 리츠',
    'REIT - Hotel & Motel': '호텔 리츠', 'REIT - Mortgage': '모기지 리츠', 'REIT - Office': '오피스 리츠',
    'Real Estate - Development': '부동산 개발', 'Utilities - Regulated Water': '수도 유틸리티', 'Utilities - Renewable': '신재생 발전',
    'Software - Infrastructure': '인프라 소프트웨어', 'Software - Application': '응용 소프트웨어',
    'Utilities - Regulated Electric': '전력 유틸리티', 'Aerospace & Defense': '항공우주·방산',
    'Semiconductors': '반도체', 'Semiconductor Equipment & Materials': '반도체 장비·소재',
    'Specialty Industrial Machinery': '산업 기계', 'Diagnostics & Research': '진단·연구',
    'Asset Management': '자산운용', 'Oil & Gas Midstream': '송유·가스관', 'Biotechnology': '바이오',
    'Banks - Regional': '지역 은행', 'Banks - Diversified': '대형 은행', 'Oil & Gas E&P': '석유·가스 탐사',
    'Drug Manufacturers - General': '대형 제약', 'Medical Devices': '의료기기', 'Credit Services': '카드·신용',
    'Capital Markets': '증권·투자은행', 'Specialty Chemicals': '특수 화학', 'Computer Hardware': '컴퓨터 하드웨어',
    'Financial Data & Stock Exchanges': '거래소·금융 데이터', 'Insurance - Property & Casualty': '손해보험',
    'Communication Equipment': '통신장비', 'Healthcare Plans': '건강보험', 'Restaurants': '외식',
    'REIT - Specialty': '특수 리츠', 'Internet Retail': '온라인 유통', 'Discount Stores': '할인점',
    'Household & Personal Products': '생활용품', 'Information Technology Services': 'IT 서비스',
    'Electronic Components': '전자부품', 'Telecom Services': '통신서비스', 'Medical Instruments & Supplies': '의료 소모품',
    'Travel Services': '여행', 'Insurance Brokers': '보험 중개', 'Integrated Freight & Logistics': '물류',
    'Scientific & Technical Instruments': '계측기기', 'Auto Manufacturers': '자동차', 'Insurance - Diversified': '종합 보험',
    'Beverages - Non-Alcoholic': '음료', 'Entertainment': '엔터테인먼트', 'Railroads': '철도',
    'Electrical Equipment & Parts': '전기장비', 'Engineering & Construction': '건설·엔지니어링',
    'Specialty Business Services': '기업 서비스', 'Oil & Gas Equipment & Services': '유전 서비스',
    'Specialty Retail': '전문 소매', 'Packaging & Containers': '포장재', 'Internet Content & Information': '인터넷 플랫폼',
    'Oil & Gas Integrated': '석유 메이저', 'Farm & Heavy Construction Machinery': '농기계·중장비',
    'REIT - Industrial': '물류 리츠', 'Medical Distribution': '의약품 유통', 'Oil & Gas Refining & Marketing': '정유',
    'Lodging': '호텔', 'Utilities - Independent Power Producers': '발전 사업자', 'Building Products & Equipment': '건축자재',
    'Industrial Distribution': '산업재 유통', 'Insurance - Life': '생명보험', 'Steel': '철강',
    'Home Improvement Retail': '주택용품 소매', 'Consumer Electronics': '가전', 'Tobacco': '담배',
    'Utilities - Diversified': '종합 유틸리티', 'Utilities - Regulated Gas': '가스 유틸리티',
    'Gold': '금광', 'Copper': '구리', 'Chemicals': '화학', 'Agricultural Inputs': '비료·농자재',
    'Packaged Foods': '가공식품', 'Apparel Retail': '의류 소매', 'Residential Construction': '주택 건설',
    'REIT - Residential': '주거 리츠', 'REIT - Retail': '상업 리츠', 'REIT - Healthcare Facilities': '헬스케어 리츠',
    'Waste Management': '폐기물', 'Rental & Leasing Services': '렌탈·리스', 'Airlines': '항공사',
    'Trucking': '트럭 운송', 'Security & Protection Services': '보안', 'Staffing & Employment Services': '인력 서비스',
    'Consulting Services': '컨설팅', 'Advertising Agencies': '광고', 'Electronic Gaming & Multimedia': '게임',
    'Leisure': '레저', 'Resorts & Casinos': '카지노·리조트', 'Auto Parts': '자동차 부품',
    'Medical Care Facilities': '병원', 'Drug Manufacturers - Specialty & Generic': '특수·제네릭 제약',
    'Conglomerates': '복합기업', 'Tools & Accessories': '공구', 'Building Materials': '건자재',
    'Solar': '태양광', 'Uranium': '우라늄', 'Mortgage Finance': '모기지', 'Insurance - Reinsurance': '재보험',
    'Apparel Manufacturing': '의류', 'Footwear & Accessories': '신발·잡화', 'Grocery Stores': '식료품점',
    'Food Distribution': '식품 유통', 'Beverages - Brewers': '맥주', 'Beverages - Wineries & Distilleries': '주류',
    'Confectioners': '제과', 'Pollution & Treatment Controls': '환경 설비', 'Metal Fabrication': '금속 가공',
    'Personal Services': '개인 서비스', 'Education & Training Services': '교육', 'Publishing': '출판',
    'Broadcasting': '방송', 'Health Information Services': '헬스케어 IT', 'Marine Shipping': '해운',
    'Airports & Air Services': '공항 서비스', 'Thermal Coal': '석탄', 'Oil & Gas Drilling': '시추',
    'Other Industrial Metals & Mining': '비철금속', 'Aluminum': '알루미늄', 'Lumber & Wood Production': '목재',
    'Real Estate Services': '부동산 서비스', 'Shell Companies': '스팩', 'Pharmaceutical Retailers': '약국',
    'Department Stores': '백화점', 'Luxury Goods': '명품', 'Recreational Vehicles': '레저 차량',
    'Furnishings, Fixtures & Appliances': '가구·가전', 'Electronics & Computer Distribution': '전자 유통',
}

SEC_KO = {'Technology': '기술', 'Financial Services': '금융', 'Healthcare': '헬스케어', 'Consumer Cyclical': '경기소비재',
          'Communication Services': '통신서비스', 'Industrials': '산업재', 'Consumer Defensive': '필수소비재', 'Energy': '에너지',
          'Basic Materials': '소재', 'Real Estate': '부동산', 'Utilities': '유틸리티'}

# 대형주 한국어 이름 — 화면 가독(나머지는 티커)
NAME_KO = {'NVDA': '엔비디아', 'MSFT': '마이크로소프트', 'AAPL': '애플', 'GOOGL': '알파벳', 'GOOG': '알파벳C',
           'AMZN': '아마존', 'META': '메타', 'AVGO': '브로드컴', 'TSLA': '테슬라', 'BRK-B': '버크셔', 'BRK-A': '버크셔',
           'JPM': 'JP모건', 'WMT': '월마트', 'LLY': '일라이릴리', 'V': '비자', 'ORCL': '오라클', 'MA': '마스터카드',
           'NFLX': '넷플릭스', 'XOM': '엑슨모빌', 'COST': '코스트코', 'JNJ': '존슨앤존슨', 'HD': '홈디포',
           'PG': 'P&G', 'BAC': '뱅크오브아메리카', 'ABBV': '애브비', 'PLTR': '팔란티어', 'AMD': 'AMD', 'KO': '코카콜라',
           'CVX': '셰브론', 'UNH': '유나이티드헬스', 'CSCO': '시스코', 'IBM': 'IBM', 'MU': '마이크론', 'INTC': '인텔',
           'TSM': 'TSMC', 'ASML': 'ASML', 'CRM': '세일즈포스', 'ADBE': '어도비', 'QCOM': '퀄컴', 'TXN': '텍사스인스트루먼트',
           'GS': '골드만삭스', 'MS': '모건스탠리', 'WFC': '웰스파고', 'DIS': '디즈니', 'MCD': '맥도날드',
           'PEP': '펩시', 'NKE': '나이키', 'BA': '보잉', 'CAT': '캐터필러', 'GE': 'GE에어로', 'LMT': '록히드마틴',
           'UBER': '우버', 'SHOP': '쇼피파이', 'ARM': 'ARM', 'ANET': '아리스타', 'NOW': '서비스나우', 'INTU': '인튜이트',
           'ISRG': '인튜이티브서지컬', 'PM': '필립모리스', 'T': 'AT&T', 'VZ': '버라이즌', 'MRK': '머크', 'PFE': '화이자',
           'AMAT': '어플라이드머티리얼즈', 'LRCX': '램리서치', 'KLAC': 'KLA', 'COIN': '코인베이스', 'HOOD': '로빈후드',
           'APP': '앱러빈', 'MSTR': '스트래티지', 'SMCI': '슈퍼마이크로', 'DELL': '델', 'VRT': '버티브'}


def _j(p):
    try:
        return json.load(open(os.path.join(BASE, p), encoding='utf-8'))
    except Exception:
        return {}


def _r(v, n=2):
    return None if v is None or v != v else round(float(v), n)


# ── 야간장(2026-12-06~) 방어 ────────────────────────────────────────────────
# 나스닥·NYSE Arca 가 2026-12-06 일요일 21:00 ET 부터 **23시간 거래**를 시작했다
# (야간 세션 21:00~04:00 ET = 한국 11:00~18:00). 그 전에는 한국 낮 시간에 미국 거래가
# 아예 없어서 '진행 중인 봉' 이 생길 수 없었다 — **이제는 생길 수 있다.**
#
# 공식 종가·종가 단일가는 여전히 16:00 ET 다. 야간 체결은 **다음 거래일**에 붙는다.
# 그래서 16:00 ET 전에 받은 '오늘 봉' 은 종가가 아니라 **진행 중인 값**이다. 그걸 종가로
# 쓰면 등락률·신고가·시장 폭이 전부 조용히 틀린다(한국 쪽은 live/bot.last_closes 가
# 처음부터 '오늘 진행 중 봉 제외' 를 하고 있었다 — 미국에도 같은 걸 넣는다).
#
# 정기 실행(21:30 UTC = 16:30 ET)은 원래 안전하다. 이 방어는 **미리보기·수동 실행**을 위한
# 것이다 — cron 에 기대면 아무 때나 돌리는 날 틀린 숫자가 나간다.
US_CLOSE_ET = (16, 5)        # 16:00 종가 + 집계 여유 5분


def _drop_live_bar(frames: dict, now=None) -> str:
    """미국 일봉에서 **아직 안 끝난 오늘 봉**을 떼어 낸다. 돌려주는 건 로그 한 줄('' = 뗀 것 없음)."""
    import pandas as pd
    try:
        from zoneinfo import ZoneInfo
        import datetime as dt
        et = now or dt.datetime.now(ZoneInfo('America/New_York'))
    except Exception:
        return ''                                  # 시간대를 모르면 건드리지 않는다
    c = frames.get('Close')
    if c is None or not len(c):
        return ''
    last = pd.Timestamp(c.index[-1]).date()
    if last != et.date():
        return ''                                  # 오늘 봉이 아예 없다 — 정상
    if (et.hour, et.minute) >= US_CLOSE_ET:
        return ''                                  # 종가가 확정됐다 — 그대로 쓴다
    for k, v in frames.items():
        if v is not None and len(v) and pd.Timestamp(v.index[-1]).date() == last:
            frames[k] = v.iloc[:-1]
    return (f'  미국 일봉: {last} 봉은 아직 장중({et:%H:%M} ET · 종가 16:00)이라 뺐다 '
            f'— 야간장(21:00~04:00 ET)이 생겨 한국 낮에도 진행 중 봉이 온다')


def _dl(syms, days=460, batch=100):
    """Yahoo 일봉 — 100종씩 끊어 받는다(한 번에 수백 종은 중간에 끊긴 적이 있다, price_store 문서)."""
    import pandas as pd
    import yfinance as yf
    # 2026-12-22 — 1년 → 약 15개월: 30거래일 전의 '직전 252일 고가'까지 있어야 신고가 추이를 그린다
    start = str((pd.Timestamp.now() - pd.Timedelta(days, 'D')).date())
    parts = {k: [] for k in ('Close', 'High', 'Low', 'Volume')}   # Low = 52주 신저가(2026-11-26)
    for i in range(0, len(syms), batch):
        try:
            d = yf.download(list(syms[i:i + batch]), start=start, interval='1d', progress=False,
                            auto_adjust=False, threads=True)
            for k in parts:
                if k in d:
                    parts[k].append(d[k])
        except Exception as e:
            print('  Yahoo 묶음 실패:', str(e)[:80])
    return {k: (pd.concat(v, axis=1) if v else pd.DataFrame()) for k, v in parts.items()}


def _trend_res(close, rule, n):
    """주간(W-FRI)·월간(ME) 상승 비율 — 그 기간 마지막 종가 기준 등락. 2026-11-15 기간 전환."""
    cc = close.resample(rule).last()
    r = cc.pct_change(fill_method=None) * 100
    out = []
    for dt, row in r.iloc[-(n + 1):].iterrows():
        v = row.dropna()
        if len(v) < 0.8 * close.shape[1]:
            continue
        out.append(dict(date=str(min(dt, close.index[-1]).date()),          # 진행 중인 주·달은 미래 말일 대신 최근 거래일
                        up=int((v > 0).sum()), down=int((v < 0).sum()), flat=int((v == 0).sum())))
    return out[-n:]


def _trend(close, n=30):
    """상승 비율 — 최근 n거래일. 그날 값이 있는 종목이 80% 미만인 날(휴장·결측)은 뺀다."""
    r = close.pct_change(fill_method=None) * 100
    out = []
    for dt, row in r.iloc[-(n + 5):].iterrows():
        v = row.dropna()
        if len(v) < 0.8 * close.shape[1]:
            continue
        out.append(dict(date=str(dt.date()), up=int((v > 0).sum()), down=int((v < 0).sum()), flat=int((v == 0).sum())))
    return out[-n:]


def _hilo_hist(c, h, lo, n=30):
    """일별 52주 신고가(종가 기준)·신저가(저가 기준) 종목 수 — 최근 n거래일. **마지막 값 = 카드의 '52주 신고가 N종'**(_view k=1 과 같은 식).
    그날의 직전 이력이 252거래일보다 짧으면 상장이 짧은 종목이 아니라 **받은 자료가 짧은 것**이라 그 날은 뺀다."""
    if lo is None or len(c) < 60:
        return []
    hh, ll = h.reindex(index=c.index, columns=c.columns), lo.reindex(index=c.index, columns=c.columns)
    pm, pl = hh.rolling(252, min_periods=1).max().shift(1), ll.rolling(252, min_periods=1).min().shift(1)
    nh = (c >= pm) & (hh >= pm) & (hh.rolling(253, min_periods=1).count() >= 30)
    nl = (ll <= pl) & (ll.rolling(253, min_periods=1).count() >= 30)
    out = []
    for i in range(max(len(c) - n, 0), len(c)):
        if i < 252 and i != len(c) - 1:
            continue
        if c.iloc[i].notna().mean() < 0.8:
            continue
        out.append(dict(date=str(c.index[i].date()), hi=int(nh.iloc[i].sum()), lo=int(nl.iloc[i].sum())))
    return out


_LIM = {1: 60, 5: 100, 21: 200}     # 기간 수익률 상한(%) — 넘으면 분할·시세 오류 의심으로 순위에서 뺀다
# ⭐ 2026-12-15 — 한국은 **시장이 정한 상한이 ±30%** 다. 60%는 그 두 배라 불가능한 값이 통과했다.
#   실제 사고: 바이오비쥬(489460)가 12-10~12-15 쇼츠·종합 탭에 매일 '상승 상위 1위'로 나갔다
#   (+41.2% / +42.7% / +45.6%). 네이버 실측은 -0.75% / +0.92% / +2.09% 였다.
#   원인은 이 모듈이 읽는 **야후 시세가 12-03~12-14 내내 13,170 으로 멈춰 있다가** 12-15 에
#   19,180 으로 뛴 것. 19,180/13,170-1 = +45.6% — 화면 숫자와 정확히 같다.
#   ⚠️ 미국에는 가격제한폭이 없다(12-14 SFIX +55.4% 는 진짜다). 그래서 **시장별로** 나눈다.
_LIM_KR = {1: 31, 5: 100, 21: 200}
# 멈춘 시세를 잡는 두 번째 그물 — 상한만으로는 30% 안쪽으로 뛰는 경우를 못 잡는다.
#   직전 거래일들이 **한 값으로 붙어 있다가** 오늘 크게 뛰면, 거래가 없던 게 아니라 수집이 멈춘 것이다.
_FROZEN_N, _FROZEN_JUMP = 5, 15.0
PERIODS = (('d1', 1), ('w1', 5), ('m1', 21))


def _view(c, h, v, meta, k, big, amt_fmt, mc_div, sec_of, min_sec=3, hm_of=None, themes_of=None, lo=None,
          min_theme=5, lim=None):
    """k거래일 수익률로 본 시장 내부 — 일간(k=1)·주간(5)·월간(21) 같은 모양. 2026-11-14.
    meta {sym: (이름, 시총)} · big = 대형주 sym 집합(상승·하락 상위는 대형주에서만) · amt_fmt(거래대금) → 글자."""
    import pandas as pd
    if len(c) <= k + 1:
        return {}
    r = ((c.iloc[-1] / c.iloc[-1 - k] - 1) * 100).dropna()
    r = r[[s for s in r.index if s in meta]]
    r = r[r.abs() <= (lim or _LIM)[k]]
    if len(r) < 50:
        return {}
    nm = lambda s: meta[s][0]
    dv = (c.iloc[-k:] * v.reindex(columns=c.columns).iloc[-k:]).sum().reindex(r.index).fillna(0)   # 기간 합계 거래대금
    rank = dv.rank(ascending=False, method='first')
    rows = pd.DataFrame(dict(sym=r.index, ret=r.values, mc=[float(meta[s][1]) for s in r.index],
                             ind=[sec_of(s) for s in r.index]))
    sectors = []
    for ind, g in rows[rows['ind'].notna()].groupby('ind'):
        if len(g) < min_sec:
            continue
        g = g.sort_values('mc', ascending=False)
        w = g['mc'] / g['mc'].sum()
        sectors.append(dict(name=ind, n=len(g), ret=_r((g['ret'] * w).sum(), 1), lead=nm(g.iloc[0]['sym']),
                            lead_ret=_r(g.iloc[0]['ret'], 1),
                            members=[dict(name=nm(x.sym), sym=x.sym, ret=_r(x.ret, 1)) for x in g.head(20).itertuples()]))
    sectors.sort(key=lambda x: -x['ret'])
    # 히트맵(2026-11-15) — 시총 상위 300, 묶음 = hm_of(sym)(미국 Yahoo sector 11 · 한국 네이버 업종 16)
    heat = [dict(name=nm(x.sym), sym=x.sym, sec=(hm_of(x.sym) if hm_of else x.ind) or '기타',
                 mc=_r(x.mc / mc_div, 1), ret=_r(x.ret, 1))
            for x in rows.sort_values('mc', ascending=False).head(300).itertuples()]
    themes = _themes(r, nm, themes_of, min_theme) if themes_of else {}
    mega = [dict(name=nm(x.sym), sym=x.sym, ret=_r(x.ret, 1), mc=_r(x.mc / mc_div, 0 if mc_div == 1e9 else 1))
            for x in rows.sort_values('mc', ascending=False).head(10).itertuples()]
    hh = h.reindex(columns=c.columns)
    nh = []
    if len(hh) > 60:
        cur, prev = hh.iloc[-k:].max(), hh.iloc[-252 - k:-k].max()
        cnt = hh.iloc[-252 - k:].notna().sum()
        for s in r.index:
            if cur.get(s) == cur.get(s) and prev.get(s) == prev.get(s) and cur[s] >= prev[s] and cnt[s] >= 30:
                nh.append(dict(name=nm(s), sym=s, ret=_r(r[s], 1), young=bool(cnt[s] < 240), _a=float(dv[s]),
                               close_high=bool(c[s].iloc[-1] >= prev[s])))
        nh.sort(key=lambda x: -x['_a'])
    # 2026-12-22 — 일간(k=1)은 종가 신고가와 '장중에 찍고 반전'을 가른다(market_report.kr_movers 와 같은 뜻).
    #   12-17 부터 kr_snapshot 이 이 dict 를 재료로 쓰는데 장중 고가 기준만 있어, 내린 종목
    #   (라온시큐어 -8.1% · 진양화학 -1.6%)이 '종가 52주 신고가' 로 나갔다(known_answers 단일 스냅샷).
    if k == 1:
        _cn = [x for x in nh if x['close_high']]
        _rv = [x for x in nh if not x['close_high']]
        nh_d = dict(n=len(_cn), n_intraday=len(nh), n_reversed=len(_rv), label='종가 52주 신고가', basis='close',
                    top=_cn[:8], reversed_top=_rv[:5])
    else:
        nh_d = dict(n=len(nh), top=nh[:8])
    # 2026-11-26 52주 신저가(오늘) — 신고가와 같은 규칙의 거울(그 기간 저가 ≤ 직전 252일 저가, 30거래일+ 이력)
    nl = []
    if lo is not None:
        ll = lo.reindex(columns=c.columns)
        if len(ll) > 60:
            curl, prevl = ll.iloc[-k:].min(), ll.iloc[-252 - k:-k].min()
            cntl = ll.iloc[-252 - k:].notna().sum()
            for s in r.index:
                if curl.get(s) == curl.get(s) and prevl.get(s) == prevl.get(s) and curl[s] <= prevl[s] and cntl[s] >= 30:
                    nl.append(dict(name=nm(s), sym=s, ret=_r(r[s], 1), _a=float(dv[s])))
            nl.sort(key=lambda x: -x['_a'])
    bg = rows[rows['sym'].isin(big)].sort_values('ret')
    row = lambda x: dict(name=nm(x.sym), sym=x.sym, ret=_r(x.ret, 1))
    hot = [dict(name=nm(s), sym=s, ret=_r(r[s], 1), tag=f"거래대금 {int(rank[s])}위", _a=float(dv[s]))
           for s in r.index if r[s] >= 7 * (1 if k == 1 else 2 if k == 5 else 4)]
    hot.sort(key=lambda x: -x['_a'])
    strip = lambda L: [{a: b for a, b in x.items() if a != '_a'} for x in L]
    return dict(asof=str(c.index[-1].date()), since=str(c.index[-1 - k].date()), k=k, universe=int(len(r)),
                breadth_all=dict(up=int((r > 0).sum()), down=int((r < 0).sum()), flat=int((r == 0).sum())),
                big_n=int(len(bg)), breadth_up=(round(float((bg['ret'] > 0).mean() * 100)) if len(bg) else None),
                sectors=sectors, megacaps=mega, new_high_52w={**nh_d, 'universe': int(len(r)), 'top': strip(nh_d['top']), **({'reversed_top': strip(nh_d['reversed_top'])} if 'reversed_top' in nh_d else {})},
                **({'new_low_52w': dict(n=len(nl), universe=int(len(r)), top=strip(nl[:8]))} if lo is not None else {}),
                featured=strip(hot[:8]), top=[row(x) for x in bg[::-1].head(8).itertuples()],
                bottom=[row(x) for x in bg.head(8).itertuples()],
                turnover_top=[dict(name=nm(s), sym=s, ret=_r(r[s], 1), tag=amt_fmt(dv[s]))
                              for s in dv.sort_values(ascending=False).index[:8]],
                turnover_txt=amt_fmt(float(dv.sum())), heatmap=heat, **themes)


_THEME_SKIP = ('스팩', 'SPAC', '우선주')


def _themes(r, nm, themes_of, min_theme=5):
    """한국 테마(네이버 테마 구성, data/sector_detail.json) 기간 수익률 — 구성 종목 단순 평균. 일간판(market_report.kr_themes)과 같은 정의.
    2026-11-15: 주간·월간에도 테마가 보이게."""
    th = {}
    for s_ in r.index:
        for t in themes_of(s_) or []:
            if not any(x in t for x in _THEME_SKIP):
                th.setdefault(t, []).append(s_)
    rows = []
    for t, ss in th.items():
        if len(ss) < min_theme:
            continue
        rets = [float(r[x]) for x in ss]
        lead = sorted(ss, key=lambda x: -r[x])[:3]
        rows.append(dict(name=t.split('(')[0].strip()[:16], n=len(ss), ret=_r(sum(rets) / len(rets), 1),
                         up=sum(1 for v in rets if v > 0), lead=[dict(name=nm(x), sym=x, ret=_r(r[x], 1)) for x in lead]))
    rows.sort(key=lambda x: -x['ret'])
    seen, uniq = set(), []
    for x in rows:
        if x['name'] not in seen:
            seen.add(x['name']); uniq.append(x)
    return dict(themes_top=uniq[:6], themes_bottom=uniq[::-1][:4])


def _clean(c):
    c = c.dropna(how='all')
    if len(c) and c.iloc[-1].notna().mean() < 0.8:      # 마지막 줄이 반쪽(장중·결측)이면 전날까지
        c = c.iloc[:-1]
    return c


def _common(c, lim=None):
    """2026-11-15 — 일·주·월 **같은 종목 집합**. 옛: 기간마다 '기준일 종가가 있는 종목'이 달라 2,619 / 2,638 / 2,639 처럼 어긋났다.
    조건: 오늘·1일 전·5일 전·21일 전 종가가 모두 있고, 기간 수익률이 상한(lim, 기본 _LIM) 안 —
    상장 1개월 미만·시세 오류 종목은 셋 다에서 빠진다. 한국은 시장 상한에 맞춘 `_LIM_KR` 을 받는다."""
    lim = lim or _LIM
    if len(c) < 23:
        return list(c.columns)
    ok = c.iloc[[-1, -2, -6, -22]].notna().all()
    for k in (1, 5, 21):
        rr = (c.iloc[-1] / c.iloc[-1 - k] - 1) * 100
        ok &= rr.abs() <= lim[k]
    # 멈춘 시세 — 직전 N거래일 종가가 한 값으로 붙어 있는데 오늘만 크게 뛰면 수집 결손이다.
    #   바이오비쥬(2026-12-15)가 정확히 이 꼴이었다. 값의 **크기**가 아니라 **모양**으로 잡는다.
    if len(c) >= _FROZEN_N + 1:
        frozen = c.iloc[-(_FROZEN_N + 1):-1].nunique(dropna=True) == 1
        jump = ((c.iloc[-1] / c.iloc[-2] - 1) * 100).abs() >= _FROZEN_JUMP
        ok &= ~(frozen & jump).reindex(ok.index).fillna(False)
    return [s for s in c.columns if ok.get(s, False)]


def _pack(c, h, v, meta, big, amt_fmt, mc_div, sec_of, n_hist, hm_of=None, themes_of=None, lo=None,
          min_theme=5, lim=None):
    c = c[_common(c, lim)]
    views = {p: _view(c, h.loc[:c.index[-1]], v.loc[:c.index[-1]], meta, k, big, amt_fmt, mc_div, sec_of,
                      hm_of=hm_of, themes_of=themes_of, min_theme=min_theme, lim=lim,
                      lo=None if lo is None else lo.loc[:c.index[-1]]) for p, k in PERIODS}
    out = dict(views.get('d1') or {})
    if not out:
        return {}
    out['periods'] = {p: views[p] for p in ('w1', 'm1') if views.get(p)}
    bc = c[[s for s in c.columns if s in big]]
    out['breadth_hist'] = _trend(bc, n_hist)
    out['hilo_hist'] = _hilo_hist(c, h.loc[:c.index[-1]], None if lo is None else lo.loc[:c.index[-1]], n_hist)
    out['breadth_hist_w'] = _trend_res(bc, 'W-FRI', 26)      # 2026-11-15 기간 전환 — 주간 26주
    out['breadth_hist_m'] = _trend_res(bc, 'ME', 12)         # 월간 12개월
    out['hist_universe'] = int(bc.shape[1])
    return out


_US_THEME_MEMO = {}


def us_theme_map() -> dict:
    """미국 테마 — 종목 → 테마 이름들. 원천 `data/us_themes.json` (직접 만든 목록, 2026-12-07).

    왜 직접 만드나
      한국은 네이버 테마를 그대로 쓴다. 미국에는 그만한 무료 공개 테마 분류가 없다.
      업종(Yahoo industry)은 '산업' 이지 '테마' 가 아니다 — 원자력·양자컴퓨팅·비만치료제처럼
      업종을 가로지르는 돈의 흐름은 업종 분류로는 안 보인다.

    한계(먼저 적는다)
      · 손으로 고른 목록이라 **빠진 테마·빠진 종목이 있다.** 유지보수가 필요하다.
      · 유니버스가 SEC 공시 미국 상장사라 외국기업 ADR(TSM·ASML·NVO·ARM 등)은 빠진다.
        'AI 반도체' 에 TSM 이 없는 건 테마 정의가 아니라 유니버스 한계다.
      · 종목 수가 적은 테마는 평균이 흔들린다 — 그래서 화면에 **종목 수를 같이 찍는다.**
    """
    if _US_THEME_MEMO:
        return _US_THEME_MEMO
    src = _j('data/us_themes.json') or {}
    for th, syms in src.items():
        if th.startswith('__'):
            continue
        for t in syms or []:
            _US_THEME_MEMO.setdefault(str(t).upper(), []).append(th)
    return _US_THEME_MEMO


def _thin_days(c, last_n=25) -> list:
    """끝 last_n 거래일 가운데 줄이 없거나 종목 80% 미만만 값이 있는 날."""
    import us_days as U
    ix = c.index[-last_n:]
    thin = [x.date() for x in ix if c.loc[x].notna().mean() < 0.8 and x.weekday() < 5 and x.date() not in U.holidays(x.year)]
    return sorted(set(thin + U.missing(c)))


def _refill_us(d, c, dl=None):
    """2026-12-24 — 빠진 날이 있으면 최근 구간만 다시 받아 메운다. 그래도 최근 6거래일이 비면 (d, None):
    한 칸 밀린 등락률을 '오늘' 로 내지 않고, 부르는 쪽이 1주 기준 예비 자료로 내려가 그렇게 적는다."""
    thin = _thin_days(c)
    if not thin:
        return d, c
    print(f"  미국 일봉에 빠진 날 {[str(x) for x in thin]} — 최근 구간을 다시 받는다")
    e = (dl or _dl)(list(c.columns), days=45)
    _drop_live_bar(e)
    d = {k: (v.combine_first(e[k]) if k in e and len(e[k]) else v) for k, v in d.items()}
    c = _clean(d['Close'])
    left = [x for x in _thin_days(c, 7)]
    if left:
        print(f"::warning::미국 시장 내부 생략: 다시 받아도 {[str(x) for x in left]} 가 비었다(하루 등락을 낼 수 없다)")
        return d, None
    return d, c


def us_internals(top_n=None, n_hist=30):      # 2026-11-27 모수 통일 — None = 전 종목(시총 $3억+). 옛 상위 500/1500
    """미국 — 유니버스 = perf_latest 미국 전 종목(시총 $3억+, NYSE·나스닥·AMEX ≈ 2,600종). 2026-11-14 확대(옛: 상위 500만).
    시장 폭·업종·신고가·거래대금은 전 종목, 상승·하락 상위·상승 비율 추이는 시총 상위 500(≈ S&P500)."""
    p = _j('results/perf_latest.json')
    us = sorted([s for s in p.get('stocks', []) if s.get('market') == 'US' and s.get('marcap')], key=lambda s: -s['marcap'])
    if len(us) < 100:
        print(f'  미국 시장 내부 생략: perf_latest 미국 {len(us)}종(<100)')
        return {}
    sd = (_j('data/sector_detail.json') or {}).get('us') or {}
    d = _dl([s['sym'] for s in us])
    msg = _drop_live_bar(d)                 # 야간장 — 아직 안 끝난 오늘 봉을 종가로 쓰지 않는다
    if msg:
        print(msg)
    c = _clean(d['Close'])
    if c.empty or len(c) < 60:   # 2026-11-28 — 11-27 판에서 조용히 비었다(오늘의 시장·히트맵 미국 공백). 이유를 남기고 50종씩 한 번 더
        print(f"  미국 시장 내부: 1차 일봉 {c.shape} — 50종씩 재시도")
        d = _dl([s['sym'] for s in us], batch=50)
        _drop_live_bar(d)
        c = _clean(d['Close'])
        if c.empty or len(c) < 60:
            print(f"  미국 시장 내부 생략: 일봉 {c.shape}(Yahoo)")
            return {}
    d, c = _refill_us(d, c)
    if c is None:
        return {}
    # 2026-11-15 이름 통일 — 미국은 전부 **티커**(옛: 70종만 한글 → '엔비디아'와 'CBRS'가 섞였다)
    meta = {s['sym']: (s['sym'], s['marcap']) for s in us if s['sym'] in c.columns}
    have = [s['sym'] for s in us if s['sym'] in c.columns and c[s['sym']].iloc[-1] == c[s['sym']].iloc[-1]]
    big = set(have if top_n is None else have[:top_n])                              # 값이 있는 종목으로 정확히 top_n(옛: 결측 1종 → 499)
    ind = lambda s: (lambda x: IND_KO.get(x, x) if x else None)((sd.get(s) or {}).get('industry'))
    fmt = lambda a: f"${a / 1e9:,.1f}B"
    hm = lambda s: SEC_KO.get((sd.get(s) or {}).get('sector'), (sd.get(s) or {}).get('sector'))
    _tm = us_theme_map()
    out = _pack(c, d['High'], d['Volume'], meta, big, fmt, 1e9, ind, n_hist, hm_of=hm,
                themes_of=lambda sy: _tm.get(sy), min_theme=3,
                lo=d['Low'] if 'Low' in d else None)
    if out:
        out['basis'] = 'd1'
    return out


def us_internals_from_artifacts(n_hist=30):
    """미국 시장 내부를 **이미 있는 산출물**로 만든다 — Yahoo 없이 (2026-12-01).

    왜 필요한가
      `us_internals()` 는 Yahoo 에서 미국 전 종목(2,622종) 일봉을 받는다. 실측으로
      **2026-10-22 ~ 11-27 판 26개가 전부 빈 값**이었다 — `try/except` 가 print 만 하고
      `return {}` 도 조용해서 한 달 넘게 아무도 몰랐다. 그 사이 미국판 쇼츠 1~2컷과
      대시보드 '오늘의 시장 — 미국' 이 비어 있었다.

    무엇으로 만드나 (전부 레포에 커밋된 산출물)
      · `results/perf_latest.json`  종목별 시총·수익률 → 히트맵·업종·상승 비율·특징주
      · `data/sector_detail.json`   종목 → 섹터·산업
      · `results/us_breadth_log.json` 하루 한 줄씩 쌓는 상승 비율(아래 `breadth_log_us`)

    ⚠️ **기준이 다르다.** perf_latest 는 주간(ret_1w)이 정본이라 이 판의 수익률은 **1주**다.
       한국판(일간)과 숫자를 나란히 놓지 말 것 — `basis='w1'` 로 표시하고, 쓰는 쪽(쇼츠 카드)은
       화면에 '최근 1주' 라고 적는다. 섞으면 2026-11-23 ui_home 분모 사고와 같은 일이 난다.
    """
    p_ = _j('results/perf_latest.json')
    us = [s_ for s_ in (p_.get('stocks') or [])
          if s_.get('market') == 'US' and s_.get('marcap') and s_.get('ret_1w') is not None]
    if len(us) < 100:
        return {}
    sd = (_j('data/sector_detail.json') or {}).get('us') or {}
    sec_of = lambda sym: SEC_KO.get((sd.get(sym) or {}).get('sector'), (sd.get(sym) or {}).get('sector'))
    us.sort(key=lambda s_: -s_['marcap'])
    rets = [float(s_['ret_1w']) for s_ in us]
    up = sum(1 for r in rets if r > 0)
    dn = sum(1 for r in rets if r < 0)

    # 업종 — 시총가중 평균(한국판 sectors 와 같은 뜻)
    grp = {}
    for s_ in us:
        k_ = sec_of(s_['sym'])
        if not k_:
            continue
        g = grp.setdefault(k_, dict(name=k_, n=0, w=0.0, wr=0.0, lead=None, lead_ret=None))
        g['n'] += 1
        g['w'] += s_['marcap']
        g['wr'] += s_['marcap'] * float(s_['ret_1w'])
        if g['lead_ret'] is None or s_['marcap'] > (g.get('_lw') or 0):
            g['lead'], g['lead_ret'], g['_lw'] = s_['sym'], _r(s_['ret_1w'], 1), s_['marcap']
    sectors = sorted([dict(name=g['name'], n=g['n'], ret=_r(g['wr'] / g['w'], 1),
                           lead=g['lead'], lead_ret=g['lead_ret'])
                      for g in grp.values() if g['w'] and g['n'] >= 3], key=lambda x: -x['ret'])

    top300 = us[:300]
    heat = [dict(name=s_['sym'], sym=s_['sym'], sec=sec_of(s_['sym']) or '기타',
                 mc=_r(s_['marcap'] / 1e9, 1), ret=_r(s_['ret_1w'], 1)) for s_ in top300]
    big = us[:500]
    byret = sorted(big, key=lambda s_: -float(s_['ret_1w']))
    row = lambda s_: dict(name=s_['sym'], sym=s_['sym'], ret=_r(s_['ret_1w'], 1))
    nh = [s_ for s_ in us if s_.get('new_high')]
    # 테마 — 구성 종목 단순 평균(한국판과 같은 정의). 원천 data/us_themes.json.
    _tm = us_theme_map()
    _th = {}
    for s_ in us:
        for t in _tm.get(s_['sym'], ()):
            _th.setdefault(t, []).append(s_)
    _trow = []
    for t, ss in _th.items():
        if len(ss) < 3:
            continue
        rr = [float(x['ret_1w']) for x in ss]
        ld = sorted(ss, key=lambda x: -float(x['ret_1w']))[:3]
        _trow.append(dict(name=t, n=len(ss), ret=_r(sum(rr) / len(rr), 1),
                          up=sum(1 for v in rr if v > 0), lead=[row(x) for x in ld]))
    _trow.sort(key=lambda x: -x['ret'])
    return dict(
        themes_top=_trow[:6], themes_bottom=_trow[::-1][:4],
        asof=str(p_.get('date') or '')[:10], since=None, k=5, universe=len(us),
        breadth_all=dict(up=up, down=dn, flat=len(us) - up - dn),
        big_n=len(big),
        breadth_up=round(sum(1 for s_ in big if float(s_['ret_1w']) > 0) / len(big) * 100) if big else None,
        sectors=sectors, megacaps=[row(s_) for s_ in us[:8]],
        new_high_52w=dict(n=len(nh), universe=len(us), top=[row(s_) for s_ in nh[:8]]),
        new_low_52w=dict(n=sum(1 for s_ in us if (s_.get('dist52') or 0) <= -60), universe=len(us), top=[]),
        # 특징주 = **많이 움직인** 대형주(한국판은 거래대금 상위). 시총 상위를 그대로 쓰면
        #   AAPL·MSFT 가 매일 나와 '특징'이 아니다(2026-12-01).
        featured=[dict(**row(s_), tag=f'주간 상승률 {i}위') for i, s_ in enumerate(byret[:6], 1)],
        top=[row(s_) for s_ in byret[:8]], bottom=[row(s_) for s_ in byret[-8:][::-1]],
        turnover_top=[], turnover_txt=None, heatmap=heat,
        breadth_hist=breadth_log_us(str(p_.get('date') or '')[:10], up, dn, len(us) - up - dn, n_hist),
        hist_universe=len(big),
        basis='w1', source='artifacts',      # ⚠️ 1주 기준 · Yahoo 판(basis='d1')과 섞지 말 것
    )


def breadth_log_us(today, up, down, flat, n_hist=30):
    """미국 상승 비율을 하루 한 줄씩 쌓는다 — `results/us_breadth_log.json`.

    한국은 `market_report.breadth_log` 가 같은 일을 한다(2026-11-12~). 미국은 없었다.
    처음에는 줄 수가 모자라 막대가 몇 개뿐이다 — **지어내지 않는다.** 쓰는 쪽이 개수를 보고
    '최근 N거래일' 로 적는다.
    """
    p_ = os.environ.get('MR_US_BREADTH_LOG') or os.path.join(BASE, 'results', 'us_breadth_log.json')
    try:
        log = _j(p_) or []
    except Exception:
        log = []
    if not today:
        return log[-n_hist:]
    log = [r for r in log if r.get('date') != today] + [dict(date=today, up=up, down=down, flat=flat)]
    log = sorted(log, key=lambda r: r['date'])[-400:]
    try:
        with open(p_, 'w', encoding='utf-8') as f:
            json.dump(log, f, ensure_ascii=False, indent=0)
    except Exception as e:
        print('  미국 상승 비율 로그 저장 실패:', str(e)[:80])
    return log[-n_hist:]


def kr_internals(n_hist=30):
    """한국 — 시총 1,000억+ (≈ 1,200종) 일봉으로 주간·월간 시장 내부 + 대형주(1조+) 상승 비율 추이.
    일간은 네이버 전 종목 시세(market_report.kr_stock_facts)가 정본 — 여기 d1 은 화면에서 쓰지 않는다."""
    import pandas as pd
    try:
        df = pd.read_csv(os.path.join(BASE, 'data', 'krx_listing_last.csv'), dtype={'Code': str})
        df['Marcap'] = pd.to_numeric(df['Marcap'], errors='coerce')
        df = df[(df['Marcap'] >= 1e11) & df['MarketId'].isin(['STK', 'KSQ'])].sort_values('Marcap', ascending=False)
        df['y'] = [f"{c.zfill(6)}.{'KS' if m == 'STK' else 'KQ'}" for c, m in zip(df['Code'], df['MarketId'])]
        d = _dl(df['y'].tolist())
        ren = dict(zip(df['y'], df['Code'].str.zfill(6)))
        c, h, v = (d[k].rename(columns=ren) for k in ('Close', 'High', 'Volume'))
        lo = d['Low'].rename(columns=ren) if 'Low' in d else None
        c = _clean(c)
        if c.empty or len(c) < 30:
            return {}
        meta = {r.Code.zfill(6): (r.Name, r.Marcap) for r in df.itertuples() if r.Code.zfill(6) in c.columns}
        big = set(c.columns)      # 2026-11-27 모수 통일 — 상승 비율·상승/하락 상위도 전 종목(시총 1,000억+). 옛 1조+
        smap = _j('data/sectors.json') or {}
        try:
            from market_report import _sec_short
        except Exception:
            _sec_short = lambda x: x
        ind = lambda s: (_sec_short(smap[s]) if smap.get(s) else None)
        fmt = lambda a: (f"{a / 1e12:,.1f}조" if a >= 1e12 else f"{a / 1e8:,.0f}억")
        _hm0 = {}
        try:
            _r0 = _j('results/market_report.json')
            for x in (((_r0.get('latest_kr') or {}).get('facts') or {}).get('stocks') or {}).get('KR', {}).get('heatmap') or []:
                _hm0[x['sym']] = x['sec']
        except Exception:
            pass
        _det = (_j('data/sector_detail.json') or {}).get('kr') or {}
        out = _pack(c, h, v, meta, big, fmt, 1e12, ind, n_hist, lim=_LIM_KR,
                    hm_of=lambda s: _hm0.get(s) or ind(s), themes_of=lambda s: (_det.get(s) or {}).get('themes'), lo=lo)
        if out:
            out['basis'] = '시총 1,000억+'
        return out
    except Exception as e:
        print('  한국 시장 내부(주간·월간) 생략:', str(e)[:100])
        return {}
