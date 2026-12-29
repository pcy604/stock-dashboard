# -*- coding: utf-8 -*-
"""🧪 퀀트 백테스트 화면 (2026-11-01, 차니 요구 1~8) — 엔진 quant_engine.py · 패널 research/quant_panel.py

모든 규칙은 표(행 추가·삭제)와 숫자로 넣는다. 화면이 만든 명세(JSON)를 그대로 보여 주고, 붙여 넣어 되살릴 수 있다.
패널은 수십 MB 라 git 이 아니라 GitHub Release 'quant-panel' 에서 받는다(로컬에 results/quant_panel_*.parquet 가 있으면 그걸 쓴다).
"""
import gc
import json
import os
import sys
import urllib.request

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import quant_engine as Q

for _f in ('_lab', '_panel'):                             # 배포로 이 파일을 다시 읽는 순간 — 함수가 바뀌면 옛 함수가 쥔 주가표는 새 clear() 로 못 지운다(수백 MB)
    if _f in globals():
        globals()[_f].clear()

SRC = 'STOCK STUDIAN 자체 백테스트'
REL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/quant_panel_{m}.parquet'
_MK = {'US': '🇺🇸 미국', 'KR': '🇰🇷 한국'}
_IDX = {'US': ['SPX', 'NDX'], 'KR': ['MKT', 'KOSPI']}   # 첫 번째 = 기본 지수 게이트
KR_FIN_START = '2017-06-01'   # 12-20 이제 **예비값** — 실제 시작은 fin_start(P)(패널에서 잰다). 패널을 못 읽을 때만 쓴다
# 2026-11-08 점검: 미국 패널 종가는 배당 반영 수정주가(AAPL 2024-11 219.2 vs 원가격 ~222) → 가격지수 SPX 와 비교하면 전략이 연 1.5%p 안팎 공짜로 앞섬.
#   비교 지수는 배당 포함 SPXTR. 한국은 패널(marcap 원가격·배당 미반영)과 코스피 가격지수가 같은 기준이라 그대로.
#   2026-12-27 연구실(_lab)의 한국은 주가표에 배당을 넣었다(P.tr) → 비교 지수도 배당 포함 KOSPITR·KOSDAQTR. 5주선 판단은 가격지수 그대로.
_BM = {'US': 'SPXTR', 'KR': 'KOSPI'}                      # 비교 지수(게이트와 별개)
# MKT(2026-11-05) = 소속 시장 지수 — 코스피 종목은 코스피, 코스닥 종목은 코스닥 5주선. 실전 규칙(live/plan.py)과 같다.
_IDXN = {'SPX': 'S&P500', 'SPXTR': 'S&P500(배당 포함)', 'NDX': '나스닥100', 'KOSPI': '코스피', 'KOSDAQ': '코스닥', 'MKT': '소속 시장(코스피·코스닥)', '': '없음'}
# 필드 선택지: '이름 (키)' — :n 이 붙은 것은 n 칸을 쓴다
_FOPT = [f"{v[0]} ({k.split(':')[0]})" for k, v in Q.FIELDS.items()]
_FKEY = {f"{v[0]} ({k.split(':')[0]})": k for k, v in Q.FIELDS.items()}
_SOPT = {f"{v[0]} ({k})": k for k, v in Q.EXIT_SIGNALS.items()}
_WT = {'equal': '동일 비중', 'rank': '순위 가중(1등 더 많이)', 'mcap': '시총 가중', 'inv_vol': '변동성 역가중(덜 흔들리는 종목 더 많이)'}

PRESETS = {
    # 2026-11-08 차니 "태초마을에서 — 처음부터 내가 지표를 조합" → 기본값. 조건은 유동성 하한(시총) 하나뿐, 손절·지수·불타기 없음.
    '🌱 빈 전략 — 처음부터 직접 조합': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ')],
        rank=dict(field='marcap', desc=True), rebalance=4, max_pos=20, weight='equal', max_w=0.10,
        exposure=dict(index='', ma=40, below=0.0),
        exit=dict(stop=0, trail=[], signals=[])),
    '🟢 지금 실전 규칙 (v1.9 · 교집합 10종목)': dict(filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80),
                                              dict(field='op_turn', op='==', value=1), dict(field='ma_gap:5', op='>', value=0)],
                                     rank=dict(field='rs', desc=True), rebalance=1, max_pos=10, max_w=0.30,
                                     entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
                                     exposure=dict(index='IDX', ma=5, below=0.0, mode='entry'),
                                     exit=dict(stop=0, trail=[[0, 20]], cooldown=2,
                                               signals=[dict(type='field', field='rs', op='<', value=70)])),
    # ── 2026-12-07 후보들. 이름에 **마지막 검사 결과**를 그대로 적는다 — 성적이 나쁜 신호를
    #    화면에서 지우지 않는다(CLAUDE.md). 지우는 대신 왜 떨어졌는지를 이름이 말한다.
    #    근거: docs/research/2026-12-07_S5_팩터곡선_S6_집중도.md
    #         results/nh_check.json · robust_one.json · walk_fwd_KR_add.json · walk_fwd_US_add.json
    #    ⚠️ 실전 규칙(v1.9)은 바꾸지 않았다. 채택은 차니 결정 사항이다.
    '후보 ⓐ 실전 규칙 + 불타기를 52주 신고가일 때만 (한국 섭동 12/12 · ⚠️ 워크포워드 미통과)': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80),
                 dict(field='op_turn', op='==', value=1), dict(field='ma_gap:5', op='>', value=0)],
        rank=dict(field='rs', desc=True), rebalance=1, max_pos=10, max_w=0.30,
        entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]], on='nh'),
        exposure=dict(index='IDX', ma=5, below=0.0, mode='entry'),
        exit=dict(stop=0, trail=[[0, 20]], cooldown=2,
                  signals=[dict(type='field', field='rs', op='<', value=70)])),
    # ⓑ 는 **v1.9 에 더한 것이 아니다** — RS≥80·흑자전환·5주선 위를 전부 빼고 변동성 상한 하나로
    #   갈아치운 것이다. 더하면 교집합이 너무 작아 CAGR 4.8% 로 무너진다(12-07 실측).
    #   단독으로는 두 레짐 CAGR 26.3% / 22.2% — v1.9(4.9 / 39.4)와 달리 장을 안 가린다.
    #   ⚠️ 12-07 저녁 워크포워드에서 떨어졌다: 매년 다시 고르면 출발 v1.9 대비 **중앙 -26.4%p**,
    #      5년 중 1년만 이겼다(results/walk_fwd_KR_add.json). 2017~21 만 보고 고른 29.25 는
    #      2022~26 에 Calmar 0.465 로 출발(1.047)의 절반도 안 된다. 그래도 지우지 않는다.
    '후보 ⓑ 변동성만: 시총 하한 + 26주 변동성 45% 이하 (⚠️ 워크포워드 기각 — 매년 다시 고르면 중앙 -26.4%p)': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='vol:26', op='<=', value=45)],
        rank=dict(field='rs', desc=True), rebalance=1, max_pos=10, max_w=0.30,
        entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
        exposure=dict(index='IDX', ma=5, below=0.0, mode='entry'),
        exit=dict(stop=0, trail=[[0, 20]], cooldown=2,
                  signals=[dict(type='field', field='rs', op='<', value=70)])),
    # ── ⓒ 는 12-07 검증 과정을 전부 통과한 유일한 조건이었다. **2026-12-22 — 미국 쪽 통과는 취소.**
    #    미국 시총 오류(us_capfix)를 고치고 다시 돌리니 '매년 다시 고르기'가 vs출발 +4.90 → -0.90 · vs무작위 +6.00 → -3.15 로
    #    탈락했다. 전 구간 CAGR 은 14.63 → 14.92%(지수 13.18%)로 그대로지만 '그 값을 고를 수 있었나'의 근거가 없어졌다.
    #    한국은 시총 원천이 달라 영향 없음. 근거 docs/research/2026-12-22_미국_시총오류_영향.md
    #    S5 조밀곡선 → S7 2팩터 격자 → 섭동 12축 → 연도 집중 → 두 시장 → 워크포워드 →
    #    **매년 다시 고르기 + vs무작위**. 마지막 관문이 중요하다 — '출발을 이겼다'가 아니라
    #    '**조밀한 격자로 고른 그 값**이 아무 값이나 집는 것보다 나은가'를 묻는다.
    #    KR: 5년 중 4년을 같은 값(1.681)으로 골랐다(임계변동 0.02) · vs무작위 +4.80
    #    US: 같은 성질(임계변동 0.06) · vs무작위 +4.45  ← 시장을 바꿔도 부호가 같다
    #    ⚠️ **수준은 다르다** — US 는 7.245 를 골랐다. KR 값 1.681 을 US 에 쓰면 CAGR 5.43% 로
    #       출발(7.2%)만 못하다. 그래서 값이 아니라 자리표 'PSR_WF' 를 넣고 _fill 이 시장별로 푼다.
    #    ⚠️⚠️ 12-07 2차 — **그 '전 과정'에 분위 검사가 없었다.** 같은 조건을 '값'이 아니라
    #       '그 주 모수 안의 분위'로 걸면 KR 23.65% → 9.45%(하위 30%) · 선택률을 맞춰도
    #       (하위 50%) 15.46% 로 무너진다. psr<=1.681 은 v1.9 모수의 35~59% 를 남기는데
    #       해마다 그 비율이 달라진다 — 즉 이 조건은 **절대 밸류에이션 수준**에 기대고 있다.
    #       시장·시간을 못 넘는 바로 그 성질이다(KR 1.681 ↔ US 7.245 로 안 옮겨간 것과 같다).
    #       근거: docs/research/2026-12-07_오차막대_분위밴드.md · research/band_sweep.py
    #    ⚠️ 공짜가 아니다 — 2023 -26.4%p · 2024 -39.9%p 를 내주고 2022 +15.7 · 2026 +18.1 을 번다.
    #       폭락장·폭등장에 벌고 **중간장을 내주는** 교환이다. 받을지는 차니 결정 사항이다.
    '후보 ⓒ 실전 규칙 + PSR 상한 (한국 1.68 · 미국 7.24 · ⚠️ 미국은 재검증 탈락 · 분위로 바꾸면 무너진다)': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80),
                 dict(field='op_turn', op='==', value=1), dict(field='ma_gap:5', op='>', value=0),
                 dict(field='psr', op='<=', value='PSR_WF')],
        rank=dict(field='rs', desc=True), rebalance=1, max_pos=10, max_w=0.30,
        entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
        exposure=dict(index='IDX', ma=5, below=0.0, mode='entry'),
        exit=dict(stop=0, trail=[[0, 20]], cooldown=2,
                  signals=[dict(type='field', field='rs', op='<', value=70)])),
    # 2026-11-08 차니 — 지수 신호 현금 확대(이탈·재진입). 사전 등록 검증(research/cash_gate_check.py): 한국 실전 규칙 기준 96조합 합격 0
    '실전 규칙 + 지수 10주선 이탈 시 현금 50% (2번 연속 회복 시 복귀)': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80),
                 dict(field='op_turn', op='==', value=1), dict(field='ma_gap:5', op='>', value=0)],
        rank=dict(field='rs', desc=True), rebalance=1, max_pos=10, max_w=0.30,
        entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
        exposure=dict(index='IDX', ma=5, below=0.0, mode='entry'),
        exit=dict(stop=0, trail=[[0, 20]], cooldown=2, signals=[dict(type='field', field='rs', op='<', value=70)]),
        cash=dict(index='IDX', rule='ma', unit='w', n=10, level=0.5, reentry='confirm', k=2)),
    '실전 규칙 + 지수 신고가 13주 정체 시 현금 50% (신고가 재돌파 시 복귀)': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80),
                 dict(field='op_turn', op='==', value=1), dict(field='ma_gap:5', op='>', value=0)],
        rank=dict(field='rs', desc=True), rebalance=1, max_pos=10, max_w=0.30,
        entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]),
        exposure=dict(index='IDX', ma=5, below=0.0, mode='entry'),
        exit=dict(stop=0, trail=[[0, 20]], cooldown=2, signals=[dict(type='field', field='rs', op='<', value=70)]),
        cash=dict(index='IDX', rule='stall', unit='w', n=13, hi=52, level=0.5, reentry='new_high')),
    'RS 상위 회전 (모멘텀)': dict(filters=[dict(field='marcap', op='>=', value='LIQ')], rank=dict(field='rs', desc=True)),
    '주도주: RS≥80 × 흑자전환': dict(filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80),
                                            dict(field='op_turn', op='==', value=1)], rank=dict(field='rs', desc=True),
                                   exit=dict(signals=[dict(type='ma_break', n=20), dict(type='field', field='op_yoy', op='<', value=-30)])),
    '저PER 가치 + 이평 위': dict(filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='per', op='between', value=[0, 12]),
                                     dict(field='ma_gap:40', op='>', value=0)], rank=dict(field='per', desc=False)),
    '할로윈 (11~4월만 주식)': dict(filters=[dict(field='marcap', op='>=', value='LIQ')], rank=dict(field='marcap', desc=True),
                                exposure=dict(months=[11, 12, 1, 2, 3, 4])),
    '예시: PER 10~30 × RS 80+ (지수 5주선 아래면 비중 축소)': dict(
        filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='per', op='between', value=[10, 30]),
                 dict(field='rs', op='>=', value=80)],
        rank=dict(field='rs', desc=True),
        exposure=dict(index='IDX', ma=5, below=0.3)),
    '차니식: 반만 사고 불타기 + 래칫': dict(filters=[dict(field='marcap', op='>=', value='LIQ'), dict(field='rs', op='>=', value=80)],
                                    rank=dict(field='rs', desc=True), max_w=0.15,
                                    entry=dict(init=0.5, pyramid=[[20, 0.25], [40, 0.25]]),
                                    exit=dict(stop=15, trail=[[0, 25], [50, 20], [100, 15]], cooldown=4,
                                              signals=[dict(type='doji_vol', vol_x=2), dict(type='macd_neg')])),
}
_LIQ = {'US': 3e8, 'KR': 1e11}      # 2026-11-27 모수 통일(옛 미국 $10억)
_CIX = {'KR': ['KOSPI', 'KOSDAQ'], 'US': ['SPX', 'NDX']}          # 현금 확대 신호용 지수(소속 시장 MKT 는 종목별이라 못 씀)
_RE = {'ma': '이평 위로 마감하면', 'confirm': '이평 위 k번 연속 마감하면', 'rising': '이평 위 + 이평이 오르기 시작하면',
       'band': '이평 × (1+x%) 위로 마감하면', 'new_high': '지수가 다시 신고가를 내면', 'm_ma': '지수가 m선 위로 마감하면'}


