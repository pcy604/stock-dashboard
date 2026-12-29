# -*- coding: utf-8 -*-
"""🧮 포트폴리오 퀀트 백테스트 엔진 — 규칙은 전부 '명세(spec) dict' 로 받는다 (2026-11-01, 차니 요구 1~8)

하드코딩 금지: 필드·필터·순위·청산 신호는 이름+숫자로 조합한다. 새 지표는 FIELDS 에 한 줄 추가하면 화면에 바로 뜬다.

명세 예 (기본값은 DEFAULT_SPEC):
  market 'US'|'KR' · start/end 'YYYY-MM-DD' · rebalance 4(주) · max_pos 20
  filters  [{'field':'marcap','op':'>=','value':1e9}, {'field':'ma_gap:40','op':'>','value':0}, {'field':'per','op':'between','value':[0,25]}]
  logic    '1 AND (2 OR 3)' — 조건 번호(1부터)를 AND·OR·NOT·괄호로. 비우면 모두 AND
  rank     {'field':'rs','desc':True}
  weight   'equal'|'rank'|'mcap'|'inv_vol'|'tier' · max_w 0.15
           tier {'n':3,'w':0.20,'by':'gain','band':0.3} — 상위 n 칸에 w 씩, 남은 몫을 나머지가 나눈다
           by: 무엇을 보고 큰 칸을 주는가 — gain(보유 수익률, 기본)·rank(후보 순위)·arrive(먼저 산 순, 대조군)
           (2026-12-07 차니 — "최대비중 종목이 2~3개 있고 나머지는 더 낮은 비중") (종목 상한 X — 넘으면 리밸런싱 때 덜어냄 = 익절)
  trim     'cap'(기본, 상한까지만 덜기) | 'target'(그 종목 목표 비중까지 덜기) | 'none'(덜지 않음)   (2026-11-07 v1.8 후보 검증)
  max_new  리밸런싱 한 번에 새로 사는 종목 수 상한(기본 없음 = 빈자리 전부)                        (2026-11-07 v1.8 후보 검증)
  exposure {'base':1.0, 'index':'SPX', 'ma':40, 'below':0.3, 'months':[1..12], 'rest':False(True=뺀 달은 전부 팔고 쉼), 'mode':'scale'|'entry', 'daily':False}
           (요구 1 — 주식 비중; 이평 아래·달력 밖이면 줄임. mode='entry' 면 줄이지 않고 신규·불타기만 막는다 = 실전 규칙.
           daily=True + index_px_daily 주면 ma 를 '일봉 n일선'으로(2026-11-06, '지수 5일선 이탈여부'). 평소엔 '주')
  cash     {'index':'KOSPI', 'rule':'ma'|'stall', 'n':10, 'unit':'w'|'d', 'level':0.0, 'reentry':..., 'k':2, 'x':2.0, 'hi':52, 'm':10}
           (2026-11-08 차니 — 지수 신호로 **현금 비중 확대**, 이탈·재진입을 따로 정한다. exposure 와 별개로 곱해진다)
           rule='ma'    : 지수가 n(주|일)선 아래로 마감하면 주식 비중 × level. 재진입 reentry =
                          'ma'(n선 위 마감) · 'confirm'(n선 위 k번 연속) · 'rising'(n선 위 + n선 기울기 상승) · 'band'(n선 × (1+x%) 위)
           rule='stall' : 지수가 hi(주|일) 신고가를 낸 뒤 n(주|일) 동안 새 신고가가 없으면 × level. 재진입 =
                          'new_high'(다시 hi 신고가) · 'ma'(m선 위 마감)
  entry    {'init':0.5, 'pyramid':[[20,0.25],[40,0.25]], 'cap':0.20}
           (요구 3 — 첫 매수는 기준 비중의 init, +n%(진입가 대비) 마다 기준의 x 만큼 추가.
            기준 = cap 이 있으면 cap, 없으면 목표 비중(= 균등배분, max_pos 10 이면 10%).
            on: 불타기를 **언제** 하는가 — gain(진입가 대비, 기본) · last(직전 매수가 대비) ·
                nh(그 주가 52주 신고가) · rs_hold(RS 가 살 때보다 안 떨어짐) · ma(ma 주선 위)
            cap = **매수로 도달할 수 있는 상한**(2026-12-07 차니 — "매수로 인한 비중 확대는 최대 20%, 10%는 너무 작다").
            max_w 와 다른 것: max_w 는 주가가 올라 저절로 커진 비중을 **덜어내는** 상한(익절)이고,
            cap 은 **능동적으로 사서** 올릴 수 있는 상한이다. cap ≤ max_w 로 쓴다.
            cap × max_pos > 100% 면 현금이 모자라 뒤 순위가 못 채워진다 — 사실상 종목 수를 줄이는 효과)
  exit     {'stop':15, 'trail':[[0,25],[50,20],[100,15]], 'min_hold':0, 'max_hold':0(n주 뒤 매도), 'cooldown':4, 'max_idle':0, 'idle_scope':'probe',
            max_idle n주 — 마지막 매수 후 n주가 지나도록 불타기가 없으면 매도(0 = 끄기).
            idle_scope 'probe'(기본) = 한 번도 불타기 못 한 종목만 / 'all' = 누구든.
            (2026-12-21 차니 — 맛보기로 판을 벌리되 신호가 안 오는 자리는 비운다),
            'signals':[{'type':'ma_break','n':5}, {'type':'rsi_down','n':14,'level':70}, ...],
            'daily':False}   (요구 4·5. daily=True — 매수·리밸런싱·순위는 그대로 주봉, **보유 종목의 고점·래칫·
            손절과 ma_break 신호만** 그 종목 일봉으로(2026-11-06, '5일선이랑 고점대비 하락폭'): 고점을 그 주
            날짜별로 쫓고, ma_break 의 n 은 '일'이 된다. 데이터 못 받으면 조용히 주봉 근사로 폴백)
  cost 0.003
체결: 주봉(날짜 = 그 주 월요일). 판정은 그 주 종가 → 다음 주 시가 체결. 손절·래칫만 주중 스탑(저가가 선 아래면 그 선에, 갭이면 시가).
고점 = 보유 중 최고 **종가**. 상장폐지·패널 이탈(가격 끊김)은 마지막 종가에 정리.
"""
import json
import math
import threading
import numpy as np
import pandas as pd

# ── 필드 사전 (화면 선택지 = 이 목록) ─────────────────────────────────
#   key → (화면 이름, 단위, 설명). 'name:n' 형식은 숫자 파라미터를 받는다.
FIELDS = {
    'marcap':    ('시가총액', '억원/$B', '그 주 시총'),
    'per':       ('PER', '배', '시총 ÷ TTM 순이익 (적자면 빈값)'),
    'pbr':       ('PBR', '배', '시총 ÷ 자본총계 (한국 2021-04~ · 미국은 SEC 재무상태표 적재 후)'),
    'psr':       ('PSR', '배', '시총 ÷ TTM 매출'),
    'rev_yoy':   ('매출 YoY', '%', '최근 분기 매출의 전년 같은 분기 대비'),
    'op_yoy':    ('영업이익 YoY', '%', '전년 같은 분기 영업이익이 흑자일 때만'),
    'op_turn':   ('영업 흑자전환', '0/1', '이번 분기 흑자 & 전년 같은 분기 적자'),
    'acc':       ('이익 가속', '0/1', '매출·영업이익 성장률 동시 가속(직전 분기보다 빨라짐) — 한국은 2026-11-07 패널부터'),
    'oi_g':      ('이익 개선폭', '%p', '(영업익 − 전년 같은 분기 영업익) ÷ |매출| — 적자 축소·흑자전환·이익 급증 모두 + (2026-11-22부터 미국도)'),
    'rs':        ('RS 상대강도', '0~99', '0.4×13주+0.2×26·39·52주 수익률의 시장 내 백분위'),
    'ret:n':     ('n주 수익률', '%', '종가 기준'),
    'rs_chg:n':  ('RS 방향(n주 변화)', '점', '지금 RS − n주 전 RS. 양수 = 상대강도가 올라가는 중'),
    'rs_vec:n':  ('RS 벡터(위치+속도)', '점', 'RS + (RS − n주 전 RS) — 높고 빠르게 오르는 종목이 위'),
    'ma_gap:n':  ('n주선 대비 괴리', '%', '종가 ÷ n주 이평 − 1 (양수 = 이평 위)'),
    'dist_hi:n': ('n주 고점 대비', '%', '종가 ÷ n주 최고가 − 1 (0 = 신고가, 항상 0 이하)'),
    'nh:n':      ('n주 신고가', '0/1', '종가가 n주 최고 종가'),
    'vol_x:n':   ('거래량 배수', '배', '이번 주 거래량 ÷ 직전 n주 평균'),
    'rsi:n':     ('RSI', '0~100', 'n주 RSI'),
    'macd_hist': ('MACD 오실레이터', '', '12/26/9 주봉'),
    # 2026-11-01 확장 — '다룰 수 있는 데이터 전부'
    'close':     ('주가', '현지 통화', '그 주 종가'),
    'turnover:n': ('거래대금(n주 평균)', '억원/$M', '주간 거래대금(종가×거래량)의 n주 평균'),
    'vol:n':     ('변동성', '%(연)', 'n주 주간 수익률 표준편차 × √52'),
    'ma_x:n':    ('이평 정배열(단기÷장기)', '%', 'n = "단기-장기" (예 10-40). 단기 이평 ÷ 장기 이평 − 1 (양수 = 골든크로스 상태)'),
    'opm':       ('영업이익률', '%', 'TTM 영업이익 ÷ TTM 매출 (미국은 최근 분기)'),
    'gpm':       ('매출총이익률', '%', '미국만 — 한국은 DART 매출총이익 미수집'),
    'rev_qoq':   ('매출 QoQ', '%', '직전 분기 대비 (2026-11-22부터 한국도)'),
    'roe':       ('ROE', '%', 'TTM 순이익 ÷ 자본총계 (한국 2021-04~ · 미국은 SEC 재무상태표 적재 후)'),
    'debt':      ('부채비율', '%', '부채 ÷ 자본 (한국 2021-04~ · 미국은 SEC 재무상태표 적재 후)'),
    # 2026-11-06 — 순이익 YoY(＝'EPS 증가율'로 많이들 부르는 것)는 패널에 따로 안 들어 있다.
    # per = 시총÷TTM순이익으로 패널이 만들어져 있어(quant_panel.py) 역산이 정확하다 — 근사가 아니다.
    # 단 주식수(유상증자·자사주)는 안 보여 '진짜 1주당' 증가율과는 다를 수 있고, 적자(PER 없음)면 공백이다.
    'ni_yoy':    ('순이익 YoY', '%', 'TTM 순이익(시총÷PER로 역산)의 1년 전 대비 — 적자(PER 없음)면 공백. 주식수 변화는 못 반영'),
    'month':     ('달(월)', '1~12', '그 주가 몇 월인가 — 할로윈·연말 효과 같은 날짜 규칙'),
    'sector':    ('업종', '글자', '업종 이름 — 조건 contains(포함) 로 사용'),
}
#   2026-12-21 — ni_neg·eq_neg 는 **적자·자본잠식 플래그**다(1=적자/잠식 · 0=정상 · 빈칸=재무 없음).
#   per·pbr 은 적자·자본잠식이면 빈칸이라(음수 PER 을 만들면 '가장 싼 종목'으로 읽힌다),
#   "적자 기업만" 같은 조건은 이 열로만 걸 수 있다. 패널에 없는 옛 판에서는 통째로 빈칸이다.
_BASE = ('open', 'high', 'low', 'close', 'volume', 'marcap', 'per', 'pbr', 'psr', 'rev_yoy', 'op_yoy', 'op_turn', 'acc', 'oi_g',
         'opm', 'gpm', 'rev_qoq', 'roe', 'debt', 'ni_neg', 'eq_neg')
