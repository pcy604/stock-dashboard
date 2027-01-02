"""표 공통 레이어 — 대시보드의 **모든 st.dataframe 이 이 모듈을 거친다** (2026-10-15).

표 50여 개가 각자 색·필터를 가지면 규칙이 표마다 달라진다(실제로 세 가지 색 규칙이
공존했다: 초록 단색 크기 / 빨강=상승·파랑=하락 / 표별 글자색). 그래서 한 곳에서 정한다.

1) 부호 색  : + 초록, − 빨강. |값|이 클수록 진하다.
   · 강도 기준은 열마다 따로 — 그 열 |편차|의 90분위에서 포화 + 0.6승 압축. 이상치 하나(+829%)가
     나머지를 전부 연하게 뭉개는 걸 막는다(2026-10-15 실측: 95분위·선형이면 +61% 가 거의 무색).
   · **부호에 의미가 있는 열만 칠한다.** 시총·가격·PER·점수처럼 '수준'인 열을
     초록으로 칠하면 '클수록 좋다'는 거짓 신호가 된다(PER 은 낮을수록 싸다).
     판정: 이름이 변화·수익·성장·대비 류이거나, 값에 음수가 섞여 있으면 부호 열.
   · 기준점이 0이 아닌 열: RS(시장 대비 배수)=1, 승률=50, 손익비=1.
   · 높을수록 '위험'인 열(의존·집중·변동성)은 칠하지 않는다 — 초록=좋음이 뒤집힌다.
   · 문자열 숫자("+12.3%", "✅ +23%", "$12B")도 숫자로 읽어 칠한다. 날짜는 안 읽는다.
   · 결측은 칠하지 않는다. 없는 값을 있는 척하지 않는다.
2) 필터·정렬: **표 안에서**(AgGrid) 한다 — 머리글 클릭 정렬 · 머리글 검색칸 · 열별 필터 메뉴.
   2026-12-06 차니 "이거 우리 사이트에서 다 없애": 표 위에 떠 있던 '🔎 필터·정렬' 팝오버를 전부 지웠다.
   버튼 하나가 표마다 한 줄씩 먹었고, 같은 일(정렬·검색·걸러내기)을 표 안에서 이미 할 수 있었다.
   호출부의 st.dataframe(..., filters=False) 는 그대로 받되(옛 호출 호환) 이제 아무 일도 하지 않는다.
3) 표 형식 (2026-10-19 사용자 규칙 — 모든 표 공통)
   ① 가장 좌측 열은 행번호 'No.' (필터 후 1부터 다시 센다)
   ② 좌측 열 순서: No. → 종목 → 코드 → 시총 (있는 것만). 종목명/티커/sym 등은 이름을 통일
   ③ 칸 안의 단위는 지우고 머리행(1행)에 적는다: '+12.3%' → 12.3, 열 이름 '수익률(%)'
      · 억/조 는 억으로, K/M/B/T 는 B 로 환산해 한 단위로 맞춘다
      · ✅/❌ 같은 판정 기호가 붙은 열은 바꾸지 않는다 — 숫자만 남기면 판정이 사라진다
   ④ 모든 표 바로 밑에 '출처 · 마지막 갱신' — src()/st.dataframe(src=, asof=) 로 준다.
      안 주면 '출처 미지정'으로 그대로 드러낸다(빈칸을 숨기지 않는다)
"""
from __future__ import annotations

import json
import math
import os
import re
import sys

import pandas as pd
from pandas.io.formats.style import Styler

GREEN = (22, 163, 74)
RED = (220, 38, 38)
A_MIN, A_MAX = 0.07, 0.48          # 0.48 보다 진하면 검정 글자가 배경에 먹힌다
# 열 머리글 필터(깔때기)를 붙일 기준 — 몇 행 안 되는 표는 눈으로 다 보인다.
#   (2026-12-06 전까지는 같은 기준으로 '🔎 필터·정렬' 팝오버를 붙였다. 팝오버는 폐지.)
MIN_ROWS_FOR_FILTER = 6
MIN_COLS_FOR_FILTER = 5
API_VERSION = 18          # install() 동작·인자를 바꾸면 올린다(옛 래퍼 교체 신호) — 14: 필터 팝오버 폐지(2026-12-06)

# 크기가 의미 없는 열 — 식별자·순번·날짜
NO_COLOR = {'No.', '회차', '주차', '코드', '종목', '종목명', '연도', '달', '연월', '월', '시장', '섹터',
            '그 해 회차', '신호', '표본', '신호 수', '첫 신호', '마지막 신호', '기준일', '날짜',
            '지수 CAGR(%)',   # 벤치마크 기준값 — 성적이 아니라 '비교 대상'이라 칠하면 뜻이 뒤집힌다(2026-12-16)
            '진행(%)', '덮음률(%)', '커버리지(%)'}
#   2026-12-24 — 진행률·덮음률은 **부호에 뜻이 없는 진척도**인데 `%` 때문에 성적처럼 초록이 됐다
#   (연구실 측정 진행 표, 실측: 100% 가 짙은 초록). CLAUDE.md '부호에 뜻이 있는 열만' 위반.
# '수준' 열 — 부호가 아니라 크기라서 칠하지 않는다(음수가 있어도: PER<0 은 적자일 뿐)
_LEVEL = re.compile(r'PER|PBR|PSR|PEG|EV/|시총|가격|현재가|진입가|매수가|평단|종가|52주고|52주저|'
                    r'점수|등급|백분위|수량|주수|비중|통과율|통과수|개수|표본|건수|거래량|배수|RS ?\(L\)|퍼센타일|'
                    r'^N$|^n$|평가금|원금|매입|중요도|경과|주기|의존|집중|변동성|베타|'
                    r'전환가|조정가|행사가|단가|발행액|희석|발행주식|보유\(주\)|'
                    # 2026-12-18 전수 탐색 · 팩터별 보기 — **구성비와 묘사 지표**는 성적이 아니다.
                    #   '재무 없음 33%' 가 초록이면 "데이터가 없을수록 좋다" 로 읽힌다(실측).
                    #   '이웃차'는 **클수록 나쁘다**(한 칸 옆에서 성적이 뒤집힌다), '폭'·'방향일치'는
                    #   좋고 나쁨이 아니라 모양의 묘사라 초록이면 뜻이 생긴다.
                    r'커버리지|결측|재무 ?없음|이웃차|방향일치|^폭\(|^정상\(')
# ↑ 2026-10-21 실화면: '최저 조정가'(이름의 '최저')·'발행주식 대비'(이름의 '대비')가 초록으로 칠해졌다 — 가격·물량은 수준이고,
#   희석 비율은 높을수록 위험이라 초록이면 뜻이 뒤집힌다.
# ↑ '의존·집중·변동성' 은 높을수록 '위험'이라 초록(=좋음)으로 칠하면 뜻이 뒤집힌다 → 칠하지 않는다
# 부호 열 힌트 — 이름만으로 '변화량'임을 알 수 있는 것
_SIGNED = ('%', '률', '대비', 'YoY', 'QoQ', '가속', 'Δ', '이후', '상승', '하락', '변화', '성장',
           '수익', '손익', '증감', '전일', '계절성', '낙폭', '최고', '최저', '초과', '알파', 'MDD',
           '리비전', '서프라이즈', '괴리', 'ret', 'chg', '1주', '4주', '12주', '13주', '26주', '52주',
           # 이익·마진·수익성 — 부호 자체가 흑자/적자를 뜻한다(표마다 음수 유무로 색이 갈리지 않게)
           'GPM', 'OPM', 'NPM', 'ROE', 'ROA', '마진', '순익', '영업익', '이익', '평균', '중앙값')
_WORD_SIGN = {'흑자전환': 1, '흑전': 1, '흑자지속': 1, '개선': 1, '상향': 1, '✅': 1,
              '적자전환': -1, '적전': -1, '적자지속': -1, '악화': -1, '하향': -1, '❌': -1}
_WORD_MAXLEN = 10                       # 이보다 긴 글은 문장 — '개선'이 들어 있어도 판정 아님
_NUM_RE = re.compile(r'^\s*(?:[✅❌🔺🔻▲▼]\s*)?([+\-−]?)\s*\$?\s*([+\-−]?)(\d[\d,]*(?:\.\d+)?)\s*'
                     r'(%p|%|p|x|배|억|조|원|\$?B|M|K|T|bp)?\s*$')
_UNIT = {'K': 1e3, 'M': 1e6, 'B': 1e9, '$B': 1e9, 'T': 1e12, '억': 1e8, '조': 1e12}


# ── 숫자 해석 ──────────────────────────────────────────────────────
def _parse(v):
    if v is None:
        return math.nan
    if isinstance(v, bool):
        return math.nan
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s or s in ('-', '—', '?', '??', '·', 'nan', 'None'):
        return math.nan
    m = _NUM_RE.match(s)
    if not m:
        return math.nan
    x = float(m.group(3).replace(',', '')) * _UNIT.get(m.group(4) or '', 1)
    # '$-19M' 처럼 부호가 통화 기호 뒤에 와도 읽는다. '$144M'·'$1.1B' 가 한 열에 섞여도 크기 순이 맞게 단위를 곱한다
    return -x if (m.group(1) + m.group(2)) in ('-', '−') else x


def numeric_view(col: pd.Series) -> pd.Series:
    """열을 숫자로 읽은 값(실패는 NaN). 숫자 dtype 이면 그대로."""
    if pd.api.types.is_bool_dtype(col):
        return pd.Series(math.nan, index=col.index)
    if pd.api.types.is_numeric_dtype(col):
        return col.astype(float)
    return col.map(_parse).astype(float)


def _word_sign(v):
    s = str(v).strip()
    if not s or len(s) > _WORD_MAXLEN:
        return 0
    for w, sg in _WORD_SIGN.items():
        if w in s:
            return sg
    return 0


def _center(name: str, vals: pd.Series) -> float:
    if '승률' in name:
        return 50.0
    if '손익비' in name or 'Profit Factor' in name:   # 1 = 본전. 0 기준이면 전부 초록이 된다
        return 1.0
    if name.upper().startswith('RS') and vals.notna().any():
        med = vals.median()
        if 0.2 < med < 5:                      # 배수(1=시장과 같음). 퍼센타일(0~100)이면 해당 없음
            return 1.0
    return 0.0