APP_KR_MIN = '2013-01-01'


def _in_app() -> bool:
    try:
        from streamlit import runtime
        return bool(runtime.exists())
    except Exception:
        return False


def fin_start(P, m: str = 'KR') -> str:
    """한국 재무 조건을 처음 쓸 수 있는 주 — 시총 1,000억+ 종목 절반 이상에 매출 YoY 가 있는 첫 주(12-20).
    전에는 '2017-06-01' 고정이었다(재무가 2016~ 뿐이던 때). 통합 원장(2008~, 원문 파싱 진행 중 → 1999~)으로 앞당겨진다."""
    if m != 'KR':
        return KR_FIN_START
    try:
        ry, mc = P.base('rev_yoy'), P.base('marcap')
        liq = mc >= 1e11
        share = (ry.notna() & liq).sum(axis=1) / liq.sum(axis=1).replace(0, np.nan)
        ok = share[share >= 0.5]
        return str(ok.index[0].date()) if len(ok) else KR_FIN_START
    except Exception:
        return KR_FIN_START


@st.cache_resource(show_spinner=False, ttl=3600 * 24)
@st.cache_resource(show_spinner=False, ttl=3600 * 12)
def _lab(m):
    """연구실 전용 — 전 조합을 잰 **바로 그 주가표**(2026-12-26). 매주 바뀌는 `_panel` 을 쓰면 저장된 성적과 즉석 계산이 어긋난다(한국 40칸 중 39칸이 달랐다).
    한국은 2003년부터 전부 싣고, 하한가에 잠겨 못 파는 주는 일봉 체결표로 계산한다. 만드는 곳 = research 브랜치 op_turn/lab_panel.py."""
    import shutil
    import tempfile

    def src(name):
        if os.path.exists(f'results/{name}'):
            return f'results/{name}'
        t = tempfile.TemporaryFile(dir='.')
        with urllib.request.urlopen(REL.format(m='x').replace('quant_panel_x.parquet', name), timeout=60) as r:
            shutil.copyfileobj(r, t, 1 << 20)
        t.seek(0)
        return t
    _ver = '2026-12-29 QoQ 신호'                 # 표를 새로 만들면 바꾼다
    k = {'KR': 'KR_TR'}.get(m, m)                       # 한국 = 배당 포함(2026-12-27). 미국 표는 원래 배당 포함
    P = Q.Panel.from_parquet(src(f'lab_panel_{k}.parquet'))
    P.tr = True
    P.univ_floor = {'KR': 5e10, 'US': 2e8}[m]
    P.sym_market = getattr(P, 'sym_market', None)
    if m == 'US':                                       # 미국은 과거 소속 기록이 없어 지금 상장된 거래소로 나눈다(2026-12-29)
        x = pd.read_csv('data/us_exchange.csv', keep_default_na=False)
        P.sym_market = pd.DataFrame({'sym': x['sym'], 'date': P.dates[0], 'market': x['exchange']})
    P.attach_flags(f'data/research/qoq_{m}.parquet')    # 흑자 전환·이익 가속의 QoQ 판. 만드는 곳 = research 브랜치 op_turn/qoq.py
    P.whole = True                                      # 전 기간이 실려 있다 — 화면에서도 시작을 옮기지 않는다
    if m == 'KR':
        P.attach_fills(src('lab_fills_KR_TR.parquet'))
    gc.collect()
    try:
        import pyarrow as pa
        pa.default_memory_pool().release_unused()
    except Exception:
        pass
    return P


@st.cache_resource(show_spinner=False, ttl=3600 * 12)
def _panel(m):
    _ver = '2026-12-20 KR 2000~ 통합 원장'      # 패널을 새로 빌드하면 이 글자를 바꾼다 — 함수 코드가 바뀌어야 배포 앱의 12시간 캐시가 버려진다
    _lab.clear()                                        # 연구실 주가표와 함께 들고 있지 않는다(메모리)
    if 'ui_steps' in sys.modules:
        sys.modules['ui_steps']._HELD['m'] = None
    loc = f'results/quant_panel_{m}.parquet'
    # 2026-12-20 — 한국 패널이 2000~ 로 늘어(245만 행) 배포 앱에서는 읽을 때 2013~ 만 싣는다(상주 531→~350MB · 읽기 정점 1.5→~1GB).
    #   2015 이후에 시작하는 백테스트는 지표 예열이 몇 년이라 결과가 같다. 연구(CI·전수 탐색)는 런타임 밖이라 전 구간을 쓴다.
    lo = APP_KR_MIN if (m == 'KR' and _in_app()) else None
    if os.path.exists(loc):
        P = Q.Panel.from_parquet(loc, lo)
    else:                                               # 내려받은 파일도 메모리에 쥐지 않고 디스크에 두고 열 하나씩 읽는다(2026-12-26)
        import shutil
        import tempfile
        t = tempfile.TemporaryFile(dir='.')             # 닫지 않는다 — 열은 쓸 때 이 파일에서 연다. 주가표를 버리면 파일도 같이 사라진다. dir='.' = 메모리 디스크(/tmp)를 피한다
        with urllib.request.urlopen(REL.format(m=m), timeout=60) as r:
            shutil.copyfileobj(r, t, 1 << 20)
        t.seek(0)
        P = Q.Panel.from_parquet(t, lo)
    P.univ_floor = {'KR': 5e10, 'US': 2e8}.get(m)       # 패널 빌더 하한과 같아야 함(research/quant_panel.py)
    P.sym_market = getattr(P, 'sym_market', None)
    gc.collect()
    try:                                                # 읽기에 쓴 빈 메모리를 OS 에 돌려줌 — Arrow 풀(mimalloc)이 약 300MB 를 쥐고 있었다
        import pyarrow as pa
        pa.default_memory_pool().release_unused()
    except Exception:
        pass
    try:                                                # 리눅스 malloc 빈 칸 반환
        import ctypes
        ctypes.CDLL('libc.so.6').malloc_trim(0)
    except Exception:
        pass
    return P


@st.cache_data(ttl=3600 * 12, show_spinner=False)
def _index(name):
    if name in ('KOSPITR', 'KOSDAQTR'):                 # 배당 포함 — 주봉으로 만들어 둔 것(research 브랜치 kr_dividend/build.py)
        return pd.read_parquet('data/research/kr_tr.parquet')[name].dropna().rename_axis(None)
    s = pd.read_parquet('data/research/macro_long_px.parquet')[name].dropna()
    s.index = pd.to_datetime(s.index)
    return s.resample('W-MON', label='left', closed='left').last()


@st.cache_data(ttl=3600 * 12, show_spinner=False)
def _index_daily(name):
    """지수 일봉 종가 — exposure.daily=True 일 때(요구: '지수 5일선 이탈여부'). 리샘플 없이 그대로."""
    s = pd.read_parquet('data/research/macro_long_px.parquet')[name].dropna()
    s.index = pd.to_datetime(s.index)
    return s


@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def _run(m, spec_json):
    return run_raw(m, json.loads(spec_json))


def run_raw(m, spec, P=None, shock=0.0, seed=0):
    """캐시 없는 실행 — 🤖 자동 탐색(quant_search)이 수백 번 부른다(결과를 캐시에 피클하지 않게). P 를 주면 그 패널로.

    shock: 생존편향 검사용 상장폐지 충격(주당 확률). 0 이면 평소와 완전히 같다.
      ⚠️ 이 인자 없이 `Q.run(P, spec)` 을 직접 불러 충격만 재면 **지수 노출·벤치마크가 빠져**
      비교가 깨진다(12-07 실측: 같은 전략이 18.0% → 10.5% 로 보였다). 반드시 이 함수로 잰다.
    """
    spec = json.loads(json.dumps(spec))      # 아래에서 spec['exposure'] 등을 고친다 — 호출자 dict 를 건드리지 않게(공유 dict 로 연속 실행하면 결과가 바뀌었다)
    P = P if P is not None else _panel(m)
    pre = ''
    # 2026-11-05 — 한국 분기 재무(흑자전환·이익 증가율·PER) 첫해에는 전년 비교가 없어 신호가 없다(2026-11-16 백필로 2016~ → 2017-06~).
    #   그 전 구간을 넣으면 몇 년치 현금 대기가 연 수익률을 깎는다(실전 규칙 2015~ 20.3% = 실제론 2018-08 첫 매매).
    _fin = {'op_turn', 'op_yoy', 'rev_yoy', 'per', 'pbr', 'psr', 'roe', 'opm', 'debt', 'rev_qoq', 'gpm'}
    if m == 'KR' and any(f.get('field', '').split(':')[0] in _fin for f in spec.get('filters', [])) \
            and pd.Timestamp(spec.get('start') or '2000-01-01') < pd.Timestamp(fin_start(P, m)):
        spec['start'] = fin_start(P, m)
        pre = (f'ℹ️ 웹 화면은 한국 {APP_KR_MIN[:4]}년 이후만 계산합니다(메모리) — 시작을 {spec["start"][:7]}로 옮겼습니다. '
               '2000년~ 전 구간 결과는 🔭 전수 탐색에 있습니다. ' if _in_app() and spec['start'] <= APP_KR_MIN[:7] + '-31'
               else f'ℹ️ 한국 재무 조건은 {spec["start"][:7]}부터 계산할 수 있어 시작을 그때로 옮겼습니다(그 전엔 신호 0건). ')
    ex = spec.get('exposure') or {}
    ixn = ex.get('index') or ''
    bm = spec.pop('bench', None) or _BM[m]              # 코스닥만 고른 전략은 코스닥과 견준다
    if getattr(P, 'tr', False) and bm in ('KOSPI', 'KOSDAQ'):
        bm += 'TR'                                      # 배당을 넣은 주가표는 배당을 넣은 지수와
    _cs = spec.get('cash') or {}
    _cpx = None
    if _cs.get('index'):
        try:
            _cpx = (_index_daily if _cs.get('unit') == 'd' else _index)(_cs['index'])
        except Exception:
            _cpx = None
    note = ''
    if ixn == 'MKT':
        blk = None
        try:
            if getattr(P, 'sym_market', None) is not None:
                blk = Q.market_block(P, P.sym_market, {'KOSPI': _index('KOSPI'), 'KOSDAQ': _index('KOSDAQ')}, int(ex.get('ma') or 5))
        except Exception as e:
            note = f'{type(e).__name__}'
        if blk is None:      # 패널에 소속 시장이 없거나 코스닥 지수가 없음 → 코스피 하나로(화면에 밝힌다)
            spec['exposure']['index'] = 'KOSPI'
            r = Q.run(P, spec, cash_px=_cpx, index_px=_index('KOSPI'), bench_px=_index(bm), shock=shock, seed=seed)
            r['note'] = pre + '⚠️ 소속 시장 자료가 아직 없어 코스닥 종목도 코스피 5주선으로 계산했습니다' + (f' ({note})' if note else '') + \
                        ' — 실전 규칙(소속 시장별)과 다릅니다.'
            return r
        spec['exposure']['index'] = ''
        r = Q.run(P, spec, cash_px=_cpx, bench_px=_index(bm), entry_block=blk, shock=shock, seed=seed)
        r['note'] = pre
        return r
    ixd = _index_daily(ixn) if ixn and ex.get('daily') else None
    r = Q.run(P, spec, cash_px=_cpx, index_px=_index(ixn) if ixn else None, bench_px=_index(bm),
              index_px_daily=ixd, shock=shock, seed=seed)
    r['note'] = pre
    return r


def _fill(spec, m):
    s = json.loads(json.dumps(spec))
    if (s.get('exposure') or {}).get('index') == 'IDX':
        s['exposure']['index'] = _IDX[m][0]
    if (s.get('cash') or {}).get('index') == 'IDX':
        s['cash']['index'] = _CIX[m][0]
    for f in s.get('filters', []):
        if f.get('value') == 'LIQ':
            f['value'] = _LIQ[m]
        elif isinstance(f.get('value'), str) and f['value'] in _MKT_VAL:
            f['value'] = _MKT_VAL[f['value']][m]
    return s


# 시장마다 **그 시장이 고른 값**을 쓰는 자리표. 한 값을 두 시장에 쓰면 안 되는 경우다.
#   PSR_WF (2026-12-07): 매년 다시 고르기에서 KR 은 5년 중 4년을 1.681 로, US 는 4년을 7.245 로
#   골랐다. 팩터는 두 시장에서 같이 통했지만 **수준이 다르다**(한국 중소형 vs 미국 대형).
#   KR 값을 US 에 그대로 쓰면 CAGR 5.43% 로 출발 7.2% 만 못하다(12-07 실측).
_MKT_VAL = {'PSR_WF': {'KR': 1.681, 'US': 7.245}}


_MUL = {'marcap': (1e8, 1e9), 'turnover': (1e8, 1e6)}      # 화면 단위 → 원·달러 (KR 억원 · US $B / $M)


def _mul(base, m):
    return _MUL[base][0 if m == 'KR' else 1] if base in _MUL else 1.0