_FLAGS = ('op_turn_q', 'acc_q')          # 흑자 전환·이익 가속을 직전 분기와 비교한 것(2026-12-29). 주가표 열이 아니라 attach_flags 로 붙인다(연구실 전용)
EXIT_SIGNALS = {
    'ma_break':  ('n주선 이탈', 'n', '종가가 n주 이평 아래로 내려온 주'),
    'rsi_down':  ('RSI 매도', 'n,level', 'RSI(n)가 level 위에서 아래로 꺾인 주'),
    'macd_neg':  ('MACD 오실레이터 약세 전환', '', '히스토그램이 + 에서 − 로'),
    'doji_vol':  ('거래량 터진 도지', 'vol_x', '몸통 ≤ 고저폭 10% 이고 거래량 ≥ 직전 20주 평균 × vol_x'),
    'bear':      ('큰 음봉', 'pct', '주봉 (종가 ÷ 시가 − 1) ≤ −pct%'),
    'field':     ('펀더멘털·지표 조건', 'field,op,value', '예: 영업이익 YoY < 0, PER > 60'),
    'rank_out':  ('순위 이탈', 'm', '순위 필드로 상위 m 밖으로 밀림(리밸런싱 주에만)'),
    'climax':    ('클라이맥스(과열 고점)', 'rule,x,action',
                  "2026-11-10 차니 '관상'. rule: ext(40주선 위 x%) · vol(거래량 52주 평균 x배 + 주간 +10%) · "
                  "rsi(주봉 RSI14 ≥ x) · streak(양봉 x주 연속) · accel(4주 +x%) · combo(위 기본값 중 2개 이상). "
                  "action: sell(전량) · half(절반 덜기, 보유당 1번) · tight(그때부터 손절을 고점 −x2%로 조임) · "
                  "min_gain: 진입가 대비 이만큼(%) 오른 뒤에만"),
}
CLIMAX_DEFAULT = dict(ext=70, vol=3, rsi=85, streak=8, accel=50)
OPS = ['>=', '<=', '>', '<', '==', '!=', 'between', 'contains']

DEFAULT_SPEC = dict(
    market='US', start='2015-01-01', end=None, rebalance=4, max_pos=20,
    filters=[dict(field='marcap', op='>=', value=1e9)], logic='',
    rank=dict(field='rs', desc=True),
    weight='equal', max_w=0.10, trim='cap', max_new=None,
    exposure=dict(base=1.0, index='', ma=40, below=0.0, months=list(range(1, 13))),
    entry=dict(init=1.0, pyramid=[], cap=None, on='gain', ma=10),
    exit=dict(stop=0, trail=[], min_hold=0, cooldown=0, signals=[dict(type='rank_out', m=40)]),
    cost=0.003,
)