def signed_column(name: str, vals: pd.Series) -> bool:
    n = str(name)
    if n in NO_COLOR or n.startswith('_'):
        return False
    if _LEVEL.search(n):
        return False
    if vals.notna().sum() == 0:
        return False
    if (vals < 0).any():
        return True
    return any(h in n for h in _SIGNED) or n.upper().startswith('RS')


def _bg(d: float, scale: float) -> str:
    if d != d or d == 0 or scale <= 0:
        return ''
    t = min(1.0, abs(d) / scale) ** 0.6     # 제곱근 근처 압축 — 두꺼운 꼬리(수익률·성장률)에서 보통 값이 묻히지 않게
    a = A_MIN + t * (A_MAX - A_MIN)
    r, g, b = GREEN if d > 0 else RED
    return f'background-color: rgba({r},{g},{b},{a:.3f})'


LIVE = {GREEN: (139, 63, 217), RED: (234, 138, 0)}          # 아직 확정되지 않은 행(보유 중) — 이익 보라, 손실 주황


def live_bg(css: str) -> str:
    for a, b in LIVE.items():
        css = css.replace('rgba(%d,%d,%d,' % a, 'rgba(%d,%d,%d,' % b)
    return css


def color_plan(df: pd.DataFrame) -> dict:
    """열 → (center, scale). 칠할 열만 담는다. 테스트·설명용으로 따로 뺐다."""
    plan = {}
    for c in df.columns:
        if isinstance(df[c], pd.DataFrame):     # 중복 열 이름
            continue
        v = numeric_view(df[c])
        if v.notna().sum() == 0:
            # 글자 판정 열(흑자전환/악화/✅ …) — 값의 절반 이상이 짧은 판정어일 때만
            nn = df[c].dropna().astype(str)
            nn = nn[~nn.isin(['-', '—', '?', ''])]
            if (len(nn) and str(c) not in NO_COLOR
                    and nn.map(_word_sign).ne(0).mean() >= 0.5):
                plan[c] = (0.0, 1.0)
            continue
        if not signed_column(c, v):
            continue
        ctr = _center(str(c), v)
        d = (v - ctr).abs().dropna()
        d = d[d > 0]
        if d.empty:
            continue
        scale = float(d.quantile(.90)) if len(d) >= 5 else float(d.max())
        plan[c] = (ctr, scale or float(d.max()))
    return plan


def apply_colors(sty: Styler, df: pd.DataFrame) -> Styler:
    for c, (ctr, scale) in color_plan(df).items():
        def _f(x, ctr=ctr, scale=scale):
            v = _parse(x) if not isinstance(x, (int, float)) or isinstance(x, bool) else float(x)
            if v != v:
                ws = _word_sign(x)
                return _bg(ws * scale, scale) if ws else ''
            return _bg(v - ctr, scale)
        sty = sty.map(_f, subset=[c])
    return sty


_NO_HELP = "화면 순서 번호 — 머리글을 눌러 정렬하거나 걸러내도 1부터 다시 셉니다."


# ── 표 형식 (2026-10-19) ───────────────────────────────────────────
_ALIAS = {'종목명': '종목', '기업': '종목', '기업명': '종목', 'name': '종목',
          '티커': '코드', 'Ticker': '코드', 'ticker': '코드', 'sym': '코드',
          'Symbol': '코드', 'symbol': '코드', '심볼': '코드', '종목코드': '코드'}
_ROWNO = {'#', 'No', 'No.', 'no', '순번', '번호'}
_CELL_RE = re.compile(r'^\s*([+\-−]?)\s*([$₩]?)\s*([+\-−]?)(\d[\d,]*(?:\.\d+)?)\s*'
                      r'(%p|%|bp|p|x|배|억|조|원|B|M|K|T)?\s*$')
_SCALE = {'억': ('억', 1), '조': ('억', 1e4),
          'K': ('B', 1e-6), 'M': ('B', 1e-3), 'B': ('B', 1), 'T': ('B', 1e3)}
CAP_MIXED = '시총(억원·$B)'
_MISSING = {'', '-', '—', '·', 'None', 'nan', 'NaN', 'N/A', 'n/a'}


_ID_COLS = {'코드', 'sym', '티커', 'Ticker', 'ticker', 'Symbol', 'symbol', '종목코드', '심볼',
            '주차', '연도', '연월', '월', '달', '기준일', '날짜', '일자', '진입일', '회복일', '고점일', '저점일',
            '발표일', '기준분기', '분기', 'period', '기간', '회차', '결정일', '청구 종료'}


def _unit_convert(col: pd.Series):
    """칸 단위가 한 가지로 모이는 글자 열이면 (숫자 열, 단위) — 아니면 None."""
    if col.dtype != object or str(col.name) in _ID_COLS:
        return None
    _sv = col.dropna().astype(str).str.strip()
    if _sv.str.fullmatch(r'0\d+').any():          # '005930' 같은 코드 — 숫자로 바꾸면 0 이 사라진다
        return None
    vals = col.dropna().astype(str).str.strip()
    vals = vals[~vals.isin(_MISSING)]
    if len(vals) == 0:
        return None
    out, units, curs = {}, set(), set()
    for i, v in vals.items():
        m = _CELL_RE.match(v)
        if not m:
            return None
        s1, d, s2, n, u = m.groups()
        x = float(n.replace(',', '')) * (-1 if '-' in (s1 + s2) or '−' in (s1 + s2) else 1)
        if d:
            curs.add(d)
        if u in _SCALE:
            base, k = _SCALE[u]
            x *= k
            u = base
        if u:
            units.add(u)
        out[i] = x
    if not (units or curs):
        # 단위 없는 숫자 + None 이 섞인 글자 열 → 숫자 열로(화면에 'None' 이 찍히던 문제, 2026-10-19)
        num = pd.Series(float('nan'), index=col.index)
        for i, x in out.items():
            num[i] = x
        return num, ''
    if len(units) > 1 or len(curs) > 1:
        return None
    u = units.pop() if units else ''
    c = curs.pop() if curs else ''
    if c == '₩':
        u = u + '원' if u in ('', '억') else u
    elif c == '$':
        u = '$' + u
    num = pd.Series(float('nan'), index=col.index)
    for i, x in out.items():
        num[i] = x
    # 2026-10-21 — 규모에 맞는 단위로: '853,000억' 처럼 0 이 줄줄이 붙지 않게 중앙값이 1조 이상이면 조,
    #   $B 인데 중앙값이 1 미만이면 $M. 시총 열은 사용자 규칙(한국 시총 = 억원)이라 그대로 둔다.
    med = num.abs().median()
    if '시총' not in str(col.name) and med == med:
        if u in ('억', '억원') and med >= 1e4:
            num, u = num / 1e4, u.replace('억', '조')
        elif u in ('B', '$B') and med < 1:
            num, u = num * 1e3, u.replace('B', 'M')
    return num, u


# 숫자 열인데 머리에 단위가 없는 것 — 이름으로 단위를 단다(규칙 ③)
_HEAD_UNIT = [
    (re.compile(r'^(평균|중앙값|시장대비|그주상승|고점대비|저점대비|YTD|매출YoY|매출성장|GPM|OPM|NPM|ROE|ROA|'
                r'이후\d+주|\d+개월상승|향후\dM계절성|수익률|상승률|승률|알파|MDD)$'), '%'),
    (re.compile(r'^(매출가속|이익가속|ΔGPM|ΔOPM|ΔNPM|ΔROE)$'), '%p'),
    (re.compile(r'^(RS\d+|PER|PBR|PSR|PEG|손익비)$'), '배'),   # RS 단독은 백분위(2026-10-26 'RS(배)' 오표기)
    (re.compile(r'^(신호|신호 수|표본)$'), '건'),
    (re.compile(r'^(누적|보유|청산|통과수)$'), '종'),
    (re.compile(r'^(종가|현재가|52주고|52주저|진입가|매수가|평단|그주종가)$'), '현지'),
]


def _head_unit(name: str, col: pd.Series):
    if '(' in name or '%' in name or col.dtype.kind not in 'fi':
        return None
    for rx, u in _HEAD_UNIT:
        if rx.match(name):
            return u
    return None


_TIME_COL = re.compile(r'^(연도|연월|날짜|일자|관측일|기준일|매수일|매도일|체결.*|월|date|Date)(\(.*\))?$')


def time_desc(df: pd.DataFrame) -> pd.DataFrame:
    """B2 정렬 표준(2026-11-20) — 시계열 표는 최신이 위. 첫 데이터 열(No.·종목·코드·시총 다음)이 시간 열이고
    오름차순이면 뒤집고 No. 를 다시 매긴다. 숫자로만 된 '연도' 문자열은 정수로(문자열은 정렬·필터를 깨뜨린다).
    합계·평균 행이 섞여 단조가 아니면 건드리지 않는다."""
    lead = {'No.', '종목', '코드'}
    first = next((c for c in df.columns if c not in lead and not str(c).startswith('시총')), None)
    if first is None or not _TIME_COL.match(str(first)) or len(df) < 3:
        return df
    s = df[first]
    if s.dtype == object and s.dropna().astype(str).str.fullmatch(r'\d{4}').all():
        df = df.copy()
        df[first] = s = pd.to_numeric(s, errors='coerce').astype('Int64')
    if s.dtype == object and not s.dropna().astype(str).str.match(r'\d{2,4}[-./년]').all():
        return df                                           # '평균'·'합계' 같은 글자 행 → 날짜 열이 아님
    try:
        if s.isna().any() or not s.is_monotonic_increasing or s.is_monotonic_decreasing:
            return df
    except TypeError:
        return df
    df = df.iloc[::-1].reset_index(drop=True)
    if 'No.' in df.columns:
        df['No.'] = range(1, len(df) + 1)
    return df


