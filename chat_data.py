# -*- coding: utf-8 -*-
"""AI 질문의 계산 담당(2027-01-02) — 종목 찾기 · 조건 선별 · 비교 · 과거 확률 · 시황 요약. 목표: docs/챗봇_목표.md

AI 는 숫자를 고르거나 세지 않는다. 여기서 계산한 결과를 설명만 한다(표는 답 아래에 그대로 붙는다).
- 지금 값 = 화면의 종목 표와 같은 원천(common_metrics) + 계절성 · 외국인 지분율 · 추정치.
- 과거 확률 = 월별 이력(tools/chat_hist.py → Release). 질문의 조건을 그대로 과거 매달에 적용해, 그 뒤 오른 비율을 같은 시총대 전체와 비교한다.
- 적용하지 못한 조건은 숨기지 않고 '적용 못 한 조건'으로 돌려준다.
"""
from __future__ import annotations

import datetime as dt
import html
import io
import json
import os
import re
import time

import numpy as np
import pandas as pd

VERSION = '2027-01-02g'
ROOT = os.path.dirname(os.path.abspath(__file__))
HIST_URL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/chat_hist.parquet'
TTL = 3600
MIN_MONTHS, MIN_OBS = 36, 100
PINNED = 10.0                       # 연 변동성이 이보다 낮으면 가격이 묶인 종목으로 본다
COST = {'KR': 1.0, 'US': 0.6}      # 사고파는 왕복 비용(%) — 연구실과 같은 가정(편도 0.5·0.3)
_MEM: dict = {}