def _fields_df(filters, m):
    rows = []
    for f in filters:
        k = f['field']; base, _, n = k.partition(':')
        lab = next(o for o, kk in _FKEY.items() if kk.split(':')[0] == base)
        v = f['value']
        txt = v if isinstance(v, str) else None
        v1, v2 = (v if isinstance(v, list) else [v, None]) if txt is None else (None, None)
        d = _mul(base, m)
        v1 = v1 / d if isinstance(v1, (int, float)) else v1
        v2 = v2 / d if isinstance(v2, (int, float)) else v2
        rows.append({'지표': lab, 'n': n or None, '조건': f['op'], '값': v1, '값2': v2, '글자': txt})
    return pd.DataFrame(rows or [{'지표': _FOPT[0], 'n': None, '조건': '>=', '값': 0.0, '값2': None, '글자': None}],
                        columns=['지표', 'n', '조건', '값', '값2', '글자'])


def _ok(v):
    return v is not None and not (isinstance(v, float) and np.isnan(v)) and str(v) != ''


def _fields_from(df, m):
    out = []
    for r in df.dropna(subset=['지표']).to_dict('records'):
        k = _FKEY[r['지표']]; base = k.split(':')[0]
        if ':' in k:
            dflt = '10-40' if base == 'ma_x' else '20'
            n = str(r.get('n') or dflt).strip().replace('.0', '')
            k = f"{base}:{n}"
        op = r.get('조건') or '>='
        if op == 'contains':
            if _ok(r.get('글자')):
                out.append(dict(field=k, op=op, value=str(r['글자'])))
            continue
        v1, v2 = r.get('값'), r.get('값2')
        if not _ok(v1):
            continue
        mul = _mul(base, m)
        if op == 'between' and _ok(v2):
            out.append(dict(field=k, op=op, value=[float(v1) * mul, float(v2) * mul]))
        else:
            out.append(dict(field=k, op=op if op != 'between' else '>=', value=float(v1) * mul))
    return out


def _nl_box(m):
    """🤖 말로 쓰기 — Gemini 가 명세를 만들고 quant_nl.validate 가 다시 검사. 세션당 15회."""
    import quant_nl as N
    with st.container(border=True):
        st.markdown("**🤖 전략을 말로 쓰기** — 쓰면 아래 설정 표가 채워집니다. 엔진이 못 하는 조건은 빼고 따로 알려 드립니다.")
        txt = st.text_area('전략', key='qb_nl_txt', height=90, label_visibility='collapsed',
                           placeholder='예) 시총 3천억 이상이고 RS 80 이상인데, 흑자전환했거나 PER 15 이하인 종목을 RS 순으로 15개. '
                                       '처음엔 절반만 사고 +20% 오르면 나머지 매수. 손절 −12%, 50% 오르면 고점 대비 −20%로 손절선 올림. '
                                       '20일선 깨지거나 MACD 약세 전환하면 매도. 코스피가 200일선 아래면 주식 30%만.')
        c1, c2 = st.columns([1, 3])
        used = st.session_state.get('qb_nl_n', 0)
        if c1.button('🤖 명세 만들기', type='primary', disabled=not txt.strip() or used >= 15, key='qb_nl_go'):
            key = ''
            try:
                key = st.secrets.get('GEMINI_KEY', '')
            except Exception:
                pass
            key = key or os.environ.get('GEMINI_KEY', '')
            if not key:
                st.error('AI 키(GEMINI_KEY)가 설정돼 있지 않습니다.')
            else:
                with st.spinner('AI 가 명세로 바꾸는 중…'):
                    try:
                        spec, notes, dropped, _raw = N.to_spec(txt, m, key)
                        st.session_state['qb_nl'] = dict(spec=spec, notes=notes, dropped=dropped, text=txt, m=m)
                        st.session_state['qb_nl_n'] = used + 1
                    except Exception as e:
                        st.error(f'변환 실패: {type(e).__name__}: {str(e)[:200]}')
        c2.caption(f'이번 접속에서 {used}/15회 사용 · AI 는 설정만 만들고, 실행은 아래 같은 엔진이 합니다. 생성된 설정은 반드시 직접 확인해 주십시오.')
        nl = st.session_state.get('qb_nl')
        if nl and nl.get('m') == m:
            if nl['dropped']:
                st.warning('**빼고 실행합니다 (데이터·기능 없음):** ' + ' · '.join(map(str, nl['dropped'])))
            if nl['notes']:
                st.caption('ℹ️ ' + ' · '.join(map(str, nl['notes'])))
            if st.button('✖ 말로 만든 설정 지우기', key='qb_nl_clear'):
                st.session_state.pop('qb_nl', None); st.rerun()
            return nl['spec']
    return None


_DESC = {
    '🌱 빈 전략 — 처음부터 직접 조합': '아무 규칙 없는 출발점 — 시총 하한만 걸려 있습니다. 아래 📐 종목 필터에서 지표를 고르고, 순위 기준·리밸런싱·비중·손절을 정해 '
        '직접 전략을 만드세요. 다 만든 전략은 맨 아래 🧾 명세를 복사해 두면 고급 → 명세 붙여넣기로 되살립니다.',
    '🟢 지금 실전 규칙 (v1.9 · 교집합 10종목)': 'RS 80↑ × 영업 흑자전환 × 5주선 위, RS 순 최대 10종목 · 첫 매수 50%, +10%·+20%에 25%씩 불타기 · 고점 −20% 손절 · RS 70 아래로 떨어지면 매도(주도주 탈락) · 소속 시장 5주선 아래면 신규 중지 — 토스 실전 시범 v1.9 와 같은 규칙',
    '실전 규칙 + 지수 10주선 이탈 시 현금 50% (2번 연속 회복 시 복귀)': '실전 규칙 그대로 + 지수(코스피/S&P500) 주봉이 10주선 아래로 마감하면 보유를 절반으로 덜고, '
        '10주선 위로 2주 연속 마감하면 원래 비중으로 — ⚠️ 사전 등록 검증에서 한국 불합격(낙폭 개선보다 수익 손실이 큼)',
    '실전 규칙 + 지수 신고가 13주 정체 시 현금 50% (신고가 재돌파 시 복귀)': '실전 규칙 그대로 + 지수가 52주 신고가를 낸 뒤 13주 동안 새 신고가가 없으면 보유를 절반으로, '
        '다시 신고가를 내면 원래 비중으로 — ⚠️ 사전 등록 검증에서 한국 불합격',
    'RS 상위 회전 (모멘텀)': '최근 많이 오른(RS 높은) 종목을 정기적으로 갈아탐',
    '주도주: RS≥80 × 흑자전환': 'RS 80↑ × 흑자전환, 20주선 이탈·이익 급감 때 매도',
    '저PER 가치 + 이평 위': 'PER 0~12 중 40주선 위 종목, PER 낮은 순',
    '할로윈 (11~4월만 주식)': '대형주를 11~4월에만 보유',
    '예시: PER 10~30 × RS 80+ (지수 5주선 아래면 비중 축소)': 'PER 10~30 이고 RS 80 이상인 종목을 RS 순으로 — '
        '지수(코스피/S&P500)가 5주선 아래면 평소 비중의 30%만. "원하는 지표 몇 개 고르고 범위 정하기"의 예시',
    '차니식: 반만 사고 불타기 + 래칫': 'RS 80↑ · 절반 매수 후 +20·40% 불타기 · 오를수록 손절선 상향',
}
_STOPS = {0: '끔', 10: '−10%', 15: '−15%', 20: '−20%', 25: '−25%', 30: '−30%'}


_W = {'equal': '동일 비중', 'rank': '순위 가중', 'mcap': '시총 가중', 'inv_vol': '변동성 역가중'}


def _easy(m):
    """쉬운 모드 — 출발점(빈 전략 또는 예시) + 뼈대 7개(시작·종목 수·순위·리밸런싱·비중·손절·지수). 2026-11-08 빈 전략이 기본."""
    c0 = st.columns([3, 2])
    pname = c0[0].selectbox('출발점 — 빈 전략에서 직접 만들거나 예시를 불러와 고치기', [k for k in PRESETS if '실전 규칙' not in k], key='qb_easy_p')
    base = Q.merged(_fill(PRESETS[pname], m))
    # 순위 기준 — '후보가 많을 때 무엇부터 사나'. 엔진 지표 전부(0/1·업종 제외)
    rk_keys = [k for k in Q.FIELDS if k.split(':')[0] not in ('op_turn', 'acc', 'nh', 'sector', 'month')]
    cur_rk = base['rank']['field']
    cur_b = cur_rk.split(':')[0]
    rk_k = next((k for k in rk_keys if k.split(':')[0] == cur_b), rk_keys[0])
    r1, r2, r3 = c0[1].columns([2, .7, 1.6])
    rkf = r1.selectbox('순위 기준 (무엇부터 살까)', rk_keys, index=rk_keys.index(rk_k), key=f'qb_easy_rk|{pname}',
                       format_func=lambda k: Q.FIELDS[k][0])
    rkn = None
    if ':' in rkf:
        rkn = r2.text_input('n', cur_rk.split(':')[1] if ':' in cur_rk and cur_b == rkf.split(':')[0] else str(_NUM_N.get(rkf.split(':')[0], 13)),
                            key=f'qb_easy_rkn|{pname}')
    _dsc0 = '높은 순' if base['rank'].get('desc', True) else '낮은 순'
    desc = (r3.segmented_control('방향', ['높은 순', '낮은 순'], default=_dsc0, key=f'qb_easy_rkd|{pname}') or _dsc0) == '높은 순'
    base['rank'] = dict(field=(f"{rkf.split(':')[0]}:{(rkn or '').strip() or _NUM_N.get(rkf.split(':')[0], 13)}" if ':' in rkf else rkf), desc=bool(desc))
    c = st.columns([1, 1, 1, 1.3, 1, 1.2])
    rb = c[2].number_input('리밸런싱 (주마다)', 1, 52, int(base.get('rebalance') or 4), 1, key=f'qb_easy_rb|{pname}',
                           help='몇 주마다 순위를 다시 매겨 갈아탈지 — 1 = 매주')
    wopts = list(_W)
    wt = c[3].selectbox('비중', wopts, index=wopts.index(base.get('weight', 'equal')) if base.get('weight', 'equal') in wopts else 0,
                        format_func=_W.get, key=f'qb_easy_w|{pname}')
    base['rebalance'], base['weight'] = int(rb), wt
    # 2026-11-08 차니 "목록으로 하드코딩하지 말고 숫자를 치게" — 숫자 선택은 전부 직접 입력(number_input)
    y_max = pd.Timestamp.today().year
    y0 = min(max(2014, pd.Timestamp(base['start']).year), y_max)
    yr = c[0].number_input('시작 연도', 2014, y_max, int(y0), 1, key=f'qb_easy_y|{pname}', help='2014~ (한국 재무 조건은 2017-06부터 자동)')
    npos = c[1].number_input('종목 수', 1, 100, int(base['max_pos']), 1, key=f'qb_easy_n|{pname}')
    tr = base['exit'].get('trail') or []
    cur = int(tr[0][1]) if len(tr) == 1 and float(tr[0][0]) == 0 else (int(base['exit'].get('stop') or 0) if not tr else None)
    stp = c[4].number_input('손절 (고점 대비 −%)', 0, 90, cur, 1, key=f'qb_easy_s|{pname}', placeholder='전략 기본',
                            help='보유 중 최고가에서 이만큼 빠지면 판다(손절선은 올라가기만) · 0 = 끔 · 비우면 전략 기본(단계별 래칫)')
    stp = 'preset' if stp is None else int(stp)
    ix_on = c[5].toggle('지수 약하면 현금', value=bool(base['exposure'].get('index')), key=f'qb_easy_i|{pname}',
                        help=f"{_IDXN[_IDX[m][0]]}이(가) 이평선 아래면 주식을 사지 않음(한국 5주선 · 미국 40주선≈200일선)")
    st.caption('ℹ️ ' + _DESC.get(pname, ''))
    base['start'] = f'{yr}-01-01'
    base['max_pos'] = int(npos)
    base['max_w'] = max(float(base['max_w']), round(1 / npos, 4))
    if stp != 'preset':
        base['exit'].update(stop=0, trail=[[0, stp]] if stp else [])
    if ix_on:
        base['exposure'].update(index=base['exposure'].get('index') or _IDX[m][0],
                                ma=int(base['exposure'].get('ma') or (5 if m == 'KR' else 40)), below=0.0)
    else:
        base['exposure'].update(index='')
    return pname, base


_BIN = {'op_turn', 'acc', 'nh'}          # 0/1 지표
# 2026-11-08 차니 — 지표 고르기를 관점별로(밸류에이션·펀더멘털·시장). 엔진에 새 지표가 생기면 '시장'에 자동으로 붙는다.
_GROUPS = {
    '💰 밸류에이션': ['per', 'pbr', 'psr', 'marcap', 'close'],
    '🏭 펀더멘털': ['rev_yoy', 'rev_qoq', 'op_yoy', 'op_turn', 'acc', 'oi_g', 'ni_yoy', 'opm', 'gpm', 'roe', 'debt'],
    '📈 시장 (가격·수급·업종)': ['rs', 'rs_chg', 'rs_vec', 'ret', 'ma_gap', 'ma_x', 'dist_hi', 'nh', 'rsi', 'macd_hist', 'vol_x',
                         'turnover', 'vol', 'sector'],
}
_MONTH = 'month'                          # 필터가 아니라 '투자할 달'(exposure.months)로 다룬다
_NUM_N = {'ret': 13, 'rs_chg': 4, 'rs_vec': 4, 'ma_gap': 5, 'dist_hi': 52, 'nh': 52, 'vol_x': 20, 'rsi': 14, 'turnover': 4, 'vol': 26, 'ma_x': '10-40'}


def _unit(base, m):
    if base == 'marcap':
        return '억원' if m == 'KR' else '$B'
    if base == 'turnover':
        return '억원' if m == 'KR' else '$M'
    u = Q.FIELDS[next(k for k in Q.FIELDS if k.split(':')[0] == base)][1]
    return u