def normalize(df: pd.DataFrame):
    """(새 df, 이름 변환표 old→new, 단위를 걷어낸 열 집합)."""
    df = df.copy()
    if not isinstance(df.index, pd.RangeIndex) and df.index.name not in (None, ''):
        df = df.reset_index()
    elif not isinstance(df.index, pd.RangeIndex) and df.index.dtype == object:
        df = df.reset_index().rename(columns={'index': '항목'})
    df = df.reset_index(drop=True)
    ren, conv = {}, set()
    cols = [str(c) for c in df.columns]
    for c in df.columns:
        new = c
        if c in _ALIAS and _ALIAS[c] not in cols and _ALIAS[c] not in ren.values():
            new = _ALIAS[c]
        r = _unit_convert(df[c])
        if r is not None:
            num, u = r
            df[c] = num
            bare = u.lstrip('$')
            if u and u not in str(new) and not (bare and bare in str(new)):
                new = f'{new}({u})'
            elif not u:
                hu = _head_unit(str(new), df[c])
                if hu:
                    new = f'{new}({hu})'
            conv.add(new)
        else:
            hu = _head_unit(str(new), df[c])
            if hu:
                new = f'{new}({hu})'
        if new != c:
            ren[c] = new
    df = df.rename(columns=ren)
    # 2026-10-19 사용자 요청 — 한국 종목이 있는 표의 시총은 **억원**. ($B 로 '0.3B' 는 감이 안 온다)
    #   미국만 있는 표는 $B 그대로. 섞인 표도 억원으로 통일(같은 단위여야 정렬·필터가 성립한다).
    # 2026-10-26 사용자 규칙 갱신 — 한국 = 억원, 미국 = $B. **섞인 표는 값은 각자 단위 그대로 두고
    #   머리행에 두 단위를 함께 적는다** '시총(억원·$B)'(두 단위가 다르다는 걸 보이게). 기본 정렬은 호출부가 달러 환산으로.
    capb = next((c for c in df.columns if str(c) == '시총($B)'), None)
    if capb is not None and FX['fn']:
        kr = _kr_rows(df)
        if kr is not None and kr.any():
            try:
                rate = float(FX['fn']())
                v = pd.to_numeric(df[capb], errors='coerce')
                name = '시총(억원)' if kr.all() else CAP_MIXED
                df[capb] = v.where(~kr, (v * rate * 10).round(0)).where(kr, v.round(1))
                df = df.rename(columns={capb: name})
                src = next((k for k, v in ren.items() if v == capb), capb)
                ren[src] = name
                conv.add(name)
            except Exception:
                pass
    # 가격 머리글의 통화 — 전부 한국이면 (원), 전부 미국이면 ($), 섞이면 (현지). 머리글이 짧아야 표가 안 넓어진다.
    _kr = _kr_rows(df)
    if _kr is not None and len(df):
        tag = '원' if _kr.all() else ('$' if not _kr.any() else None)
        if tag:
            r2 = {c: str(c).replace('(현지)', f'({tag})') for c in df.columns if str(c).endswith('(현지)')}
            if r2:
                df = df.rename(columns=r2)
                for k, v in list(ren.items()):
                    if v in r2:
                        ren[k] = r2[v]
                for old_c, new_c in r2.items():
                    if old_c not in ren.values() and old_c not in ren:
                        ren[old_c] = new_c
                conv = {r2.get(c, c) for c in conv}
    n = len(df)
    for c in list(df.columns):
        if str(c) in _ROWNO and n and pd.to_numeric(df[c], errors='coerce').tolist() == list(range(1, n + 1)):
            df = df.drop(columns=[c])
    df.insert(0, 'No.', range(1, n + 1))
    cap = next((c for c in df.columns if str(c).startswith('시총') or '시가총액' in str(c)), None)
    lead = ['No.'] + [c for c in ('종목', '코드', cap) if c is not None and c in df.columns]
    df = df[lead + [c for c in df.columns if c not in lead]]
    # 2026-11-08 차니 "소수는 둘째 자리까지, 11.350000000000001 같은 무의미한 자릿수 없이" — 실수 열은 값 자체를 둘째 자리로 반올림
    for c in df.columns:
        if pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].round(2)
    return df, ren, conv


def _remap_subset(sub, ren):
    if sub is None:
        return None
    if isinstance(sub, str):
        return ren.get(sub, sub)
    if isinstance(sub, (list, tuple, pd.Index)) and not (isinstance(sub, tuple) and len(sub) == 2
                                                       and not isinstance(sub[0], str)):
        return [ren.get(x, x) for x in sub]
    return sub


def _safe(func):
    def f(*a, **k):
        try:
            return func(*a, **k)
        except Exception:
            return ''
    return f


_PRINTF = re.compile(r'%([+]?)(,?)\.?(\d*)([dfi])')


def _na_dash(sty: Styler, df: pd.DataFrame, cfg: dict) -> Styler:
    """수치 열의 결측만 '-' 로. 값 표시는 column_config 의 printf 형식(없으면 소수 1자리)을 따른다.
    호출부가 이미 서식을 단 칸은 건드리지 않는다."""
    taken = {c for (_, c) in sty._display_funcs} if hasattr(sty, '_display_funcs') else set()
    fm = {}
    for i, c in enumerate(df.columns):
        if c == 'No.' or i in taken or not pd.api.types.is_numeric_dtype(df[c]) or not df[c].isna().any():
            continue
        f = (cfg.get(c) or {}).get('type_config', {}).get('format') if isinstance(cfg.get(c), dict) else None
        m = _PRINTF.search(f or '')
        plus, dp = (m.group(1), (0 if m.group(4) in 'di' else int(m.group(3) or 0))) if m else ('', 1)
        if not m and pd.api.types.is_integer_dtype(df[c].dropna()):
            dp = 0
        if not m and df[c].dropna().apply(lambda v: float(v).is_integer()).all():
            dp = 0
        fm[c] = (lambda v, dp=dp, plus=plus: '-' if pd.isna(v) else f"{v:{plus},.{dp}f}")
    return sty.format(fm) if fm else sty


def restyle_for(sty: Styler, new_df: pd.DataFrame, ren: dict, conv: set) -> Styler:
    """호출부 Styler 의 서식·색 함수를 정규화한 표로 옮긴다."""
    new = new_df.style
    for fn, args, kw in sty._todo:
        args = list(args)
        if args:
            args[0] = _safe(args[0]) if callable(args[0]) else args[0]
            args[-1] = _remap_subset(args[-1], ren)
        new._todo.append((fn, tuple(args), kw))
    pos = {c: i for i, c in enumerate(new_df.columns)}
    for (r, c), f in sty._display_funcs.items():
        old = sty.data.columns[c]
        nm = ren.get(old, old)
        if nm in pos and nm not in conv:
            new._display_funcs[(r, pos[nm])] = f
    # 2026-10-21 — conv 가 비면 format({}) 가 **모든 열의 서식을 기본값으로 덮어** 호출부 서식(부호·소수 자리)이
    #   사라졌다(재무제표 증감 '+17' → '16.800000'). 변환한 열이 있을 때만, 그 열에만 건다.
    if conv:
        new.format({c: (lambda v: '-' if pd.isna(v) else f'{v:,.0f}') if str(c).endswith('원)')
                    else (lambda v: '-' if pd.isna(v) else f'{v:,.1f}') for c in conv}, subset=list(conv))
    for a in ('table_styles', 'css', 'table_attributes'):
        if hasattr(sty, a):
            setattr(new, a, getattr(sty, a))
    return new


_FMT_SPEC = re.compile(r'%[+\-#0 ]*\d*(?:\.\d+)?[dfeEgGis]')


def strip_fmt_units(cfg: dict) -> dict:
    """column_config 의 표시 포맷이 칸 안에 단위를 다시 붙이지 않게('$%.1fB' → '%.1f')."""
    for k, v in list(cfg.items()):
        if not isinstance(v, dict):
            continue
        tc = v.get('type_config') or {}
        f = tc.get('format')
        if isinstance(f, str) and '%' in f:
            m = _FMT_SPEC.search(f.replace('%%', ''))
            if m and m.group(0) != f:
                v = dict(v)
                v['type_config'] = dict(tc, format=m.group(0))
                cfg[k] = v
    return cfg


_PRINTF_NUM = re.compile(r'%(\+)?(0|\'.)?(-)?(,|_)?(\d+)?(\.\d+)?([dif])')


def _yearish(s: pd.Series) -> bool:
    """연도·코드처럼 쉼표를 찍으면 안 되는 정수 열(2,025 가 되면 안 된다)."""
    if str(s.name) in _ID_COLS or str(s.name) == 'No.':
        return True
    v = pd.to_numeric(s, errors='coerce').dropna()
    return len(v) > 0 and bool(((v >= 1900) & (v <= 2100) & (v == v.round())).all())


def add_thousands(cfg: dict, df: pd.DataFrame) -> dict:
    """2026-10-21 — 모든 표 숫자에 천 단위 쉼표. Streamlit 기본 표시는 쉼표를 안 찍는다(numbro thousandSeparated:false).
    printf 서식 '%.1f'·'%+.1f'·'%d' → '%,.1f'·'%+,.1f'·'%,d' (Streamlit sprintf-js 는 '+' 다음 ',' 순서만 받는다)."""
    for k, v in list(cfg.items()):
        if not isinstance(v, dict) or k not in df.columns or _yearish(df[k]):
            continue
        tc = v.get('type_config') or {}
        f = tc.get('format')
        if not (isinstance(f, str) and '%' in f):
            continue
        m = _PRINTF_NUM.search(f)
        if not m or m.group(4):
            continue
        sign, pad, left, _, width, prec, typ = m.groups()
        nf = f[:m.start()] + '%' + (sign or '') + (pad or '') + (left or '') + ',' + (width or '') + (prec or '') + typ + f[m.end():]
        v = dict(v)
        v['type_config'] = dict(tc, format=nf)
        cfg[k] = v
    return cfg


# ── 종목 클릭 → 종목 분석 (2026-10-19) ────────────────────────────
NAV = {'fn': None}
FX = {'fn': None}      # 원/달러 — 대시보드가 set_fx(_usdkrw) 로 넣는다


def set_fx(fn):
    FX['fn'] = fn


def _kr_rows(df):
    """행마다 한국 종목인가. '시장' 열이 있으면 그걸, 없으면 코드 모양(6자리)으로."""
    if '시장' in df.columns:
        return df['시장'].astype(str).str.upper().eq('KR')
    if '코드' in df.columns:
        return df['코드'].astype(str).str.fullmatch(r'\d{5}[0-9A-Z]')
    return None