def _j(p):
    try:
        with open(os.path.join(ROOT, p), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def _memo(key, fn, ttl=TTL):
    """만료 있는 메모리 — 클라우드 앱은 며칠씩 안 내려간다. 실패(None)는 10분만 기억한다."""
    hit = _MEM.get(key)
    if hit and time.time() - hit[0] < (ttl if hit[1] is not None else 600):
        return hit[1]
    v = fn()
    _MEM[key] = (time.time(), v)
    return v


def today() -> dt.date:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()


# ── 종목 이름 ───────────────────────────────────────────────────────────
NICK = {'삼전': '005930', '하이닉스': '000660', '하닉': '000660', '현차': '005380', '현대자동차': '005380', '기아차': '000270', '네이버': '035420',
        '엘지전자': '066570', '엘지화학': '051910', '엘지에너지솔루션': '373220', 'LG엔솔': '373220', '엔솔': '373220', '삼바': '207940',
        '한화에어로': '012450', '포스코': '005490', '포스코홀딩스': '005490', '에스케이하이닉스': '000660', '두산에너빌': '034020',
        '구글': 'GOOGL', '마소': 'MSFT', '페이스북': 'META', '메타플랫폼스': 'META', '버크셔': 'BRK-B', '버크셔해서웨이': 'BRK-B', '릴리': 'LLY',
        '마이크로스트래티지': 'MSTR', '아이온큐': 'IONQ', '로켓랩': 'RKLB', '템퍼스': 'TEM', '오클로': 'OKLO', '뉴스케일': 'SMR', '리게티': 'RGTI',
        '소파이': 'SOFI', '크라우드스트라이크': 'CRWD', '팔로알토': 'PANW', '스노우플레이크': 'SNOW', '데이터독': 'DDOG', '옥타': 'OKTA',
        '포티넷': 'FTNT', '스타벅스': 'SBUX', '에어비앤비': 'ABNB', '페이팔': 'PYPL', '쿠팡': 'CPNG', '노보노디스크': 'NVO', '암젠': 'AMGN',
        '리비안': 'RIVN', '루시드': 'LCID', '슈퍼마이크로컴퓨터': 'SMCI', '버라이즌': 'VZ', '록히드': 'LMT', '엑슨': 'XOM', '제이피모건': 'JPM'}
# 일상어와 같은 회사 이름 — '주가·실적'처럼 종목을 묻는 말이 바로 붙을 때만 종목으로 본다
COMMON = {'대상', '국전', '동양', '동서', '선진', '세방', '신원', '신흥', '우진', '태성', '성우', '서연', '고영', '미코', '핑거', '원', '보령', '한진', '백산',
          '서산', '전방', '레이', '나노', '비트코인', '아이', '오늘', '한국', '테스', '야스', '코텍', '대덕', '영풍', '유니온'}
NOT_TICKER = {'AI', 'US', 'KR', 'ETF', 'PER', 'PBR', 'PSR', 'RS', 'EPS', 'ROE', 'MDD', 'VIX', 'FOMC', 'CPI', 'GDP', 'PEG', 'IT', 'CAGR', 'TTM', 'YOY', 'QOQ', 'OPM',
              'ADR', 'IPO', 'TOP', 'VOC', 'PDF', 'OK', 'NO', 'SK', 'LG', 'GS', 'CJ', 'KT', 'LS', 'DB', 'DL', 'LF', 'NC', 'PE', 'AND', 'OR', 'THE', 'FOR', 'IS', 'ARE', 'ALL',
              'NOW', 'ON', 'IN', 'SO', 'BE', 'HAS', 'CAN', 'YOU', 'WHAT', 'HOW', 'WHY', 'BEST', 'GOOD', 'BUY', 'SELL', 'ANY', 'NEXT', 'KRW', 'USD', 'HBM', 'EV'}


def names() -> list[tuple[str, str]]:
    """(소문자·공백 제거 이름, 코드) — 긴 이름부터. 짧은 이름이 긴 이름 안에서 잡히지 않게(SK ⊂ SK하이닉스)."""
    def make():
        out = {}
        st = _j('results/perf_latest.json').get('stocks') or []
        have = {str(x['sym']) for x in st}
        for x in st:
            s, n = str(x['sym']), html.unescape(str(x.get('name') or ''))
            if x.get('market') == 'KR':
                out.setdefault(_norm(n), s)
            else:
                w = re.sub(r"(/[A-Z]+/|,|\.$)", ' ', n).split()
                if w and len(w[0]) >= 5 and w[0].isascii() and w[0].upper() not in GENERIC:
                    out.setdefault(w[0].casefold(), s)
        try:
            from market_internals import NAME_KO
        except Exception:
            NAME_KO = {}
        for s, n in NAME_KO.items():
            if s in have and not n.isascii():
                out.setdefault(_norm(n), s)
        out.update({_norm(n): s for n, s in NICK.items() if s in have})
        return sorted(((n, s) for n, s in out.items() if n), key=lambda t: -len(t[0]))
    return _memo('names', make)


GENERIC = {'FIRST', 'AMERICAN', 'UNITED', 'GLOBAL', 'NATIONAL', 'GENERAL', 'GROUP', 'ENERGY', 'CAPITAL', 'UNIVERSAL', 'INTERNATIONAL', 'STANDARD', 'PACIFIC', 'SOUTHERN',
           'NORTHERN', 'WESTERN', 'EASTERN', 'FINANCIAL', 'HEALTH', 'DIGITAL', 'ADVANCED', 'APPLIED', 'CENTRAL', 'COMMUNITY', 'GOLDEN', 'GREAT', 'GREEN', 'MARKET', 'SIGNAL',
           'STOCK', 'INDEX', 'TARGET', 'SELECT', 'PRIME', 'POWER', 'POINT', 'RATIO', 'VALUE', 'GROWTH', 'TRADE', 'QUANTUM', 'FREQUENCY', 'MATCH', 'BLOCK', 'SUPER', 'ROYAL',
           'STRATEGY', 'PROGRESSIVE', 'PUBLIC', 'PERFORMANCE', 'PIONEER', 'PREMIER', 'SIMPLE', 'SMART', 'SUMMIT', 'UNITY', 'WORLD', 'DOUBLE', 'DREAM', 'EAGLE', 'EXPAND', 'RANGE',
           'WHERE', 'WHICH', 'ABOUT', 'THERE', 'THESE', 'SEMICONDUCTOR', 'REPUBLIC', 'LIBERTY', 'HIGHEST', 'EQUITY', 'INVESCO'}


def _norm(s):
    return re.sub(r'\s+', '', s).casefold()


def find(q: str, limit=4) -> list[str]:
    """질문 속 종목 코드 — 적힌 순서대로."""
    low, pos = q.casefold(), []
    # 띄어 쓴 이름도 잡되, 영문 이름은 낱말 경계에서만
    idx = [i for i, c in enumerate(low) if not c.isspace()]
    sq = ''.join(low[i] for i in idx)
    used = [False] * len(sq)
    for n, s in names():
        a = sq.find(n)
        while a >= 0:
            b = a + len(n)
            i0, i1 = idx[a], idx[b - 1] + 1
            pre, post = low[i0 - 1:i0], low[i1:i1 + 1]
            ok = not any(used[a:b])
            if n.isascii():
                ok = ok and not re.match(r'[a-z0-9]', pre) and not re.match(r'[a-z0-9]', post)
            elif len(n) <= 3 or n in COMMON:
                ok = ok and not re.match(r'[가-힣a-z0-9]', pre) and bool(re.match(JOSA, low[i1:]))
            if n in COMMON:
                ok = ok and bool(re.match(r'\s*(주가|실적|PER|RS|어때|전망|주식|시총)', low[i1:], re.I))
            if ok:
                used[a:b] = [True] * (b - a)
                pos.append((i0, s))
            a = sq.find(n, a + 1)
    st = {str(x['sym']) for x in (_j_perf())}
    for m in re.finditer(r'(?<![A-Za-z0-9])([A-Za-z]{1,5}(?:-[A-Z])?|\d{6})(?![A-Za-z0-9])', q):
        t = m[1]
        u = t.upper()
        if u in st and u not in NOT_TICKER and (t == u if len(t) < 4 and not q.strip().casefold() == t.casefold() else True) and not any(p[0] <= m.start() < p[0] + 1 for p in pos):
            pos.append((m.start(), u))
    return list(dict.fromkeys(s for _, s in sorted(pos)))[:limit]


JOSA = r'($|[\s,.?!·/]|이?랑|하고|[은는이가을를과와도의에]|요즘|지금|주가|실적|전망|어때|중|보다|[가-힣]{0,2}$)'


def _j_perf():
    return _memo('perf', lambda: _j('results/perf_latest.json').get('stocks') or []) or []


# ── 지금 값 ────────────────────────────────────────────────────────────
def fx() -> tuple[float, str]:
    for k in ('latest_kr', 'latest_daily'):
        for x in ((_report().get(k) or {}).get('facts') or {}).get('indices') or []:
            if x.get('sym') == 'KRW=X' and 800 < (x.get('close') or 0) < 2500:
                return float(x['close']), x['date']
    return 1400.0, '가정'


def _report():
    return _memo('report', lambda: _j('results/market_report.json')) or {}


def hist() -> pd.DataFrame | None:
    """월별 이력. 로컬 파일(만든 직후·개발) → Release. 못 받으면 None — 확률을 지어내지 않고 '준비 중'이라고 한다."""
    def make():
        p = os.path.join(ROOT, 'results', 'chat_hist.parquet')
        try:
            if os.path.exists(p):
                d = pd.read_parquet(p)
            else:
                import requests
                r = requests.get(HIST_URL, timeout=(6, 40))
                r.raise_for_status()
                d = pd.read_parquet(io.BytesIO(r.content))
            return prep(d)
        except Exception as e:
            print('chat_hist:', type(e).__name__, str(e)[:120])
            return None
    return _memo('hist', make, 6 * 3600)


def prep(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d['volq'] = (d.groupby(['mk', 'i'], observed=True).vol.rank(pct=True) * 100).astype('float32')
    return d


def table() -> tuple[pd.DataFrame, dict]:
    return _memo('table', _table)


def _table():
    import common_metrics as CM
    rate, rate_day = fx()
    b, meta = CM.build(rate)
    T = pd.DataFrame(index=b.index)
    T['mk'] = b['시장']
    ko = {s: n for s, n in _ko().items()}
    T['name'] = [ko.get(s) or _short(html.unescape(str(n))) for s, n in zip(b.index, b['종목'])]
    T['cap'] = b['_mc_local'].astype(float)
    T['capw'] = T.cap.where(T.mk == 'KR', T.cap * rate)
    T['RS'], T['r1'], T['hi'] = b['RS'], b['1개월(%)'], b['52주고점대비(%)']
    T['rev'], T['op'], T['per'] = (pd.to_numeric(b[c], errors='coerce') for c in ('매출YoY(%)', '영업익YoY(%)', 'PER(배)'))
    loss = b['_ey'] <= 0
    T['loss'] = loss.fillna(False)
    R = {str(x['sym']): x for x in _j('results/returns.json').get('stocks') or []}
    for k in ('ret_3m', 'ret_12m'):
        T[k] = [(R.get(s) or {}).get(k) for s in T.index]
    P = {str(x['sym']): x for x in _j_perf()}
    T['px'] = [(P.get(s) or {}).get('curr_price') for s in T.index]
    F = _j('results/fund_snapshot.json').get('stocks') or {}
    T['qend'] = [(F.get(s) or {}).get('q_end') for s in T.index]
    sd, ut = _j('data/sector_detail.json').get('kr') or {}, {}
    for t, ss in _j('data/us_themes.json').items():
        for s in ss if isinstance(ss, list) else []:
            ut.setdefault(s, []).append(t)
    T['sec'] = [((sd.get(s) or {}).get('upjong') or b['_업종full'].get(s)) if m == 'KR' else b['_업종full'].get(s) for s, m in zip(T.index, T.mk)]
    T['sec'] = T.sec.where(T.sec.map(lambda x: isinstance(x, str)), None)
    T['tags'] = [' | '.join([str(x or '')] + ((sd.get(s) or {}).get('themes') or [] if m == 'KR' else ut.get(s, []))) for s, m, x in zip(T.index, T.mk, T.sec)]
    tr = {str(x['sym']) for x in _j('results/turnaround_latest.json').get('stocks') or [] if x.get('status') == '흑자전환완료'}
    T['turn'] = [float(s in tr) for s in T.index]
    board = {}
    try:
        L = pd.read_csv(os.path.join(ROOT, 'data', 'krx_listing_last.csv'), dtype={'Code': str}, usecols=['Code', 'Market'])
        board = {c: '코스닥' if 'KOSDAQ' in str(k) else '코스피' if k == 'KOSPI' else '' for c, k in zip(L.Code, L.Market)}
    except Exception:
        pass
    T['board'] = [board.get(s, '') for s in T.index]
    T['vol'] = T['roe'] = np.nan
    H = hist()
    if H is not None:                       # 변동성·ROE 는 이력의 마지막 행(최근 3개월 안)만
        z = H[H.i >= H.groupby('mk', observed=True).i.transform('max') - 2].sort_values('i').drop_duplicates('sym', keep='last')
        z = z.set_index(z.sym.astype(str))
        T['vol'], T['roe'] = z.vol.reindex(T.index).astype(float), z.roe.reindex(T.index).astype(float)
    T['volq'] = T.groupby('mk').vol.rank(pct=True) * 100
    px = _j('results/returns.json').get('px') or {}
    meta = dict(kr=(px.get('KR') or {}).get('date') or meta.get('ret_date'), us=(px.get('US') or {}).get('date') or meta.get('ret_date'), fx=rate, fx_day=rate_day)
    return T, meta


def _ko():
    try:
        from market_internals import NAME_KO
        return {s: n for s, n in NAME_KO.items() if not n.isascii()} | {'OKTA': '옥타', 'FTNT': '포티넷', 'SBUX': '스타벅스', 'PYPL': '페이팔', 'CPNG': '쿠팡'}
    except Exception:
        return {}


def _short(n):
    n = re.sub(r"(,?\s+(inc|corp|corporation|co|plc|ltd|company|holdings|lp|n\.?v|s\.?a)\b\.?)+\s*(/\w+/)?$", '', n, flags=re.I).strip(' ,.')
    n = re.sub(r'/[A-Z]{2,}/?$', '', n).strip()
    n = n.title() if n.isascii() and n.isupper() and len(n) > 5 else n
    return n if len(n) <= 24 else n[:23] + '…'


def cap_txt(mk, v):
    if not v or v != v:
        return '-'
    if mk == 'US':
        return f'${v / 1e9:,.0f}B' if v >= 1e10 else f'${v / 1e9:,.1f}B'
    return f'{v / 1e12:,.1f}조 원' if v >= 1e12 else f'{v / 1e8:,.0f}억 원'


def _f(v, d=0, sign=False, unit=''):
    return '-' if v is None or v != v else f"{v:{'+' if sign else ''},.{d}f}{unit}"


# ── 질문 → 조건 ─────────────────────────────────────────────────────────
OPS = r'(이상|이하|미만|초과|넘|아래|위|밑|안쪽|이내)'
SECTORS = {'반도체': r'반도체|semiconductor', '2차전지|이차전지|배터리': r'2차전지|batter|리튬', '바이오|제약|헬스케어': r'바이오|제약|생명|의약|pharmaceutical|biological|비만|유전자',
           '자동차': r'자동차|motor vehicle|전기차', '은행|금융주': r'은행|bank', '증권': r'증권|broker', '보험': r'보험|insurance', '조선': r'조선|ship.*build', '방산|방위': r'방위|방산|국방|우주항공|guided missile|aircraft',
           '화장품|뷰티': r'화장품|perfume|cosmetic', '원전|원자력': r'원자력|원전|우라늄', '로봇': r'로봇|robot', '게임': r'게임', '엔터': r'엔터|음반|k-?pop', '건설': r'건설', '철강': r'철강|steel',
           '소프트웨어': r'소프트웨어|prepackaged software|클라우드', '보안': r'보안', '통신': r'통신서비스|telephone|radiotelephone', '정유|석유|에너지': r'석유|정유|petroleum|에너지', '전력|전선|변압기': r'전력|전선|변압기|전기장비|데이터센터',
           '양자': r'양자', 'AI|인공지능': r'인공지능|\bAI\b|AI ?반도체|지능형', '항공': r'항공|air transport', '음식료|식품': r'식품|음료|food|beverage', '유통': r'유통|백화점|retail'}
LABEL = {'per': 'PER', 'RS': 'RS', 'capw': '시총', 'op': '영업이익 증가율', 'rev': '매출 증가율', 'hi': '52주 고점 대비', 'r1': '최근 1개월', 'volq': '변동성 순위', 'roe': 'ROE', 'turn': '흑자전환', 'sw': '계절성'}
UNSUP = [(r'배당', '배당'), (r'PBR|피비알', 'PBR'), (r'부채', '부채비율'), (r'공매도', '공매도'), (r'외국인.{0,8}(사|매수|순매수)', '종목별 외국인 매수'), (r'기관.{0,6}(사|매수|순매수)', '종목별 기관 매수'),
         (r'목표 ?주가', '목표주가'), (r'골든 ?크로스|이평선|이동평균|볼린저|MACD|RSI', '차트 신호'), (r'PSR', 'PSR'), (r'자사주', '자사주'), (r'저평가|싼 ?(?:종목|주식)', None)]
PICK = re.compile(r'골라|추천|유망|상승 ?예상|오를|사면|살 ?만한|뜰|반등할|확률 ?높|기대되는|좋은 ?(?:종목|주식)|담을|들고 ?갈')
LIST = re.compile(r'종목|보여|알려|찾|리스트|목록|뭐|어떤|뽑|주식|대형주|성장주|우량주|[가-힣]주(?:\s|$|는|가|중)')
LAB = re.compile(r'연구실|백테스|전략|CAGR|손절이|보유가 나')


def _op(w):
    return '>=' if w in ('이상', '초과', '넘', '위') else '<='


def parse(q: str) -> dict:
    """말로 된 조건 → {mk:[...], n:{}, conds:[(열, 연산, 값 또는 {시장:값})], sector, sort, asc, h, month, miss}."""
    c, miss = [], []

    def add(k, op, v):
        c[:] = [x for x in c if x[0] != k or x[1] != op] + [(k, op, v)]
    season = bool(re.search(r'(?<!\d)(?:1[0-2]|[1-9])월[엔에]?[^.]{0,8}(?:강한|강했|잘 ?오|좋은|좋았|계절)|계절성', q))
    num = r'(-?\d[\d,]*(?:\.\d+)?)'
    F = lambda s: float(s.replace(',', ''))
    KRW, USW = r'한국|국장|국내|코스피|코스닥', r'미국|미장|나스닥|뉴욕|S&P|해외'
    mk = [m for m, w in (('KR', KRW), ('US', USW)) if re.search(w, q, re.I)] or ['KR', 'US']
    board = '코스닥' if '코스닥' in q and '코스피' not in q else '코스피' if '코스피' in q and '코스닥' not in q else None
    if re.search('나스닥|뉴욕', q):
        miss.append('나스닥·뉴욕 구분')
    n = {}
    for m, w in (('KR', KRW), ('US', USW)):
        x = re.search(rf'(?:{w})[^\d,.]{{0,10}}(\d{{1,2}}) ?(?:개|종목)', q)
        if x:
            n[m] = int(x[1])
    if not n:
        x = re.search(r'(?<![\d.])(\d{1,2}) ?(?:개(?!월)|종목)', q)
        k = int(x[1]) if x else 1 if re.search(r'하나만|(?<![가-힣])한 ?(?:종목|개)|딱 하나', q) else 5
        n = {m: k for m in mk}
    n = {m: max(1, min(10, n.get(m, 5))) for m in mk}
    # 시총
    for x in re.finditer(rf'시총[^\d]{{0,12}}{num} ?(조|천억|억)?(?: ?원)?[^가-힣]{{0,2}} ?{OPS}?', q):
        add('capw', _op(x[3] or '이상'), F(x[1]) * {'조': 1e12, '천억': 1e11, '억': 1e8, None: 1e12}[x[2]])
    if not any(k == 'capw' for k, *_ in c):
        if re.search(r'대형주|우량주|대기업|시총 ?(?:이 ?)?큰', q):
            add('capw', '>=', 1e13)
        elif re.search(r'중소형|소형주|시총 ?(?:이 ?)?작은', q):
            add('capw', '<=', 1e12)
    # PER
    x = re.search(rf'(?:PER|피이알)[^\d-]{{0,6}}{num} ?배? ?{OPS}', q, re.I)
    if x:
        add('per', _op(x[2]), F(x[1]))
    elif re.search(r'저 ?PER|PER ?(?:이 ?)?낮|저평가|싼 ?(?:종목|주식)', q, re.I):
        add('per', '<=', {'KR': 10.0, 'US': 15.0})
    x = re.search(rf'RS[^\d]{{0,8}}{num} ?{OPS}?', q, re.I)
    if x:
        add('RS', _op(x[2] or '이상'), F(x[1]))
    elif not season and re.search(r'RS ?(?:가 ?)?높|상대강도 ?(?:가 ?)?높|주도주|강한 ?(?:종목|주식)', q):
        add('RS', '>=', 80.0)
    for k, w in (('op', r'영업 ?이익|이익|실적'), ('rev', r'매출')):
        x = re.search(rf'(?:{w})[^\d%.]{{0,10}}{num} ?(%|퍼센트|배)[^.]{{0,8}}?(?:이상|넘|초과|늘|증가|성장)', q)
        if x:
            add(k, '>=', (F(x[1]) - 1) * 100 if x[2] == '배' else F(x[1]))
        elif re.search(rf'(?:{w})[^.,]{{0,8}}(?:늘|증가|성장|좋아지|개선|좋은)', q):
            add(k, '>=', .1)
    if '성장주' in q or '고성장' in q:
        add('rev', '>=', 20.0)
    if re.search(r'흑자 ?전환|턴어라운드', q):
        add('turn', '>=', 1.0)
    x = re.search(rf'ROE[^\d]{{0,6}}{num} ?%? ?{OPS}?', q, re.I)
    if x:
        add('roe', _op(x[2] or '이상'), F(x[1]))
    x = re.search(rf'(?:고점|신고가)[^\d]{{0,8}}-?{num} ?(?:%|퍼센트|프로)[^가-힣]{{0,2}} ?(이상|넘|초과|이내|안쪽|이하)?', q)
    if x:
        add('hi', '>=' if x[2] in ('이내', '안쪽') else '<=', -abs(F(x[1])))
    elif re.search(r'(?:고점|신고가) ?(?:근처|부근|가까|직전)', q):
        add('hi', '>=', -10.0)
    elif re.search(r'신고가', q):
        add('hi', '>=', -1.0)
    elif re.search(r'많이 ?(?:빠진|떨어진|내린)|낙폭 ?과대|반등', q):
        add('hi', '<=', -40.0)
    if re.search(r'안정|변동성 ?(?:이 ?)?(?:낮|작)|안전|방어|덜 ?위험', q):
        add('volq', '<=', 20.0)
    mm = re.search(r'(?<!\d)(1[0-2]|[1-9])월', q)
    month = int(mm[1]) if mm else None
    now = today()
    if season:
        add('sw', '>=', 60.0)
    sec = next(((re.split(r'\|', a)[0], b) for a, b in SECTORS.items() if re.search(rf'(?:{a})(?!원)', q)), None)
    # 보유 기간
    h = 12 if re.search(r'1 ?년|일 ?년|12 ?개월|장기|올해', q) else 6 if re.search(r'6 ?개월|반 ?년|상반기', q) else 3 if re.search(r'3 ?개월|석 ?달|세 ?달|분기', q) else 1
    sort, asc = None, False
    for w, k, a in ((r'제일 ?센|가장 ?센|강한|RS ?(?:가 ?)?높', 'RS', False), (r'제일 ?싼|가장 ?싼|저 ?PER|PER ?(?:이 ?)?낮', 'per', True), (r'많이 ?오른|상승률|급등', 'r1', False),
                    (r'안정|안전|방어|덜 ?위험', 'volq', True), (r'많이 ?(?:빠진|떨어진)|낙폭', 'hi', True), (r'시총 ?(?:이 ?)?(?:큰|상위)', 'capw', False)):
        if re.search(w, q):
            sort, asc = k, a
            break
    if season:
        sort, asc, h = 'sw', False, 1            # 이력의 계절성은 '다음 한 달'에 대한 값이다
    for w, lab in UNSUP:
        if lab and re.search(w, q, re.I):
            miss.append(lab)
    return dict(mk=mk, n=n, conds=c, board=board, sector=sec, sort=sort, asc=asc, h=h, month=month or (now.month % 12 + 1 if now.day > 20 else now.month), season=season, miss=miss)


def intent(q: str, syms: list) -> str:
    """screen(조건으로 찾기) · pick(확률로 고르기) · compare(비교) · stock · '' """
    if LAB.search(q):
        return ''
    if len(syms) >= 2:
        return 'compare'
    if syms:
        return 'stock'
    if re.search(r'어디서|어떻게 ?계산|무슨 ?뜻', q):
        return ''
    p = parse(q)
    if re.search(r'뭐야\?*$|무슨 ?뜻|뜻이|어떻게 ?계산|어디서|언제|차이', q) and not PICK.search(q) and not re.search(r'종목|제일|가장', q):
        return ''
    if not (PICK.search(q) or LIST.search(q)) or re.search(r'비트코인|코인|날씨|비상장|상장 ?안', q):
        return ''
    if p['season']:
        return 'pick'
    if PICK.search(q) and re.search(r'종목|주식|[가-힣]주(?:\s|$|는|가)|\d ?개|하나|골라|추천|유망', q):
        return 'pick'
    if p['conds'] or p['miss'] and '종목' in q or p['sector'] and re.search(r'제일|가장|센|강한|싼|큰|종목 ?(?:보여|알려|찾|뭐|목록|리스트)', q):
        return 'screen'
    return ''


# ── 선별 ───────────────────────────────────────────────────────────────
def cond_txt(c, mk=None):
    k, op, v = c
    w = '이상' if op == '>=' else '이하'
    if isinstance(v, dict):
        v = v[mk] if mk else v
    if k == 'capw':
        return f"시총 {v / 1e12:g}조 원 {w}" if v >= 1e12 else f"시총 {v / 1e8:,.0f}억 원 {w}"
    if k == 'hi':
        return f'52주 고점에서 {-v:g}% 이내' if op == '>=' else f'52주 고점에서 {-v:g}% 이상 하락'
    if k == 'turn':
        return '흑자전환'
    if k == 'volq':
        return f'변동성 낮은 {v:g}%'
    if k == 'sw':
        return f'그 달의 과거 상승 비율 {v:g}% {w}(8년 이상)'
    if isinstance(v, dict):
        return f"PER 한국 {v['KR']:g}배·미국 {v['US']:g}배 {w}"
    if k in ('op', 'rev') and v == .1:
        return LABEL[k].replace(' 증가율', '') + ' 증가'
    return f"{LABEL[k]} {v:g}{'배' if k == 'per' else '' if k == 'RS' else '%'} {w}"


def _mask(d, conds, mk, rate=None, hist_=False):
    """같은 조건을 지금 표와 과거 이력에 똑같이 건다. 값이 비면 통과가 아니다."""
    ok = pd.Series(True, index=d.index)
    for k, op, v in conds:
        if isinstance(v, dict):
            v = v[mk]
        if k == 'capw' and hist_:
            k, v = 'cap', v / (1 if mk == 'KR' else rate)
        x = d[k]
        ok &= (x >= v) if op == '>=' else (x <= v)
        if k == 'per':
            ok &= x > 0
        if k == 'sw':
            ok &= (d.sn >= 8) & (d.sm > 0)
    return ok


def defaults(p: dict, q: str) -> list:
    """고르기 질문에 조건이 모자랄 때 채우는 기본 조건 — 답에 반드시 적는다."""
    have = {c[0] for c in p['conds']}
    add = []
    if 'capw' not in have:
        add.append(('capw', '>=', 1e12))
    if not have - {'capw'}:
        add += [('RS', '>=', 80.0), ('hi', '>=', -20.0), ('op', '>=', .1)]
    elif have & {'volq', 'hi'} and 'op' not in have and not p['season']:
        add.append(('op', '>=', .1))
    return add


def with_season(T, month):
    S = {str(x['sym']): (x.get('months') or {}).get(str(month)) or {} for x in _memo('season', lambda: _j('results/seasonality.json').get('stocks') or []) or []}
    T = T.copy()
    for k, a in (('sm', 'ret'), ('sw', 'wr'), ('sn', 'n')):
        T[k] = pd.to_numeric(pd.Series([(S.get(s) or {}).get(a) for s in T.index], index=T.index), errors='coerce')
    return T


def screen(p: dict, auto=()) -> dict:
    T, meta = table()
    T = with_season(T, p['month'])
    conds = p['conds'] + list(auto)
    out = {}
    for m in p['mk']:
        d = T[T.mk == m]
        ok = _mask(d, conds, m)
        if p['sector']:
            ok &= d.tags.str.contains(p['sector'][1], case=False, regex=True)
        if p['board'] and m == 'KR':
            ok &= d.board == p['board']
        if any(c[0] == 'volq' for c in conds):   # 인수합병 발표로 가격이 묶인 종목은 '안정적'이 아니다(2027-01-02 Penumbra 연 5%)
            ok &= d.vol >= PINNED
        r = d[ok]
        s = p['sort'] or ('RS' if auto else 'capw')
        r = r.sort_values([s, 'RS'], ascending=[p['asc'] if p['sort'] else False, False], na_position='last')
        # 같은 회사의 두 주식(GOOGL·GOOG)은 한 번만
        r = r[~r['name'].replace({'알파벳C': '알파벳'}).duplicated()]
        out[m] = dict(total=int(ok.sum()), rows=r.head(p['n'].get(m, 5)), sort=s)
    return out


# ── 과거 확률 ───────────────────────────────────────────────────────────
def prob(conds: list, mk: str, h=1, H=None, rate=None) -> dict | None:
    """같은 조건이던 종목이 h개월 뒤 오른 비율 — 달마다 구해 평균(종목이 많은 달이 결과를 좌우하지 않게). 비교 = 같은 시총대 전체."""
    H = hist() if H is None else H
    if H is None:
        return None
    rate = rate or fx()[0]
    f = f'f{h}'
    d = H[(H.mk == mk) & H[f].notna()]
    d = d[_mask(d, [c for c in conds if c[0] == 'capw'], mk, rate, True)]
    use = [c for c in conds if c[0] != 'capw']
    if not use:
        return None
    s = d[_mask(d, use, mk, rate, True)]
    d = d[d.i.isin(s.i.unique())]
    if s.empty:
        return dict(months=0, obs=0, ok=False)
    gs, gd = s.groupby('i')[f], d.groupby('i')[f]
    ex = gs.mean() - gd.mean()
    n = len(ex)
    sd = ex.std()
    up = lambda x: float((x[f] > 0).groupby(x.i).mean().mean() * 100)
    dn = lambda x: float((x[f] <= -10).groupby(x.i).mean().mean() * 100)
    return dict(months=n, obs=len(s), up=up(s), base=up(d), ex=float(ex.mean()), dn=dn(s), dn0=dn(d), t=float(ex.mean() / sd * (n / h) ** .5) if n > 2 and sd > 0 else 0.0,
                h=h, since=f'{int(s.i.min()) // 12}', until=f'{int(s.i.max()) // 12}-{int(s.i.max()) % 12 + 1:02d}', ok=n >= MIN_MONTHS and len(s) >= MIN_OBS)


def verdict(p, mk):
    if not p['ok']:
        return '표본이 적어 판단 불가'
    if abs(p['t']) < 2:
        return '차이가 작아 우연일 수 있음'
    if p['t'] < 0:
        return '전체보다 꾸준히 낮았음'
    return '전체보다 꾸준히 높았음' + (', 다만 차이가 거래 비용(왕복 약 %g%%)보다 작음' % COST[mk] if p['ex'] < COST[mk] else '')


def prob_txt(p, mk):
    m = '한국' if mk == 'KR' else '미국'
    if p is None:
        return f'{m}: 과거 확률 계산 자료를 아직 받지 못함'
    if not p['obs']:
        return f'{m}: 과거에 같은 조건이던 종목 없음'
    return (f"{m}: 과거 상승 비율 {p['up']:.0f}% (같은 시총대 전체 {p['base']:.0f}%) · 평균 초과수익 {p['ex']:+.1f}%p · 10% 넘게 하락한 비율 {p['dn']:.0f}% (전체 {p['dn0']:.0f}%)"
            f" · {p['since']}년~{p['until']}, {p['months']}개월 {p['obs']:,}건 → {verdict(p, mk)}")


def similar(sym: str, h=1) -> tuple[list, dict] | None:
    """이 종목과 지금 상태가 비슷했던 종목들(시총대·RS·고점 대비)의 과거 — '오를 확률은?'에 쓴다."""
    T, _ = table()
    if sym not in T.index:
        return None
    r = T.loc[sym]
    if r.RS != r.RS or r.hi != r.hi:
        return None
    lo, hi = next(((a, b) for a, b in ((1e13, None), (1e12, 1e13), (0, 1e12)) if r.capw >= a), (0, 1e12))
    c = [('capw', '>=', lo)] + ([('capw', '<=', hi)] if hi else [])
    a = min(80, int(r.RS // 20) * 20)
    c += [('RS', '>=', float(a)), ('RS', '<=', float(a + 20))]
    e = [(-10, 1), (-25, -10), (-40, -25), (-101, -40)]
    l, u = next((x for x in e if r.hi >= x[0]), e[-1])
    c += [('hi', '>=', float(l)), ('hi', '<=', float(u))]
    p = prob(c, r.mk, h)
    wide = ''
    if p is not None and not p['ok']:              # 표본이 적으면 RS 조건을 풀어 다시 센다(고점 대비가 상태를 더 잘 가른다)
        g = prob([x for x in c if x[0] != 'RS'], r.mk, h)
        if g['ok']:
            p, wide = g, ' — RS 까지 맞추면 표본이 적어 시총·고점 대비만 맞춤'
    txt = f"시총 {lo / 1e12:g}조 원 이상" + (f"·{hi / 1e12:g}조 원 이하" if hi else '') + (f", RS {a}~{a + 20}" if not wide else '') + ", 고점 대비 " + (f'{l}%보다 위' if u > 0 else f'{u}% 아래' if l < -100 else f'{l}~{u}%') + wide
    return txt, p


# ── 글로 만들기 ─────────────────────────────────────────────────────────
def md_table(rows, cols, month=None) -> str:
    C = {'시총': lambda r: cap_txt(r.mk, r.cap), 'RS': lambda r: _f(r.RS), '고점 대비(%)': lambda r: _f(r.hi, 0, True), '영업익 증가(%)': lambda r: _f(r.op, 0, True),
         '매출 증가(%)': lambda r: _f(r.rev, 0, True), 'PER(배)': lambda r: '적자' if r.loss else _f(r.per, 1), '1개월(%)': lambda r: _f(r.r1, 1, True), '변동성(연, %)': lambda r: _f(r.vol),
         '그 달 상승 비율(%)': lambda r: _f(r.get('sw')), 'ROE(%)': lambda r: _f(r.roe)}
    o = ['| 종목 | ' + ' | '.join(cols) + ' |', '|---|' + '---:|' * len(cols)]
    o += [f"| [{r['name'].replace('|', ' ')}](?sym={s}) | " + ' | '.join(C[c](r) for c in cols) + ' |' for s, r in rows.iterrows()]
    return '\n'.join(o)


def answer_screen(q: str, kind: str) -> dict:
    """조건으로 찾기·확률로 고르기 → {md(화면에 그대로 붙는 표), ctx(AI 가 설명할 재료), lead(AI 가 없을 때 첫 줄)}."""
    p = parse(q)
    d0, _ = table()                                   # 변동성·ROE 는 이력 파일에서 온다 — 못 받았으면 '통과 0종목'이 아니라 '적용 못 함'이다
    gone = [c for c in p['conds'] if c[0] in ('volq', 'roe') and d0[c[0]].notna().sum() == 0]
    if gone:
        p['conds'] = [c for c in p['conds'] if c not in gone]
        p['miss'] += [cond_txt(c) + '(자료를 아직 받지 못함)' for c in gone]
        if p['sort'] in ('volq', 'roe'):
            p['sort'], p['asc'] = 'capw', False
    auto = defaults(p, q) if kind == 'pick' else []
    conds = p['conds'] + auto
    R = screen(p, auto)
    _, meta = table()
    cols = ['시총', 'RS', '고점 대비(%)', '영업익 증가(%)', 'PER(배)']
    ks = {c[0] for c in conds}
    for k, a in (('rev', '매출 증가(%)'), ('volq', '변동성(연, %)'), ('sw', '그 달 상승 비율(%)'), ('roe', 'ROE(%)')):
        if k in ks:
            cols.append(a)
    if p['sort'] == 'r1':
        cols.append('1개월(%)')
    ex = ([f"{p['sector'][0]} 업종·테마"] if p['sector'] else []) + ([p['board'] + ' 상장'] if p['board'] else [])
    ct = ' · '.join([cond_txt(c) for c in conds] + ex) or '없음'
    G = {}
    md, ctx = [], [f"[조건 통과 후보] 질문의 조건을 전체 종목에 적용한 선별 결과. 조건: {ct}"]
    md.append(f"**조건** {ct}" + (f"  \n(질문에 없어 기본값으로 넣은 조건: {' · '.join(cond_txt(c) for c in auto)})" if auto else ''))
    if p['miss']:
        md.append(f"⚠️ **적용 못 한 조건**: {', '.join(dict.fromkeys(p['miss']))} — 챗봇이 쓸 수 있는 자료 없음")
        ctx.append('적용하지 못한 조건: ' + ', '.join(p['miss']))
    so = {'RS': 'RS 높은 순', 'capw': '시총 큰 순', 'per': 'PER 낮은 순', 'r1': '1개월 수익률 순', 'volq': '변동성 낮은 순', 'hi': '고점 대비 하락 큰 순', 'sw': '그 달 상승 비율 순'}
    tot = 0
    for m, r in R.items():
        nm, day = ('한국', meta['kr']) if m == 'KR' else ('미국', meta['us'])
        tot += r['total']
        md.append(f"**{nm}** — {r['total']}종목 통과 · {so[r['sort']]} {len(r['rows'])}개 ({day} 종가)" + ('' if r['total'] else ' · 조건을 느슨하게 바꿔 다시 물어보세요'))
        if r['total']:
            md.append(md_table(r['rows'], cols))
        ctx.append(f"{nm}({day} 종가) {r['total']}종목 통과. {so[r['sort']]}: " + ('; '.join(
            f"{x['name']}({s}) 시총 {cap_txt(x.mk, x.cap)}, RS {_f(x.RS)}, 고점 대비 {_f(x.hi, 1, True)}%, 영업익 증가 {_f(x.op, 0, True)}%, PER {'적자' if x.loss else _f(x.per, 1)}배, 업종 {x.sec or '-'}"
            for s, x in r['rows'].iterrows()) or '없음'))
    hc = [c for c in conds]
    if [c for c in hc if c[0] != 'capw']:
        L = []
        for m in p['mk']:
            g = prob(hc, m, p['h'])
            G[m] = g
            L.append(prob_txt(g, m))
        t = f"과거 같은 조건 종목의 {p['h']}개월 뒤"
        md.append(f"**{t}**\n" + '\n'.join('- ' + x for x in L))
        ctx.append(f"[과거 확률] {t} — " + ' / '.join(L))
        note = ['거래 비용 차감 전', '미국은 상장폐지 종목이 거의 빠져 실제보다 좋게 나올 수 있음'] if 'US' in p['mk'] else ['거래 비용 차감 전']
        if ex:
            note.append('업종·시장 조건은 과거 계산에서 제외')
        md.append('*' + ' · '.join(note) + '*')
    wk = gate_txt(p['mk'])
    if kind == 'pick' and wk:
        md.append('**지금 시장** ' + wk)
        ctx.append('[지금 시장] ' + wk)
    nm = {'KR': '한국', 'US': '미국'}
    if not tot:
        lead = '조건을 모두 통과한 종목이 없습니다.'
    elif kind == 'screen':
        lead = '조건에 맞는 종목은 ' + ', '.join(f"{nm[m]} {r['total']}개" for m, r in R.items()) + '입니다.' + ('' if all(r['total'] == len(r['rows']) for r in R.values()) else ' 아래 표는 그중 일부입니다.')
    else:
        lead = '오를 종목을 확정할 수는 없습니다. 지금 조건에 맞는 후보는 ' + ', '.join(f"{nm[m]} {'·'.join(r['rows'].name)}" for m, r in R.items() if r['total']) + '입니다.'
        g = [f"{nm[m]} {x['up']:.0f}%(같은 시총대 전체 {x['base']:.0f}%)" for m, x in G.items() if x and x.get('ok')]
        if g:
            lead += f"\n같은 조건이던 종목이 {p['h']}개월 뒤 오른 비율은 " + ', '.join(g) + '입니다.'
    return dict(md='\n\n'.join(md), ctx='\n'.join(ctx), lead=lead, final=True)


def gate_txt(mk):
    pl = __import__('live_data').plan()
    o = []
    for k, n, m in (('KR', '코스피', 'KR'), ('KQ', '코스닥', 'KR'), ('US', 'S&P500', 'US')):
        v = (pl.get('index') or {}).get(k) or {}
        if m in mk and v.get('last') and v.get('ma200'):
            o.append(f"{n} {v['last']:,.0f} — {v.get('lbl') or '기준선'}({v['ma200']:,.0f}) {'위' if v['last'] > v['ma200'] else '아래'}")
    return ' · '.join(o)


MORE = re.compile(r'외국인|기관|공매도|발표|왜|이유|추정|컨센|수급|1[0-2]월|[1-9]월|확률')
FOCUS = (('per', 'PER', '배', 'PER 이 낮은', r'싸|비싸|저평가|고평가|PER|밸류'), ('vol', '변동성', '%', '변동성이 낮은', r'위험|안전|안정|변동|출렁'),
         ('rev', '매출 증가율', '%', '최근 분기 매출 증가율이 높은', r'실적|성장|매출'), ('op', '영업이익 증가율', '%', '최근 분기 영업이익 증가율이 높은', r'실적|성장|이익'),
         ('roe', 'ROE', '%', 'ROE 가 높은', r'수익성|ROE'), ('RS', 'RS', '', 'RS 가 높은', r'RS|강한|강해|세|센|모멘텀'), ('hi', '고점 대비', '%', '52주 고점에 가까운', r'고점|빠졌|빠진'))


def leaders(r, q: str) -> str:
    """어느 종목이 무엇에서 앞서는지 — AI 가 632% 를 783% 보다 높다고 적었다(2027-01-02). 견주는 일은 코드가 한다."""
    hit = [f for f in FOCUS if re.search(f[4], q, re.I)] or list(FOCUS)
    o = []
    for k, _, u, t, _w in hit:
        v = r[k].where(r.per > 0) if k == 'per' else r[k]
        v = v.dropna()
        if len(v) < 2:
            continue
        s = v.idxmin() if k in ('per', 'vol') else v.idxmax()
        f = lambda x: _f(x, 1 if k == 'per' else 0, k in ('rev', 'op', 'hi')) + u
        if f(v[s]) in [f(x) for i, x in v.items() if i != s]:
            o.append(f"- {t} 종목: 차이 거의 없음({f(v[s])})")
        else:
            o.append(f"- {t} 종목: **{r.name_[s]}** {f(v[s])} (" + ', '.join(f"{r.name_[i]} {f(x)}" for i, x in v.items() if i != s) + ')')
    return '\n'.join(o)


def answer_compare(syms: list, q: str = '') -> dict:
    T, meta = table()
    r = T.loc[[s for s in syms if s in T.index]]
    md = md_table(r, ['시총', 'RS', '고점 대비(%)', '매출 증가(%)', '영업익 증가(%)', 'PER(배)', '변동성(연, %)'])
    return dict(md=md + f"\n\n*한국 {meta['kr']} · 미국 {meta['us']} 종가 · 변동성 = 최근 26주*", ctx='', final=not MORE.search(q),
                lead=(leaders(r.assign(name_=r['name']), q) or '같은 기준으로 비교한 표입니다.') + ('\n\n어느 쪽이 더 나은지는 무엇을 중요하게 보는지에 따라 다릅니다.' if re.search('나아|나은|좋', q) else '')) if len(r) > 1 else {}


def _last(d, kind, sym):
    x = d[(d.kind == kind) & (d.sym == sym)].sort_values('date')
    return x if len(x) else None


def stock_text(sym: str, month=None, h=1, full=True) -> str:
    """한 종목의 지금 값 전부 — 단위까지 붙인 문장(AI 가 환산하지 않게)."""
    T, meta = table()
    if sym not in T.index:
        return ''
    p = parse('')
    month = month or p['month']
    r = with_season(T.loc[[sym]], month).loc[sym]
    day = meta['kr'] if r.mk == 'KR' else meta['us']
    px = '-' if not r.px else (f'{r.px:,.0f}원' if r.mk == 'KR' else f'${r.px:,.2f}')
    L = [f"[종목] {r['name']} ({sym}, {'한국 ' + r.board if r.mk == 'KR' else '미국'}) — {day} 종가 기준",
         f"- 주가 {px} · 시총 {cap_txt(r.mk, r.cap)} · 업종 {r.sec or '-'}",
         f"- RS {_f(r.RS)} (같은 시장 상위 {max(1, 100 - int(r.RS)) if r.RS == r.RS else '-'}%) · 52주 고점 대비 {_f(r.hi, 1, True)}% · 1개월 {_f(r.r1, 1, True)}% · 3개월 {_f(r.ret_3m, 1, True)}% · 12개월 {_f(r.ret_12m, 1, True)}%",
         f"- 최근 분기({r.qend or '-'}) 전년 대비: 매출 {_f(r.rev, 1, True)}% · 영업익 {_f(r.op, 1, True)}%",
         f"- PER(최근 4분기 이익 기준) {'적자라 계산 안 함' if r.loss else _f(r.per, 1) + '배'}" + (f" · ROE {_f(r.roe)}%" if r.roe == r.roe else ''),
         f"- 변동성(최근 26주, 연율) {_f(r.vol)}% — 같은 시장에서 낮은 쪽부터 {_f(r.volq)}% 자리(100%에 가까울수록 많이 출렁임)" if r.vol == r.vol else '- 변동성: 자료를 아직 받지 못함']
    if r.sn == r.sn:
        L.append(f"- 과거 {month}월: 평균 {_f(r.sm, 1, True)}% · 오른 해 {_f(r.sw)}% ({_f(r.sn)}년)")
    if r.sec and r.RS == r.RS:
        g = T[(T.mk == r.mk) & (T.sec == r.sec) & T.RS.notna()]
        pe = g.per[g.per > 0]
        if len(g) >= 5:
            L.append(f"- 같은 업종 {len(g)}종목 중 RS {int((g.RS > r.RS).sum()) + 1}위 · 업종 PER 중앙값 {_f(pe.median(), 1)}배")
    pm = T.per[(T.mk == r.mk) & (T.per > 0)]
    if r.per > 0 and not r.loss:
        L.append(f"- PER 비교: 같은 시장 흑자 종목 중앙값 {pm.median():.1f}배, 이 종목보다 PER 이 낮은 종목 {(pm < r.per).mean() * 100:.0f}% (높을수록 비싼 편)")
    if r.mk == 'KR' and full:
        d = _memo('flow', _flow)
        if d is not None:
            a, b = _last(d, 'foreign', sym), _last(d, 'short', sym)
            if a is not None:
                z = a[a.date.astype(str) <= str(pd.Timestamp(a.date.iloc[-1]) - pd.DateOffset(months=3))[:10]]
                L.append(f"- 외국인 지분율 {a.value.iloc[-1]:.1f}%" + (f" (3개월 전보다 {a.value.iloc[-1] - z.value.iloc[-1]:+.1f}%p)" if len(z) else '') + f", {a.date.iloc[-1]} 기준. 이 종목을 외국인이 며칠간 샀는지 팔았는지 금액은 자료에 없고, 지분율 변화로만 안다")
            if b is not None:
                L.append(f"- 공매도 잔고 비중 {b.value.iloc[-1]:.2f}% ({b.date.iloc[-1]})")
        c = (_memo('cons', _cons) or {}).get(sym) or []
        if len(c) >= 2 and c[0][1] and c[0][1] > 0:
            L.append(f"- 증권사의 올해 영업이익 추정치(컨센서스) {c[0][0]} 이후 {(c[-1][1] / c[0][1] - 1) * 100:+.1f}% 변화 ({c[-1][0]} 기준)")
    sn = _j(f'results/snap/{sym}.json')
    if sn and full:
        for b in (sn.get('blocks') or {}).values():
            for x in b.get('cards') or []:
                if '다음 실적 발표' in str(x.get('label')):
                    L.append(f"- 다음 실적 발표 {re.sub(r' *\(D-.*', '', str(x.get('value')))} ({sn.get('asof')}에 확인한 예정일)")
    sm = similar(sym, h) if full else None
    if sm:
        L.append(f"- [과거 확률] 지금 상태가 비슷했던 종목({sm[0]})의 {h}개월 뒤 — {prob_txt(sm[1], r.mk)}")
    return '\n'.join(L)


def _flow():
    try:
        return pd.read_parquet(os.path.join(ROOT, 'data', 'krx_stock_flow.parquet'))
    except Exception:
        return None


def _cons():
    o = {}
    try:
        with open(os.path.join(ROOT, 'results', 'consensus_history.jsonl'), encoding='utf-8') as f:
            for ln in f:
                x = json.loads(ln)
                if x.get('op_0y') is not None:
                    o.setdefault(x['sym'], []).append((x['date'], x['op_0y']))
    except Exception:
        pass
    return o


# ── 시황 ───────────────────────────────────────────────────────────────
TIMING = re.compile(r'(?:사도|들어가도|투자해도|매수해도|시작해도) ?(?:돼|되|될|괜찮)|(?:살|투자할|들어갈) ?(?:때|만한 ?장|타이밍)')


def answer_timing(q: str) -> dict:
    """'지금 주식 사도 되는 장이야?' — 사라 마라 대신 판단에 쓸 사실만. AI 는 '자료에 없습니다'로 피했다(2027-01-02)."""
    if not TIMING.search(q) or re.search(r'코인|부동산|(?<!지)금(?:을|은|에)? |대출|빚|전 ?재산', q):
        return {}
    m = _j('results/macro.json') or {}
    ph, w = m.get('phase') or {}, m.get('flow') or {}
    o = ['- 지수: ' + gate_txt(['KR', 'US'])]
    if ph.get('name'):
        o.append(f"- 시장 국면: {ph['name']}({ph.get('stage')}, {ph.get('since')}부터) · 금리 방향 {ph.get('rate_dir')} · 물가 {ph.get('infl')} · 실적 {ph.get('growth')} ({m.get('asof')})")
    if w.get('word'):
        o.append(f"- 돈의 흐름: {w['word']} ({m.get('asof')})")
    o += ['- ' + re.sub(r'^\[수급\] ', '', x) for x in market_text().split('\n') if x.startswith('[수급]')]
    return dict(lead='사도 된다, 안 된다는 답하지 않습니다. 판단에 쓸 지금의 시장 상태입니다.', md='\n'.join(o) + '\n\n*자세히: 🏠 종합 · 🌍 매크로*', ctx='', final=True)


def market_text() -> str:
    """시황 리포트를 문장으로 — 통째로 넣던 때는 글자 수에 잘려 지수 등락·이유·환율이 빠졌다(2027-01-02)."""
    rep = _report()
    K, U = rep.get('latest_kr') or {}, rep.get('latest_daily') or {}
    fk, fu = K.get('facts') or {}, U.get('facts') or {}
    L, seen = [], {}
    for x in (fu.get('indices') or []) + (fk.get('indices') or []):
        if x.get('close') is not None and (x['name'] not in seen or x['date'] >= seen[x['name']]['date']):
            seen[x['name']] = x
    if seen:
        L.append('[지수·환율·금리] ' + ' · '.join(f"{n} {x['close']:,.2f} ({_f(x.get('d1'), 2, True)}%, {x['date']}" + (f", 52주 고점 대비 {x['from_52w_high']:+.1f}%" if x.get('from_52w_high') is not None else '') + ')' for n, x in seen.items()))
    hy = fu.get('hy') or {}
    if hy.get('close'):
        L.append(f"하이일드 스프레드 {hy['close']}% ({hy['date']})")
    a = (fu.get('us') or {}).get('assets') or []
    if a:
        L.append('[자산] ' + ' · '.join(f"{x.get('name')} {_f(x.get('d1') if x.get('d1') is not None else x.get('ret'), 1, True)}%" for x in a[:10]))
    row = lambda v, k=6: ', '.join(f"{x['name']} {x['ret']:+.1f}%" for x in (v or [])[:k] if x.get('ret') is not None)
    for nm, rp, f, i in (('한국', K, fk, 'internals_kr'), ('미국', U, fu, 'internals_us')):
        if not rp:
            continue
        L.append(f"[{nm} 증시 마감 {rp.get('date')}]")
        nv = f.get('narrative') or {}
        L += [f"요약: {nv['summary']}"] if nv.get('summary') else []
        L += [f"이유(기사 종합): {re.sub(r' ?\[\d+\]', '', str(f.get('explain') or nv.get('explain')))}"] if f.get('explain') or nv.get('explain') else []
        s = f.get(i) or {}
        b = s.get('breadth_all') or {}
        if b:
            L.append(f"상승 {b.get('up')} · 하락 {b.get('down')}종목")
        ss = s.get('sectors') or []
        L += [f"강한 업종: {row(ss)}", f"약한 업종: {row(ss[::-1])}"] if ss else []
        L += [f"강한 테마: {row(s.get('themes_top'))}", f"약한 테마: {row(s.get('themes_bottom'), 4)}"] if s.get('themes_top') else []
        L += [f"상승 상위: {row(s.get('top'))} / 하락 상위: {row(s.get('bottom'))}"] if s.get('top') else []
        nh, nl = s.get('new_high_52w') or {}, s.get('new_low_52w') or {}
        L += [f"종가 52주 신고가 {nh.get('n')}종목: {row(nh.get('top'))} · 신저가 {nl.get('n', '-')}종목"] if nh else []
    fl = _j('results/kr_flow.json').get('summary') or {}
    for k, n in (('KOSPI', '코스피'), ('KOSDAQ', '코스닥')):
        x = fl.get(k) or {}
        if x:
            w = lambda v: f'{v / 1e4:+,.1f}조 원' if abs(v) >= 1e4 else f'{v:+,.0f}억 원'
            L.append(f"[수급] {n} 외국인 순매수: 당일 {w(x['d1'])} · 5일 {w(x['d5'])} · 20일 {w(x['d20'])} · 60일 {w(x['d60'])} ({x['date']}) → 20일 기준 {'사는' if x['d20'] > 0 else '파는'} 쪽")
    c = fl.get('credit') or {}
    if c:
        L.append(f"[신용] 신용잔고 {c['v'] / 1e4:.1f}조 원 · 20일 변화 {c['chg20']:+.1f}% · 최근 최고({c['peak_date']}) 대비 {c['from_peak']:+.1f}% · 예탁금 대비 {_f(fl.get('credit_ratio'), 1)}% ({c['date']})")
    m = _j('results/macro.json')
    if m:
        ph, g, w, e = (m.get(k) or {} for k in ('phase', 'greed', 'flow', 'econ'))
        L.append(f"[매크로 {m.get('asof')}] 국면 {ph.get('name')}({ph.get('stage')}, {ph.get('since')}부터) · 금리 방향 {ph.get('rate_dir')}{ {'상승': '(인상기 쪽)', '하락': '(인하기 쪽)'}.get(ph.get('rate_dir'), '')} · 물가 {ph.get('infl')} · 실적 {ph.get('growth')} · 욕심 조절 '{g.get('word')}'"
                 f" · 돈의 흐름 '{w.get('word')}' · 경기 '{e.get('word')}'({e.get('sub')})")
    try:
        import events
        ev = events.build(today=today(), days=60)
        L.append('[앞으로 60일 일정, 한국 시각] ' + (' · '.join(f"{x['date']} {x['time']} {x['name']}" for x in ev[:12]) or '등록된 일정 없음'))
        fo = [x for x in ev if 'FOMC' in x['name'] and '결정' in x['name']]
        L.append(f"다음 FOMC 금리 결정: {fo[0]['date'] + ' ' + fo[0]['time'] if fo else '사이트 일정표에 아직 없음(연준 공식 일정에서 확인)'}")
    except Exception:
        pass
    return '\n'.join(L)


# ── 숫자 검사 ───────────────────────────────────────────────────────────
_NUM = re.compile(r'\d[\d,]*(?:\.\d+)?')


def _nums(s):
    return [(float(x.replace(',', '').rstrip('.')), len(x.split('.')[1]) if '.' in x else 0) for x in _NUM.findall(s) if x.replace(',', '').strip()]


def check_numbers(ans: str, src: str) -> tuple[str, list]:
    """답의 숫자가 자료에 있나 — 자료의 수를 반올림한 값까지 인정. 근거 없는 숫자가 든 줄은 지운다. (남은 답, 지운 줄)"""
    have = {v for v, _ in _nums(src)}
    def ok(v, d):
        return (d == 0 and v <= 5) or any(abs(round(s, d) - v) < 1e-9 for s in have)
    keep, cut = [], []
    for ln in ans.split('\n'):
        body = re.sub(r'^\s*(?:[-*]|\d+[.)])\s+', '', ln)
        (keep if all(ok(v, d) for v, d in _nums(body)) else cut).append(ln)
    return '\n'.join(keep).strip(), cut