@st.cache_data(ttl=3600 * 12, show_spinner=False)
def _avail(m):
    """2026-11-22 0값 버그 원인 — 화면에 있는 지표인데 그 시장 패널에 값이 없는 것(전부 빈값 → 조건 전부 거짓 → 매매 0건).
    실측(11-22 오전): 미국 PBR·ROE·부채비율·이익 개선폭·업종 0% · 한국 이익 개선폭·매출총이익률·매출 QoQ 0%, 한국 PBR·ROE·부채비율은 2021-04~.
    11-22 오후 채운 것: 미국 업종(SEC SIC)·미국 이익 개선폭·한국 이익 개선폭·한국 매출 QoQ.
    남은 빈 열: 미국 PBR·ROE·부채비율(leaders_build 가 SEC 재무상태표를 받기 시작했다 — 적재 1회 후 채워짐) ·
                한국 매출총이익률(DART 매출총이익 미수집) · 한국 PBR·ROE·부채비율 2021-04 이전(DART 재무상태표 소급 필요).
    이 함수는 **패널을 직접 재어** 돌려주므로 위 문구가 낡아도 화면 표시는 실제 값을 따른다.
    반환 {기본 필드: (값 있는 비율 %, 첫 값 'YYYY-MM' 또는 None)} — 체크박스에 '데이터 없음'·'YYYY-MM~' 표시."""
    P = _panel(m)
    live = np.isfinite(P.base('close').values)
    n = max(int(live.sum()), 1)
    out = {}
    for b in Q._BASE:
        if b in ('open', 'high', 'low', 'close', 'volume', 'marcap'):
            continue
        h = np.isfinite(P.base(b).values) & live
        fw = np.where(h.any(1))[0]
        out[b] = (float(h.sum() / n * 100), P.dates[fw[0]].strftime('%Y-%m') if len(fw) else None)
    out['_start'] = P.dates[0].strftime('%Y-%m')
    return out


def _filter_bar(m, base, pname):
    """📐 상단 필터 바 (2026-11-08 차니 "PER·PBR·RS 강도 등 쓸 수 있는 지표를 전부 취사선택") —
    엔진이 아는 지표(quant_engine.FIELDS) 전부를 골라 범위를 넣는다. 고른 전략의 필터가 처음 값으로 깔린다.
    값을 안 건드린 칸은 전략의 원래 조건(>·== 등)을 그대로 쓴다 — 프리셋 결과가 바뀌지 않게."""
    keys = list(Q.FIELDS)
    bk = {k.split(':')[0]: k for k in keys}
    orig = {}
    for f in base.get('filters') or []:
        orig.setdefault(f['field'].split(':')[0], f)
    K = f"qb_fb|{pname}|{m}"
    with st.container(border=True):
        st.markdown("**📐 종목 필터** — 사용할 지표를 선택하고 범위를 입력합니다. 빈 칸은 제한 없음")
        grp = {g: [bk[b] for b in bs if b in bk] for g, bs in _GROUPS.items()}
        _seen = {k for v in grp.values() for k in v} | {bk.get(_MONTH)}
        grp['📈 시장 (가격·수급·업종)'] += [k for k in keys if k not in _seen]
        ck = lambda k: f"{K}|ck|{k.split(':')[0]}"
        for k in keys:                                          # 처음 한 번: 전략 필터를 체크해 둔다
            if ck(k) not in st.session_state:
                st.session_state[ck(k)] = k.split(':')[0] in orig
        try:
            av = _avail(m)
        except Exception:
            av = {}

        def _cov_tag(k):
            a = av.get(k.split(':')[0])
            if not a:
                return ''
            if a[0] == 0:
                return ' · 데이터 없음'
            st0 = av.get('_start')
            return f" · {a[1]}~" if a[1] and st0 and a[1][:4] > st0[:4] else ''
        _nm = lambda k: Q.FIELDS[k][0] + (f" ({_unit(k.split(':')[0], m)})" if _unit(k.split(':')[0], m) else '') + _cov_tag(k)
        n_on = sum(1 for v in grp.values() for k in v if st.session_state.get(ck(k)))
        with st.popover(f"➕ 지표 고르기 · {n_on}개 선택", use_container_width=True):
            gc = st.columns(len(grp))
            for col, (g, ks) in zip(gc, grp.items()):
                col.markdown(f"**{g}**")
                for k in ks:
                    _none = _cov_tag(k) == ' · 데이터 없음'
                    col.checkbox(_nm(k), key=ck(k), disabled=_none and not st.session_state.get(ck(k)),
                                 help=Q.FIELDS[k][2] + (' — 이 시장 패널에 값이 없어 조건으로 쓰면 매매가 0건이 됩니다' if _none else ''))
        sel = [k for ks in grp.values() for k in ks if st.session_state.get(ck(k))]
        out, txt, pos = [], [], {}      # pos: 화면 번호 → 실제 조건 번호(범위 빈 칸은 빠지므로)
        cols = st.columns(3)
        for i, k in enumerate(sel, 1):
            b = k.split(':')[0]
            o = orig.get(b)
            d = _mul(b, m)
            lab, _u, hlp = Q.FIELDS[k]
            with cols[(i - 1) % 3].container(border=True):
                st.markdown(f"**{i}. {lab}**" + (f" <span style='color:#7c8290;font-size:12px'>{_u if b not in _MUL else _unit(b, m)}</span>" if _u else ''),
                            unsafe_allow_html=True, help=hlp)
                n = None
                if ':' in k:
                    n0 = o['field'].split(':')[1] if o and ':' in o['field'] else str(_NUM_N.get(b, 20))
                    n = st.text_input('n(주)', n0, key=f'{K}|{b}|n', help="n주 · 이평 정배열은 '단기-장기'")
                fk = f"{b}:{str(n).strip() or _NUM_N.get(b, 20)}" if ':' in k else b
                if b == 'sector':
                    v0 = o['value'] if o and isinstance(o.get('value'), str) else ''
                    v = st.text_input('포함(쉼표 = 또는)', v0, key=f'{K}|{b}|t', placeholder='반도체, 전기')
                    if v.strip():
                        out.append(dict(field=fk, op='contains', value=v.strip())); pos[i] = len(out); txt.append(f"{i}. 업종 ∋ {v.strip()}")
                    continue
                if b in _BIN:
                    v0 = 0 if o and o.get('value') in (0, 0.0) and o.get('op') == '==' else 1
                    v = st.radio('값', [1, 0], index=[1, 0].index(v0), horizontal=True, key=f'{K}|{b}|b',
                                 format_func=lambda z: '예' if z == 1 else '아니오', label_visibility='collapsed')
                    out.append(dict(field=fk, op='==', value=v)); pos[i] = len(out); txt.append(f"{i}. {lab} {'예' if v else '아니오'}")
                    continue
                lo0 = hi0 = None
                if o:
                    ov = o['value']
                    if o['op'] == 'between' and isinstance(ov, list):
                        lo0, hi0 = ov[0] / d, ov[1] / d
                    elif o['op'] in ('>=', '>'):
                        lo0 = ov / d
                    elif o['op'] in ('<=', '<'):
                        hi0 = ov / d
                    elif o['op'] == '==':
                        lo0 = hi0 = ov / d
                c1, c2 = st.columns(2)
                lo0 = None if lo0 is None else float(lo0)
                hi0 = None if hi0 is None else float(hi0)
                lo = c1.number_input('최소', value=lo0, key=f'{K}|{b}|lo', placeholder='제한 없음')
                hi = c2.number_input('최대', value=hi0, key=f'{K}|{b}|hi', placeholder='제한 없음')
                if o and lo == lo0 and hi == hi0 and o['field'] == fk:
                    out.append(o)                                    # 안 건드림 → 전략 원래 조건 그대로
                elif lo is not None and hi is not None:
                    out.append(dict(field=fk, op='between', value=[float(min(lo, hi)) * d, float(max(lo, hi)) * d]))
                elif lo is not None:
                    out.append(dict(field=fk, op='>=', value=float(lo) * d))
                elif hi is not None:
                    out.append(dict(field=fk, op='<=', value=float(hi) * d))
                else:
                    st.caption('범위를 넣어야 적용됩니다')
                    continue
                pos[i] = len(out)
                txt.append(f"{i}. {lab} " + (f"{lo:,.4g}~{hi:,.4g}" if lo is not None and hi is not None else
                                             (f"≥ {lo:,.4g}" if lo is not None else f"≤ {hi:,.4g}")))
        lg0 = base.get('logic') or ''
        modes = ['모두 만족 (AND)', '하나라도 (OR)', '결합식 직접']
        g1, g2 = st.columns([2, 3])
        mode = g1.segmented_control('결합', modes, default=modes[2 if lg0 else 0], key=f'{K}|mode', label_visibility='collapsed') or modes[2 if lg0 else 0]
        logic = ''
        if mode == modes[1] and len(out) > 1:
            logic = ' OR '.join(str(i) for i in range(1, len(out) + 1))
        elif mode == modes[2]:
            raw = g2.text_input('결합식 (위 칸 번호)', lg0, key=f'{K}|lg', placeholder='1 AND (2 OR 3) · NOT 4', label_visibility='collapsed')
            import re as _re
            bad = [int(z) for z in _re.findall(r'\d+', raw) if int(z) not in pos]
            logic = _re.sub(r'\d+', lambda mm: str(pos.get(int(mm.group()), mm.group())), raw)
            try:
                if bad:
                    raise ValueError(f'{bad}번 칸은 범위가 비었거나 없습니다')
                Q.parse_logic(logic, len(out))
            except Exception as e:
                st.error(f'결합식 오류 → 모두 AND 로 실행: {e}')
                logic = ''
        st.caption('적용: ' + (f"{logic} · " if logic else ('모두 AND · ' if len(out) > 1 else '')) + (' · '.join(txt) if txt else '필터 없음(전 종목)') +
                   (' · ⚠️ 범위가 빈 지표는 번호에서 빠집니다' if len(out) < len(sel) else ''))
        # 📅 투자할 달 — '달(월)'은 종목 조건이 아니라 '언제 주식을 들고 있나'(할로윈 등). 고른 달에만 보유, 나머지 달은 현금.
        ex0 = base.get('exposure') or {}
        mo0 = ex0.get('months') or list(range(1, 13))
        mf = orig.get(_MONTH)                                       # 말로 쓰기 등에서 온 달 필터 → 달 선택으로 옮김
        if mf and mf.get('op') == 'between' and isinstance(mf.get('value'), list):
            a_, b_ = int(mf['value'][0]), int(mf['value'][1])
            mo0 = [x for x in range(1, 13) if (a_ <= x <= b_ if a_ <= b_ else (x >= a_ or x <= b_))]
        mos = st.pills('📅 투자할 달 — 고른 달에만 주식 보유, 나머지는 현금', list(range(1, 13)), selection_mode='multi', default=mo0,
                       format_func=lambda x: f'{x}월', key=f'{K}|months')
        mos = sorted(mos) or list(range(1, 13))
        if len(mos) < 12:
            st.caption('📅 ' + ' · '.join(f'{x}월' for x in mos) + '에만 보유 (' + ', '.join(f'{x}월' for x in range(1, 13) if x not in mos) + ' 현금)')
    base = json.loads(json.dumps(base))
    base['filters'], base['logic'] = out, logic
    base.setdefault('exposure', {})['months'] = mos
    return base