def set_nav(fn):
    """dashboard 가 '종목 분석으로 이동' 함수를 꽂는다. 표의 종목·코드 칸 클릭 → fn(코드)."""
    NAV['fn'] = fn


# ── 열 폭을 내용에 맞춘다 (2026-10-19) ────────────────────────────
#   Streamlit 기본 폭은 내용과 무관하게 넓다(No. 열이 숫자 한 자리에 100px+).
#   머리글·값 중 가장 긴 것 기준으로 px 를 잡고, 표 전체 폭도 내용만큼만 쓴다.
import unicodedata as _ud


def _dw(s: str) -> int:
    return sum(2 if _ud.east_asian_width(ch) in ('W', 'F') else 1 for ch in s)


def _fmt_len(v) -> int:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return 1
    if isinstance(v, float):
        return len(f'{v:,.1f}')
    return _dw(str(v))


# 표 높이 계측값(2026-10-24, 크로미움 실측): 앱 CSS 가 글자 기준을 14px 로 줄여 머리행·행이 31px.
#   row_height 를 따로 주면 행만 그 값이고 머리행은 31 그대로다. 테두리 2px.
HEAD_PX, ROW_PX, BORDER_PX = 31, 31, 2
HSCROLL = 8           # 가로 스크롤바 자리(윈도, CSS 로 6px). 넓은 표에만


def fit_height(n: int, row_height=None) -> int:
    """n행이 빈 행 없이 딱 들어가는 높이(px)."""
    return HEAD_PX + max(int(n), 1) * int(row_height or ROW_PX) + BORDER_PX


# ── 표가 놓인 칸의 폭 (2026-10-24) ─────────────────────────────────
#   종목마다 글 길이가 달라(부문명·주요제품) 반쪽 칸에서 표가 넘쳐 오른쪽 열이 잘렸다.
#   서버는 화면 폭을 모르지만 st.columns 비율은 안다 → 본문 폭 × 비율로 '들어갈 자리'를 어림한다.
PAGE_PX = 1150          # 본문 최대 1320(1400−여백)이지만 노트북(1280~1366px) 화면에 맞춰 보수적으로 — 넘쳐서 숫자가 잘리는 것보다 글이 줄어드는 게 낫다
GAP_PX = 28             # 칸 사이 간격(중간 gap) 몫


def _patch_blocks():
    """st.columns 가 만든 칸에 비율(_mo_frac)을 붙인다. 한 번만."""
    from streamlit.delta_generator import DeltaGenerator as _DG
    if getattr(_DG._block, '_mo_frac', False):
        return
    _orig = _DG._block

    def _block(self, block_proto=None, dg_type=None, *args, **kwargs):
        # 2026-11-06 — Streamlit 1.67 이 _block 에 agent_props 인자를 추가해 옛 서명이 앱 전체를 죽였다
        #   (requirements 는 >=1.66 → 클라우드가 다시 설치하면 1.67). 모르는 인자는 그대로 넘긴다.
        dg = _orig(self, block_proto, dg_type, *args, **kwargs)
        try:
            if block_proto is not None and block_proto.WhichOneof('type') == 'column':
                dg._mo_frac = float(block_proto.column.weight) or 1.0
        except Exception:
            pass
        return dg
    _block._mo_frac = True
    _DG._block = _block
    if not getattr(_DG.metric, '_mo', False):
        _DG.metric = _metric_patch(_DG.metric)
    if not getattr(_DG.plotly_chart, '_mo', False):
        _DG.plotly_chart = _plotly_patch(_DG.plotly_chart)


def avail_px() -> int:
    """지금 그리려는 자리의 대략적 폭(px). 칸 안의 칸이면 비율을 곱한다."""
    try:
        import streamlit as st
        dg = st._main._active_dg
        w, n = float(PAGE_PX), 0
        while dg is not None and n < 12:
            # DeltaGenerator 는 없는 속성도 함수로 돌려준다(__getattr__) → __dict__ 에서 직접 읽는다
            f = vars(dg).get('_mo_frac')
            if isinstance(f, float) and f > 0:
                w = w * f - GAP_PX
            dg = vars(dg).get('_parent')
            n += 1
        return int(max(w, 240))
    except Exception:
        return PAGE_PX


def auto_widths(df: pd.DataFrame, cfg: dict, avail: int | None = None) -> dict:
    """열 폭 = 내용 폭. 자리(avail)를 넘으면 **글 열부터** 줄여 맞춘다 — 숫자 열은 자르지 않는다
    (잘린 글은 마우스를 올리면 전체가 보인다)."""
    cfg = dict(cfg or {})
    want, floor, textcol, fixed = {}, {}, set(), {}
    for c in df.columns:
        col = df[c].head(300)
        # 머리글(12px)은 값보다 좁게 친다 — 머리글이 열 폭을 지배하지 않게(2026-10-19)
        hw = _dw(str(c)) * 6.1 + 22
        vw = max([_fmt_len(v) for v in col.tolist()] or [1]) * 7.3 + 18
        is_text = col.dtype == object and str(c) not in ('No.', '코드')
        # 문장 열('할 일·근거')은 넓게, 이름 열은 240·종목은 170 상한(2026-10-19·24)
        _cap = 520 if (is_text and str(c) != '종목' and vw > 360) else 240
        px = int(min(max(hw, vw, 44), _cap))
        if str(c) == '종목':
            px = min(px, 170)
        cur = cfg.get(c)
        if isinstance(cur, dict) and isinstance(cur.get('width'), (int, float)):
            fixed[c] = cur['width']                       # 호출부가 정한 숫자 폭은 존중
            continue
        if isinstance(cur, dict) and isinstance(cur.get('width'), str) and px <= 400:
            continue                                      # 'small'·'medium'·'large' 그대로
        want[c] = px
        if is_text:
            textcol.add(c)
            floor[c] = int(max(hw, 96))                   # 글 열은 머리글이 보이는 만큼까지 줄일 수 있다
        else:
            floor[c] = px
    if avail:
        total = sum(want.values()) + sum(fixed.values())
        over = total - avail
        room = sum(want[c] - floor[c] for c in textcol)
        if over > 0 and room > 0:
            k = min(1.0, over / room)                     # 글 열의 '줄일 수 있는 몫'을 같은 비율로
            for c in textcol:
                want[c] = int(want[c] - (want[c] - floor[c]) * k)
    for c, px in want.items():
        cur = cfg.get(c)
        cfg[c] = dict(cur, width=px) if isinstance(cur, dict) else {'width': px}
    return cfg


def total_width(cfg: dict) -> int:
    return int(sum(v['width'] for v in cfg.values()
                   if isinstance(v, dict) and isinstance(v.get('width'), (int, float))))


def src(text: str, asof: str | None = None):
    """이후 그려지는 표들의 출처·갱신일. 다음 src() 호출 전까지 유지된다."""
    import streamlit as st
    st.session_state['_tbl_src'] = (text, asof)


def _footer(st, text, asof):
    """표 아래 `출처 · 마지막 갱신` (CLAUDE.md 2026-10-19 — 안 주면 '⚠️ 미지정'이 뜬다).

    ⚠️ 2026-12-24 — `_caption_patch` 는 `출처` 로 시작하는 캡션을 **접기에서 빼 둔다**(법적 문구와
       같이 묶여 있었다). 그래서 연구실 출처 줄이 176자까지 통으로 깔렸다(실측 11줄 중 2줄).
       여기서 **원천과 마지막 갱신은 보이게 두고 열 정의만 접는다** — CLAUDE.md 가 요구하는
       두 가지는 화면에 남고, 긴 설명만 '자세히'로 간다. **글자는 버리지 않는다(이동).**
    """
    if not text:
        text, asof = st.session_state.get('_tbl_src') or (None, None)
    txt, ao = text or '⚠️ 미지정', asof or '미상'
    tail = f" · 마지막 갱신: {ao}"
    room = NOTE_MAX - len('출처: ') - len(tail)
    if len(txt) > room and ' · ' in txt:
        head, rest = split_note(txt, max(room, 40))
        if rest:
            return st.markdown(
                f"<div class='mo-note'>{_md_inline('출처: ' + head + tail)}"
                f"<details><summary>자세히 ▾</summary>{_md_inline(rest)}</details></div>",
                unsafe_allow_html=True)
    st.caption(f"출처: {txt}{tail}")


# ── 긴 설명 접기 (2026-10-24) ─────────────────────────────────────
#   캡션이 최대 415자 — 표·차트 아래 회색 문단이 화면을 덮었다. 첫 문장만 보이고 나머지는 '자세히'.
#   글자를 지우지 않는다(데이터 원칙: 한계는 화면에 남긴다). 출처 줄·예외 문구(백틱 시작)는 그대로.
NOTE_MAX = 150


def _md_inline(t: str) -> str:
    import html as _h, re as _re
    t = _h.escape(t, quote=False)
    t = _re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = _re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = _re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2" target="_blank">\1</a>', t)
    return t.replace('\n', '<br>')


def split_note(text: str, limit: int = NOTE_MAX):
    """(머리, 나머지). 짧으면 나머지는 ''. 문장 끝(. — ·) 에서 자르고 없으면 공백에서."""
    t = text.strip()
    if len(t) <= limit:
        return t, ''
    cut = -1                                     # 첫 문장(30자 이상)에서 끊는다 — 요지만 보이게
    for mark in ('. ', ' — ', '; '):
        i = t.find(mark, 30)
        if i != -1 and i + 1 <= limit and (cut < 0 or i + 1 < cut):
            cut = i + (1 if mark == '. ' else 0)
    if cut < 20:
        #   ⚠️ 2026-12-24 — docstring 은 `·` 에서 자른다고 했지만 **목록에 없었다.**
        #      그래서 `· 미국 2014-03-01 ~ 2026-12-07` / `(12.8년) ·` 처럼 **토막 중간**이
        #      잘렸다(연구실 측정 조건 배너, 실측). 이런 캡션은 `·` 로 끊어 읽는 글이므로
        #      마지막 `·` 경계에서 자른다 — 문장 부호가 있을 때의 '첫 문장만' 규칙은 그대로.
        cut = t.rfind(' · ', 0, limit)
    if cut < 20:
        cut = t.rfind(' ', 0, limit)
    if cut < 20:
        cut = limit
    head, rest = t[:cut].strip(), t[cut:].strip(' —;')
    if head.count('**') % 2:                     # 굵게 표시가 반으로 갈라지지 않게
        return t, ''
    return head, rest