def merged(spec):
    out = json.loads(json.dumps(DEFAULT_SPEC))
    for k, v in (spec or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


# ── 지표 계산 (행 = 주, 열 = 종목) ──────────────────────────────────────
_MAX_DERIVED = 24        # 파생 행렬 캐시 상한(LRU) — 무한 증가가 배포 앱 메모리 초과 원인(2026-11-01)
_MAX_DERIVED_MB = 200    # 개수로만 막으면 한국(하나에 17MB)은 400MB 까지 찬다(2026-12-28)


def _by_cols(fn, *src, step=400):
    """시간 방향 계산(이평·RSI·MACD 등)을 종목 400개씩 나눠 한다 — 종목끼리 상관이 없어 결과는 같고 잠깐 쓰는 메모리만 작다(2026-12-28).
    한꺼번에 하면 float64 중간표가 여럿 겹쳐 한국에서 100~200MB 가 튀었다."""
    d = src[0]
    out = np.empty(d.shape, 'float32')
    for a in range(0, d.shape[1], step):
        out[:, a:a + step] = np.asarray(fn(*[x.iloc[:, a:a + step] for x in src]))
    return pd.DataFrame(out, index=d.index, columns=d.columns)


class Panel:
    """긴 표를 받자마자 넓은 float32 행렬로 바꾸고 긴 표는 버린다(2026-11-01 메모리 초과 수정: 상주 1.3GB → 0.47GB)."""

    @classmethod
    def from_parquet(cls, src, date_min=None):
        """파일에서 열 하나씩 읽어 만든다 — 결과는 Panel(표 전체)과 같고 일시 메모리만 작다.
        2026-12-26: 표를 통째로 펼치는 순간 미국 +650MB·한국 +1.4GB 가 튀어 배포 서버가 멈췄다(503)."""
        import pyarrow.parquet as pq
        f = pq.ParquetFile(src, read_dictionary=[c for c in ('sym', 'name', 'sector', 'market')])
        have = list(f.schema_arrow.names)
        read = lambda c: f.read(columns=[c]).column(0)
        df = pd.DataFrame({'date': pd.to_datetime(read('date').to_pandas())})
        keep = (df['date'] >= pd.Timestamp(date_min)).to_numpy() if date_min else None
        df = df[keep].reset_index(drop=True) if keep is not None else df
        for c in ('sym', 'name', 'sector', 'market'):
            if c in have:
                v = read(c).to_pandas()
                df[c] = v[keep].reset_index(drop=True) if keep is not None else v

        def load(c):
            v = read(c).to_numpy()
            return pd.Series(v[keep] if keep is not None else v)
        P = cls(df, load, have, lazy=True)
        if 'market' in df.columns:                      # 주마다 소속 시장(이전 상장 반영) — 작은 표만 남긴다
            k = df['market'].isin(['KOSPI', 'KOSDAQ'])
            if k.any():
                if not k.all():                         # 전부 해당하면(한국) 골라낸 사본을 만들지 않는다 — 여기서 100MB 가 튀었다(2026-12-28)
                    df = df.loc[k, ['sym', 'date', 'market']].reset_index(drop=True)
                P.sym_market = pd.DataFrame({'sym': df['sym'], 'date': df['date'], 'market': df['market'].cat.remove_unused_categories()}, copy=False)
        return P

    def __init__(self, df, load=None, columns=None, lazy=False):
        load, columns = load or df.__getitem__, df.columns if columns is None else columns
        last = df[[c for c in ('sym', 'name', 'sector') if c in df.columns]].drop_duplicates('sym', keep='last').astype(object).set_index('sym')
        self.names = last['name'].to_dict() if 'name' in last else {}
        self.syms = pd.Index(sorted(df['sym'].unique()))
        self._sector = last['sector'].reindex(self.syms).fillna('').astype(str) if 'sector' in last else pd.Series('', index=self.syms)
        self.dates = pd.DatetimeIndex(sorted(df['date'].unique()))
        ri = self.dates.get_indexer(df['date']).astype('int32')                            # 칸 위치를 한 번만 계산
        if isinstance(df['sym'].dtype, pd.CategoricalDtype):
            ci = self.syms.get_indexer(df['sym'].cat.categories.astype(object)).astype('int32')[df['sym'].cat.codes.to_numpy()]
        else:
            ci = self.syms.get_indexer(df['sym']).astype('int32')
        self._base, self._todo, self._lock = {}, {c for c in _BASE if c in columns}, threading.RLock()
        self._cols = set(self._todo)

        def fill(c):                                     # 열 하나 → 행렬 하나(나중 행이 이김 = keep last). 전부 빈 열은 None
            v = load(c)
            if v.isna().all():
                return None
            a = np.full((len(self.dates), len(self.syms)), np.nan, dtype='float32')
            a[ri, ci] = v.to_numpy(dtype='float32', na_value=np.nan)
            if c in ('open', 'high', 'low'):            # 2026-11-20 거래정지 주(KRX 시가·고가·저가 0) → 빈값. 0 이면 저가 ≤ 스탑으로
                a[a <= 0] = np.nan                      #   손절이 '가격 0'에 체결됐다(-100%, KR 39,830행) — 정지 중엔 못 팔고 재개 시가에 판다
            return pd.DataFrame(a, index=self.dates, columns=self.syms)
        self._fill = fill
        if not lazy:                                    # 표를 통째로 받았으면 바로 다 채우고 긴 표를 버린다
            for c in [c for c in _BASE if c in self._todo]:
                self._open(c)
            self._fill = None
        self._m = {}
        # 2026-11-12: 패널이 '한 번 하한을 넘은 종목'의 이후 행을 남기게 바뀌었다(research/quant_panel._keep_once_in).
        #   RS 백분위는 그 주 유니버스(시총 ≥ 하한) 안에서만 매긴다 — 화면·실전 RS(returns.json, 현재 시총 기준 목록)와 같은 분모.
        #   기본값은 종목 코드로 시장을 추정(한국 6자리 숫자 = 500억, 그 밖 = $2억) — research/ 스크립트도 같은 분모를 쓰게.
        _kr = len(self.syms) and pd.Series(self.syms[:50]).astype(str).str.fullmatch(r'\d{6}').mean() > 0.5
        self.univ_floor = 5e10 if _kr else 2e8

    def _open(self, col):
        """아직 안 연 열을 연다 — 파일에서 만든 패널은 쓰는 열만 메모리에 올린다(2026-12-26). 두 접속자가 동시에 불러도 한 번만."""
        with self._lock:
            if col in self._todo:
                v = self._fill(col)
                if v is not None:
                    self._base[col] = v
                self._todo.discard(col)

    def full(self):
        """안 연 열을 전부 연다 — `_base` 를 직접 훑는 코드(전수 탐색의 자료 지문)용."""
        for c in [c for c in _BASE if c in self._todo]:
            self._open(c)
        return self

    fills = None                                         # {(주, 종목): (시작, 끝)} — attach_fills 로 단다. 없으면 전과 같은 체결

    def attach_fills(self, src):
        """하한가가 낀 주의 일봉(sym·date·d·시고저종·dn)을 단다(2026-12-26) — 손절가에 팔렸다고 치면 잠겨서 못 판 날까지 판 것이 된다."""
        d = (src if isinstance(src, pd.DataFrame) else pd.read_parquet(src)).sort_values(['sym', 'date', 'd'], kind='stable').reset_index(drop=True)
        t, j = self.dates.get_indexer(pd.to_datetime(d['date'])), self.syms.get_indexer(d['sym'].astype(str))
        k = t.astype('int64') * len(self.syms) + j
        at = np.r_[0, np.flatnonzero(np.diff(k)) + 1, len(k)] if len(k) else [0]
        self._fd = d[['Open', 'High', 'Low', 'Close', 'dn']].to_numpy('float64')
        self.fills = {(int(t[a]), int(j[a])): (int(a), int(b)) for a, b in zip(at[:-1], at[1:]) if t[a] >= 0 and j[a] >= 0}
        return self

    def fill(self, t, j, stop):
        """그 주 손절선에 닿았을 때 실제로 팔 수 있던 값(일봉이 없는 주는 None).
        하루 종일 하한가 잠김 → 못 팔고 다음 날 시가 · 닿은 날이 하한가로 끝남 → 그날 종가 · 그 외 → 시가와 손절가 중 낮은 값 · 주말까지 못 팔면 그 주 종가."""
        r = self.fills.get((t, j))
        if r is None:
            return None
        late, days = False, self._fd[r[0]:r[1]].tolist()
        for o, h, l, c, dn in days:
            if not (o > 0 and h > 0 and l > 0):             # 거래정지 날
                continue
            if late or l <= stop:
                if h <= l * 1.0001 and dn:
                    late = True
                    continue
                return min(o, stop) if late or not dn else c
        return days[-1][3]

    def attach_flags(self, src):
        """주가표에 없는 0/1 신호를 붙인다. src = (sym, k 신호 이름, a 첫 주, b 끝 주) — 1 인 기간만 적은 작은 표."""
        d = pd.read_parquet(src)
        d = d.assign(j=self.syms.get_indexer(d['sym'].astype(str)), a=self.dates.searchsorted(d['a'], 'left'), b=self.dates.searchsorted(d['b'], 'right'))
        self.flags = {k: g[['j', 'a', 'b']].to_numpy('int32') for k, g in d[d['j'] >= 0].groupby('k', observed=True)}
        return self

    def _flag(self, col):
        v = np.where(np.isfinite(self.base('close').to_numpy()), np.float32(0), np.float32(np.nan))      # 주가가 없는 주는 빈칸
        for j, a, b in self.flags[col]:
            v[a:b, j] += 1
        return pd.DataFrame(v, index=self.dates, columns=self.syms)

    def slim(self):
        """파생 지표와 자주 안 쓰는 열을 내려놓는다 — 파일에서 만든 패널은 다시 쓸 때 다시 연다."""
        with self._lock:
            self._m.clear()
            for c in [c for c in self._base if self._fill and c not in ('open', 'high', 'low', 'close', 'marcap')]:
                del self._base[c]
                self._todo |= {c} & self._cols

    def base(self, col):
        if col in self._todo:
            self._open(col)
        if col not in self._base and col in getattr(self, 'flags', {}):
            self._base[col] = self._flag(col)
        if col not in self._base:                       # 이 시장에 없는 데이터 → 조건은 전부 거짓
            self._base[col] = pd.DataFrame(np.float32(np.nan), index=self.dates, columns=self.syms)
        return self._base[col]

    def get(self, key):
        if key in self._m:
            self._m[key] = self._m.pop(key)                 # 최근 사용을 뒤로(LRU)
            return self._m[key]
        name, _, p = key.partition(':')
        if name == 'board':                                 # board:KOSPI — 그 주에 그 시장 소속이면 1 (2026-12-26 차니 '코스피만·코스닥만')
            sm = getattr(self, 'sym_market', None)
            if sm is None:
                raise ValueError('이 주가표에는 소속 시장 자료가 없습니다')
            v = pd.DataFrame((market_codes(self, sm, [p]) == 0).astype('float32'), index=self.dates, columns=self.syms)
            self._m[key] = v
            return v
        n = int(float(p)) if p and '-' not in p else None
        c = self.base('close')
        if name in _BASE or name in _FLAGS:
            return self.base(name)
        if name == 'sector':
            sec = self._sector
            v = pd.DataFrame(np.tile(sec.values, (len(self.dates), 1)), index=self.dates, columns=self.syms)
            self._m[key] = v
            return v
        if name == 'month':
            mm = (self.dates + pd.Timedelta(days=4)).month.values.astype(float)
            v = pd.DataFrame(np.repeat(mm[:, None], len(self.syms), axis=1), index=self.dates, columns=self.syms)
            self._m[key] = v
            return v
        if name == 'ret':
            v = _by_cols(lambda c: (c / c.shift(n) - 1) * 100, c)
        elif name == 'ma':
            v = _by_cols(lambda c: c.rolling(n, min_periods=n).mean(), c)
        elif name == 'ma_gap':
            v = _by_cols(lambda c, m: (c / m - 1) * 100, c, self.get(f'ma:{n}'))
        elif name == 'dist_hi':
            v = _by_cols(lambda c, h: ((c / h.rolling(n, min_periods=max(4, n // 2)).max() - 1) * 100).clip(upper=0), c, self.base('high'))
        elif name == 'nh':
            v = _by_cols(lambda c: (c >= c.rolling(n, min_periods=max(4, n // 2)).max()).astype(float).where(c.notna()), c)
        elif name == 'vol_x':
            v = _by_cols(lambda q: q / q.shift(1).rolling(n, min_periods=max(2, n // 2)).mean(), self.base('volume'))
        elif name == 'rsi':
            def rsi(c):
                d = c.diff()
                up, dn = d.clip(lower=0), (-d).clip(lower=0)
                ru, rd = up.ewm(alpha=1 / n, adjust=False).mean(), dn.ewm(alpha=1 / n, adjust=False).mean()
                return 100 - 100 / (1 + ru / rd.replace(0, np.nan))
            v = _by_cols(rsi, c)
        elif name == 'macd_hist':
            def macd(c):
                m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
                return m - m.ewm(span=9, adjust=False).mean()
            v = _by_cols(macd, c)
        elif name == 'turnover':
            v = _by_cols(lambda c, q: (c * q).rolling(n, min_periods=max(1, n // 2)).mean(), c, self.base('volume'))
        elif name == 'vol':
            v = _by_cols(lambda c: (c / c.shift(1) - 1).rolling(n, min_periods=max(4, n // 2)).std() * np.sqrt(52) * 100, c)
        elif name == 'ma_x':
            a_, b_ = (int(x) for x in p.split('-'))
            v = _by_cols(lambda x, y: (x / y - 1) * 100, self.get(f'ma:{a_}'), self.get(f'ma:{b_}'))
        elif name == 'rs':                          # 순위는 그 주 안에서만 매기므로 주를 나눠 계산해도 같다(앞 52주만 덧붙인다)
            mc = self.base('marcap') if self.univ_floor else None
            v = np.empty(c.shape, 'float32')
            for i in range(0, len(c), 200):
                k0 = max(0, i - 52)
                x = c.iloc[k0:i + 200]
                r = {k: x / x.shift(k) - 1 for k in (13, 26, 39, 52)}
                sc = 0.4 * r[13] + 0.2 * r[26] + 0.2 * r[39] + 0.2 * r[52]
                if self.univ_floor:
                    sc = sc.where(mc.iloc[k0:i + 200] >= self.univ_floor)
                v[i:i + 200] = np.asarray(sc.iloc[i - k0:].rank(axis=1, pct=True) * 99)
            v = pd.DataFrame(v, index=c.index, columns=c.columns)
        elif name == 'rs_chg':                      # 2026-11-06 차니: RS 의 방향(속도) — 지금 RS − n주 전 RS (백분위 점수 차)
            rs = self.get('rs')
            v = rs - rs.shift(n)
        elif name == 'rs_vec':                      # RS 위치 + 속도(벡터 합): RS + (RS − n주 전 RS)
            rs = self.get('rs')
            v = rs + (rs - rs.shift(n))
        elif name == 'ni_yoy':
            per = self.base('per')
            ni = self.base('marcap') / per.where(per > 0)
            v = (ni / ni.shift(52) - 1) * 100
        else:
            raise KeyError(f'모르는 필드: {key}')
        v = v.astype('float32')
        self._m[key] = v
        while len(self._m) > _MAX_DERIVED or (len(self._m) > 1 and len(self._m) * v.size * 4 > _MAX_DERIVED_MB * 2 ** 20):
            self._m.pop(next(iter(self._m)))
        return v


def _cond(M, op, val):
    if op == 'contains':
        terms = [t.strip() for t in str(val).split(',') if t.strip()]
        return M.apply(lambda col: col.astype(str).str.contains('|'.join(map(__import__('re').escape, terms)), case=False, na=False)) \
            if terms else M.astype(bool) & False
    if op == 'between':
        lo, hi = val
        return (M >= lo) & (M <= hi)
    if op in PCT_OPS:
        raise ValueError(f"{op} 는 _cond 가 아니라 _pct_cond 로 푼다 (모수가 필요하다)")
    return {'>=': M >= val, '<=': M <= val, '>': M > val, '<': M < val, '==': M == val, '!=': M != val}[op]


# ── 분위 조건 — **값이 아니라 그 주의 순위로 건다** (2026-12-07 차니) ──────────────
#   왜: 'PSR 1.681 이하' 는 ① 시장마다 뜻이 다르고(한국 하위 30% ≈ 미국 하위 3%)
#   ② 시간이 가면 뜻이 변한다(시장 전체가 재평가되면 같은 숫자가 다른 자리다).
#   그래서 워크포워드에서 해마다 고른 값이 춤췄다(rev_qoq 2022: 138.7 → 2024: -60.87).
#   'PSR 하위 30%' 로 걸면 시장·시간 둘 다에 중립이다.
#   모수(누구들 사이의 30%인가) = **다른 조건을 전부 통과한 종목들**. 그래야 사람이 말하는
#   뜻과 같다("내가 보는 종목들 중 PSR 하위 30%"). 전 상장종목 기준이면 유동성 미달
#   소형주가 모수를 채워 하위 30% 가 엉뚱한 자리가 된다.
PCT_OPS = {'pct<=': 'q_hi', 'pct>=': 'q_lo', 'pct_between': 'band'}


def _pct_cond(M, op, val, base):
    """그 주에 base(True) 인 종목들 사이에서의 분위(0~1, 작을수록 작은 값)로 건다.

    base: 다른 조건을 전부 통과한 종목 마스크(시간×종목, bool ndarray).
    모수가 2종목 미만인 주는 **전부 False** — 2종목 중 하위 30% 는 뜻이 없다.
    """
    out = np.zeros(M.shape, bool)
    for i in range(0, len(M), 200):                      # 순위는 그 주 안에서만 매긴다 → 200주씩 나눠도 같다(2026-12-28 메모리)
        X = M.iloc[i:i + 200].where(base[i:i + 200])
        q = X.rank(axis=1, pct=True, na_option='keep')
        if op == 'pct<=':
            r = q <= float(val)
        elif op == 'pct>=':
            r = q >= float(val)
        else:
            lo, hi = val
            r = (q >= float(lo)) & (q <= float(hi))
        out[i:i + 200] = r.values & (X.notna().sum(axis=1) >= 2).values[:, None]
    return pd.DataFrame(out, index=M.index, columns=M.columns)


def parse_logic(expr, n):
    """'1 AND (2 OR 3) AND NOT 4' → 파이썬 식(c[0] & (c[1] | c[2]) & ~c[3]). 빈 값·'모두'면 전부 AND.
    숫자·AND·OR·NOT·괄호 외 글자가 있거나 없는 번호를 쓰면 ValueError — eval 전에 검증한다."""
    import re
    e = (expr or '').strip()
    if not e or e in ('모두', '모두 AND', 'ALL'):
        return ' & '.join(f'c[{i}]' for i in range(n)) or 'True'
    e = e.upper().replace('그리고', ' AND ').replace('또는', ' OR ').replace('아님', ' NOT ').replace('&', ' AND ').replace('|', ' OR ')
    toks = re.findall(r'\d+|AND|OR|NOT|\(|\)|\S', e)
    out = []
    for t in toks:
        if t.isdigit():
            k = int(t)
            if not 1 <= k <= n:
                raise ValueError(f'조건 {k}번이 없습니다 (1~{n})')
            out.append(f'c[{k - 1}]')
        elif t in ('AND', 'OR', 'NOT', '(', ')'):
            out.append({'AND': '&', 'OR': '|', 'NOT': '~'}.get(t, t))
        else:
            raise ValueError(f"결합식에 쓸 수 없는 글자: '{t}' — 숫자·AND·OR·NOT·괄호만")
    py = ' '.join(out)
    compile(py, '<logic>', 'eval')                       # 괄호 짝 등 문법 확인
    return py


def _exit_matrix(P, sig):
    t = sig.get('type')
    c, o, h, l = P.base('close'), P.base('open'), P.base('high'), P.base('low')
    if t == 'ma_break':
        m = P.get(f"ma:{int(sig.get('n', 5))}")
        return (c < m) & (c.shift(1) >= m.shift(1))
    if t == 'rsi_down':
        r = P.get(f"rsi:{int(sig.get('n', 14))}"); lv = float(sig.get('level', 70))
        return (r < lv) & (r.shift(1) >= lv)
    if t == 'macd_neg':
        m = P.get('macd_hist')
        return (m < 0) & (m.shift(1) >= 0)
    if t == 'doji_vol':
        body, rng = (c - o).abs(), (h - l)
        return (body <= 0.1 * rng) & (rng > 0) & (P.get('vol_x:20') >= float(sig.get('vol_x', 2)))
    if t == 'bear':
        return (c / o - 1) * 100 <= -abs(float(sig.get('pct', 7)))
    if t == 'field':
        return _cond(P.get(sig['field']), sig.get('op', '<'), sig.get('value', 0))
    if t == 'climax':
        return climax_matrix(P, sig.get('rule', 'ext'), sig.get('x'))
    return None                                         # rank_out 은 리밸런싱 때 따로


def climax_matrix(P, rule, x=None):
    """과열 고점 '관상'을 숫자로(2026-11-10). 그 주 종가로 판정 → 다음 주 시가 체결(미래 정보 없음)."""
    c, o = P.base('close'), P.base('open')
    d = CLIMAX_DEFAULT
    if rule == 'ext':
        return P.get('ma_gap:40') >= float(x if x is not None else d['ext'])
    if rule == 'vol':
        return (P.get('vol_x:52') >= float(x if x is not None else d['vol'])) & (P.get('ret:1') >= 10)
    if rule == 'rsi':
        return P.get('rsi:14') >= float(x if x is not None else d['rsi'])
    if rule == 'streak':
        n = int(x if x is not None else d['streak'])
        up = (c > c.shift(1)).astype(float).where(c.notna())
        return up.rolling(n, min_periods=n).sum() >= n
    if rule == 'accel':
        return P.get('ret:4') >= float(x if x is not None else d['accel'])
    if rule == 'combo':
        k = int(x if x is not None else 2)
        ms = [climax_matrix(P, r).fillna(False).astype(int) for r in ('ext', 'vol', 'rsi', 'streak', 'accel')]
        return sum(ms) >= k
    raise KeyError(f'모르는 클라이맥스 규칙: {rule}')


def cash_state(px: pd.Series, c: dict) -> pd.Series:
    """지수 종가(일 또는 주) → 그 봉 마감 기준 '현금 확대 중' bool. 상태 기계(이탈·재진입이 다른 규칙일 수 있어서).
    그 봉 종가로 판정 → 엔진은 다음 주 시가에 체결(미래 정보 없음)."""
    p = px.dropna().astype(float)
    v = p.values
    n = max(1, int(c.get('n') or 10))
    rule, re_ = c.get('rule', 'ma'), c.get('reentry') or ('ma' if c.get('rule', 'ma') == 'ma' else 'new_high')
    k, x = max(1, int(c.get('k') or 2)), float(c.get('x') or 0.0) / 100
    ma = p.rolling(n, min_periods=n).mean().values
    mm = p.rolling(int(c.get('m') or n), min_periods=int(c.get('m') or n)).mean().values
    hh = p.rolling(int(c.get('hi') or 52), min_periods=int(c.get('hi') or 52)).max().values
    out = np.zeros(len(v), bool)
    cash, cnt, last_nh = False, 0, None
    for i in range(len(v)):
        if rule == 'stall':
            nh = np.isfinite(hh[i]) and v[i] >= hh[i] - 1e-12
            if nh:
                last_nh = i
            if not cash:
                if last_nh is not None and i - last_nh == n:                  # 신고가 뒤 정확히 n봉째 = 정체 확정(한 번만)
                    cash = True
            else:
                if (re_ == 'new_high' and nh) or (re_ == 'ma' and np.isfinite(mm[i]) and v[i] >= mm[i]):
                    cash = False
        else:
            if not np.isfinite(ma[i]):
                out[i] = cash
                continue
            if not cash:
                if v[i] < ma[i]:
                    cash, cnt = True, 0
            else:
                above = v[i] >= ma[i]
                cnt = cnt + 1 if above else 0
                if re_ == 'confirm':
                    ok_ = cnt >= k
                elif re_ == 'rising':
                    ok_ = above and i > 0 and np.isfinite(ma[i - 1]) and ma[i] > ma[i - 1]
                elif re_ == 'band':
                    ok_ = v[i] >= ma[i] * (1 + x)
                else:
                    ok_ = above
                if ok_:
                    cash = False
        out[i] = cash
    return pd.Series(out, index=p.index)


def run(panel: Panel, spec, index_px: pd.Series = None, bench_px: pd.Series = None, entry_block=None,
        index_px_daily: pd.Series = None, cash_px: pd.Series = None, shock: float = 0.0, seed: int = 0):
    """cash_px: spec.cash 용 지수 종가(cash.unit='w' 면 주봉, 'd' 면 일봉). 없으면 cash 무시.
    반환 dict(equity, bench, exposure, trades(DataFrame), holdings(DataFrame), stats, last_pf)

    shock: **생존편향 크기를 재는** 상장폐지 충격(주당 확률). 보유 종목이 매주 확률 shock 로
      0원이 된다. CLAUDE.md — 생존편향은 "한계입니다"라고 적지 말고 크기를 잰다.
      손익분기 연 5% 부도율(실제 평시 0.3~0.5%)이 기준. 주당 확률이므로 연 5% ≈ shock 0.001.
      기본 0.0 = 끄기. 명세(spec) 가 아니라 **인자**다 — 전략의 일부가 아니라 검사 도구이기 때문.
      (research/spec_engine.py 의 shock 과 같은 뜻 · 같은 방식)

    entry_block: (날짜 × 종목) bool 행렬 — True 면 그 주 그 종목은 신규·불타기 금지(보유분은 그대로).
      2026-11-05: 지수 게이트를 '소속 시장'별로(코스피 종목 = 코스피 5주선, 코스닥 종목 = 코스닥 5주선) — 실전 규칙과 같게.
      market_block() 으로 만든다.
    index_px_daily: exposure.daily=True 일 때 쓰는 지수의 **일봉** 종가(리샘플 없이). exposure.ma 는 이때 '일'이
      된다(평소엔 '주'). 2026-11-06 — '지수 5일선 이탈여부'는 주봉 5주선과 다른 질문이라 주봉으로 근사하면 안 된다."""
    S = merged(spec)
    P = panel
    dates = P.dates
    t0 = int(np.searchsorted(dates, pd.Timestamp(S['start'])))
    t1 = len(dates) if not S.get('end') else int(np.searchsorted(dates, pd.Timestamp(S['end']), side='right'))
    O, H, L, C = (P.base(k).values for k in ('open', 'high', 'low', 'close'))
    if not S.get('full'):                                # 2026-12-30 — 조건 없는 측정은 거래정지 주에 사고팔지 않는다(못 판 것은 거래가 풀린 주의 시가에)
        O = np.where(np.isfinite(O), O, C)
    # 분위 조건은 **다른 조건을 통과한 종목들**을 모수로 쓴다 → 값 조건을 먼저 푼다.
    plain = [f for f in S['filters'] if f['op'] not in PCT_OPS]
    conds = [None] * len(S['filters'])
    for i, f in enumerate(S['filters']):
        if f['op'] not in PCT_OPS:
            conds[i] = np.asarray(_cond(P.get(f['field']), f['op'], f['value']).fillna(False).values, bool)
    if any(f['op'] in PCT_OPS for f in S['filters']):
        base = np.ones(C.shape, bool)
        pb = S.get('pct_base')          # 순위의 모수로 쓸 조건 번호(0부터). 없으면 값 조건 전부 — '또는' 으로 묶을 때 다른 갈래가 모수를 줄이지 않게
        for i, f in enumerate(S['filters']):
            if conds[i] is not None and (pb is None or i in pb):
                base &= conds[i]
        for i, f in enumerate(S['filters']):
            if conds[i] is None:
                conds[i] = np.asarray(_pct_cond(P.get(f['field']), f['op'], f['value'], base).values, bool)
    ok = eval(parse_logic(S.get('logic', ''), len(conds)), {'__builtins__': {}}, {'c': conds, 'True': np.ones(C.shape, bool)}) \
        if conds else np.ones(C.shape, bool)
    rk = P.get(S['rank']['field']).values
    rk = rk if S['rank'].get('desc', True) else -rk
    sigs = []
    for sg in S['exit']['signals']:
        M = _exit_matrix(P, sg)
        if M is not None:
            sigs.append((EXIT_SIGNALS[sg['type']][0] + (f" {sg.get('n', '')}".rstrip() if sg['type'] == 'ma_break' else ''), M.fillna(False).values, sg))
    rank_out = [s for s in S['exit']['signals'] if s.get('type') == 'rank_out']
    vol = P.get('ret:1').rolling(26, min_periods=8).std().values if S['weight'] == 'inv_vol' else None
    mc = P.base('marcap').values
    score = None
    if S['weight'] == 'score':                               # 시총 × 모멘텀 점수(2026-12-30) — 점수의 모수 = 시총 하한을 넘는 종목
        _ms = mom_score(P).values
        _un = np.isfinite(C) & np.logical_and.reduce([conds[i] for i, f in enumerate(S['filters']) if f['field'] == 'marcap' and f['op'] == '>='] or [np.ones(C.shape, bool)])
        score = lambda t: _score_row(_ms[t], _un[t])

    # ── 일봉으로 보는 것 2026-11-06(사용자 요청: "5일선이랑 고점대비 하락폭만") ──
    #   ① 보유 종목의 고점·래칫·손절 — 주봉 종가 1번/주 대신 그 주 날짜별로 고점을 갱신하고
    #      스탑을 건드린 첫 날의 실제 가격으로 판다(_daily_walk).
    #   ② ma_break 탈출 신호 — daily=True 면 n 은 '일'(평소엔 '주'), 그 주 안 어느 날이든 교차하면 신호.
    #   매수·리밸런싱·순위는 전부 주봉 그대로. 일봉을 못 받으면 조용히 주봉 근사로 되돌아간다
    #   (백테스트가 외부 서버 때문에 통째로 죽으면 안 된다).
    daily_exit = bool(S['exit'].get('daily'))
    _dcache, _dfail = {}, set()

    def _daily_df(j):
        if j in _dcache or j in _dfail:
            return _dcache.get(j)
        import daily_store
        d = daily_store.get(P.syms[j], S['market'], str(dates[t0].date()), str(dates[min(t1, len(dates) - 1)].date()))
        if d is None or not len(d):
            _dfail.add(j); return None
        _dcache[j] = d
        return d

    def _daily_walk(t, j, p):
        """그 주(dates[t]~+6일) 날짜별로 고점·래칫을 갱신하며 스탑에 걸리는지 본다.
        반환 (closed, price) — 일봉이 없으면 (False, None): 호출부가 기존 주봉 방식을 쓰라는 신호.
        걸리지 않고 끝나도 p['peak']·p['stop'] 은 이미 (일봉 기준으로) 갱신돼 있다."""
        if not daily_exit:
            return False, None
        d = _daily_df(j)
        if d is None:
            return False, None
        wk = d.loc[(d.index >= dates[t]) & (d.index < dates[t] + pd.Timedelta(days=7))]
        if not len(wk):
            return False, None
        for _, row in wk.iterrows():
            if pd.isna(row['Close']):
                continue
            p['peak'] = max(p['peak'], float(row['Close']))
            g = p['peak'] / p['entry'] - 1
            if t - p['t0'] >= int(S['exit'].get('min_hold', 0)):
                for th, trl in tr_l:
                    if g * 100 >= th:
                        p['stop'] = max(p['stop'], p['peak'] * (1 - trl / 100))
            if p.get('tight'):
                p['stop'] = max(p['stop'], p['peak'] * (1 - p['tight'] / 100))
            if p['stop'] and pd.notna(row['Low']) and row['Low'] <= p['stop']:
                px = min(row['Open'], p['stop']) if pd.notna(row['Open']) else p['stop']
                return True, float(px)
        return False, None

    def _ma_break_daily(t, j, n):
        """daily=True 일 때 ma_break 를 '일봉 n일선'으로. 그 주 안 어느 날이든 교차하면 True.
        데이터·역사 부족하면 None(호출부가 주봉 판정을 쓰라는 신호)."""
        d = _daily_df(j)
        if d is None:
            return None
        wk_end = dates[t] + pd.Timedelta(days=7)
        sub = d.loc[d.index < wk_end]
        if len(sub) < n + 2:
            return None
        ma = sub['Close'].rolling(int(n), min_periods=int(n)).mean()
        broke = (sub['Close'] < ma) & (sub['Close'].shift(1) >= ma.shift(1))
        hit = broke.loc[sub.index >= dates[t]]
        return bool(hit.any()) if len(hit) else False

    # 노출(요구 1): 지수 이평 · 달력. exposure.daily=True·index_px_daily 있으면 '일봉 n일선'으로(요구 2026-11-06).
    ex = S['exposure']
    expo = np.full(len(dates), float(ex.get('base', 1.0)))
    if ex.get('index') and ex.get('ma'):
        if ex.get('daily') and index_px_daily is not None:
            ixd = index_px_daily
            below_d = (ixd < ixd.rolling(int(ex['ma']), min_periods=int(ex['ma'])).mean()).fillna(False)
            below = below_d.reindex(dates, method='ffill').fillna(False).values
        elif index_px is not None:
            ix = index_px.reindex(dates, method='ffill')
            below = (ix < ix.rolling(int(ex['ma']), min_periods=int(ex['ma'])).mean()).fillna(False).values
        else:
            below = np.zeros(len(dates), bool)
        expo = np.where(below, expo * float(ex.get('below', 0.0)), expo)
    cs = S.get('cash') or {}
    cash_on = np.zeros(len(dates), bool)
    if cs.get('index') and cash_px is not None and len(cash_px):
        st_ = cash_state(cash_px, cs)
        if cs.get('unit', 'w') == 'd':                                 # 일봉 → 그 주 마지막 거래일 판정(다음 주 시가 체결)
            wk = st_.groupby(st_.index.to_period('W-SUN')).last()
            wk.index = wk.index.start_time
            cash_on = wk.reindex(dates).ffill().fillna(False).astype(bool).values
        else:
            cash_on = st_.reindex(dates, method='ffill').fillna(False).astype(bool).values
        expo = np.where(cash_on, expo * float(cs.get('level', 0.0)), expo)
    months = set(ex.get('months') or range(1, 13))
    fri = dates + pd.Timedelta(days=4)
    #   rest=True(2026-12-26) — 뺀 달은 **첫 주부터** 전부 팔고 쉰다. mode='entry' 여도 판다. 달력은 미리 아니 다음 주의 달을 보고 지금 정한다.
    off = np.array([bool(ex.get('rest')) and m not in months for m in (fri + pd.Timedelta(days=7)).month])
    expo = np.where(off, 0.0, expo) if ex.get('rest') else np.where([m in months for m in fri.month], expo, 0.0)

    cost = float(S['cost'])
    tr_l = sorted([tuple(map(float, x)) for x in (S['exit'].get('trail') or [])])
    pyr = sorted([tuple(map(float, x)) for x in (S['entry'].get('pyramid') or [])])
    init = float(S['entry'].get('init', 1.0))
    ecap = float(S['entry'].get('cap') or 0) or None       # 매수로 도달 가능한 상한(없으면 목표 비중)
    pyr_on = str(S['entry'].get('on') or 'gain')           # 불타기 조건: gain(기본)·last·nh·rs_hold·ma
    pyr_ma = int(S['entry'].get('ma') or 10)               # on='ma' 일 때 몇 주선 위인가
    nh52 = P.get('nh:52') if pyr_on == 'nh' else None
    rsm = P.get('rs') if pyr_on == 'rs_hold' else None
    pyr_mam = P.get(f'ma_gap:{pyr_ma}') if pyr_on == 'ma' else None
    nh52 = np.asarray(nh52, float) if nh52 is not None else None
    rsm = np.asarray(rsm, float) if rsm is not None else None
    pyr_mam = np.asarray(pyr_mam, float) if pyr_mam is not None else None
    max_w, max_pos = float(S['max_w']), int(S['max_pos'])
    # ── tier 비중 프로파일 (2026-12-07 차니 — "최대비중 종목이 2~3개, 나머지는 더 낮은 비중") ──
    #   상위 n 칸에 w 씩, 남은 몫을 나머지 칸이 똑같이 나눈다. 합은 1.0(= 노출 100%).
    _tr = S.get('tier') or {}
    tier_n, tier_w = int(_tr.get('n', 3)), float(_tr.get('w', 0.20))
    # by = **무엇을 보고 '최대비중 종목' 을 정하는가**. 이게 핵심 설계 선택이다:
    #   'arrive' 먼저 산 종목이 큰 칸을 영구히 차지한다(= 사실상 '운'. 비교용 대조군)
    #   'rank'   매주 후보 순위(RS 등)로 다시 줄을 세운다
    #   'gain'   매주 **보유 수익률**로 줄을 세운다 — 이긴 종목에 더 싣는다(대가들이 말하는 그것)
    tier_by = str(_tr.get('by', 'gain'))
    tier_band = float(_tr.get('band', 0.3))      # 목표의 ±30% 밖일 때만 손댄다(회전 억제)

    def tier_prof():
        rest = max(0.0, 1.0 - tier_w * min(tier_n, max_pos)) / max(1, max_pos - tier_n)
        return [tier_w if i < tier_n else rest for i in range(max_pos)]
    cash, pos, cool, tws = 1.0, {}, {}, {}
    rent = S['exit'].get('reentry') or {}          # {'k':1.0(%), 'weeks':26} — 스탑 매도가 × (1+k%) 매수 스탑, weeks 안에서만
    reent = {}
    rsig = S['exit'].get('reentry_signal') or {}   # {'weeks':26} — 스탑으로 판 종목이 W주 안에 신호가 다시 뜨면 신규 후보보다 먼저 산다
    rsig_t = {}
    sig_rb = S['exit'].get('sig_every') == 'rebalance'   # 탈출 신호를 리밸런싱 주에만 본다(월간 실험)
    pend = []            # (kind, j, frac_of_equity or None, reason) — 다음 주 시가
    eq_s, ex_s, trades = [], [], []
    # 비중 이력 — 차니 요구(2026-12-07): "최대비중종목 비중이 20%는 반드시 되어야 함 /
    #   20% x5종목이 아니라, 최대비중 종목이 2~3개 있고 나머지 종목은 더 낮은 비중".
    #   이걸 확인하려면 주마다 **비중 분포**가 있어야 한다. 엔진은 마지막 포트만 돌려줬다.
    #   w_s[t] = (1등 비중, 상위3 합, 보유 종목 수) — 전부 자본 대비.
    w_s = []
    hold_log = [] if S.get('log_held') else None       # 주마다 보유 종목 전부(2026-12-29 차니 "그 당시의 구성 종목이랑 비중") — 화면이 달라고 할 때만

    # 2026-12-14 차니 — 실전 원금으로 '1주 단위' 검증. lot_capital(원) 을 주면 자본 1.0 = 그 금액으로 보고
    #   매수·불타기·재매수·덜기를 정수 주식으로 내림한다(1주도 못 사면 건너뜀). 없으면 예전과 같다(소수 주식).
    _lot_k = float(S.get('lot_capital') or 0)

    def _lot(amt, px):
        if _lot_k <= 0 or not (px > 0):
            return amt
        return math.floor(amt * _lot_k / px) * px / _lot_k

    def val(t):
        return cash + sum(p['u'] * (C[t, j] if np.isfinite(C[t, j]) else p['last']) for j, p in pos.items())

    def log(t, j, side, px, amt, why, ret=None):
        trades.append(dict(날짜=dates[t], 종목=P.names.get(P.syms[j], P.syms[j]),
                           코드=P.syms[j], 구분=side, 가격=float(px), 금액비중=round(amt * 100, 2), 사유=why,
                           수익률=None if ret is None else round(ret * 100, 1)))

    rng = np.random.default_rng(int(seed)) if shock > 0 else None
    for t in range(t0, t1):
        E = val(t - 1) if t > t0 else 1.0
        if shock > 0:                       # 상장폐지 충격 — 보유 종목이 주당 확률 shock 로 0원
            for j in list(pos):
                if rng.random() < shock:
                    p = pos.pop(j)
                    log(t, j, '매도', 0.0, 0.0, '상폐 충격(생존편향 검사)', -1.0)
                    cool[j] = t + int(S['exit'].get('cooldown', 0))
                    pend = [x for x in pend if x[1] != j]
        # ① 시가 체결 — 지난주 결정
        scale, wait = None, []
        for kind, j, w, why in pend:
            px = O[t, j]
            if not np.isfinite(px) or px <= 0:
                if kind == 'sell' and S.get('full'):
                    wait.append((kind, j, w, why))
                continue
            if kind == 'sell' and j in pos:
                p = pos.pop(j); amt = p['u'] * px
                cash += amt * (1 - cost); cool[j] = t + int(S['exit'].get('cooldown', 0))
                log(t, j, '매도', px, amt / max(E, 1e-12), why, px / p['avg'] - 1)
            elif kind == 'trim' and j in pos:
                p = pos[j]; cur = p['u'] * px; cut = _lot(max(0.0, cur - w * E), px)
                if cut > 0:
                    p['u'] -= cut / px; cash += cut * (1 - cost)
                    log(t, j, '덜기', px, cut / E, why, px / p['avg'] - 1)
            elif kind in ('buy', 'add'):
                if S.get('full') and scale is None:                 # 현금이 모자라면(수수료·갭) 살 종목 모두 같은 비율로 줄인다 — 순서에 따라 뒤 종목만 덜 사지 않게
                    need = sum(x[2] for x in pend if x[0] in ('buy', 'add') and np.isfinite(O[t, x[1]]) and O[t, x[1]] > 0) * E * (1 + cost)
                    scale = min(1.0, cash / need) if need > 0 else 1.0
                amt = _lot(min(w * E * (scale if scale is not None else 1.0), cash / (1 + cost)), px)
                if amt <= E * 1e-4:
                    continue
                cash -= amt * (1 + cost)
                if j in pos:
                    p = pos[j]; p['avg'] = (p['avg'] * p['u'] + amt) / (p['u'] + amt / px); p['u'] += amt / px
                    # '노출 복원'·'재배치' 는 **불타기가 아니다** — 단계(adds)를 먹지도, iw 를 더하지도 않는다.
                    #   (재배치는 바로 위에서 iw 를 이미 그 칸의 값으로 바꿔 놓았다)
                    if kind == 'add' and '노출 복원' not in why and '재배치' not in why:
                        p['adds'] += 1; p['iw'] += amt / E / max(expo[t - 1], 1e-9)
                        p['last_buy'] = px            # entry.on='last' — 다음 불타기는 이 가격 기준
                        p['t_buy'] = t                # exit.max_idle — 불타기를 했으니 시계를 되감는다
                else:
                    pos[j] = dict(u=amt / px, avg=px, entry=px, peak=px, t0=t, t_buy=t, adds=0, stop=0.0, last=px, tw=tws.get(j, max_w),
                                  last_buy=px, rs0=(float(rsm[t, j]) if rsm is not None and np.isfinite(rsm[t, j]) else -1e9),
                                  iw=amt / E / max(expo[t - 1], 1e-9))     # iw = 노출 100% 일 때의 의도 비중
                    if S['exit'].get('stop'):
                        pos[j]['stop'] = px * (1 - float(S['exit']['stop']) / 100)
                log(t, j, '매수' if kind == 'buy' else '불타기', px, amt / E, why)
        pend = []
        # ①' 재진입 매수 스탑(2026-11-10): 지난주 이전에 스탑으로 판 종목이 이번 주 고가로 '판 가격 × (1+k%)'를 회복하면
        #     그 가격(갭 상승이면 시가)에 판 때 비중만큼 다시 산다. 종목 수 상한·냉각·지수 게이트를 무시(=무조건), 현금 한도만.
        fresh = set()
        if rent:
            for j in list(reent):
                r_ = reent[j]
                if j in pos or t - r_['t'] > int(rent.get('weeks', 26)):
                    reent.pop(j); continue
                if t <= r_['t'] or not np.isfinite(H[t, j]):
                    continue
                trig = r_['level'] * (1 + float(rent.get('k', 1.0)) / 100)
                if H[t, j] >= trig:
                    px = max(O[t, j], trig) if np.isfinite(O[t, j]) else trig
                    Ev = val(t - 1)
                    amt = _lot(min(min(r_['w'], max_w) * Ev, cash / (1 + cost)), px)
                    reent.pop(j)
                    if amt <= Ev * 1e-4:
                        continue
                    cash -= amt * (1 + cost)
                    pos[j] = dict(u=amt / px, avg=px, entry=px, peak=px, t0=t, adds=r_['adds'], stop=0.0, last=px, tw=r_['tw'],
                                  iw=amt / Ev / max(expo[t - 1], 1e-9))
                    if S['exit'].get('stop'):
                        pos[j]['stop'] = px * (1 - float(S['exit']['stop']) / 100)
                    fresh.add(j)
                    log(t, j, '재매수', px, amt / Ev, f"손절가 회복 재진입(+{float(rent.get('k', 1.0)):.0f}%)")
        # ② 주중 스탑(손절·래칫) — 일봉 있으면 날짜별로 고점까지 다시 쫓는다(_daily_walk), 없으면 주봉 근사
        for j in list(pos):
            p = pos[j]
            if j in fresh:                                           # 이번 주 재진입분은 주중 순서를 몰라 다음 주부터 스탑
                continue
            closed, dpx = _daily_walk(t, j, p)
            if not closed and dpx is None and p['stop'] and np.isfinite(L[t, j]) and L[t, j] <= p['stop'] and t - p['t0'] >= 0:
                dpx = P.fill(t, j, p['stop']) if P.fills else None     # 하한가가 낀 주는 일봉 순서대로 팔 수 있던 값
                closed, dpx = True, (dpx if dpx is not None else min(O[t, j], p['stop']) if np.isfinite(O[t, j]) else p['stop'])
            if closed:
                px = dpx
                amt = p['u'] * px; cash += amt * (1 - cost)
                why = '손절(스탑)' if p['peak'] <= p['entry'] * 1.0001 or not tr_l else '래칫(스탑)'
                log(t, j, '매도', px, amt / max(val(t), 1e-12), why, px / p['avg'] - 1)
                if rsig:
                    rsig_t[j] = t                                     # 신호 재진입 우선권(2026-11-10)
                if rent:                                             # 2026-11-10 차니: 손절가 회복하면 무조건 다시 산다
                    reent[j] = dict(level=float(p['stop']), t=t, w=amt / max(val(t), 1e-12), adds=p['adds'], tw=p.get('tw', max_w))
                pos.pop(j); cool[j] = t + int(S['exit'].get('cooldown', 0))
        # ③ 종가: 고점·래칫 갱신(①이 일봉으로 이미 했으면 여기선 더 큰 값이 없어 그대로 — 안전), 패널 이탈 정리
        for j in list(pos):
            p = pos[j]
            if np.isfinite(C[t, j]):
                p['last'] = C[t, j]; p['peak'] = max(p['peak'], C[t, j])
                g = p['peak'] / p['entry'] - 1
                if t - p['t0'] >= int(S['exit'].get('min_hold', 0)):
                    for th, trl in tr_l:
                        if g * 100 >= th:
                            p['stop'] = max(p['stop'], p['peak'] * (1 - trl / 100))
                if p.get('tight'):
                    p['stop'] = max(p['stop'], p['peak'] * (1 - p['tight'] / 100))
            elif t + 1 < len(dates) and not np.isfinite(C[t + 1:min(t + 5, len(dates)), j]).any():
                amt = p['u'] * p['last']; cash += amt * (1 - cost)
                log(t, j, '매도', p['last'], amt / max(val(t), 1e-12), '가격 끊김(상폐·이탈)', p['last'] / p['avg'] - 1)
                pos.pop(j)
        E = val(t)
        eq_s.append(E)
        stock_w = 1 - cash / E if E > 0 else 0
        ex_s.append(stock_w)
        if E > 0 and pos:
            ws = sorted((p_['u'] * (C[t, j_] if np.isfinite(C[t, j_]) else p_['last']) / E
                         for j_, p_ in pos.items()), reverse=True)
            w_s.append((ws[0], sum(ws[:3]), len(ws)))
        else:
            w_s.append((0.0, 0.0, 0))
        if hold_log is not None and E > 0:
            for j_, p_ in pos.items():
                q_ = C[t, j_] if np.isfinite(C[t, j_]) else p_['last']
                hold_log.append((dates[t], P.syms[j_], p_['u'] * q_ / E * 100, (q_ / p_['avg'] - 1) * 100, dates[p_['t0']]))
        if t + 1 >= t1:
            break
        # ④ 다음 주 주문 결정
        sold = set()
        #  exit.max_idle — '맛보기로 사 두고 불타기 신호가 안 오면 자리를 비운다' (2026-12-21 차니:
        #    "최근 4주 내 신호 종목만 보유하고자 하는 의지" · "수익 저조·손실 종목을 리프레시").
        #    idle_scope='probe'(기본) = 아직 한 번도 불타기 못 한 종목만 / 'all' = 마지막 매수 후 n주면 누구든.
        #    불타기를 하면 t_buy 가 갱신되므로 시계는 '마지막 매수로부터' 다시 센다.
        mi = int(S['exit'].get('max_idle', 0) or 0)
        if mi:
            probe_only = str(S['exit'].get('idle_scope', 'probe')) == 'probe'
            for j, p in pos.items():
                if probe_only and p['adds'] > 0:
                    continue
                if t - int(p.get('t_buy', p['t0'])) >= mi:
                    pend.append(('sell', j, None, f"{mi}주 무신호(불타기 없음)")); sold.add(j)
        mh = int(S['exit'].get('max_hold', 0) or 0)                  # 2026-12-26 — 산 지 n주가 되면 다음 주 시가에 무조건 판다(0 = 안 씀)
        if mh:
            for j, p in pos.items():
                if j not in sold and t - p['t0'] >= mh - 1:
                    pend.append(('sell', j, None, f'보유 기간 {mh}주 만료')); sold.add(j)
        for j, p in pos.items():                                     # 청산 신호(요구 5)
            if j in sold:
                continue
            if t - p['t0'] < int(S['exit'].get('min_hold', 0)):
                continue
            if sig_rb and (t - t0) % int(S['rebalance']) != 0:
                continue
            for nm, M, sg in sigs:
                trig = bool(M[t, j])
                if daily_exit and sg.get('type') == 'ma_break':      # 2026-11-06: n 을 '일'로(주봉 교차보다 민감)
                    db = _ma_break_daily(t, j, int(sg.get('n', 5)))
                    if db is not None:
                        trig = db
                        nm = f"{int(sg.get('n', 5))}일선 이탈"       # 일봉으로 판정했을 때만 라벨도 '일'로(정직)
                if trig and sg.get('type') == 'climax' and np.isfinite(C[t, j]) and \
                        (C[t, j] / p['entry'] - 1) * 100 < float(sg.get('min_gain', 0)):
                    trig = False                                     # 클라이맥스는 '오른 뒤'에만 — 산 직후 과열은 고점이 아니다
                if trig and sg.get('type') == 'climax' and sg.get('action', 'sell') != 'sell':
                    nm = f"클라이맥스({sg.get('rule', 'ext')})"
                    if sg['action'] == 'half' and not p.get('halved') and np.isfinite(C[t, j]):
                        p['halved'] = True
                        pend.append(('trim', j, p['u'] * C[t, j] / E * 0.5, nm + ' 절반 덜기'))
                    elif sg['action'] == 'tight':
                        p['tight'] = float(sg.get('x2', 10))
                        p['stop'] = max(p['stop'], p['peak'] * (1 - p['tight'] / 100))
                    continue
                if trig:
                    pend.append(('sell', j, None, nm)); sold.add(j); break
        tgt_e = expo[t]
        entry_only = ex.get('mode') == 'entry'                       # 2026-11-04: 실전 규칙 — 지수 약세면 신규·불타기만 중지, 보유분은 손절대로
        if off[t]:
            for j in pos:
                if j not in sold:
                    pend.append(('sell', j, None, '쉬는 달')); sold.add(j)
        elif entry_only and not cash_on[t]:                           # cash 신호(현금 확대)는 entry 모드에서도 실제로 덜어낸다
            pass
        elif tgt_e <= 0 and pos:                                       # 노출 0 → 전부 정리
            for j in pos:
                if j not in sold:
                    pend.append(('sell', j, None, '노출 0 (지수·달력)')); sold.add(j)
        elif stock_w > tgt_e + 0.02 and pos:                         # 노출 축소 → 비례 덜기
            f = tgt_e / stock_w
            for j, p in pos.items():
                if j not in sold:
                    pend.append(('trim', j, p['u'] * C[t, j] / E * f if np.isfinite(C[t, j]) else 0, '노출 축소'))
        for j, p in pos.items():                                     # 불타기(요구 3)
            if j in sold or not np.isfinite(C[t, j]):
                continue
            # 불타기 기준가 — 'gain'(기본): 진입가 대비 · 'last': **직전 매수가** 대비(계단식)
            g = C[t, j] / (p.get('last_buy') or p['entry']) - 1 if pyr_on == 'last' else C[t, j] / p['entry'] - 1
            w_now = p['u'] * C[t, j] / E
            # 2026-12-07 차니 — "불타기를 언제 해야 할지 이런 것도 잘 정해야 하고".
            #   gain(현행) 은 '조금 올랐다' 는 사실만 본다. 추세가 살아 있는지는 안 본다.
            #   nh: 그 주가 52주 신고가일 때만 · rs_hold: RS 가 살 때보다 안 떨어졌을 때만 ·
            #   ma: 그 종목이 pyr_ma 주선 위일 때만. 전부 '오르는 중' 을 확인하고 더 산다.
            _gate = True
            if pyr_on == 'nh':
                _gate = bool(nh52 is not None and np.isfinite(nh52[t, j]) and nh52[t, j] >= 1)
            elif pyr_on == 'rs_hold':
                _gate = bool(rsm is not None and np.isfinite(rsm[t, j]) and rsm[t, j] >= p.get('rs0', -1e9))
            elif pyr_on == 'ma':
                _gate = bool(pyr_mam is not None and np.isfinite(pyr_mam[t, j]) and pyr_mam[t, j] > 0)
            if p['adds'] < len(pyr) and g * 100 >= pyr[p['adds']][0] and _gate and tgt_e > 0 and not (entry_block is not None and entry_block[t, j]):
                unit = ecap if ecap is not None else p.get('tw', max_w)      # 불타기 단위의 기준
                ceil = min(ecap, max_w) if ecap is not None else (min(p.get('tw', max_w), max_w) if S.get('full') else max_w)        # 불타기가 넘을 수 없는 선
                add = min(pyr[p['adds']][1] * unit, ceil - w_now)
                if add > 0.001:
                    pend.append(('add', j, add, f"불타기 +{pyr[p['adds']][0]:.0f}%")); continue
            # 2026-12-07 수정: 이 검사는 전에 위 불타기의 `elif` 였다. 그래서 **불타기 단계가 남아 있는
            #   종목은 비중 상한을 넘겨도 영원히 안 덜어냈다** — 한 주에 크게 뛴 종목(g 가 바로 다음
            #   단계를 넘지만 자리가 없어 add ≤ 0)이 매주 위 가지로 들어가 트림을 건너뛰었다.
            #   상한 초과 익절은 불타기와 무관하게 늘 본다. (add 가 나간 주는 w_now < 상한이라 둘이 겹치지 않는다)
            if w_now > max_w * 1.05 and S.get('trim', 'cap') != 'none':   # 상한 초과 → 덜기(익절)
                to = p.get('tw', max_w) if S.get('trim') == 'target' else max_w
                pend.append(('trim', j, to, f'상한 {max_w * 100:.0f}% 초과 → {to * 100:.0f}% 익절'))
        if wait and ((t - t0) % int(S['rebalance']) != 0 or tgt_e <= 0):       # 거래정지로 못 판 종목 — 다음 주에 다시 판다
            pend += wait
        if (t - t0) % int(S['rebalance']) == 0 and tgt_e > 0:        # 리밸런싱: 신규 편입
            cand = np.where(ok[t] & np.isfinite(rk[t]) & np.isfinite(C[t]))[0]
            # 2026-12-20 정합: 동점 순서를 고정한다 — 기본 quicksort 는 동점(RS 0~99 백분위라 칸마다 평균 24종)을
            #   numpy 버전·입력에 따라 다르게 늘어놓아 같은 입력이 다른 종목을 뽑았다. 2차 기준 = 열 순서(= 종목코드 정렬).
            order = cand[np.argsort(-rk[t, cand], kind='stable')]
            for r in rank_out:
                top = set(order[:int(r.get('m', max_pos * 2))])
                for j in pos:
                    if j not in sold and j not in top and t - pos[j]['t0'] >= int(S['exit'].get('min_hold', 0)):
                        pend.append(('sell', j, None, f"순위 이탈(상위 {int(r.get('m', max_pos * 2))} 밖)")); sold.add(j)
            if S['weight'] == 'tier' and tier_by in ('rank', 'gain') and S.get('trim', 'cap') != 'none':
                # 주간 재배치 — 보유 종목을 by 기준으로 다시 줄 세워 큰 칸·작은 칸을 옮긴다.
                #   by='gain' 이면 **이긴 종목이 큰 칸으로 올라오고** 진 종목은 작은 칸으로 내려간다.
                #   목표의 ±band 밖일 때만 손대서 매주 전부 갈아타는 것을 막는다.
                prof = tier_prof()
                live = [j for j in pos if j not in sold and np.isfinite(C[t, j])]
                if tier_by == 'rank':
                    live.sort(key=lambda j: -(rk[t, j] if np.isfinite(rk[t, j]) else -np.inf))
                else:
                    live.sort(key=lambda j: -(C[t, j] / pos[j]['entry']))
                for i, j in enumerate(live):
                    p = pos[j]
                    want = min(prof[min(i, max_pos - 1)] * tgt_e, max_w)
                    p['iw'] = prof[min(i, max_pos - 1)]              # 노출 복원·불타기 기준도 같이 옮긴다
                    tws[j] = float(want)
                    cur = p['u'] * C[t, j] / E
                    if want - cur > tier_band * want:
                        pend.append(('add', j, want - cur, f'재배치 {i + 1}번 칸 → {want * 100:.1f}%'))
                    elif cur - want > tier_band * want:
                        pend.append(('trim', j, want, f'재배치 {i + 1}번 칸 → {want * 100:.1f}%'))
            if S.get('full'):                                        # 2026-12-30 조건 없는 측정 — 때마다 조건에 맞는 종목으로 다시 짜고 목표 비중에 맞춘다
                pend += _full_orders(S, P, t, order, pos, sold, cool, None if entry_block is None else entry_block[t], C, E, tgt_e, max_pos, max_w, mc, score, pyr, init, tws)
                continue
            _rebal = {x[1] for x in pend if x[0] in ('add', 'trim')}
            for j, p in pos.items():                                 # 노출이 돌아오면 줄였던 종목을 의도 비중까지 복원
                if j in sold or j in _rebal or not np.isfinite(C[t, j]):
                    continue
                want = min(p['iw'] * tgt_e, max_w) - p['u'] * C[t, j] / E
                if want > 0.2 * p['iw'] * tgt_e:
                    pend.append(('add', j, want, '노출 복원'))
            free = max_pos - (len(pos) - len(sold))
            if rsig:
                W_ = int(rsig.get('weeks', 26))
                pri = [j for j in order if j in rsig_t and t - rsig_t[j] <= W_]
                order = np.array(pri + [j for j in order if not (j in rsig_t and t - rsig_t[j] <= W_)], dtype=int) if len(pri) else order
            new = [j for j in order if j not in pos and cool.get(j, -1) <= t
                   and not (entry_block is not None and entry_block[t, j])][:max(0, free)]
            if S.get('max_new'):
                new = new[:int(S['max_new'])]
            if new:
                n_all = len(pos) - len(sold) + len(new)
                if S['weight'] == 'tier':
                    # 빈 칸 중 **가장 위 칸**부터 신규에 준다. by='arrive' 면 이 자리가 영구적이고,
                    # by='rank'/'gain' 이면 아래 주간 재배치가 매주 다시 줄을 세운다.
                    prof = tier_prof()
                    held = len(pos) - len(sold)
                    slots = prof[held:held + len(new)] or [prof[-1]] * len(new)
                    raw = np.array(slots + [prof[-1]] * (len(new) - len(slots)), float)[:len(new)]
                elif S['weight'] == 'rank':
                    raw = np.array([max_pos - i for i in range(len(new))], float)
                elif S['weight'] == 'mcap':
                    raw = np.array([mc[t, j] if np.isfinite(mc[t, j]) else 0 for j in new])
                elif S['weight'] == 'inv_vol':
                    raw = np.array([1 / vol[t, j] if vol is not None and np.isfinite(vol[t, j]) and vol[t, j] > 0 else 0 for j in new])
                else:
                    raw = np.ones(len(new))
                if S['weight'] == 'tier':
                    # raw 가 이미 목표 '비중' 이다 — 정규화하면 상위 집중이 사라진다. 노출만 곱한다.
                    tw = np.minimum(raw * tgt_e, max_w)
                else:
                    share = tgt_e * len(new) / max(n_all, max_pos) if S['weight'] == 'equal' else tgt_e * len(new) / max_pos
                    tw = np.minimum(raw / raw.sum() * share if raw.sum() > 0 else raw, max_w)
                rank_of = {j: i + 1 for i, j in enumerate(order[:max_pos * 3])}
                for j, w in zip(new, tw):
                    if w > 0:
                        tws[j] = float(w)                            # 목표 비중 — 불타기 단위·상한의 기준
                        w0 = min(ecap, max_w) if ecap is not None else w
                        pend.append(('buy', j, w0 * init, f"편입(순위 {rank_of.get(j, '-')})"))

    idx = dates[t0:t0 + len(eq_s)]
    eq = pd.Series(eq_s, index=idx)
    T = pd.DataFrame(trades)
    bench = None
    if bench_px is not None:
        b = bench_px.reindex(idx, method='ffill')
        bench = b / b.iloc[0]
    wdf = pd.DataFrame(w_s[:len(idx)], index=idx, columns=['1등', '상위3', '종목수'])
    return dict(equity=eq, bench=bench, exposure=pd.Series(ex_s, index=idx), trades=T,
                비중이력=wdf, **({} if hold_log is None else {'보유이력': _held_df(P, hold_log)}),
                holdings=_holdings(P, pos, C, len(eq_s) + t0 - 1, val(len(eq_s) + t0 - 1)),
                stats=stats(eq, bench, T))



def mom_score(P):
    """종목마다 모멘텀 점수(주 × 종목) — S&P 모멘텀 지수의 식. 최근 한 달을 뺀 1년 수익률 ÷ 1년 변동성을 그 주 표준점수(±3)로 바꾸고,
    0 보다 크면 1+z, 작으면 1/(1−z). 견줄 1년치가 없는 종목은 1. 모수 = 값이 있는 종목 전부(부르는 쪽이 대상 종목으로 좁힌다)."""
    c = P.base('close')
    f = c.ffill(limit=4)
    return (f.shift(4) / f.shift(52) - 1) / f.pct_change(fill_method=None).rolling(52, min_periods=45).std()


def _score_row(x, base):
    v = np.where(base, x, np.nan)
    k = np.isfinite(v)
    if k.sum() < 2:
        return np.ones(len(v))
    q = np.clip((v - v[k].mean()) / max(v[k].std(), 1e-12), -3, 3)
    return np.where(np.isfinite(q), np.where(q > 0, 1 + q, 1 / (1 - np.minimum(q, 0))), 1.0)


def _full_orders(S, P, t, order, pos, sold, cool, block, C, E, tgt_e, max_pos, max_w, mc, score, pyr=(), init=1.0, tws=None):
    """다시 짜는 주의 주문 — 빠진 종목은 팔고, 남은 종목은 목표 비중으로 맞추고, 새 종목은 산다. 다음 주 시가에 판다 → 덜기 → 더 사기 → 새로 사기 순."""
    ok_ = lambda j: (j in pos and j not in sold) or (j not in pos and cool.get(j, -1) <= t and not (block is not None and block[j]))
    pick = [int(j) for j in order if ok_(int(j))][:max_pos]
    keep = set(pick)
    out = [('sell', j, None, '조건 이탈') for j in pos if j not in sold and int(j) not in keep]
    if not pick:
        return out
    raw = np.ones(len(pick))
    if S['weight'] in ('mcap', 'score'):
        raw = np.array([mc[t, j] if np.isfinite(mc[t, j]) else 0.0 for j in pick], float)
        if S['weight'] == 'score':
            raw = raw * score(t)[pick]
    w = np.minimum(raw / raw.sum() * tgt_e, max_w)
    trim, add, new = [], [], []
    for j, x in zip(pick, w):
        if j not in pos:
            tws[j] = float(x)
            new.append(('buy', j, float(x) * init, '편입'))
            continue
        cur = pos[j]['u'] * C[t, j] / E
        if cur > x:
            trim.append(('trim', j, float(x), '비중 맞춤'))
        elif not pyr and not (block is not None and block[j]):     # 불타기를 골랐으면 더 사는 것은 불타기가 정한다 · 지수 조건이 막은 종목은 더 사지 않는다
            add.append(('add', j, float(x - cur), '비중 맞춤(재배치)'))
        pos[j]['iw'] = float(x) / max(tgt_e, 1e-9)
    return out + trim + add + new


def _held_df(P, held):
    h = pd.DataFrame(held, columns=['주', '코드', '비중', '수익률', '산 주'])
    h.insert(1, '종목', [P.names.get(x, x) for x in h['코드']])
    return h.astype({'종목': 'category', '코드': 'category', '비중': 'float32', '수익률': 'float32'})


def _holdings(P, pos, C, t, E):
    rows = []
    per = P.base('per').values
    for j, p in pos.items():
        px = C[t, j] if np.isfinite(C[t, j]) else p['last']
        rows.append(dict(종목=P.names.get(P.syms[j], P.syms[j]), 코드=P.syms[j], 비중=p['u'] * px / E * 100,
                         평단=p['avg'], 현재가=px, 수익률=(px / p['avg'] - 1) * 100, 고점대비=(px / p['peak'] - 1) * 100,
                         손절선=p['stop'] or None, 불타기=p['adds'], PER=per[t, j] if np.isfinite(per[t, j]) else None))
    return pd.DataFrame(rows).sort_values('비중', ascending=False) if rows else pd.DataFrame()


def market_codes(panel, sym_market: pd.DataFrame, names: list) -> np.ndarray:
    """주 × 종목 → 소속 시장 번호(names 의 자리, 그 밖의 시장은 len(names), 모르면 -1)."""
    D, S = panel.dates, panel.syms
    cat = sym_market['market'].astype('category')
    code = np.array([names.index(c) if c in names else len(names) for c in cat.cat.categories] + [-1], 'int8')[cat.cat.codes.to_numpy()]
    y = sym_market['sym']
    ci = (S.get_indexer(y.cat.categories.astype(object))[y.cat.codes.to_numpy()] if isinstance(y.dtype, pd.CategoricalDtype) else S.get_indexer(y))
    ri = D.get_indexer(pd.DatetimeIndex(sym_market['date']))
    ok = (ri >= 0) & (ci >= 0) & (code >= 0)
    m = np.full((len(D), len(S)), -1, 'int8')
    m[ri[ok], ci[ok]] = code[ok]                       # 나중 행이 이김(= last)
    last = np.full(len(S), -1, 'int8')
    for t in range(len(D)):                            # 빈 주는 앞 주 값
        last = np.where(m[t] >= 0, m[t], last)
        m[t] = last
    nxt = np.full(len(S), -1, 'int8')
    for t in range(len(D) - 1, -1, -1):                # 맨 앞 빈 주는 뒤 주 값
        nxt = np.where(m[t] >= 0, m[t], nxt)
        m[t] = nxt
    return m


def market_block(panel: Panel, sym_market: pd.DataFrame, index_by_market: dict, ma: int = 5):
    """소속 시장 지수 게이트 행렬. sym_market: 열 sym·date·market(주마다 — 이전 상장도 반영), index_by_market: {시장: 주봉 종가}.
    시장 이름이 index_by_market 에 없으면(코넥스 등) 막지 않는다. 지수가 이평 아래면 True(막음)."""
    D, S = panel.dates, panel.syms
    # 2026-12-26 — 글자 표를 피벗하던 것을 숫자 행렬로(결과 같음 · 잠깐 쓰는 메모리 165MB → 수십 MB)
    names, m = list(index_by_market), market_codes(panel, sym_market, list(index_by_market))
    out = np.zeros((len(D), len(S)), bool)
    for mk, px in index_by_market.items():
        ix = px.reindex(D, method='ffill')
        below = (ix < ix.rolling(int(ma), min_periods=int(ma)).mean()).fillna(False).values
        out |= below[:, None] & (m == names.index(mk))
    return out


def stats(eq, bench=None, T=None):
    if len(eq) < 2:
        return {}
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / max(yrs, 1e-9)) - 1
    dd = (eq / eq.cummax() - 1).min()
    r = eq.pct_change().dropna()
    out = dict(CAGR=cagr * 100, MDD=dd * 100, Sharpe=(r.mean() / r.std() * math.sqrt(52)) if r.std() > 0 else None,
               Calmar=(cagr / -dd) if dd < 0 else None, 최종배수=float(eq.iloc[-1] / eq.iloc[0]), 기간년=yrs)
    if bench is not None and len(bench.dropna()) > 1:
        b = bench.dropna()
        out['BM_CAGR'] = ((b.iloc[-1] / b.iloc[0]) ** (1 / max(yrs, 1e-9)) - 1) * 100
        out['BM_MDD'] = (b / b.cummax() - 1).min() * 100
    if T is not None and len(T):
        s = T[T.구분 == '매도']
        out['매도건수'] = int(len(s))
        out['승률'] = float((s.수익률 > 0).mean() * 100) if len(s) else None
        w, l_ = s[s.수익률 > 0].수익률, s[s.수익률 <= 0].수익률
        out['손익비'] = float(w.mean() / -l_.mean()) if len(w) and len(l_) and l_.mean() < 0 else None
    return out


# ── 결과 리포트 확장 (2026-11-22 차니 승인: "TSR·MDD 말고 연도별 수익·MDD, −n% 몇 번 맞았나") ─────────
#   화면(ui_quant)은 이 dict 를 그리기만 한다. 엔진 쪽 순수 함수라 합성 곡선으로 정답 테스트를 건다.
DD_LEVELS = (10, 20, 30)


def dd_events(eq, min_depth=5.0):
    """낙폭 사건 — 고점 → 바닥 → (회복) 한 덩어리씩. 깊이 min_depth% 미만은 버린다.
    반환 DataFrame: 고점일·바닥일·회복일(None=미회복)·깊이(%)·바닥까지(주)·회복까지(주)·수중(주)."""
    e = eq.dropna()
    if len(e) < 2:
        return pd.DataFrame(columns=['고점일', '바닥일', '회복일', '깊이(%)', '바닥까지(주)', '회복까지(주)', '수중(주)'])
    peak = e.cummax()
    dd = e / peak - 1
    rows, i, n = [], 0, len(e)
    while i < n:
        if dd.iloc[i] >= 0:
            i += 1
            continue
        s = i - 1                                   # 고점 = 수중 직전 주
        j = i
        while j < n and dd.iloc[j] < 0:
            j += 1
        seg = dd.iloc[i:j]
        b = int(np.argmin(seg.values)) + i
        depth = float(dd.iloc[b]) * 100
        if -depth >= min_depth:
            rec = j if j < n else None
            rows.append({'고점일': e.index[s], '바닥일': e.index[b], '회복일': e.index[rec] if rec is not None else None,
                         '깊이(%)': round(depth, 2), '바닥까지(주)': b - s,
                         '회복까지(주)': (rec - b) if rec is not None else None, '수중(주)': (rec if rec is not None else n - 1) - s})
        i = j
    return pd.DataFrame(rows, columns=['고점일', '바닥일', '회복일', '깊이(%)', '바닥까지(주)', '회복까지(주)', '수중(주)'])


def _yr_ret(e):
    return (float(e.iloc[-1] / e.iloc[0]) - 1) * 100 if len(e) >= 2 else None


def _yr_mdd(e):
    return float((e / e.cummax() - 1).min()) * 100 if len(e) >= 2 else None


def report(eq, bench=None, T=None):
    """확장 리포트. eq·bench = 주봉 자산곡선(같은 날짜축), T = run() 의 trades.
    연도 수익은 '전년 마지막 주 → 그해 마지막 주'(첫해는 시작 주부터) — 월별 표(monthly_stats)와 같은 기준."""
    e = eq.dropna()
    out = {}
    b = bench.reindex(e.index).ffill() if bench is not None and len(bench.dropna()) > 1 else None
    # ① 연도별 수익·MDD
    rows = []
    for y in sorted(set(e.index.year)):
        prev = e[e.index.year < y]
        seg = e[e.index.year == y]
        es = pd.concat([prev.iloc[-1:], seg]) if len(prev) else seg
        r = {'연도': int(y), '전략 수익(%)': _yr_ret(es), '전략 MDD(%)': _yr_mdd(es)}
        if b is not None:
            bs = b.loc[es.index].dropna()
            r['지수 수익(%)'] = _yr_ret(bs)
            r['지수 MDD(%)'] = _yr_mdd(bs)
            r['차이(%p)'] = (r['전략 수익(%)'] - r['지수 수익(%)']) if r['전략 수익(%)'] is not None and r['지수 수익(%)'] is not None else None
        rows.append(r)
    Y = pd.DataFrame(rows)
    out['yearly'] = Y
    if b is not None and len(Y):
        v = Y.dropna(subset=['차이(%p)'])
        out['이긴연도'], out['전체연도'] = int((v['차이(%p)'] > 0).sum()), int(len(v))
    # ② 낙폭 사건
    ev = dd_events(e)
    out['dd_events'] = ev
    for k in DD_LEVELS:
        out[f'낙폭{k}회'] = int((ev['깊이(%)'] <= -k).sum()) if len(ev) else 0
    out['최장수중주'] = int(ev['수중(주)'].max()) if len(ev) else 0
    if b is not None:
        bev = dd_events(b.dropna())
        for k in DD_LEVELS:
            out[f'지수낙폭{k}회'] = int((bev['깊이(%)'] <= -k).sum()) if len(bev) else 0
    out['underwater'] = (e / e.cummax() - 1) * 100
    # ③ 시장 대비 — 주간 수익 기준 상승·하락장 포착률(평균 비율)과 베타
    if b is not None:
        rs, rb = e.pct_change(), b.pct_change()
        m = rs.notna() & rb.notna()
        rs, rb = rs[m], rb[m]
        up, dn = rb > 0, rb < 0
        out['상승포착'] = float(rs[up].mean() / rb[up].mean() * 100) if up.sum() >= 5 and rb[up].mean() != 0 else None
        out['하락포착'] = float(rs[dn].mean() / rb[dn].mean() * 100) if dn.sum() >= 5 and rb[dn].mean() != 0 else None
        out['베타'] = float(np.cov(rs, rb)[0, 1] / np.var(rb, ddof=1)) if len(rb) > 10 and np.var(rb, ddof=1) > 0 else None
    # ④ 롤링 1년(52주) 수익 분포
    if len(e) > 60:
        r52 = (e / e.shift(52) - 1).dropna() * 100
        out['롤링1년'] = dict(최악=float(r52.min()), 중앙=float(r52.median()), 최고=float(r52.max()),
                            플러스비율=float((r52 > 0).mean() * 100))
        if b is not None:
            b52 = (b / b.shift(52) - 1).reindex(r52.index) * 100
            mm = b52.notna()
            out['롤링1년']['지수상회비율'] = float((r52[mm] > b52[mm]).mean() * 100) if mm.any() else None
    # ⑤ 거래 — 보유 기간 · 연속 손실 · 종목별 실현 기여(근사)
    if T is not None and len(T):
        T = T.sort_values('날짜', kind='stable')
        opened, holds, seq, best_seq, contrib = {}, [], 0, 0, {}
        for _, r in T.iterrows():
            k = r['코드']
            if r['구분'] in ('매수', '불타기'):
                opened.setdefault(k, r['날짜'])
            elif r['구분'] == '매도':
                if k in opened:
                    holds.append((r['날짜'] - opened.pop(k)).days / 7)
                ret = r['수익률']
                if ret is not None and np.isfinite(ret):
                    seq = seq + 1 if ret <= 0 else 0
                    best_seq = max(best_seq, seq)
                    # 매도 금액(자산 대비 %) × 수익률/(1+수익률) = 실현 손익(자산 대비 %p, 그 시점 자산 기준 근사)
                    g = float(r['금액비중']) * (ret / 100) / (1 + ret / 100) if ret > -100 else -float(r['금액비중'])
                    nm = f"{r['종목']} ({k})"
                    contrib[nm] = contrib.get(nm, 0.0) + g
        out['평균보유주'] = float(np.mean(holds)) if holds else None
        out['중앙보유주'] = float(np.median(holds)) if holds else None
        out['최대연속손실'] = int(best_seq)
        if contrib:
            c = pd.Series(contrib).sort_values(ascending=False)
            pos = c[c > 0].sum()
            out['상위기여'] = pd.DataFrame({'종목': c.index[:5], '실현 기여(%p)': c.values[:5].round(2)})
            out['상위5비중'] = float(c.iloc[:5].clip(lower=0).sum() / pos * 100) if pos > 0 else None
    # ⑥ 신뢰 — 거래 수 · 구간 일관성
    # 표본 = 진입(신규 매수) 횟수 — 오래 들고 가는 전략은 매도가 거의 없어 매도 수로 세면 늘 '표본 부족'이 된다
    n_sell = int((T['구분'] == '매수').sum()) if T is not None and len(T) else 0
    halves = []
    if len(e) >= 40:
        mid = e.index[len(e) // 2]
        for a_, z_ in ((e.index[0], mid), (mid, e.index[-1])):
            s_ = e.loc[a_:z_]
            yrs = (s_.index[-1] - s_.index[0]).days / 365.25
            sc = (float(s_.iloc[-1] / s_.iloc[0]) ** (1 / yrs) - 1) * 100 if yrs > 0 else None
            bc = None
            if b is not None:
                bb = b.loc[a_:z_].dropna()
                bc = (float(bb.iloc[-1] / bb.iloc[0]) ** (1 / yrs) - 1) * 100 if len(bb) >= 2 and yrs > 0 else None
            halves.append(None if sc is None or bc is None else sc > bc)
    both = len(halves) == 2 and all(h is True for h in halves)
    one = any(h is True for h in halves)
    if n_sell >= 100 and both:
        grade = 'A'
    elif n_sell >= 30 and (both or one):
        grade = 'B'
    elif n_sell >= 30:
        grade = 'C'
    else:
        grade = 'D'
    out['신뢰'] = dict(등급=grade, 진입건수=n_sell, 두구간상회=both,
                     설명={'A': '진입 100건 이상 · 기간을 반으로 나눠도 두 구간 모두 지수 상회',
                           'B': '진입 30건 이상 · 한 구간 이상 지수 상회',
                           'C': '진입 30건 이상이나 두 구간 모두 지수 미달',
                           'D': '진입 30건 미만 — 통계로 판단하기에 표본 부족'}[grade])
    return out


# ── 조건 진단 (2026-11-22 차니 제보: "성립 가능한 조건인데 결과가 전부 0") ─────────────────────────────
#   0 이 나오는 길은 넷이다 — ① 그 시장 패널에 없는 필드(base() 가 전부 빈값 → 전부 거짓) ② 값 범위 밖(단위 % vs 소수 등)
#   ③ 조건 하나하나는 맞는데 같은 주에 겹치지 않음 ④ 순위 지표가 빈값이라 후보에서 빠짐(run() 650행 isfinite(rk)).
#   결과 위에 단계별 '주 평균 충족 종목 수'를 보여 주면 어느 단계에서 0 이 되는지 바로 보인다.
def diagnose(panel, spec):
    S = merged(spec)
    P = panel
    dates = P.dates
    t0 = int(np.searchsorted(dates, pd.Timestamp(S['start'])))
    t1 = len(dates) if not S.get('end') else int(np.searchsorted(dates, pd.Timestamp(S['end']), side='right'))
    sl = slice(t0, t1)
    C = P.base('close').values[sl]
    live = np.isfinite(C)
    n_live = max(int(live.sum()), 1)
    rows, masks, why = [], [], []
    for i, f in enumerate(S['filters'], 1):
        lab = f"{f['field']} {f['op']} {f['value']}"
        try:
            M = P.get(f['field'])
        except KeyError:
            rows.append({'No.': i, '단계': f'조건 {i}', '내용': lab, '데이터 보유(%)': 0.0, '첫 데이터': None,
                         '값 하위5%': None, '값 중앙': None, '값 상위5%': None, '주 평균 충족(종목)': 0.0, '충족 주 비율(%)': 0.0})
            masks.append(np.zeros(C.shape, bool))
            why.append(f'조건 {i}: 모르는 필드 `{f["field"]}`')
            continue
        V = M.values[sl]
        if V.dtype.kind in 'fc':
            has = np.isfinite(V)
        else:
            has = pd.DataFrame(V).astype(str).ne('').values & pd.DataFrame(V).notna().values
        cov = float((has & live).sum() / n_live * 100)
        fw = np.where(has.any(1))[0]
        first = dates[t0 + fw[0]].date() if len(fw) else None
        q5 = q50 = q95 = None
        if V.dtype.kind in 'fc' and has.any():
            q5, q50, q95 = (float(x) for x in np.nanpercentile(V[has], [5, 50, 95]))
        hit = np.asarray(_cond(M, f['op'], f['value']).fillna(False).values, bool)[sl] & live
        per = hit.sum(1)
        masks.append(hit)
        rows.append({'No.': i, '단계': f'조건 {i}', '내용': lab, '데이터 보유(%)': round(cov, 1), '첫 데이터': first,
                     '값 하위5%': None if q5 is None else round(q5, 2), '값 중앙': None if q50 is None else round(q50, 2),
                     '값 상위5%': None if q95 is None else round(q95, 2),
                     '주 평균 충족(종목)': round(float(per.mean()), 1), '충족 주 비율(%)': round(float((per > 0).mean() * 100), 1)})
        if cov == 0:
            why.append(f'조건 {i}: `{f["field"]}` 값이 이 시장·기간에 하나도 없음(이 시장에 없는 데이터) → 전부 거짓')
        elif per.sum() == 0:
            why.append(f'조건 {i}: 값은 있으나 기준을 넘는 종목이 한 번도 없음 — 값 분포 {q5:.2f} ~ {q95:.2f} 와 기준 {f["value"]} 의 단위(% / 소수 / 원)를 확인'
                       if q5 is not None else f'조건 {i}: 충족 종목 0')
    ok = eval(parse_logic(S.get('logic', ''), len(masks)), {'__builtins__': {}}, {'c': masks, 'True': np.ones(C.shape, bool)}) \
        if masks else live.copy()
    ok = np.asarray(ok, bool) & live
    k = len(rows) + 1
    rows.append({'No.': k, '단계': '결합식 적용', '내용': S.get('logic') or '모두 AND', '데이터 보유(%)': None, '첫 데이터': None,
                 '값 하위5%': None, '값 중앙': None, '값 상위5%': None,
                 '주 평균 충족(종목)': round(float(ok.sum(1).mean()), 1), '충족 주 비율(%)': round(float((ok.sum(1) > 0).mean() * 100), 1)})
    try:
        rk = P.get(S['rank']['field']).values[sl]
        rk_ok = np.isfinite(rk)
    except KeyError:
        rk_ok = np.zeros(C.shape, bool)
        why.append(f"순위 지표: 모르는 필드 `{S['rank']['field']}`")
    cand = ok & rk_ok
    rows.append({'No.': k + 1, '단계': '순위 지표 값 있음(최종 후보)', '내용': S['rank']['field'],
                 '데이터 보유(%)': round(float((rk_ok & live).sum() / n_live * 100), 1), '첫 데이터': None,
                 '값 하위5%': None, '값 중앙': None, '값 상위5%': None,
                 '주 평균 충족(종목)': round(float(cand.sum(1).mean()), 1), '충족 주 비율(%)': round(float((cand.sum(1) > 0).mean() * 100), 1)})
    if not why:
        if masks and all(m.any() for m in masks) and not ok.any():
            why.append('조건 하나하나는 충족되지만 같은 주·같은 종목에서 동시에 충족된 적이 없음 → 결합식(AND)을 OR 로 바꾸거나 기준 완화')
        elif ok.any() and not cand.any():
            why.append(f"조건은 충족되지만 순위 지표 `{S['rank']['field']}` 가 그 종목·주에 빈값 → 후보에서 빠짐. 다른 순위 지표를 고를 것")
    return pd.DataFrame(rows), why