def _cash_box(m, base, pname):
    """🏦 지수 신호 현금 확대 (2026-11-08 차니) — ① 지수 n일·n주선 이탈 ② 지수 신고가 뒤 n일·n주 정체. 재진입을 따로 고른다."""
    cs0 = base.get('cash') or {}
    K = f"qb_cash|{pname}|{m}"
    with st.container(border=True):
        on = st.toggle('🏦 지수 신호로 현금 비중 확대', value=bool(cs0.get('index')), key=f'{K}|on',
                       help='지수가 약해지면 보유 종목을 같은 비율로 덜어 현금을 늘리고, 재진입 조건이 맞으면 원래 비중으로 되돌립니다. '
                            '(실전 규칙의 "지수 5주선 아래면 신규 중지"와는 별개 — 이건 이미 산 것까지 덜어냄)')
        if not on:
            base = json.loads(json.dumps(base)); base.pop('cash', None)
            return base
        c = st.columns([1.2, 1, 0.8, 0.8, 1])
        rule = c[0].radio('이탈 신호', ['ma', 'stall'], index=1 if cs0.get('rule') == 'stall' else 0, horizontal=True, key=f'{K}|rule',
                          format_func=lambda v: '이평선 이탈' if v == 'ma' else '신고가 정체')
        ixs = _CIX[m]
        ix = c[1].selectbox('지수', ixs, index=ixs.index(cs0['index']) if cs0.get('index') in ixs else 0, key=f'{K}|ix', format_func=_IDXN.get)
        unit = c[2].radio('단위', ['w', 'd'], index=1 if cs0.get('unit') == 'd' else 0, horizontal=True, key=f'{K}|u',
                          format_func=lambda v: '주' if v == 'w' else '일')
        u = '주' if unit == 'w' else '일'
        n = c[3].number_input(f"n({u})", 1, 500, int(cs0.get('n') or (10 if unit == 'w' else 50)), 1, key=f'{K}|n',
                              help='이평선 이탈: n선 · 신고가 정체: 신고가 뒤 n봉 동안 새 신고가 없음')
        lv = c[4].number_input('그때 주식 비중(평소 대비 %)', 0, 100, int(round(float(cs0.get('level', 0.5)) * 100)), 5, key=f'{K}|lv',
                               help='0 = 전부 현금, 50 = 보유를 절반으로')
        cs = dict(index=ix, rule=rule, unit=unit, n=int(n), level=lv / 100)
        r = st.columns([1.6, 1, 1])
        if rule == 'ma':
            opts = ['ma', 'confirm', 'rising', 'band']
            re_ = r[0].selectbox('재진입', opts, index=opts.index(cs0.get('reentry')) if cs0.get('reentry') in opts else 0, key=f'{K}|re',
                                 format_func=lambda v: _RE[v].replace('이평', f'{int(n)}{u}선'))
            if re_ == 'confirm':
                cs['k'] = int(r[1].number_input('k(번 연속)', 1, 60, int(cs0.get('k') or 2), 1, key=f'{K}|k'))
            if re_ == 'band':
                cs['x'] = float(r[1].number_input('x(%)', 0.0, 30.0, float(cs0.get('x') or 2.0), 0.5, key=f'{K}|x'))
            txt = f"{_IDXN[ix]} {u}봉이 {int(n)}{u}선 아래로 마감 → 주식 {lv}% · " + _RE[re_].replace('이평', f'{int(n)}{u}선').replace('k번', f"{cs.get('k', 2)}번").replace('x%', f"{cs.get('x', 2)}%") + ' 복귀'
        else:
            hi = r[1].number_input(f"신고가 기준({u})", 10, 1000, int(cs0.get('hi') or (52 if unit == 'w' else 252)), 1, key=f'{K}|hi',
                                   help='며칠(몇 주) 최고가를 신고가로 볼지 — 52주 = 252일')
            opts = ['new_high', 'ma']
            re_ = r[0].selectbox('재진입', opts, index=opts.index(cs0.get('reentry')) if cs0.get('reentry') in opts else 0, key=f'{K}|re',
                                 format_func=lambda v: _RE['new_high'] if v == 'new_high' else _RE['m_ma'].replace('m선', f'm{u}선'))
            cs['hi'] = int(hi)
            if re_ == 'ma':
                cs['m'] = int(r[2].number_input(f"m({u})", 2, 500, int(cs0.get('m') or (10 if unit == 'w' else 50)), 1, key=f'{K}|m'))
            cs['reentry'] = re_
            txt = (f"지수({_IDXN[ix]})가 {int(hi)}{u} 신고가를 낸 뒤 {int(n)}{u} 동안 새 신고가 없음 → 주식 {lv}% · "
                   + ('다시 신고가를 내면' if re_ == 'new_high' else f"{cs.get('m')}{u}선 위로 마감하면") + ' 복귀')
        cs['reentry'] = re_
        st.caption('적용: ' + txt + ' · 판정은 그 봉 종가, 체결은 다음 주 시가')
        try:
            V = json.load(open('results/cash_gate_check.json', encoding='utf-8'))['markets'].get(m)
            if V:
                st.caption(f"🔬 사전 등록 검증({_MK[m]}, 실전 규칙 기준 {len(V['rows'])}조합): 합격 {V['n_pass']}개 "
                           f"(기준 = 수익 하락 3%p 이내 + 낙폭 5%p 이상 개선 + 이웃 n 절반 합격) — research/cash_gate_check.py")
        except Exception:
            pass
    base = json.loads(json.dumps(base))
    base['cash'] = cs
    return base


def _seg(e):
    e = e.dropna()
    if len(e) < 20:
        return None, None
    yrs = (e.index[-1] - e.index[0]).days / 365.25
    return (float(e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100 if yrs > 0 else None, float((e / e.cummax() - 1).min()) * 100


def _halves(eq, bm, bmn, tsrc):
    """2026-11-08 — 기간을 반으로 나눠도 이기나(워크포워드 대용). 한쪽 기간에서만 이기면 그 시절 운일 가능성이 크다."""
    mid = eq.index[len(eq) // 2]
    rows = []
    for lab, a_, b_ in (('앞 절반', eq.index[0], mid), ('뒤 절반', mid, eq.index[-1])):
        sc, sm = _seg(eq.loc[a_:b_])
        bc, bm_ = _seg(bm.loc[a_:b_]) if bm is not None else (None, None)
        if sc is None:
            continue
        rows.append({'구간': f"{lab} {a_:%Y-%m}~{b_:%Y-%m}", '전략 연 수익(%)': sc, f'{bmn} 연 수익(%)': bc,
                     '차이(%p)': (sc - bc) if bc is not None else None, '전략 최대 낙폭(%)': sm, f'{bmn} 최대 낙폭(%)': bm_})
    if len(rows) == 2:
        both = all((r['차이(%p)'] or 0) > 0 for r in rows)
        st.markdown(f"**기간 나눠 보기** — {'✅ 두 구간 모두 ' + bmn + ' 보다 높음' if both else '⚠️ 한 구간에서만 이김 — 그 시절 운일 수 있음' if any((r['차이(%p)'] or 0) > 0 for r in rows) else '❌ 두 구간 모두 못 이김'}")
        tsrc(SRC, asof=str(eq.index[-1].date()))
        st.dataframe(pd.DataFrame(rows), filters=False)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=4)
def _diag(m, spec_json):
    """조건 진단 — run_raw 와 같은 시작일 보정(한국 재무 조건은 KR_FIN_START 부터)을 거친 명세로."""
    spec = json.loads(spec_json)
    _fin = {'op_turn', 'op_yoy', 'rev_yoy', 'per', 'pbr', 'psr', 'roe', 'opm', 'debt', 'rev_qoq', 'gpm'}
    if m == 'KR' and any(f.get('field', '').split(':')[0] in _fin for f in spec.get('filters', [])) \
            and pd.Timestamp(spec.get('start') or '2000-01-01') < pd.Timestamp(fin_start(_panel(m), m)):
        spec['start'] = fin_start(_panel(m), m)
    return Q.diagnose(_panel(m), spec)


def _diag_box(m, spec, tsrc, eq_last=None, expanded=False):
    """2026-11-22 — 결과가 0 일 때 어느 단계에서 0 이 되는지: 조건별 · 결합식 · 순위 지표 순으로 '주 평균 충족 종목 수'."""
    with st.expander('🩺 조건 진단 — 단계별 충족 종목 수 (결과가 0 이면 여기서 원인 확인)', expanded=expanded):
        try:
            D, why = _diag(m, json.dumps(spec, sort_keys=True))
        except Exception as e:
            st.caption(f'진단 실패: {type(e).__name__}: {str(e)[:160]}')
            return
        for w in why:
            st.markdown(f'- ⚠️ {w}')
        if not why:
            st.caption('막히는 단계 없음 — 후보가 있는 주에는 순위대로 매수합니다.')
        tsrc(SRC + ' · 충족 = 그 주 조건을 만족한 종목 수(가격 있는 종목 중)', asof=eq_last)
        st.dataframe(D, filters=False)


def _cards(S, R, bmn):
    """상단 카드 6개(2026-11-22 승인): 수익 · 낙폭 · 지수 대비 · 하락장 포착 · −20% 낙폭 횟수 · 신뢰."""
    c = st.columns(6)
    c[0].metric('연 수익률(CAGR)', f"{S['CAGR']:.1f}%", f"{S['CAGR'] - S.get('BM_CAGR', 0):+.1f}%p vs {bmn}")
    c[1].metric('최대 낙폭(MDD)', f"{S['MDD']:.1f}%", f"{S['MDD'] - S.get('BM_MDD', 0):+.1f}%p vs {bmn}")
    c[2].metric('지수 이긴 연도', f"{R.get('이긴연도', 0)}/{R.get('전체연도', 0)}년" if R.get('전체연도') else '-',
                help=f'달력 연도별 수익률이 {bmn} 보다 높았던 해의 수')
    dc = R.get('하락포착')
    c[3].metric('하락장 포착률', f'{dc:.0f}%' if dc is not None else '-',
                f"상승장 {R['상승포착']:.0f}%" if R.get('상승포착') is not None else None, delta_color='off',
                help=f'{bmn} 이 떨어진 주에 전략이 떨어진 비율(평균). 100% 미만 = 지수보다 덜 빠짐. 상승장은 높을수록 좋음')
    c[4].metric('−20% 낙폭', f"{R.get('낙폭20회', 0)}회", f"{bmn} {R.get('지수낙폭20회', 0)}회" if '지수낙폭20회' in R else None,
                delta_color='off', help='고점 대비 −20% 이상 빠진 사건 수(회복 전까지 한 번으로 셈)')
    g = R['신뢰']
    c[5].metric('신뢰 등급', g['등급'], f"진입 {g['진입건수']:,}건", delta_color='off', help=g['설명'])


def _yearly_vs(R, bmn, eq, tsrc):
    Y = R['yearly']
    if not len(Y):
        return
    cols = ['연도', '전략 수익(%)'] + ([c for c in ('지수 수익(%)', '차이(%p)') if c in Y.columns])
    t = Y[cols].rename(columns={'지수 수익(%)': f'{bmn} 수익(%)'}).sort_values('연도', ascending=False).round(2)
    rl = R.get('롤링1년')
    line = f"**연도별 수익** — {bmn} 이긴 해 {R.get('이긴연도', 0)}/{R.get('전체연도', 0)}" if R.get('전체연도') else '**연도별 수익**'
    if rl:
        line += (f" · 아무 때나 1년 보유 시 최악 {rl['최악']:.1f}% · 중앙 {rl['중앙']:.1f}% · 최고 {rl['최고']:.1f}%"
                 f" · 플러스 {rl['플러스비율']:.0f}%" + (f" · {bmn} 상회 {rl['지수상회비율']:.0f}%" if rl.get('지수상회비율') is not None else ''))
    st.markdown(line)
    tsrc(SRC + ' · 연도 수익 = 전년 마지막 주 → 그해 마지막 주 · 단위 %', asof=str(eq.index[-1].date()))
    st.dataframe(t, filters=False)


def _dd_tab(R, eq, bm, bmn, tsrc):
    lv = ' · '.join(f"−{k}%: {R.get(f'낙폭{k}회', 0)}회" + (f" ({bmn} {R[f'지수낙폭{k}회']}회)" if f'지수낙폭{k}회' in R else '')
                    for k in Q.DD_LEVELS)
    st.markdown(f"**낙폭 사건** — {lv} · 최장 수중 {R.get('최장수중주', 0)}주")
    uw = R['underwater']
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=uw.index, y=uw.values, name='전략 낙폭', line=dict(color='#D9363E', width=1.2),
                             fill='tozeroy', fillcolor='rgba(217,54,62,0.10)'))
    if bm is not None and len(bm.dropna()) > 1:
        b = bm.dropna()
        fig.add_trace(go.Scatter(x=b.index, y=(b / b.cummax() - 1) * 100, name=f'{bmn} 낙폭', line=dict(color='#7C8AA5', width=1)))
    fig.update_layout(height=260, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', y=1.12, x=0),
                      yaxis=dict(title='고점 대비 %'))
    st.plotly_chart(fig, use_container_width=True)
    Y = R['yearly']
    if len(Y):
        cols = ['연도', '전략 MDD(%)'] + (['지수 MDD(%)'] if '지수 MDD(%)' in Y.columns else [])
        tsrc(SRC + ' · 그해 안의 최대 낙폭 · 단위 %', asof=str(eq.index[-1].date()))
        st.dataframe(Y[cols].rename(columns={'지수 MDD(%)': f'{bmn} MDD(%)'}).sort_values('연도', ascending=False).round(2), filters=False)
    ev = R['dd_events']
    if len(ev):
        t = ev.sort_values('깊이(%)').head(15).copy()
        for c in ('고점일', '바닥일', '회복일'):
            t[c] = t[c].map(lambda d: d.strftime('%Y-%m-%d') if pd.notna(d) else '미회복')
        tsrc(SRC + ' · −5% 이상 낙폭, 깊은 순 15개 · 기간 단위 주', asof=str(eq.index[-1].date()))
        st.dataframe(t, filters=False)


def _trade_tab(S, R, eq, tsrc):
    c = st.columns(4)
    c[0].metric('샤프', f"{S['Sharpe']:.2f}" if S.get('Sharpe') is not None else '-',
                f"수익÷낙폭 {S['Calmar']:.2f}" if S.get('Calmar') else None, delta_color='off')
    c[1].metric('승률 · 손익비', f"{S.get('승률') or 0:.0f}% · {S.get('손익비') or 0:.2f}", f"매도 {S.get('매도건수', 0):,}건", delta_color='off')
    c[2].metric('평균 보유', f"{R['평균보유주']:.0f}주" if R.get('평균보유주') is not None else '-',
                f"중앙 {R['중앙보유주']:.0f}주" if R.get('중앙보유주') is not None else None, delta_color='off')
    c[3].metric('최대 연속 손실', f"{R.get('최대연속손실', 0)}회")
    if R.get('상위기여') is not None:
        sh = R.get('상위5비중')
        st.markdown('**수익 기여 상위 5종목**' + (f' — 이익 합계의 {sh:.0f}%' if sh is not None else ''))
        tsrc(SRC + ' · 실현 기여 = 매도 금액(자산 대비 %) × 수익률 ÷ (1+수익률), 매도 시점 자산 기준 근사 · 단위 %p',
             asof=str(eq.index[-1].date()))
        st.dataframe(R['상위기여'], filters=False)


MIN_SELL = 30                                       # 이보다 적으면 이겼다·졌다를 말하지 않는다(연구실 결과 지도와 같은 기준)


def _verdict(S, bmn):
    n = S.get('매도건수', 0) or 0
    if n < MIN_SELL:                                # 2026-12-25 — 매도 0건·신뢰 D 인데 ✅ 가 떴다
        return f"**판단 보류** — 매도가 {n}건입니다. {MIN_SELL}건은 되어야 {bmn}와 비교할 수 있습니다"
    dc, dm = S['CAGR'] - S.get('BM_CAGR', 0), S['MDD'] - S.get('BM_MDD', 0)    # MDD 는 음수 — 클수록(0에 가까울수록) 좋음
    if dc >= 0 and dm >= 0:
        v = f"✅ **{bmn}보다 수익도 높고 낙폭도 작았습니다**"
    elif dc >= 0:
        v = f"⚠️ **수익은 {bmn}보다 높지만 낙폭이 더 컸습니다** — 감내 가능한 낙폭인지 확인이 필요합니다"
    elif dm >= 0:
        v = f"🛡️ **수익은 {bmn}보다 낮지만 낙폭은 작았습니다**"
    else:
        v = f"❌ **수익·낙폭 모두 {bmn}보다 나빴습니다**"
    return v