# 2026-11-08 차니 — 글 속 숫자도 '11.350000000000001%' 같은 부동소수 자릿수 금지: 소수 셋째 자리 이상 숫자는 둘째 자리로.
_LONGF = re.compile(r'(?<![\d.])(-?\d+\.\d{3,})(?![\d.])')


def clean_num(t):
    if not isinstance(t, str) or '.' not in t:
        return t
    return _LONGF.sub(lambda m: f"{float(m.group(1)):,.2f}".rstrip('0').rstrip('.'), t)


def md_safe(t, html=False):
    """글 속 '2016.12~2026.09 … 2021.12~' 의 물결 두 개가 취소선으로, '$B/$M' 가 수식으로 바뀌지 않게 한다.
    일부러 쓴 취소선(~~)·이미 막은 것(\\~ \\$)·코드(`)·HTML 은 그대로 둔다. 2026-12-23"""
    if not isinstance(t, str) or html or '`' in t or '$$' in t:
        return t
    t = re.sub(r'(?<![\\~])~(?!~)', r'\\~', t)
    return re.sub(r'(?<![\\\w])\$(?=[BMKT]\b|\d)', r'\\$', t)


_SIGNED_IN = re.compile(r'(?<![\w.~%()\-−])([+\-−])(?=\d)')


def delta_sign(delta):
    """지표 카드 보조글 속 숫자의 부호: 1·-1, 부호 있는 숫자가 없으면 0. 부호로 시작하거나 숫자 하나뿐이면 None(원래대로)."""
    if not isinstance(delta, str) or not delta.strip() or re.match(r'\s*([+\-−]|\$?[\d.,]+\s*[^\s\d]{0,3}\s*$)', delta):
        return None
    m = _SIGNED_IN.search(delta)
    return 0 if not m else (1 if m.group(1) == '+' else -1)


def _metric_patch(orig):
    """'5일 -3.23조원' 처럼 글로 시작하면 Streamlit 은 늘 '오름'으로 보고 ↑·초록을 붙였다(뜻이 반대). 2026-12-23
    화살표를 직접 정한 호출(delta_arrow)과 off 색은 건드리지 않는다."""
    def metric(self, label, value, delta=None, delta_color='normal', *a, **kw):
        if not a and 'delta_arrow' not in kw:
            s = delta_sign(delta)
            if s == 0:
                kw['delta_arrow'] = 'off'
            elif s == -1:
                kw['delta_arrow'] = 'down'
                delta_color = {'normal': 'inverse', 'inverse': 'normal'}.get(delta_color, delta_color)
        return orig(self, label, value, delta, delta_color, *a, **kw)
    metric._mo = True
    return metric


#   날짜 간격에만 맞는 범위만 쓴다 — 왼쪽을 None 으로 열면 숫자 축에도 걸린다
DATE_STOPS = [dict(dtickrange=[86400000, 'M1'], value='%m/%d'), dict(dtickrange=['M1', 'M6'], value='%Y-%m'),
              dict(dtickrange=['M12', None], value='%Y')]


def chart_std(fig):
    """모든 Plotly 차트 공통 — 날짜 축은 숫자로('Nov 2025' → 2025-11), 오른쪽 축은 자기 눈금(16.99·14.38 같은 값 방지).
    호출부가 정한 형식은 그대로 둔다. Streamlit 이 템플릿을 자기 것으로 바꿔서 그림에 직접 적는다. 2026-12-23"""
    try:
        for ax in fig.select_xaxes():
            if ax.tickformat is None and not ax.tickformatstops and ax.ticktext is None:
                ax.tickformatstops = DATE_STOPS
        for ax in fig.select_yaxes():
            if ax.overlaying and ax.tickmode is None and ax.tickvals is None:
                ax.tickmode = 'auto'
    except AttributeError:                       # Figure 가 아니면(dict 등) 그대로
        pass
    return fig


def _plotly_patch(orig):
    def plotly_chart(self, figure_or_data, *a, **kw):
        return orig(self, chart_std(figure_or_data), *a, **kw)
    plotly_chart._mo = True
    return plotly_chart


def _text_patch(orig):
    def f(body=None, *a, **kw):
        return orig(md_safe(clean_num(body), kw.get('unsafe_allow_html')), *a, **kw)
    return f


def _caption_patch(st, orig):
    def caption(body, *a, **kw):
        raw = clean_num(body)
        body = md_safe(raw, kw.get('unsafe_allow_html'))
        try:
            if a or set(kw) - {'unsafe_allow_html'} or not isinstance(body, str):
                return orig(body, *a, **kw)
            t = raw.strip()
            # 법적 안내(투자 권유 아님·면책)는 접지 않는다 — 다 보여야 한다
            if t.startswith('`') or t.startswith('출처') or '<' in t or '$' in t or '권유' in t or '책임' in t:
                return orig(body, *a, **kw)
            head, rest = split_note(t)
            if not rest:
                return orig(body, *a, **kw)
            return st.markdown(f"<div class='mo-note'>{_md_inline(head)}<details><summary>자세히 ▾</summary>"
                               f"{_md_inline(rest)}</details></div>", unsafe_allow_html=True)
        except Exception as e:
            if type(e).__module__.startswith('streamlit'):
                raise
            return orig(body, *a, **kw)
    return caption


# ── 설치 ──────────────────────────────────────────────────────────
def begin_run(st):
    """스크립트 매 실행 맨 위에서 호출 — 같은 줄의 표가 여러 번 그려질 때 키 순번을 0부터."""
    st.session_state['_tbl_seen'] = {}
    st.session_state['_tbl_src'] = (None, None)


# ── AgGrid 경로 (2026-11-04) ───────────────────────────────────────
# 왜: st.dataframe 의 머리글 클릭 정렬은 브라우저 안에서만 일어나 'No.' 가 행을 따라 움직인다(Streamlit 1.66 에
#   고정 행번호 옵션 없음 — 직접 확인). AgGrid 는 No. 를 '화면 순서'(rowIndex+1)로 그려 어떤 정렬에도 1부터.
# 규격은 st.dataframe 경로와 같다: 같은 normalize·필터·부호 색(color_plan)·소수 자리·'-' 결측·종목 클릭 이동.
GRID_ON = os.environ.get('TABLE_GRID', '1') != '0'      # 끄기 스위치: 환경변수 TABLE_GRID=0 → 전부 st.dataframe
G_ROW, G_HEAD = 31, 33          # 그리드 전용(위 HEAD_PX·ROW_PX 와 이름을 겹치지 않게 — 겹치면 기존 표 높이가 바뀐다)
_FONT = "'Pretendard','Pretendard Variable',-apple-system,'Segoe UI','Malgun Gothic',system-ui,sans-serif"


def _fmt_spec(cfg_v) -> tuple:
    """column_config 항목 → (소수 자리, 쉼표). 모르면 (None, True) = 값대로 최대 1자리."""
    fmt = ''
    if isinstance(cfg_v, dict):
        fmt = str((cfg_v.get('type_config') or {}).get('format') or '')
    if not fmt or fmt == 'localized':
        return None, True
    m = re.search(r'\.(\d)f', fmt)
    dp = int(m.group(1)) if m else 0
    return dp, ',' in fmt


def _fmt_full(cfg_v) -> dict:
    """printf 서식 → 그리드 표시 규칙(소수 자리·쉼표·부호·앞뒤 글자). '%+.1f'·'%.0f%%'·'%,d' 를 그대로 살린다."""
    dp, comma = _fmt_spec(cfg_v)
    fmt = str(((cfg_v or {}).get('type_config') or {}).get('format') or '') if isinstance(cfg_v, dict) else ''
    m = re.search(r'%([+,]*)(?:\.(\d))?[dfg]', fmt)
    out = dict(dp=dp, comma=comma, plus=False, pre='', suf='')
    if m:
        out['plus'] = '+' in m.group(1)
        out['comma'] = comma or ',' in m.group(1)
        out['pre'] = fmt[:m.start()]
        out['suf'] = fmt[m.end():].replace('%%', '%')
    return out


def grid_frame(df: pd.DataFrame, color=True):
    """AgGrid 에 넘길 표 + 숨은 배경색 열. 테스트 가능하게 화면과 분리했다.
    반환 (data, {열: 숨은 색 열 이름}). 색은 apply_colors 와 같은 _bg 를 쓴다(정렬해도 행과 함께 움직임)."""
    data = df.reset_index(drop=True).copy()
    for c in data.columns:            # 날짜는 'YYYY-MM-DD' 글자로(사전순 = 날짜순) — 그리드에 타임스탬프 숫자가 뜨지 않게
        if pd.api.types.is_datetime64_any_dtype(data[c]):
            data[c] = data[c].dt.strftime('%Y-%m-%d')
    bgs = {}
    if color:
        for i, (c, (ctr, scale)) in enumerate(color_plan(df).items()):
            def _one(x, ctr=ctr, scale=scale):
                v = _parse(x) if not isinstance(x, (int, float)) or isinstance(x, bool) else float(x)
                if v != v:
                    ws = _word_sign(x)
                    return _bg(ws * scale, scale) if ws else ''
                return _bg(v - ctr, scale)
            name = f'__bg{i}'
            data[name] = df[c].reset_index(drop=True).map(_one).str.replace('background-color: ', '', regex=False)
            bgs[c] = name
    return data, bgs