def _advanced(m, base, pname):
    """⚙️ 고급 — 모든 규칙을 표·숫자로 직접 조합(말로 쓰기 · 명세 붙여넣기 포함)."""
    nl_spec = _nl_box(m)
    with st.popover('📋 명세 붙여넣기'):
        raw = st.text_area('JSON (결과 아래 "명세 보기"에서 복사한 것)', key='qb_json_in', height=160)
        if raw.strip():
            try:
                base = Q.merged(json.loads(raw)); st.caption('✅ 붙여 넣은 명세 사용 중')
            except Exception as e:
                st.error(f'JSON 오류: {e}')
    if nl_spec:
        base = Q.merged(nl_spec)
        st.caption('🤖 말로 만든 설정을 쓰는 중 — 위 전략 선택은 무시됩니다')
    K = f"{pname}|{m}|{hash(json.dumps(base, sort_keys=True)) % 10**8}"
    with st.form(f'qb_form_{K}'):
        st.markdown("**① 기간 · 리밸런싱**")
        a1, a2, a3 = st.columns(3)
        start = a1.date_input('시작', pd.Timestamp(base['start']).date(), min_value=pd.Timestamp('2014-06-01').date())
        reb = a2.number_input('리밸런싱 주기(주)', 1, 26, int(base['rebalance']))
        mxp = a3.number_input('최대 보유 종목 수', 1, 100, int(base['max_pos']))
        st.markdown(f"**② 종목 필터** — 행 번호(맨 왼쪽, 1부터)로 아래 결합식을 씁니다 · 시총 {'억원' if m == 'KR' else '$B'} · "
                    f"거래대금 {'억원' if m == 'KR' else '$M'} · n = 주 수(이평 정배열은 '10-40')")
        _fd = _fields_df(base['filters'], m)
        _fd.index = range(1, len(_fd) + 1)
        fdf = st.data_editor(_fd, num_rows='dynamic', hide_index=False, use_container_width=True,
                             column_config={'지표': st.column_config.SelectboxColumn(options=_FOPT, required=True, width='large'),
                                            'n': st.column_config.TextColumn(help='n주선·n주 수익률의 n. 이평 정배열은 "단기-장기"(예 10-40)'),
                                            '조건': st.column_config.SelectboxColumn(options=Q.OPS, required=True),
                                            '값': st.column_config.NumberColumn(), '값2': st.column_config.NumberColumn(help='between 일 때 상한'),
                                            '글자': st.column_config.TextColumn(help='contains(업종 포함) 일 때 — 쉼표로 여러 개 = 또는')})
        lgc = st.text_input('조건 결합식 — 비우면 모두 AND. 예: 1 AND 2 AND (3 OR 4) · NOT 5', value=base.get('logic') or '',
                            placeholder='1 AND 2 AND (3 OR 4)')
        r1, r2, r3 = st.columns(3)
        rk_lab = next(o for o, kk in _FKEY.items() if kk.split(':')[0] == base['rank']['field'].split(':')[0])
        rk = r1.selectbox('③ 순위 매기는 지표', _FOPT, index=_FOPT.index(rk_lab))
        rk_n = r2.text_input('순위 지표의 n(해당 시)', base['rank']['field'].split(':')[1] if ':' in base['rank']['field'] else '13')
        rk_d = r3.radio('방향', ['큰 값 먼저', '작은 값 먼저'], index=0 if base['rank'].get('desc', True) else 1, horizontal=True)

        st.markdown("**④ 비중 (요구 2·3)** — 종목 비중의 합 = 주식 비중, 나머지 = 현금")
        b1, b2, b3 = st.columns(3)
        wt = b1.selectbox('나누는 방식', list(_WT), index=list(_WT).index(base['weight']), format_func=_WT.get)
        mxw = b2.number_input('종목당 최대 비중 X(%) — 넘으면 리밸런싱 때 익절', 1.0, 100.0, float(base['max_w']) * 100, 1.0)
        ini = b3.number_input('첫 매수 = 목표 비중의 몇 %', 10.0, 100.0, float(base['entry']['init']) * 100, 5.0)
        st.caption('불타기: 진입가 대비 +n% 오르면 목표 비중의 x% 를 더 산다(위에서부터 순서대로, 최대 비중 X 까지)')
        pyr = st.data_editor(pd.DataFrame(base['entry']['pyramid'] or [], columns=['상승(%)', '추가(목표 대비 %)']).assign(**{'추가(목표 대비 %)': lambda d: d['추가(목표 대비 %)'] * 100}),
                             num_rows='dynamic', hide_index=True, use_container_width=True)

        st.markdown("**⑤ 주식 vs 현금 (요구 1)** — 지수가 약하거나 정한 달이 아니면 주식 비중을 줄인다")
        e1, e2, e3, e4 = st.columns(4)
        ex = base['exposure']
        bse = e1.number_input('평소 주식 비중(%)', 0.0, 100.0, float(ex.get('base', 1.0)) * 100, 5.0)
        ixo = [''] + _IDX[m]
        ixs = e2.selectbox('기준 지수', ixo, index=ixo.index(ex.get('index') or '') if (ex.get('index') or '') in ixo else 0, format_func=_IDXN.get)
        ma = e3.number_input('지수 n주선(일봉 토글 켜면 n일선)', 2, 200, int(ex.get('ma') or 40))
        blw = e4.number_input('지수가 그 아래면 주식 비중(평소 대비 %)', 0.0, 100.0, float(ex.get('below', 0.0)) * 100, 10.0)
        ix_daily = st.toggle('지수 이탈을 일봉 n일선으로 (기본은 n주선)', value=bool(ex.get('daily')), disabled=ixs == 'MKT',
                             help='"지수 5일선 이탈여부"처럼 주봉보다 빨리 반응해야 할 때. 소속 시장(MKT) 게이트는 이미 자체 n(기본 5)이 '
                                  '있어 이 토글과 무관합니다.')
        mon = st.multiselect('주식을 들고 있을 달 (할로윈 = 11~4월)', list(range(1, 13)), default=ex.get('months') or list(range(1, 13)),
                             format_func=lambda x: f'{x}월')

        st.markdown("**⑥ 탈출 (요구 4·5)** — 손절선은 오를수록 올라가고 내려가지 않는다")
        x1, x2, x3 = st.columns(3)
        xe = base['exit']
        stp = x1.number_input('손절: 진입가 대비 −y%(0=끔)', 0.0, 90.0, float(xe.get('stop') or 0), 1.0)
        mh = x2.number_input('최소 보유(주) — 이 기간엔 래칫·신호 무시', 0, 156, int(xe.get('min_hold') or 0))
        cd = x3.number_input('판 뒤 다시 사지 않는 기간(주)', 0, 52, int(xe.get('cooldown') or 0))
        daily_ex = st.toggle('고점·손절·래칫·ma_break 를 일봉으로 (매수·리밸런싱은 그대로 주봉)', value=bool(xe.get('daily')),
                             help='보유 중 고점을 그 주 날짜별로 쫓고, 스탑을 건드린 날의 실제 가격으로 판다("고점대비 하락폭"). '
                                  '탈출 신호의 ma_break 는 n 이 "일"이 된다("5일선"). 종목마다 외부에서 일봉을 새로 받아 와 '
                                  '**처음 돌리면 느리다**(이후 캐시). 못 받으면 조용히 주봉 근사로.')
        st.caption('래칫: 진입 후 최고 수익이 +a% 를 넘으면 손절선을 고점 대비 −b% 로 끌어올린다')
        trl = st.data_editor(pd.DataFrame(xe.get('trail') or [], columns=['최고 수익(%) 이상', '고점 대비(−%)']),
                             num_rows='dynamic', hide_index=True, use_container_width=True)
        st.caption('탈출 신호 — 하나라도 뜨면 다음 주 시가에 판다. 파라미터 칸은 해당 신호에만 씀(n·level·vol_x·pct·m, 펀더멘털은 지표·조건·값)')
        srows = []
        for sg in xe.get('signals') or []:
            lab = next(o for o, kk in _SOPT.items() if kk == sg['type'])
            fl = next((o for o, kk in _FKEY.items() if kk.split(':')[0] == str(sg.get('field', '')).split(':')[0]), None)
            srows.append({'신호': lab, 'n/m': sg.get('n') or sg.get('m'), 'level/배수/%': sg.get('level') or sg.get('vol_x') or sg.get('pct') or sg.get('x'),
                          '지표': fl, '조건': sg.get('op'), '값': sg.get('value')})
        sdf = st.data_editor(pd.DataFrame(srows, columns=['신호', 'n/m', 'level/배수/%', '지표', '조건', '값']), num_rows='dynamic',
                             hide_index=True, use_container_width=True,
                             column_config={'신호': st.column_config.SelectboxColumn(options=list(_SOPT), required=True, width='large'),
                                            '지표': st.column_config.SelectboxColumn(options=_FOPT),
                                            '조건': st.column_config.SelectboxColumn(options=['<', '>', '<=', '>=', '=='])})
        go_ = st.form_submit_button('▶ 이 설정으로 실행', type='primary')

    # 화면 값 → 명세
    sigs = []
    for r in sdf.dropna(subset=['신호']).to_dict('records'):
        t = _SOPT[r['신호']]; a, b = r.get('n/m'), r.get('level/배수/%')
        ok = lambda v: v is not None and v == v
        d = dict(type=t)
        if t in ('ma_break', 'rsi_down'):
            d['n'] = int(a) if ok(a) else (5 if t == 'ma_break' else 14)
        if t == 'rsi_down':
            d['level'] = float(b) if ok(b) else 70.0
        if t == 'doji_vol':
            d['vol_x'] = float(b) if ok(b) else 2.0
        if t == 'bear':
            d['pct'] = float(b) if ok(b) else 7.0
        if t == 'rank_out':
            d['m'] = int(a) if ok(a) else int(mxp) * 2
        if t == 'climax':                                            # 화면에선 '40주선 위 x%' 전량 매도만(검증 결과 뒤 확장)
            d.update(rule='ext', x=float(b) if ok(b) else 70.0)
        if t == 'field':
            if not r.get('지표'):
                continue
            k = _FKEY[r['지표']]
            d.update(field=k if ':' not in k else f"{k.split(':')[0]}:{int(a) if ok(a) else 20}",
                     op=r.get('조건') or '<', value=float(r['값']) if ok(r.get('값')) else 0.0)
        sigs.append(d)
    rkk = _FKEY[rk]
    fdf = fdf.reset_index(drop=True)
    _filt = _fields_from(fdf, m)
    try:
        Q.parse_logic(lgc, len(_filt))
        import re as _re
        _used = {int(x) for x in _re.findall(r'\d+', lgc)} if lgc.strip() else set(range(1, len(_filt) + 1))
        _unused = [i for i in range(1, len(_filt) + 1) if i not in _used]
        st.caption(f"적용 조건: {lgc.strip() or '모두 AND'}" + (f" · ⚠️ 결합식에 없는 조건 {_unused}번은 쓰이지 않습니다" if _unused else ''))
    except Exception as e:
        st.error(f'조건 결합식 오류 → 모두 AND 로 실행합니다: {e}')
        lgc = ''
    spec = dict(market=m, start=str(start), rebalance=int(reb), max_pos=int(mxp), filters=_filt, logic=lgc,
                rank=dict(field=rkk if ':' not in rkk else f"{rkk.split(':')[0]}:{str(rk_n).strip() or '13'}", desc=rk_d == '큰 값 먼저'),
                weight=wt, max_w=mxw / 100,
                exposure=dict(base=bse / 100, index=ixs, ma=int(ma), below=blw / 100, months=sorted(mon) or list(range(1, 13)),
                              daily=bool(ix_daily)),
                entry=dict(init=ini / 100, pyramid=[[float(a), float(b) / 100] for a, b in pyr.dropna().values.tolist()]),
                exit=dict(stop=stp, trail=[[float(a), float(b)] for a, b in trl.dropna().values.tolist()], min_hold=int(mh),
                          cooldown=int(cd), signals=sigs, daily=bool(daily_ex)),
                cost=0.003)
    if base.get('cash'):
        spec['cash'] = base['cash']                                    # 🏦 현금 확대는 위 상자에서(고급 표 밖)
    return spec


def render(mkt_sel: str, tsrc):
    st.caption("조건을 고르면 바로 계산합니다. 주봉 종가로 판단 → 다음 주 시가 매매 · 손절은 주중 스탑 · 편도 0.3% · 상장폐지 종목 포함.")
    mk = [m for m in (['US', 'KR'] if mkt_sel == '전체' else [mkt_sel])]
    m = mk[0] if len(mk) == 1 else st.segmented_control('시장', mk, default='KR', key='qb_m', format_func=_MK.get) or 'KR'
    pname, base = _easy(m)
    if not st.session_state.get('qb_adv'):
        base = _filter_bar(m, base, pname)
    else:
        st.caption('⚙️ 고급 모드 — 종목 필터는 아래 ② 표에서 고칩니다(상단 필터 바는 숨김).')
    base = _cash_box(m, base, pname)
    if st.toggle('⚙️ 직접 조합 (고급 — 필터·결합식·불타기·래칫·탈출 신호·말로 쓰기)', key='qb_adv'):
        spec = _advanced(m, base, pname)
    else:
        spec = base

    try:
        with st.spinner(f'{_MK[m]} 패널 불러와 계산 중… (처음 한 번은 수십 초)'):
            r = _run(m, json.dumps(spec, sort_keys=True))
    except Exception as e:
        st.error(f'백테스트 실패: {type(e).__name__}: {e}')
        st.caption('패널이 아직 없으면 GitHub Actions "quant-panel" 을 실행해야 합니다: https://github.com/pcy604/stock-dashboard/actions/workflows/quant-panel.yml')
        return
    S, eq, bm, T, Hd = r['stats'], r['equity'], r['bench'], r['trades'], r['holdings']
    if not S:
        st.info('결과가 없습니다 — 아래 조건 진단에서 어느 단계에서 0 이 되는지 확인해 주십시오.')
        _diag_box(m, spec, tsrc, eq_last=None, expanded=True)
        return
    bmn = _IDXN[_BM[m]]
    if r.get('note'):
        st.caption(r['note'])
    if T is None or not len(T):                     # 2026-11-22 차니 제보 — 성립 가능한 조건인데 전부 0: 원인을 결과 맨 위에
        st.warning('매매가 한 건도 없습니다 — 조건 진단(아래 🧪 신뢰·진단 탭)에 0 이 된 단계와 이유가 있습니다.')
    st.markdown('#### ' + _verdict(S, bmn).replace('**', ''))
    R = Q.report(eq, bm, T)
    _cards(S, R, bmn)
    tabs = st.tabs(['📈 수익', '📉 낙폭', '🔁 거래', '🧪 신뢰·진단'])
    with tabs[0]:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=eq.index, y=eq.values * 100, name='전략', line=dict(color='#D9363E', width=2)))
        if bm is not None:
            fig.add_trace(go.Scatter(x=bm.index, y=bm.values * 100, name=bmn, line=dict(color='#7C8AA5', width=1.5)))
        fig.add_trace(go.Scatter(x=r['exposure'].index, y=r['exposure'].values * 100, name='주식 비중(%)', yaxis='y2',
                                 line=dict(color='#2453C8', width=0.8), fill='tozeroy', fillcolor='rgba(36,83,200,0.08)'))
        fig.update_layout(height=360, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', y=1.08, x=0),
                          yaxis=dict(type='log', title='100에서 시작'), yaxis2=dict(overlaying='y', side='right', range=[0, 300], showgrid=False, title=None, tickvals=[0, 50, 100]))
        st.plotly_chart(fig, use_container_width=True)
        _yearly_vs(R, bmn, eq, tsrc)
        with st.expander('월별 수익 — 달마다 얼마나 벌고 잃었나'):
            _yearly(eq, bm, bmn, m, tsrc)
    with tabs[1]:
        _dd_tab(R, eq, bm, bmn, tsrc)
    with tabs[2]:
        _trade_tab(S, R, eq, tsrc)
        with st.expander(f"📜 매매 내역 · 매도 {S.get('매도건수', 0):,}건"):
            _trades(T, eq, m, tsrc)
        with st.expander('📦 마지막 주 보유'):
            _holdings(Hd, eq, tsrc)
    with tabs[3]:
        g = R['신뢰']
        st.markdown(f"**신뢰 등급 {g['등급']}** — {g['설명']}")
        _halves(eq, bm, bmn, tsrc)
        _diag_box(m, spec, tsrc, eq_last=str(eq.index[-1].date()), expanded=not (T is not None and len(T)))
        with st.expander('🧾 명세 보기 (복사해 두면 고급 → 명세 붙여넣기로 되살림)'):
            st.code(json.dumps(spec, ensure_ascii=False), language='json')
    st.caption('⚠️ 백테스트는 과거 한 경로입니다. 여러 설정을 돌려 가장 좋은 것을 고르면 숫자가 부풀려집니다 — 다른 시작 연도·인접 값에서도 결과가 유지되는지 확인해 주십시오.')
    _strategy_box(m, spec, S, eq)
    with st.expander('🤖 자동 탐색 — 조건을 하나씩 바꿔 가며 우수 전략 찾기 (과적합 판정 포함)'):
        _auto(m, spec)
    with st.expander('🏁 시도 리더보드 — 지금까지 몇 번 찾아봤는가 (분모를 숨기지 않습니다)'):
        _leaderboard(m, tsrc)


_SPLIT = {'KR': '2022-07-01', 'US': '2021-01-04'}       # 학습/검증 경계 기본값 — 결과 보기 전에 고정(research/opt_search 와 같은 KR 경계)


def _axv(v):
    """탐색 축 값 하나를 글자로 — 숫자는 :g, 글자(비중 배분·상한 초과분 처리)는 그대로(2026-12-07)."""
    return f'{v:g}' if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def axis_values(QS, k, txt):
    """탐색 축 입력칸 한 줄 → (값 목록, 오류문구 또는 None). 화면 비의존 — 테스트가 이걸 본다.

    2026-12-07 — 값이 **글자인 축**도 있다(비중 배분 equal/rank/mcap/inv_vol · 상한 초과분 cap/target/none).
    예전엔 전부 float() 로 읽어, 그런 축을 고르면 영원히 '숫자를 쉼표로' 만 떴고 탐색이 시작되지 않았다.
    """
    name, dflt = QS.AXES[k][0], QS.AXES[k][1]
    pick = [x.strip() for x in str(txt).split(',') if x.strip()]
    if all(isinstance(v, str) for v in dflt):
        ok = [v for v in pick if v in dflt]
        err = None if len(ok) == len(pick) else f"{name}: 쓸 수 있는 값은 {', '.join(dflt)}"
        return sorted(set(ok), key=dflt.index), err
    try:
        vals = [float(x) for x in pick]
    except ValueError:
        return [], f'{name}: 숫자를 쉼표로 구분해 주십시오'
    # 정수로 떨어지면 정수로(화면 표시·조합 서명이 10.0 과 10 으로 갈리지 않게). 비중 축은 소수를 유지한다.
    keep_float = k in ('init', 'max_w')
    return sorted(set(v if keep_float or not v.is_integer() else int(v) for v in vals)), None


def _auto(m, spec):
    """2026-11-20 차니 요구 6 — 사람이 하나씩 바꾸는 대신 전 조합을 돌리고, 학습에서 고른 것을 검증 구간에서 채점."""
    import quant_search as QS
    st.caption('지금 위에 설정된 전략을 출발점으로, 고른 축의 전 조합을 **학습 구간**에서 돌려 1등(수익÷낙폭)을 고르고 '
               '**검증 구간**(빈 계좌에서 새로 시작)에서 4가지 기준으로 채점합니다. 고르는 법·기준은 고정 — 결과를 보고 바꾸지 않습니다.')
    keys = st.pills('탐색할 축', list(QS.AXES), selection_mode='multi', default=['max_pos', 'trail', 'rs_min'],
                    format_func=lambda k: QS.AXES[k][0], key=f'qs_ax|{m}') or []
    axes = {}
    cols = st.columns(max(1, min(4, len(keys)))) if keys else []
    for i, k in enumerate(keys):
        txt = cols[i % len(cols)].text_input(QS.AXES[k][0], ', '.join(str(v) for v in QS.AXES[k][1]), key=f'qs_v|{m}|{k}')
        vals, err = axis_values(QS, k, txt)
        if err:
            st.caption(f'`{err}`')
        if vals:
            axes[k] = vals
    c1, c2 = st.columns([1, 2])
    split = str(c1.date_input('학습/검증 경계', pd.Timestamp(_SPLIT[m]), key=f'qs_split|{m}'))
    n = len(QS.combos(axes)) if axes else 0
    c2.caption(f'조합 **{n}개** · 예상 약 {n * 2 // 60 + 1}분 (상한 {QS.MAX_COMBOS}개) · 시작 {spec.get("start")} · 학습 ~{split} · 검증 {split}~')
    if n > QS.MAX_COMBOS:
        # 2026-12-07 — 상한은 **화면이 버티는 선**이고 통계 기준이 아니다. 막기만 하지 않고 어디서 돌리는지 적는다.
        c2.caption(f'`상한은 화면이 버티는 선입니다(통계 기준 아님). 더 많은 조합은 화면 밖에서: '
                   f'python research/sweep.py --market {m} --preset v19 --split {split} '
                   f'--axes {",".join(axes)} --tag 내가_붙일_이름`'
                   if axes else '')
        c2.caption('그 쪽은 돌린 조합을 **시도 원장**(results/sweep_trials.jsonl)에 전부 적고, '
                   '과적합 판정(DSR)의 N 을 원장 전체로 셉니다 — 많이 돌릴수록 합격선이 올라갑니다.')
    if st.button('🤖 탐색 실행', disabled=not axes or n > QS.MAX_COMBOS, key=f'qs_go|{m}'):
        bar = st.progress(0.0, '조합 계산 중…')
        try:
            P = _panel(m)
            res = QS.search(spec, axes, lambda s: run_raw(m, s, P), split, idx=_IDX[m][0],
                            progress=lambda f, t: bar.progress(f, f'조합 {t}'))
            st.session_state[f'qs_res|{m}'] = (res, spec)
        except Exception as e:
            st.error(f'탐색 실패: {type(e).__name__}: {e}')
        bar.empty()
    got = st.session_state.get(f'qs_res|{m}')
    if not got:
        return
    res, spec0 = got
    v, df = res['verdict'], res['df']
    sel = df.loc[v['pick']]
    bt, be = res['base_tr'], res['base_te']
    if v['passed']:
        st.success(f"✅ 실전 후보 — 4개 기준 모두 통과 ({v['n']}개 조합 중 학습 1등)")
    else:
        st.warning(f"🟡 관찰 — {sum(c[1] for c in v['crit'])}/4 통과. 출발 전략을 바꿀 근거가 부족합니다 ({v['n']}개 조합 중 학습 1등 기준)")
    for name, ok, why in v['crit']:
        st.markdown(f"{'✅' if ok else '❌'} **{name}** — {why}")
    extra = []
    if v.get('dsr'):
        extra.append(f"DSR {v['dsr']['dsr']:.2f}(시도 {v['dsr']['n_trials']}회 보정 후 샤프>0 확률 · 0.95+ 권장)")
    if v.get('pbo'):
        extra.append(f"PBO {v['pbo']['pbo']:.2f}(학습 1등이 검증 중앙 이하일 확률 · 0.5 이상이면 고르기가 운)")
    if extra:
        st.caption('다중 시도 보정 — ' + ' · '.join(extra))
    if v.get('overfit_err'):
        st.caption(f"`과적합 지표 계산 실패: {v['overfit_err']}`")
    st.caption(f"출발 전략 — 학습 {bt['CAGR']:.1f}% / {bt['MDD']:.1f}% · 검증 {be['CAGR']:.1f}% / {be['MDD']:.1f}% · "
               f"고른 조합 = " + ' · '.join(f"{QS.AXES[k][0].split('(')[0]} {_axv(sel[k])}" for k in res['axes']))
    ren = {k: QS.AXES[k][0].split('(')[0] for k in res['axes']}
    show = df.sort_values('학습_Calmar', ascending=False).head(30)
    show = show[list(res['axes']) + ['학습_CAGR', '학습_MDD', '학습_Calmar', '검증_CAGR', '검증_MDD', '검증_Calmar', '검증_BM']]
    show = show.rename(columns={**ren, '학습_CAGR': '학습 CAGR(%)', '학습_MDD': '학습 MDD(%)', '학습_Calmar': '학습 수익÷낙폭(배)',
                                '검증_CAGR': '검증 CAGR(%)', '검증_MDD': '검증 MDD(%)', '검증_Calmar': '검증 수익÷낙폭(배)', '검증_BM': '검증 지수 CAGR(%)'})
    st.dataframe(show.round(2), hide_index=True, src=f'quant_search.py · 패널 quant_panel_{m} (화면에서 계산) · 학습 수익÷낙폭 순 상위 30',
                 asof=res['split'])
    best = QS.apply(spec0, {k: sel[k] for k in res['axes']}, _IDX[m][0])
    if st.button('↩ 고른 조합을 위 백테스트에 불러오기', key=f'qs_load|{m}'):
        _load_spec(best)
        st.rerun()


# ── 💾 전략 저장 · 🌐 공개 게시판 (2026-11-16) ─────────────────────────────
NOTICE = ("**고지** — 백테스트는 과거 데이터에 대한 가상 시뮬레이션이며 실제 투자 성과가 아닙니다. "
          "같은 데이터로 여러 설정을 시험해 고른 전략은 과적합으로 과거 성과가 부풀려지는 경향이 있고, 미래 수익을 보장하지 않습니다. "
          "공개 전략은 이용자가 직접 만든 것으로 운영자의 추천·검증·투자 권유가 아니며, 투자 판단과 결과의 책임은 투자자 본인에게 있습니다. "
          "거래비용(편도 0.3%)·체결 가정(주봉 종가 판단 → 다음 주 시가)이 실제와 다를 수 있습니다.")


def _load_spec(spec):
    st.session_state['qb_adv'] = True
    st.session_state['qb_json_in'] = json.dumps(spec, ensure_ascii=False)


def _stat_rows(rows):
    out = []
    for x in rows:
        s = x.get('stats') or {}
        out.append({'전략': x.get('name'), '작성자': x.get('display') or '-', '시장': _MK.get(x.get('market'), x.get('market')),
                    '기간': f"{s.get('start') or '-'} ~ {s.get('end') or '-'}",
                    '연수익 CAGR(%)': s.get('CAGR'), '최대낙폭(%)': s.get('MDD'), '수익÷낙폭(배)': s.get('Calmar'),
                    '샤프': s.get('Sharpe'), '매도(건)': s.get('매도건수'), '등록일': str(x.get('created_at') or '')[:10]})
    return pd.DataFrame(out)