# AgGrid 필터 창 한글 (2026-12-06) — 표 위 '🔎 필터·정렬' 팝오버를 지우고 이 창이 그 자리를 대신한다.
#   기본 영어였다(Equals · Filter…). 사이트 전체가 한글이라 그대로 두면 여기만 튄다.
AG_LOCALE = {
    'equals': '같음', 'notEqual': '같지 않음',
    'lessThan': '보다 작음', 'lessThanOrEqual': '이하', 'greaterThan': '보다 큼', 'greaterThanOrEqual': '이상',
    'inRange': '사이', 'inRangeStart': '부터', 'inRangeEnd': '까지',
    'contains': '포함', 'notContains': '포함하지 않음', 'startsWith': '로 시작', 'endsWith': '로 끝남',
    'blank': '값 없음', 'notBlank': '값 있음', 'blanks': '(값 없음)',
    'filterOoo': '걸러낼 값…', 'searchOoo': '검색…', 'applyFilter': '적용', 'resetFilter': '지우기',
    'clearFilter': '지우기', 'cancelFilter': '취소', 'andCondition': '그리고', 'orCondition': '또는',
    'noMatches': '맞는 값 없음', 'loadingOoo': '불러오는 중…', 'noRowsToShow': '행 없음',
    'to': '~', 'of': '/', 'page': '쪽',
}


def render_grid(st, df: pd.DataFrame, cfg: dict, key: str, height: int, color=True, select=False, navigate=True,
                filt=False, spec=(), groups=None, live=None):
    """select=True: st.dataframe(on_select, selection_mode='single-row') 대신 — 반환값 .selection.rows 가 같은 뜻
    (원래 표에서의 위치). 정렬해도 위치는 원래 행을 가리킨다(숨은 __pos 열)."""
    from st_aggrid import AgGrid, GridOptionsBuilder, JsCode

    data, bgs = grid_frame(df, color)
    if live and live[0] in data.columns:                # (열, 값) 인 행은 미확정 — 다른 색으로(2027-01-02 차니)
        _lv = data[live[0]].eq(live[1])
        for n in bgs.values():
            data.loc[_lv, n] = data.loc[_lv, n].map(live_bg)
    import i18n as _I
    _en = _I.lang() != 'ko'
    _hn = _I.tr if _en else str                         # 머리글 표시 이름(열 이름 자체는 한국어 그대로)
    if _en:                                             # 칸 값도 표시용 사본만 — 종목 이름은 회사 이름 사전으로
        for c in data.columns:
            if c in ('종목', '종목명'):
                data[c] = [_I.company(v) for v in data[c]]
            elif not str(c).startswith('__') and c != '코드' and data[c].dtype == object:
                q = str(c) == '분위'                      # 분위 '열'의 10분위 = 10번째 백분위(연구실의 '10분위로 나눔'과 뜻이 다르다)
                data[c] = [(_I.pct(v) if q else _I.tr(v)) if isinstance(v, str) else v for v in data[c]]
    if select:
        data['__pos'] = range(len(data))
    if 'No.' in data.columns:
        data['No.'] = range(1, len(data) + 1)
    gb = GridOptionsBuilder.from_dataframe(data)
    # 2026-12-06 — 표 위 '🔎 필터·정렬' 팝오버를 지우면서 그 기능을 여기로 옮겼다:
    #   열 머리글의 깔때기 아이콘 = 그 열 필터(숫자는 범위, 글자는 포함). 아이콘은 평소 투명이고
    #   머리글에 마우스를 올리거나 필터가 걸린 열에만 보인다(아래 custom_css).
    #   ⚠️ AgGrid 자체 툴바(show_toolbar)는 쓰지 않는다 — 표 위에 '떠 있는' 접힌 상자라 평소엔 보이지도 않고
    #      머리글을 가린다(2026-12-06 실측: position:absolute · visibility:hidden).
    gb.configure_default_column(sortable=True, resizable=True, filter=filt, floatingFilter=False,
                                suppressMovable=True, suppressHeaderMenuButton=True,
                                suppressHeaderFilterButton=not filt,
                                cellStyle={'fontVariantNumeric': 'tabular-nums'})
    for c in data.columns:
        if str(c).startswith('__'):
            gb.configure_column(c, hide=True)
    if 'No.' in data.columns:
        gb.configure_column('No.', headerName='No.', pinned='left', sortable=False, width=58,
                            minWidth=52, maxWidth=70,     # 바닥이 없으면 열이 많은 표에서 'N.' 으로 잘린다(실측)
                            type=[], filter=False, cellClass='ag-right-aligned-cell',
                            headerClass='ag-right-aligned-header',
                            valueGetter=JsCode('function(p){return p.node.rowIndex + 1;}'),
                            headerTooltip='화면 순서 번호 — 머리글을 눌러 정렬해도 1부터 다시 셉니다')
    for c in df.columns:
        if c == 'No.':
            continue
        # 폭 = 머리글·값 중 가장 긴 표시 폭(한글 2칸) — 내용 맞춤. 종목명이 '…'으로 잘리던 것(실측)
        _w = max([_dw(_hn(str(c)))] + [_fmt_len(v) for v in data[c].head(200)])
        # minWidth = 머리글이 절대 안 잘리는 폭. 열이 많은 표에서 AgGrid 가 폭을 균등하게 줄이면서
        #   '매출YoY(…' · '52주고점대비(…' 로 머리글이 잘렸다(2026-12-06 실측 — 사용자 지적).
        #   머리글 글자 실측 비율 = 반각 한 칸당 최대 7.7px(YoY 같은 ASCII) + 칸 여백 14px → 7.9×폭 + 20.
        #   값은 잘려도 뜻이 남지만(아래 tooltip), 머리글이 잘리면 그 열이 무슨 열인지 알 수 없다.
        #   짧은 값 열(코드·시총·%)은 **값도 잘리면 안 된다** — 'GOOGL' 이 'GO…' 가 되면 종목이 바뀐다.
        #   그래서 바닥 = max(머리글 폭, 값 폭 단 120px 까지). 긴 글 열(종목명·업종)만 120px 에서 줄고,
        #   잘린 글자는 마우스를 올리면 tooltip 으로 전체가 보인다.
        _hw = int(7.9 * _dw(_hn(str(c)))) + 20
        _cw = int(min(360, 7.4 * _w + 30))
        opts = {'width': max(_cw, _hw), 'minWidth': max(_hw, min(_cw, 120))}
        _need = (cfg.get(c) or {}).get('width') if isinstance(cfg.get(c), dict) else None
        if isinstance(_need, int) and (_need > 360 or groups and _need >= 200):             # 호출부가 '이 글은 다 보여야 한다'고 정한 열(전략 조건)만
            opts.update(width=_need, minWidth=_need)
        if _en:
            opts['headerName'] = _hn(str(c))
        _cv = cfg.get(c) if isinstance(cfg.get(c), dict) else {}
        if _cv.get('label') and _cv['label'] != c:        # column_config 라벨(예: 'sym' → '코드')을 머리행에
            opts['headerName'] = str(_cv['label'])
        if _cv.get('help'):
            opts['headerTooltip'] = str(_cv['help'])
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            if filt:
                # 범위(이상·이하·사이) — 옛 팝오버의 슬라이더 자리. 기본은 '이상'(= 이 값보다 좋은 것만 보기)
                opts['filter'] = 'agNumberColumnFilter'
                opts['filterParams'] = {'defaultOption': 'greaterThanOrEqual', 'buttons': ['reset'],
                                        'maxNumConditions': 2}
            f = _fmt_full(_cv)
            if _yearish(df[c]):
                f.update(dp=0, comma=False, plus=False)
            js_dp = 'null' if f['dp'] is None else str(f['dp'])
            opts.update(type=['numericColumn'], valueFormatter=JsCode(
                "function(p){var v=p.value; if(v===null||v===undefined||Number.isNaN(v)) return '-';"
                f"var d={js_dp}; if(d===null) d=(Math.abs(v)%1===0)?0:1;"
                f"var s=Number(v).toLocaleString('ko-KR',{{minimumFractionDigits:d,maximumFractionDigits:d,useGrouping:{'true' if f['comma'] else 'false'}}});"
                f"if({'true' if f['plus'] else 'false'} && v>0) s='+'+s;"
                f"return {json.dumps(f['pre'], ensure_ascii=False)}+s+{json.dumps(f['suf'], ensure_ascii=False)};}}"))
        else:
            if filt:
                opts['filterParams'] = {'defaultOption': 'contains', 'buttons': ['reset'], 'maxNumConditions': 1}
            if str(c) in ('종목', '업종', '종목명'):      # 긴 이름이 '…'으로 잘려도 마우스를 올리면 전체가 보이게
                opts['tooltipField'] = c
            opts['valueFormatter'] = JsCode("function(p){var v=p.value; return (v===null||v===undefined||v==='')?'-':v;}")
        if c in bgs:
            opts['cellStyle'] = JsCode(
                f"function(p){{var b=p.data['{bgs[c]}']; return b?{{backgroundColor:b,fontVariantNumeric:'tabular-nums'}}"
                ":{fontVariantNumeric:'tabular-nums'};}")
        if c in spec:
            # 2026-12-06 — '이 목록만의 근거' 열(맨 오른쪽). 머리글을 옅은 파랑으로 묶어
            #   어디부터가 목록 고유인지 눈에 보이게 한다(왼쪽 뼈대는 어느 목록이나 같다).
            opts['headerClass'] = (opts.get('headerClass', '') + ' ag-spec-col').strip()
        if c in ('종목', '코드') and NAV['fn']:
            opts['headerTooltip'] = '더블클릭하면 새 창에서 종목 분석'
            opts['cellStyle'] = opts.get('cellStyle') or {'cursor': 'pointer', 'fontVariantNumeric': 'tabular-nums'}
        gb.configure_column(c, **opts)
    nav = bool(NAV['fn']) and navigate and not select and '코드' in data.columns
    if select:
        gb.configure_selection('single')
    go = gb.build()
    if filt:
        go['localeText'] = AG_LOCALE
    go.update(suppressFieldDotNotation=True, rowHeight=G_ROW, headerHeight=G_HEAD, animateRows=False,
              suppressCellFocus=False, ensureDomOrder=True,
              # 열 폭 = 내용에 맞춤(st.dataframe 경로의 auto_widths 와 같은 의도 — 종목명이 '…'으로 잘렸다, 실측)
              # 정렬·필터 뒤 No. 를 다시 계산 — valueGetter 는 처음 그릴 때만 돌아 번호가 행을 따라갔다(실측 1,3,5,2,4)
              onSortChanged=JsCode("function(e){e.api.refreshCells({columns:['No.'],force:true});}"),
              onFilterChanged=JsCode("function(e){e.api.refreshCells({columns:['No.'],force:true});}"))
    if select:   # 행 클릭 = 선택(이 AG Grid 버전은 클릭 선택이 기본 꺼짐 — 실측)
        go['rowSelection'] = {'mode': 'singleRow', 'enableClickSelection': True, 'checkboxes': False}
    if nav:      # 2026-11-14: 종목·코드 칸 더블클릭 → **새 창**에서 종목 분석(?sym=). 옛: 한 번 클릭에 같은 창이 통째로 넘어감
        go['onCellDoubleClicked'] = JsCode(
            "function(e){var f=e.colDef&&e.colDef.field; if(f!=='종목'&&f!=='코드') return; var c=e.data&&e.data['코드'];"
            "if(!c) return; var u; try{u=window.top.location.origin+window.top.location.pathname;}"
            "catch(x){try{u=window.parent.location.origin+window.parent.location.pathname;}catch(y){u=(document.referrer||'').split('?')[0];}}"
            "window.open(u+'?sym='+encodeURIComponent(String(c)),'_blank');}")
    h = G_HEAD + G_ROW * min(len(data), 25) + 4 if len(data) <= 25 else int(height)
    # 2026-11-16 — 작은 표인데 세로 스크롤이 생겼다(구간 목록 4행 중 1행만 보임, 실측):
    #   ① 열 폭 합이 화면보다 넓으면 가로 스크롤바가 마지막 행을 덮는다 → 그 높이만큼 더한다
    #   ② 같은 key 로 행 수만 바뀌면 iframe 높이가 처음 값에 머문다 → key 에 행 수를 넣는다
    _tot = 58 + sum(int(min(360, max(7.4 * max([_dw(str(c))] + [_fmt_len(v) for v in df[c].head(200)]) + 30,
                                     7.9 * _dw(str(c)) + 20)))
                    for c in df.columns if c != 'No.')
    if len(data) <= 25 and _tot > 1000:
        h += 18
    if _tot <= 1000:          # 좁은 표는 화면 폭에 맞춰 늘린다(오른쪽 빈 공간·가로 스크롤 없음)
        go['autoSizeStrategy'] = {'type': 'fitGridWidth'}
    elif _tot > avail_px() and '종목' in data.columns:
        # 2026-12-06 — 가로로 넘치는 표에서 오른쪽(목록 고유 열)을 보려고 스크롤하면 종목명이 사라졌다.
        #   왼쪽에 No. 와 함께 고정한다. 어느 행 이야기인지 놓치지 않게.
        for _cg in go.get('columnDefs') or []:
            if _cg.get('field') == '종목':
                _cg['pinned'] = 'left'
    if groups:               # 머리행 위에 묶음 이름 한 줄(2027-01-01 차니) — {묶음: (열, …)}. 묶이지 않은 열(No.)은 그대로 둔다
        _by, _out = {c: g for g, cs in groups.items() for c in cs}, []
        for d in go.get('columnDefs') or []:
            g = _by.get(d.get('field'))
            if not g:
                _out.append(d)
            elif _out and _out[-1].get('_g') == g:
                _out[-1]['children'].append(d)
            else:
                _out.append({'_g': g, 'headerName': _hn(g), 'children': [d], 'marryChildren': True, 'headerClass': 'ag-grp'})
        for d in _out:
            d.pop('_g', None)
        go['columnDefs'], go['groupHeaderHeight'] = _out, G_HEAD
        h += G_HEAD if len(data) <= 25 else 0
    _css = {'.ag-header-group-cell.ag-grp': {'background-color': '#E8ECF3 !important', 'border-left': '1px solid #C9D1DE', 'font-family': _FONT + ' !important', 'font-size': '13px !important', 'font-weight': '700 !important'},
            '.grid-toolbar': {'display': 'none !important'},        # 떠다니는 툴바는 안 쓴다(위 주석)
            '.ag-header-cell.ag-spec-col': {'background-color': '#EFF6FF !important',
                                            'box-shadow': 'inset 2px 0 0 #BFDBFE'},
            '.ag-header-cell.ag-spec-col ~ .ag-header-cell.ag-spec-col': {'box-shadow': 'none'},
            '.ag-root-wrapper': {'font-family': _FONT + ' !important', 'font-size': '14px !important',
                                 'border-radius': '6px !important'},
            # 2026-12-23 — 줄·머리글에는 그리드 테마가 따로 준 글꼴('Apple SD Gothic Neo' 하나)이 이겨서
            #   애플 기기가 아니면 표만 명조체로 나왔다. 줄·칸에 직접 지정하고, 표(iframe) 안에서도 글꼴 파일을 읽는다.
            '@font-face': {'font-family': 'Pretendard', 'font-weight': '100 900', 'font-display': 'swap',
                           'src': "url('../../app/static/fonts/PretendardVariable.woff2') format('woff2')"},
            '.ag-row, .ag-header, .ag-cell, .ag-header-cell': {'font-family': _FONT + ' !important'},
            '.ag-cell, .ag-header-cell': {'font-size': '14px !important'},
            '.ag-header': {'background-color': '#F7F8FA !important'},
            '.ag-header-cell-text': {'font-weight': '600 !important'}}
    if filt:
        # 깔때기 아이콘을 **레이아웃 밖**(absolute)에 둔다 — 아이콘이 자리를 차지하면 머리글이
        # '52주고점대비(…' 처럼 잘린다(2026-12-06 실측). 평소 투명 · 머리글 hover 와 필터 걸린 열에만 보인다.
        _css.update({'.ag-header-cell .ag-header-cell-filter-button':
                     {'position': 'absolute !important', 'right': '2px', 'top': '50%',
                      'transform': 'translateY(-50%)', 'opacity': '0', 'transition': 'opacity .12s',
                      'z-index': '3',        # 머리글 글자 위 — 없으면 글자가 클릭을 먹는다(2026-12-06 실측)
                      'background': '#F7F8FA', 'border-radius': '3px', 'padding': '1px'},
                     '.ag-header-cell:hover .ag-header-cell-filter-button': {'opacity': '0.8'},
                     '.ag-header-cell.ag-header-cell-filtered .ag-header-cell-filter-button': {'opacity': '1'},
                     '.ag-header-cell.ag-header-cell-filtered': {'background-color': '#EEF2FF !important'}})
    resp = AgGrid(data, gridOptions=go, height=h, allow_unsafe_jscode=True, theme='streamlit', key=f"{key}|{len(data)}",
                  update_on=['selectionChanged'] if select else [],
                  show_toolbar=False, show_search=False, show_download_button=False,
                  custom_css=_css)
    if select:
        from types import SimpleNamespace
        sel = getattr(resp, 'selected_rows', None)
        rows = []
        if sel is not None and len(sel):
            r0 = sel.iloc[0] if hasattr(sel, 'iloc') else sel[0]
            try:
                rows = [int(r0.get('__pos'))]
            except Exception:
                rows = []
        return SimpleNamespace(selection=SimpleNamespace(rows=rows, columns=[], cells=[]), grid=resp)
    return resp