def _strategy_box(m, spec, S, eq):
    import access as _acc
    import strategy_store as SS
    st.markdown('##### 💾 내 전략 · 🌐 공개 전략')
    st.caption(NOTICE)
    if not SS.ready():
        st.caption('`전략 저장소 미설정 — Secrets [store] 확인`')
        return
    em = _acc.email() if hasattr(_acc, 'email') else ''
    t_save, t_mine, t_pub = st.tabs(['💾 저장', '📂 내 전략', '🌐 공개 전략'])
    with t_save:
        if not em:
            st.caption('구글 로그인 후 저장할 수 있습니다(계정별 보관 · 이메일 원문은 저장하지 않음).')
        else:
            with st.form('qs_save', border=False):
                c1, c2, c3 = st.columns([3, 1.4, 2])
                nm = c1.text_input('전략 이름', max_chars=60, placeholder='예: RS 80 + 흑자전환 + 5주선')
                pub = c2.toggle('전체 공개', value=False)
                who = c3.segmented_control('공개 이름', ['익명 번호', '닉네임'], default='익명 번호') or '익명 번호'
                nick = st.text_input('닉네임(공개 이름 = 닉네임일 때)', max_chars=24)
                ok = st.form_submit_button('저장', width='stretch')
            if ok:
                disp = nick.strip() if (who == '닉네임' and nick.strip()) else SS.anon_name(em)
                try:
                    SS.save(em, nm, m, spec, SS.slim_stats(S, eq.index[0] if len(eq) else None, eq.index[-1] if len(eq) else None), pub, disp)
                    st.success(f"저장 완료{' · 공개(' + disp + ')' if pub else ' · 비공개'}")
                except Exception as e:
                    st.error(f'저장 실패: {str(e)[:160]}')
    with t_mine:
        if not em:
            st.caption('구글 로그인 후 사용할 수 있습니다.')
        else:
            try:
                rows = SS.mine(em)
            except Exception as e:
                rows = None
                st.caption(f'`내 전략 불러오기 실패: {str(e)[:120]}`')
            if rows == []:
                st.caption('저장한 전략이 없습니다.')
            elif rows:
                df = _stat_rows(rows)
                df.insert(2, '공개', ['공개' if x.get('public') else '비공개' for x in rows])
                st.dataframe(df, hide_index=True, src='strategy_store(Supabase) · 성과는 저장 시점 서버 계산', asof=df['등록일'].max())
                lab = {f"{x['name']} · {str(x['created_at'])[:10]} (#{x['id']})": x for x in rows}
                c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
                pick = lab[c1.selectbox('전략 선택', list(lab), key='qs_mine_pick')]
                c2.button('불러오기', key='qs_mine_load', on_click=_load_spec, args=(pick['spec'],), width='stretch')
                if c3.button('공개 전환' if not pick.get('public') else '비공개 전환', key='qs_mine_pub', width='stretch'):
                    SS.update(em, pick['id'], public=not pick.get('public'), display=pick.get('display') or SS.anon_name(em))
                    st.rerun()
                if c4.button('삭제', key='qs_mine_del', width='stretch'):
                    SS.delete(em, pick['id'])
                    st.rerun()
    with t_pub:
        try:
            rows = SS.public_list(m)
        except Exception as e:
            rows = None
            st.caption(f'`공개 전략 불러오기 실패: {str(e)[:120]}`')
        if rows == []:
            st.caption('아직 공개된 전략이 없습니다.')
        elif rows:
            st.caption('최신 등록순 · 열 머리를 눌러 정렬 · 순위 기준은 준비 중(과거 성과 순위는 과적합 경쟁이 되기 쉬워 별도 검증 구간 기준을 검토 중)')
            df = _stat_rows(rows)
            st.dataframe(df, hide_index=True, src='strategy_store(Supabase) · 이용자 공개 전략 · 성과는 등록 시점 서버 계산', asof=df['등록일'].max())
            lab = {f"{x['name']} — {x.get('display') or '-'} (#{x['id']})": x for x in rows}
            c1, c2 = st.columns([4, 1])
            pick = lab[c1.selectbox('전략 선택', list(lab), key='qs_pub_pick')]
            c2.button('불러와 다시 계산', key='qs_pub_load', on_click=_load_spec, args=(pick['spec'],), width='stretch')


def _monthly_frame(eq):
    """주봉 자산곡선 → monthly_stats 형식(연도×월 + 연간). 주 라벨(월요일) 값 = 그 주 마지막 거래일 종가라
    금요일로 옮겨 달을 가른다(3/30 주 = 4/3 마감 → 4월). 첫 달도 빠지지 않게 시작 직전 값 1.0 을 둔다."""
    import monthly_stats as MS
    s = eq.copy()
    s.index = pd.DatetimeIndex(s.index) + pd.Timedelta(days=4)
    s = pd.concat([pd.Series([1.0 if abs(float(eq.iloc[0]) - 1) < 1e-9 else float(eq.iloc[0])],
                             index=[s.index[0] - pd.Timedelta(days=7)]), s])
    return MS.build(s, max_years=40)


def _yearly(eq, bm, bmn, m, tsrc):
    """2026-11-08 차니 — 연도별만이 아니라 월별로: 종목분석 탭 '📆 월별 상승률 통계'(monthly_stats)와 같은 표."""
    import monthly_stats as MS
    view = st.segmented_control('보기', ['전략', bmn, f'차이 (전략 − {bmn})'], default='전략', key=f'qb_mview|{m}',
                                label_visibility='collapsed') or '전략'
    raw_s, sum_s = _monthly_frame(eq)
    raw_b, sum_b = _monthly_frame(bm / bm.iloc[0]) if bm is not None and len(bm) else (None, None)
    if raw_s is None:
        st.caption('기간이 1년 미만이라 월별 표를 만들 수 없습니다.')
        return
    if view == '전략':
        raw, summ = raw_s, sum_s
    elif view == bmn and raw_b is not None:
        raw, summ = raw_b, sum_b
    elif raw_b is not None:
        a, b = raw_s.set_index('연도'), raw_b.set_index('연도')
        raw = (a - b.reindex(a.index)).reset_index()
        summ = None
    else:
        raw, summ = raw_s, sum_s

    def cfg(first):
        c = {first: st.column_config.TextColumn(first, width=70)}
        c.update({k: st.column_config.NumberColumn(k, format='%.1f', width=54) for k in MS.MONTHS})
        c['연간'] = st.column_config.NumberColumn('연간', format='%.1f', width=66)
        return c
    tsrc(SRC + ' · 단위 %' + (' · 차이 = %p' if view.startswith('차이') else ''),
         asof=str(eq.index[-1].date()))
    st.dataframe(raw, column_config=cfg('연도'), filters=False, footer=False)
    if summ is not None and len(summ):
        _avg = summ[summ['구분'].str.endswith('평균')].reset_index(drop=True)
        _win = summ[summ['구분'].str.endswith('승률')].reset_index(drop=True)
        tsrc(SRC, asof=str(eq.index[-1].date()))
        st.dataframe(_avg, column_config=cfg('구분'), filters=False)
        tsrc(SRC, asof=str(eq.index[-1].date()))
        st.dataframe(_win, column_config=cfg('구분'), filters=False, color=False)
    st.caption("칸 = 그 달 수익률(%), 연간 = 전년 말 대비(첫 해는 시작일부터, 올해는 연초부터). 주봉 자산곡선이라 달의 경계는 "
               "그 주 마지막 거래일 기준(월말이 주 중간이면 며칠이 옆 달로 갈 수 있음). 승률 = 그 달이 오른 해의 비율.")


def _trades(T, eq, m, tsrc, key=None):
    if len(T):
        # 2026-11-08 — date 객체는 AgGrid 가 못 그려 칸이 비었다 → 글자로. 체결 = 그 주 첫 거래일 시가(주 라벨 = 월요일)
        TT = T.copy()
        _d = pd.to_datetime(TT['날짜'])
        TT['날짜'] = _d.dt.strftime('%Y-%m-%d')
        TT.insert(1, '연월', _d.dt.strftime('%Y-%m'))
        TT = TT.rename(columns={'날짜': '체결 주(월요일)'})
        TT = TT.rename(columns={'가격': '수정주가(현지)', '금액비중': '금액(자산 대비 %)', '수익률': '수익률(%)'})
        tsrc(SRC, asof=str(eq.index[-1].date()))
        st.dataframe(TT.iloc[::-1].reset_index(drop=True), hide_index=True, use_container_width=True, height=380)
        st.download_button('⬇ 매매 내역 CSV', TT.to_csv(index=False).encode('utf-8-sig'), f'trades_{m}.csv', 'text/csv', key=key and f'{key}_csv')
        why = T[T.구분 == '매도'].groupby('사유').수익률.agg(['count', 'median']).sort_values('count', ascending=False)
        st.caption('수정주가 = 분할·병합·무상증자·감자를 반영해 과거 가격을 이어 붙인 값(한국은 KRX 등락률 기준) — 그 당시 화면 호가와 다를 수 있고, 수익률은 정확합니다.')
        st.caption('매도 사유별: ' + ' · '.join(f"{i} {int(c)}건(중앙 {md:+.0f}%)" for i, (c, md) in why.iterrows()))


def _holdings(Hd, eq, tsrc):
    if len(Hd) and Hd.PER.notna().any():
        h = Hd.dropna(subset=['PER']); ey = (h.비중 / h.PER).sum() / h.비중.sum()
        st.metric('지금 보유 PER (요구 6)', f"{1 / ey:.1f}배" if ey > 0 else '-', f"재무 커버 {h.비중.sum() / max(Hd.비중.sum(), 1e-9) * 100:.0f}%", delta_color='off',
                  help='1 ÷ Σ(비중 × 1/PER). 적자 종목(PER 없음)은 제외')
    else:
        st.metric('지금 보유 PER (요구 6)', '-')



# ── 🏁 시도 리더보드 (2026-12-07 차니 요구) ───────────────────────────────
def _leaderboard(m, tsrc):
    """장부(results/sweep_trials.jsonl)에 쌓인 모든 시도 — 상위 20 과 **합격선**을 같이 본다.

    왜 화면에 두는가: 백테스트 숫자는 '몇 번 찾아봤는가' 를 모르면 읽을 수 없다.
    같은 22% 가 3번 중 1등이면 실력이고 2,000번 중 1등이면 운이다.
    """
    import importlib.util
    import os
    pth = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'research', 'leaderboard.py')
    led = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results', 'sweep_trials.jsonl')
    if not os.path.exists(led):
        st.caption('아직 장부가 없습니다 — `python research/sweep.py` · `python research/factor_search.py` 가 쌓습니다.')
        return
    try:
        sp = importlib.util.spec_from_file_location('_lb', pth)
        LB = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(LB)
        fams = LB.families()
    except Exception as e:
        st.caption(f'`리더보드를 읽지 못했습니다 — {type(e).__name__}: {e}`')
        return
    if not fams:
        st.caption('장부가 비어 있습니다.')
        return
    st.caption('**가족** = 같은 시장·같은 출발 전략을 두드린 시도 전부. 검증 방식이 달라도 한 가족입니다 — '
               '방식을 바꿔 시도 수를 리셋하면 합격선이 저절로 내려갑니다.')
    names = [f['가족'] for f in fams]
    dflt = next((n for n in names if n.startswith(m + '|')), names[0])
    pick = st.segmented_control('가족', names, default=dflt, key='lb|fam') or dflt
    f = next(x for x in fams if x['가족'] == pick)
    b = LB.board(pick, top=20)
    c = st.columns(4)
    c[0].metric('서로 다른 조합', f"{b['시도N']:,}")
    c[1].metric('운으로 나오는 최대 샤프', '-' if b['운으로_나오는_최대샤프'] is None else f"{b['운으로_나오는_최대샤프']:.3f}",
                help='시도 N 개를 돌리면 **실력이 없어도** 이 정도 샤프가 하나는 나온다(SR0). 합격선은 N 과 함께 올라갑니다.')
    c[2].metric('실제 최고 샤프', '-' if b['샤프_최고'] is None else f"{b['샤프_최고']:.3f}")
    c[3].metric('SR0 넘는 조합', '-' if b['운을_넘는_조합수'] is None else f"{b['운을_넘는_조합수']:,}")
    st.caption(f"장부 {b['장부줄']:,}줄 · 같은 조합 재실행 {b['재실행']:,}건(시도로 세지 않음) · "
               f"실험 {f['실험']} · 마지막 {f['마지막']}")
    df = LB.frame(b)
    if df is None or df.empty:
        st.caption('점수를 낼 수 있는 줄이 없습니다.')
        return
    tsrc('시도 장부 results/sweep_trials.jsonl — research/sweep.py · research/factor_search.py 가 쌓는다',
         asof=str(f['마지막'] or ''))
    # ⚠️ grid=False — AgGrid 는 **접힌 expander 안에서 마운트**되면 폭 0 으로 잡고 다시 재지 않는다.
    #   (2026-12-07 실측: 펼친 뒤 .ag-root-wrapper 폭이 2px, 표 자리는 세로줄 하나로만 보였다)
    #   이 표는 expander 안이라 기본 그리드를 쓸 수 없다 — 머리글 필터 대신 기존 표로 그린다.
    st.dataframe(df, hide_index=True, tkey='lb|top', grid=False,
                 src='시도 장부', asof=str(f['마지막'] or ''),
                 column_config={'점수': st.column_config.NumberColumn('점수', format='%.2f',
                                    help='Calmar(수익÷낙폭). 어떤 기준으로 잰 Calmar 인지는 바로 옆 점수기준 열에.'),
                                'CAGR': st.column_config.NumberColumn('CAGR(%)', format='%.1f'),
                                'MDD': st.column_config.NumberColumn('MDD(%)', format='%.1f'),
                                '샤프': st.column_config.NumberColumn('샤프', format='%.3f', help='주간(비연환산) 샤프 — 위 SR0 과 같은 자로 잰 값'),
                                '매도': st.column_config.NumberColumn('매도(건)', format='%d')})
    st.caption('⚠️ **점수기준 열을 보십시오.** 기준이 섞여 있습니다 — 믿을 만한 기준(두 레짐 중 나쁜 쪽)이 위에 오고, '
               '`검증 구간 Calmar ⚠️` 는 2026-12-07 폐기된 단일 분할(2023-01-01) 점수입니다. '
               '학습 구간이 코스피 CAGR −1.1% 의 횡보장, 검증 구간이 +23.7% 의 폭등·붕괴장이라 레짐 차이와 섞여 있습니다.')