def install(st):
    """st.dataframe 을 감싼다. 한 번만 감싸고(재실행·다중 세션에서 겹치지 않게),
    세션별 상태는 session_state 에만 둔다(모듈 전역 금지 — 세션 간 공유된다)."""
    # 2026-10-20 사고: 클라우드 프로세스가 **옛 래퍼**를 st 에 붙인 채로 새 코드를 돌려
    #   새 인자(footer)가 Streamlit 원본까지 흘러가 종목분석 섹션이 죽었다. 그래서 버전이 다르면
    #   다시 감싸고, 원본은 늘 st._main.dataframe(감싸지 않은 진짜)에서 가져온다(겹겹이 감싸지 않게).
    if getattr(st, '_tbl_ver', None) == API_VERSION:
        return
    orig = st._main.dataframe
    _patch_blocks()

    def dataframe(data=None, *a, filters=None, color=True, src=None, asof=None, footer=True, tkey=None, grid=None,
                  spec=None, groups=None, live=None, **kw):
        # grid: AgGrid 로 그린다 — 머리글 클릭 정렬에도 No. 가 1부터 고정. 2026-11-04 카나리 1개 → 11-05 기본값(전 표, 사용자 요청).
        #   grid=False 로 끌 수 있고, Styler 표(행마다 서식·색이 다른 재무제표·계절성 행렬)는 자동으로 기존 표.
        kw['_grid'] = GRID_ON if grid is None else (bool(grid) and GRID_ON)
        # tkey: 공통 함수(dashboard._std_table)가 대신 부를 때 호출 자리를 키로 넘긴다 — 안 주면 모든 표가
        #   같은 줄 번호 키를 써서 필터 위젯 키가 겹친다(2026-10-26 DuplicateElementKey)
        # footer=False: 바로 아래 이어지는 표(한 묶음)가 출처를 대신 단다 — 같은 줄이 두 번 뜨지 않게
        try:
            return _dataframe(data, *a, filters=filters, color=color, _tkey=tkey, _spec=spec, _groups=groups, _live=live, **kw)
        finally:
            if footer:
                _footer(st, src, asof)

    def _dataframe(data=None, *a, filters=None, color=True, _tkey=None, _spec=None, _groups=None, _live=None, **kw):
        _grid = kw.pop('_grid', False)
        # '이 목록만의 근거' 열(common_metrics.frame 이 맨 오른쪽에 붙인다) — 머리글을 묶어 보이려고 받는다
        if _spec is None:
            _spec = list((getattr(data, 'attrs', None) or {}).get('spec') or ())
        # 호출부가 직접 준 선택·키(아래 '종목 클릭 이동'이 kw 에 on_select·key 를 덧붙이기 전 상태)
        _u_sel, _u_mode, _u_key = kw.get('on_select'), kw.get('selection_mode'), kw.get('key')
        try:
            sty = data if isinstance(data, Styler) else None
            df = sty.data if sty is not None else data
            if not isinstance(df, pd.DataFrame):
                return orig(data, *a, **kw)

            # 표 형식(행번호·좌측 열 순서·단위는 머리행) — 2026-10-19
            df, ren, conv = normalize(df)
            _spec = [ren.get(c, c) for c in (_spec or ())]     # normalize 가 이름을 바꾼 열도 따라간다
            if kw.pop('time_desc', True) and sty is None:      # Styler 는 행 위치에 서식이 묶여 있어 뒤집지 않는다
                df = time_desc(df)
            # 2026-10-24 행 높이 하나로 — 표마다 25·31px 가 섞여 탭마다 표 밀도가 달랐다
            kw.pop('row_height', None)
            if sty is not None:
                sty = restyle_for(sty, df, ren, conv)
            data = sty if sty is not None else df
            kw['hide_index'] = True
            if isinstance(kw.get('column_config'), dict):
                kw['column_config'] = strip_fmt_units(
                    {ren.get(k, k): v for k, v in kw['column_config'].items()})
                kw['column_config'].setdefault('No.', st.column_config.NumberColumn('No.', format='%d', help=_NO_HELP))
            if kw.get('column_order'):
                kw['column_order'] = ['No.'] + [ren.get(c, c) for c in kw['column_order'] if c != 'No.']

            # 표시 소수 1자리(2026-08-17 규칙) — 호출부가 column_config 를 안 줬을 때만
            # 2026-10-21 — column_config 서식은 Styler 서식보다 우선한다(Streamlit 문서). 호출부가 Styler 로 서식을 정한 열
            #   (재무제표처럼 행마다 단위가 다른 표)에 기본 '%.1f' 를 깔면 그 서식(부호·쉼표·소수 자리)이 지워졌다 → 건너뛴다.
            _sty_cols = set()
            if sty is not None:
                _sty_cols = {sty.data.columns[c] for (_r, c) in sty._display_funcs.keys()
                             if c < len(sty.data.columns)}
            cfg = kw.get('column_config') if isinstance(kw.get('column_config'), dict) else None
            if cfg is None:
                cfg = {'No.': st.column_config.NumberColumn('No.', format='%d', help=_NO_HELP)}
            for c in df.columns:
                if c in cfg or c in _sty_cols or c == 'No.':
                    continue
                if pd.api.types.is_float_dtype(df[c]):
                    # 주식 수는 정수로(6,539.0 → 6,539) — 2026-10-21 실화면
                    _int = '(주)' in str(c) or str(c) in ('주수', '수량') or (df[c].dropna() % 1 == 0).all() and df[c].abs().max() >= 1000
                    cfg[c] = st.column_config.NumberColumn(format='%.0f' if _yearish(df[c]) else '%,.0f' if _int else '%,.1f')
                elif pd.api.types.is_integer_dtype(df[c]) and not _yearish(df[c]):
                    cfg[c] = st.column_config.NumberColumn(format='%,d')
            kw['column_config'] = add_thousands(cfg, df)

            fr = sys._getframe(2)   # dataframe() → _dataframe() 한 겹 더
            base = f'tf|{_tkey}' if _tkey else f'tf|{os.path.basename(fr.f_code.co_filename)}:{fr.f_lineno}'
            seen = st.session_state.setdefault('_tbl_seen', {})
            seen[base] = seen.get(base, -1) + 1
            key = f'{base}#{seen[base]}'
            # 2026-12-06 — 표 위 '🔎 필터·정렬' 팝오버 폐지(차니). 같은 일을 표 안에서 한다:
            #   정렬 = 머리글 클릭 · 검색 = 표 머리의 검색칸 · 걸러내기 = 열 머리글 필터 메뉴(AgGrid).
            #   filters= 인자는 옛 호출부(수십 곳)가 그대로 돌게 받기만 하고 쓰지 않는다.
            _toolbar = (len(df) >= MIN_ROWS_FOR_FILTER and
                        len([c for c in df.columns if not str(c).startswith('_')]) >= MIN_COLS_FOR_FILTER
                        and filters is not False)   # filters=False = '이 표는 건드리지 마라'(옛 호출부)

            # 시총 — 억원은 쉼표 정수, $B 는 소수 1자리, 섞인 열은 행마다 자기 단위(localized 가 소수 자리를 값대로 보인다)
            kw.setdefault('column_config', {})
            if '시총(억원)' in df.columns:
                kw['column_config']['시총(억원)'] = st.column_config.NumberColumn('시총(억원)', format='localized')
            if '시총($B)' in df.columns:
                kw['column_config']['시총($B)'] = st.column_config.NumberColumn('시총($B)', format='%,.1f')
            if CAP_MIXED in df.columns:
                kw['column_config'][CAP_MIXED] = st.column_config.NumberColumn(
                    CAP_MIXED, format='localized',
                    help='한국 종목 = 억원, 미국 종목 = $B (값의 단위가 다르다). 기본 순서는 달러 환산 시총 기준 — '
                         '머리글을 눌러 정렬하면 두 단위가 섞여 정렬된다')

            # 높이 — 25행 이하는 스크롤 없이 전부, 빈 행 없이(2026-10-24 재설계).
            #   원인: 행 높이를 35px 로 가정했는데 이 앱은 글자 기준을 14px 로 줄여(rem) 실제 행·머리행이 31px 다.
            #   행마다 4px 씩 남아 5행이면 빈 행 하나가 생겼고, 짧은 표 +12·넓은 표 +16 여유분이 그 위에 더해졌다.
            _av = avail_px()
            kw['column_config'] = auto_widths(df, kw.get('column_config'), _av)
            _tw = total_width(kw['column_config'])
            if len(df) <= 25:
                # 가로 스크롤바가 자리를 차지하는 환경(윈도 크롬)에서 마지막 행이 가려지지 않게 — 실제로 넘칠 표만
                kw['height'] = fit_height(len(df), kw.get('row_height')) + (HSCROLL if _tw > _av else 0)
            elif not kw.get('height'):
                kw['height'] = fit_height(25, kw.get('row_height'))
            kw.pop('use_container_width', None)
            kw['width'] = 'content'
            # 2026-10-21 — 빈 칸을 '-' 로. Streamlit 은 결측을 Styler 서식과 무관하게 회색 'None' 으로 그린다
            #   (프런트 기본 placeholder='None'). 그래서 _na_dash 만으로는 안 바뀌었다(실화면 확인). streamlit>=1.66 인자.
            kw.setdefault('placeholder', '-')

            # 종목·코드 칸 클릭 → 종목 분석으로 (호출부가 선택을 따로 쓰지 않을 때만)
            if NAV['fn'] and '코드' in df.columns and not kw.get('on_select') and 'key' not in kw:
                codes = df['코드'].astype(str).tolist()
                skey = key + '|sel'

                def _go(skey=skey, codes=codes):
                    ev = st.session_state.get(skey) or {}
                    sel = ev.get('selection', {}) if isinstance(ev, dict) else getattr(ev, 'selection', {})
                    for r, c in (sel.get('cells') or []):
                        if c in ('종목', '코드') and 0 <= r < len(codes) and codes[r] not in ('', 'nan', 'None'):
                            NAV['fn'](codes[r])
                            return
                kw.update(on_select=_go, selection_mode='single-cell', key=skey)
                cc = kw['column_config']
                for c in ('종목', '코드'):
                    if isinstance(cc.get(c), dict):
                        cc[c] = dict(cc[c], help='클릭하면 종목 분석으로 이동')

            _sel = bool(_u_sel) and _u_mode in ('single-row', None)
            if _grid and sty is None and (not _u_sel or _sel):
                try:
                    gdf = df
                    _ord = kw.get('column_order')
                    if _ord:                     # 필터 UI 의 '열 숨기기'·호출부 column_order 를 그리드에도
                        gdf = df[['No.'] + [c for c in _ord if c in df.columns and c != 'No.']] if 'No.' in df.columns \
                            else df[[c for c in _ord if c in df.columns]]
                    _cc = kw.get('column_config') or {}
                    gdf = gdf[[c for c in gdf.columns if not (c in _cc and _cc[c] is None)]]
                    return render_grid(st, gdf, _cc, (_u_key or key) + '|grid',
                                       kw.get('height') or fit_height(min(len(gdf), 25)), color=color,
                                       select=_sel, navigate=_u_key is None, filt=_toolbar,
                                       spec=[c for c in (_spec or ()) if c in gdf.columns], groups=_groups, live=_live)
                except Exception as _ge:      # 그리드 실패 → 기존 표로(화면을 죽이지 않는다) — 조용히 넘기지 않고 화면에 남긴다
                    print(f'[table_ui] AgGrid 실패 → st.dataframe: {type(_ge).__name__}: {_ge}', file=sys.stderr)
                    st.session_state.setdefault('_tbl_errors', []).append(f'AgGrid {type(_ge).__name__}: {_ge}')
                    st.caption(f"`정렬 고정 표 실패 → 기본 표로 표시(No. 가 정렬을 따라 움직임): {type(_ge).__name__}: {str(_ge)[:100]}`")
            if color:
                if sty is None:
                    sty = df.style
                sty = apply_colors(sty, df)
            # 결측은 '-' — Streamlit 은 NaN 을 'None' 으로 그린다(2026-10-19, 데이터 원칙)
            sty = _na_dash(sty if sty is not None else df.style, df, kw.get('column_config') or {}) \
                if df.select_dtypes('number').isna().any().any() else sty
            return orig(sty if sty is not None else df, *a, **kw)
        except Exception as e:                      # 표시 보정 실패가 화면을 죽이면 안 된다
            if type(e).__module__.startswith('streamlit'):
                raise
            # 조용히 넘기지 않는다 — 원본 표는 그리되 로그를 남긴다
            print(f'[table_ui] 보정 실패 → 원본 표로 표시: {type(e).__name__}: {e}', file=sys.stderr)
            st.session_state.setdefault('_tbl_errors', []).append(f'{type(e).__name__}: {e}')
            return orig(data, *a, **kw)

    st.dataframe = dataframe
    st.caption = _caption_patch(st, st._main.caption)
    for _n in ('metric', 'plotly_chart'):        # st.metric 은 import 때 묶인 옛 함수라 클래스만 바꾸면 안 바뀐다
        setattr(st, _n, getattr(st._main, _n))
    for _n in ('markdown', 'warning', 'info', 'success'):          # 2026-11-08 글 속 긴 소수 정리
        setattr(st, _n, _text_patch(getattr(st._main, _n)))
    st._tbl_patched = True
    st._tbl_ver = API_VERSION
