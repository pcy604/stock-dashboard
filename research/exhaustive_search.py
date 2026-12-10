# -*- coding: utf-8 -*-
"""research/exhaustive_search.py — 1~4단계 **무인** 전수 탐색 (2026-12-10 차니 지시)

사람이 지켜보지 않아도 6시간마다 깨어나 **정해진 계획표를 한 칸씩** 돌리고,
누적 결과를 `results/exhaustive/REPORT.md` · `summary.json` 에 다시 쓰고 커밋한다.

## 왜 '계획표' 인가 — 전수는 불가능하다

15축 기본 후보만 전 조합 7,166만 개(= 3,200년, research/sweep.py 주석). 그래서 '전수' 는
**단계를 나눠 한 단계의 결론으로 다음 단계의 격자를 좁히는 것**을 뜻한다. 계획표는 돌리기
**전에** 전부 열거되고(`plan()`), 길이가 유한하다. 끝나면 더 돌지 않는다 —
무한히 도는 작업은 저장소를 불린다(CLAUDE.md 2026-11-16 경량화).

1단계 단일 팩터 **분위 구간**별 성적 (구간 5개 × 필드 22개 × 2시장)
   ⚠️ 임계값 스윕(research/factor_curve.py)과 다른 질문이다. 저기는 "이 값 이상을 사면",
   여기는 "**이 구간만** 사면" — 1분위(가장 싼 PER)와 3분위를 따로 본다. 단조인지 U자인지가
   임계값 곡선에서는 안 보인다.
2단계 2개 이상 팩터 조합 — 1단계 상위 필드의 최량 구간을 격자(쌍 전부)로, 3개는 난수 표본
3단계 이산 필터(거래량·정배열·이익가속·신고가) 조합 — 크기 1~3 전부
4단계 포트폴리오 규칙 — 축 하나씩 전수(민감도) + 움직인 축만 난수 조합

## 검증 — 단순 시계열 반분할은 **쓰지 않는다**

차니 지시(2026-12-10): "2017~2021 vs 2022~2026 같은 단순 시계열 반분할은 절대 쓰지 말 것."
하락장이 몇 번 안 드는 짧은 표본을 둘로 쪼개면, 뒷 토막은 '검증' 이 아니라 **다른 한 장세**다.
대신 네 가지를 쓴다.

① PBO (CSCV) — 기간을 16조각으로 잘라 C(16,8)=12,870가지 조합/검증 짝. 고른 전략이
   검증 쪽에서 중앙값 아래로 떨어질 확률. research/overfit.pbo. **월간** 수익률로 잰다
   (주간을 전부 들고 있으면 저장소가 불어난다 — 조각 16개면 월 115개로 충분하다).
② DSR — 시도 수로 깎은 샤프의 유의성. research/overfit.dsr.
③ **종목 반분할** — 종목 코드 해시로 유니버스를 A/B 로 가르고 같은 규칙을 양쪽에 돌린다.
   기간이 아니라 **종목**이 외표본이다. 한쪽에서만 되는 규칙은 그 종목들에 맞춘 것이다.
   ⚠️ RS 백분위는 각 반쪽 안에서 다시 매겨진다(분모가 반이다) — 완전한 '같은 규칙' 이
   아니라 '같은 뜻의 규칙' 이다. 보고서에 적는다.
④ **장세별 초과수익** — 벤치마크 13주 수익률로 주를 상승(+5%↑)·횡보·하락(-5%↓)으로
   이름 붙이고(연속 구간이 아니다 — 시계열 분할이 아니라는 뜻), 장세마다 벤치마크 대비
   초과수익을 잰다. 세 장세 **전부**에서 초과가 아니면 합격이 아니다.

## 실행

    python research/exhaustive_search.py                  # 기본 18분, 두 시장
    python research/exhaustive_search.py --budget 300 --market KR
    python research/exhaustive_search.py --report-only     # 돌리지 않고 보고서만 다시 쓴다
    python research/exhaustive_search.py --restart         # 계획표를 처음부터(장부는 보존)

산출물(전부 `results/exhaustive/`): trials.jsonl(시도 원장) · summary.json · REPORT.md
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import random
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results', 'exhaustive')
TRIALS = os.path.join(OUT, 'trials.jsonl')
SUMMARY = os.path.join(OUT, 'summary.json')
REPORT = os.path.join(OUT, 'REPORT.md')

PLAN_VER = 'p1'          # 계획표를 바꾸면 올린다 — uid 가 달라져 처음부터 다시 돈다
MARKETS = ('KR', 'US')
NB = 5                   # 1단계 분위 구간 수
MIN_SELL = 30            # 매도 n건 미만은 '성적' 으로 세지 않는다(우연이다)
KEEP_SPEC = 40           # 상위 n개만 명세(spec)를 남긴다 — 나머지는 계획표에서 다시 만들 수 있다

# ── 1단계 필드 ───────────────────────────────────────────────────────
#   factor_curve.FIELDS 와 같은 집합(같은 팩터를 두 파일이 다르게 보면 비교가 안 된다).
FIELDS = [
    ('가치', 'per'), ('가치', 'psr'), ('가치', 'pbr'),
    ('성장', 'rev_yoy'), ('성장', 'op_yoy'), ('성장', 'ni_yoy'), ('성장', 'rev_qoq'),
    ('질', 'opm'), ('질', 'roe'), ('전환', 'oi_g'),
    ('모멘텀', 'rs'), ('모멘텀', 'rs_chg:13'), ('모멘텀', 'ma_gap:5'), ('모멘텀', 'ma_gap:20'),
    ('모멘텀', 'ma_x:10-40'), ('모멘텀', 'dist_hi:52'), ('모멘텀', 'ret:13'),
    ('모멘텀', 'rsi:14'), ('모멘텀', 'macd_hist'),
    ('거래량', 'vol_x:4'), ('위험', 'vol:26'), ('위험', 'debt'),
]
# 커버리지가 얇아 '그 조건' 이 아니라 '그 기간·그 종목' 을 고르게 되는 필드 — 돌리되 표에 적는다.
THIN = {'pbr': '한국 2021-04~ (전 구간 커버리지 16%)', 'roe': '한국 2021-04~ (15%)',
        'debt': '한국 2021-04~ (16%)', 'ni_yoy': 'PER 역산이라 적자면 공백 (32%)',
        'per': '적자면 공백 (44%)'}
# ── 3단계 이산 필터 ──────────────────────────────────────────────────
DIGITAL = [
    ('흑자전환', 'op_turn', '==', 1), ('이익가속', 'acc', '==', 1), ('52주신고가', 'nh:52', '==', 1),
    ('정배열10-40', 'ma_x:10-40', '>', 0), ('5주선 위', 'ma_gap:5', '>', 0),
    ('20주선 위', 'ma_gap:20', '>', 0), ('거래량 1.5배', 'vol_x:4', '>=', 1.5),
    ('13주 양수', 'ret:13', '>=', 0),
]
# ── 4단계 포트폴리오 축 ─────────────────────────────────────────────
#   값은 research/sweep.SENS 와 같다(두 파일이 다른 격자를 쓰면 결과를 못 합친다).
AX_ORDER = ['max_pos', 'max_w', 'trail', 'cooldown', 'min_hold', 'rebalance',
            'init', 'index_ma', 'max_new', 'weight', 'trim', 'rank_out', 'ma_entry']
S4_RANDOM = 150          # 민감도에서 움직인 축만 난수 조합


# ── 모듈 적재 ────────────────────────────────────────────────────────
_CACHE: dict = {}


def _mod(name: str):
    if name in _CACHE:
        return _CACHE[name]
    sp = importlib.util.spec_from_file_location(f'_{name}_ex', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    _CACHE[name] = m
    return m


def _uq():
    if 'UQ' not in _CACHE:
        import ui_quant as UQ          # plotly·streamlit 을 끌고 온다 — 테스트가 import 만 할 때는 부르지 않게 늦게
        import quant_search as QS
        _CACHE['UQ'], _CACHE['QS'] = UQ, QS
    return _CACHE['UQ'], _CACHE['QS']


# ── 성적 조각 ────────────────────────────────────────────────────────
def regime_labels(bench: pd.Series, win: int = 13, band: float = 0.05) -> pd.Series:
    """벤치마크 13주 수익률로 주마다 상승/횡보/하락 이름표.

    **연속 구간이 아니다** — 2018년 어느 주와 2024년 어느 주가 같은 '하락' 에 들어간다.
    그래서 이것은 시계열 반분할이 아니다(차니 지시: 단순 반분할 금지).
    """
    b = pd.Series(bench).astype(float)
    r = b.pct_change(win)
    lab = pd.Series('횡보', index=b.index, dtype=object)
    lab[r >= band] = '상승'
    lab[r <= -band] = '하락'
    lab[~np.isfinite(r.to_numpy(float))] = ''
    return lab


def regime_excess(eq: pd.Series, bench: pd.Series) -> dict:
    """장세별 **벤치마크 대비 초과수익**(연율 %p 근사 = 주간 평균차 × 52)."""
    if eq is None or bench is None or len(eq) < 30:
        return {}
    e = pd.Series(eq).astype(float).pct_change()
    b = pd.Series(bench).astype(float).pct_change()
    lab = regime_labels(bench)
    out = {}
    for nm in ('상승', '횡보', '하락'):
        k = np.array((lab == nm).reindex(e.index, fill_value=False).to_numpy(bool), copy=True)
        k &= np.isfinite(e.to_numpy(float)) & np.isfinite(b.to_numpy(float))
        if k.sum() < 8:
            out[nm] = None
            continue
        out[nm] = round(float((e.to_numpy(float)[k] - b.to_numpy(float)[k]).mean() * 52 * 100), 2)
    out['주수'] = {nm: int((lab == nm).sum()) for nm in ('상승', '횡보', '하락')}
    return out


def monthly(eq: pd.Series) -> tuple[str, list[int]]:
    """월간 수익률(첫 달, **bp 정수**). PBO·DSR 용.

    주간을 다 들고 있으면 저장소가 불어난다(CLAUDE.md 경량화) — 조각 16개면 월 113개로 충분하다.
    bp 정수로 적는 이유도 같다: `0.012345` 8자 → `123` 3자, 파일이 절반이 된다.
    """
    if eq is None or len(eq) < 8:
        return '', []
    e = pd.Series(eq).astype(float)
    mo = e.resample('ME').last().dropna()
    r = mo.pct_change().dropna()
    if not len(r):
        return '', []
    return r.index[0].strftime('%Y-%m'), [int(round(float(x) * 1e4)) for x in r.to_numpy(float)]


def _matrix(rows: list[dict]) -> tuple[np.ndarray, list[int]]:
    """시도들의 월간 수익률을 **공통 달력**에 맞춘 (T × N) 행렬. 없는 달은 0(현금)."""
    keep = [i for i, r in enumerate(rows) if r.get('m')]
    if len(keep) < 4:
        return np.zeros((0, 0)), []
    idx = pd.period_range(min(pd.Period(rows[i]['m_from'], 'M') for i in keep),
                          max(pd.Period(rows[i]['m_from'], 'M') + len(rows[i]['m']) - 1 for i in keep), freq='M')
    M = np.zeros((len(idx), len(keep)))
    for j, i in enumerate(keep):
        s = pd.Period(rows[i]['m_from'], 'M')
        a = idx.get_loc(s)
        v = np.asarray(rows[i]['m'], float)
        if rows[i].get('mu') == 'bp':            # bp 정수로 적힌 줄(2026-12-10~) — 옛 줄은 소수 그대로
            v = v / 1e4
        M[a:a + len(v), j] = v
    return M, keep


# ── 종목 반분할 ─────────────────────────────────────────────────────
def half_mask(syms) -> np.ndarray:
    """종목 코드 해시 → A(0)/B(1). 코드만 보고 가르므로 **매번 같은 분할**이다."""
    return np.array([int(hashlib.md5(str(s).encode()).hexdigest()[:8], 16) % 2 for s in syms])


def subset_panel(P, keep: list):
    """패널의 **열(종목)만** 잘라낸 얕은 복사. 가격·재무 행렬을 다시 읽지 않는다."""
    Q = copy.copy(P)
    k = pd.Index(keep)
    Q.syms = k
    Q._base = {c: df.reindex(columns=k) for c, df in P._base.items()}
    Q._m = {}
    try:
        Q._sector = P._sector.reindex(k).fillna('')
    except Exception:
        pass
    sm = getattr(P, 'sym_market', None)
    if sm is not None:
        Q.sym_market = sm[sm['sym'].isin(set(keep))]
    return Q


def halves(market: str, P):
    if ('half', market) not in _CACHE:
        h = half_mask(P.syms)
        _CACHE[('half', market)] = (subset_panel(P, list(np.asarray(P.syms)[h == 0])),
                                    subset_panel(P, list(np.asarray(P.syms)[h == 1])))
    return _CACHE[('half', market)]


def half_check(market: str, spec: dict, P) -> dict:
    """같은 규칙을 종목 반쪽 A·B 에 각각 돌린다 — 기간이 아니라 종목이 외표본."""
    UQ, _QS = _uq()
    A, B = halves(market, P)
    out = {}
    for nm, pp in (('A', A), ('B', B)):
        try:
            r = UQ.run_raw(market, copy.deepcopy(spec), pp)
            st = r.get('stats') or {}
            out[nm] = dict(CAGR=_f(st.get('CAGR')), MDD=_f(st.get('MDD')),
                           Sharpe=_f(st.get('Sharpe')), 매도=_f(st.get('매도건수')))
        except Exception as e:                       # 반쪽에 종목이 없어 못 돌 수도 있다 — 조용히 죽지 않게 이유를 남긴다
            out[nm] = dict(오류=f'{type(e).__name__}: {e}'[:120])
    a, b = out.get('A', {}).get('CAGR'), out.get('B', {}).get('CAGR')
    out['둘다양수'] = bool(a is not None and b is not None and a > 0 and b > 0)
    out['차이'] = round(abs(a - b), 2) if (a is not None and b is not None) else None
    out['주의'] = 'RS 백분위는 각 반쪽 안에서 다시 매겨진다(분모가 반)'
    return out


def _f(x):
    try:
        v = float(x)
        return None if not np.isfinite(v) else round(v, 4)
    except Exception:
        return None


# ── 한 시도 ─────────────────────────────────────────────────────────
def evaluate(market: str, name: str, spec: dict, P, meta: dict | None = None) -> dict:
    """한 명세를 **전 구간 한 번** 돌리고 전체·레짐·장세·월간곡선을 적는다."""
    UQ, _QS = _uq()
    FS = _mod('factor_search')
    r = UQ.run_raw(market, copy.deepcopy(spec), P)
    eq, bm = r.get('equity'), r.get('bench')
    st = r.get('stats') or {}
    whole = FS._seg(eq)
    regs = {nm: FS._seg(eq, a, b) for nm, a, b in FS.REGIMES.get(market, FS.REGIMES['KR'])}
    cals = [g['Calmar'] for g in regs.values() if g.get('Calmar') is not None]
    m_from, m = monthly(eq)
    return dict(이름=name, **(meta or {}),
                CAGR=_f(whole.get('CAGR')), MDD=_f(whole.get('MDD')), Calmar=_f(whole.get('Calmar')),
                Sharpe=_f(st.get('Sharpe')), 승률=_f(st.get('승률')), 손익비=_f(st.get('손익비')),
                BM_CAGR=_f(st.get('BM_CAGR')), 매도=_f(st.get('매도건수')),
                레짐={nm: {k: _f(v) for k, v in g.items()} for nm, g in regs.items()},
                점수=(round(min(cals), 3) if len(cals) == len(regs) and cals else None),
                장세=regime_excess(eq, bm), m_from=m_from, m=m, mu='bp')


def scored(r: dict) -> float | None:
    """선택에 쓰는 점수 — 최소 레짐 Calmar. 매도가 적으면 성적이 아니다."""
    if (r.get('매도') or 0) < MIN_SELL:
        return None
    s = r.get('점수')
    return s if isinstance(s, (int, float)) and np.isfinite(s) else None


# ── 계획표 ──────────────────────────────────────────────────────────
def bucket_bounds(P, field: str, nb: int = NB) -> list[tuple[float, float]]:
    """패널의 실제 분위수로 구간 경계. 값으로 균등 분할하면 PER 처럼 꼬리가 긴 필드는
    구간 하나에 29/30이 몰려 '구간별' 이 아니게 된다(factor_curve 와 같은 이유)."""
    v = pd.Series(np.asarray(P.get(field), float).ravel()).replace([np.inf, -np.inf], np.nan).dropna()
    if len(v) < 500:
        return []
    qs = [float(v.quantile(i / nb)) for i in range(nb + 1)]
    out = []
    for i in range(nb):
        lo, hi = round(qs[i], 4), round(qs[i + 1], 4)
        if i and lo == out[-1][0]:                   # 같은 값이 겹치는 구간(이산 필드) 은 버린다
            continue
        out.append((lo, hi))
    return out


def _spec_bucket(base: dict, field: str, lo: float, hi: float, i: int, nb: int) -> dict:
    FS = _mod('factor_search')
    s = copy.deepcopy(base)
    conds = []
    if i > 0:
        conds.append(dict(field=field, op='>=', value=lo))
    if i < nb - 1:
        conds.append(dict(field=field, op='<=', value=hi))
    s['filters'] = FS._liq_filter(base) + conds      # 모수(시총 하한)만 남기고 이 구간으로 갈아치운다
    s['logic'] = ''
    return s


def _spec_add(base: dict, conds: list[dict]) -> dict:
    s = copy.deepcopy(base)
    s['filters'] = list(base.get('filters') or []) + list(conds)
    s['logic'] = ''
    return s


def base_spec(market: str, preset: str = 'v19', start=None, end=None) -> dict:
    UQ, _QS = _uq()
    S = _mod('sweep')
    b = UQ._fill(UQ.PRESETS[S.PRESET_ALIAS[preset]], market)
    return dict(b, start=start or ('2017-06-01' if market == 'KR' else '2014-03-01'),
                end=end or pd.Timestamp.today().strftime('%Y-%m-%d'))


def plan(market: str, P, done: dict) -> list[dict]:
    """이 시장에서 **아직 안 돌린** 작업 단위. 단계는 앞 단계가 끝나야 열린다(관문)."""
    base = base_spec(market)
    units: list[dict] = []
    rng = random.Random(f'{PLAN_VER}|{market}')

    # ── 0단계: 출발 v1.9 기준선 — 장세별 초과수익의 **자리표**다.
    #   '세 장세 전부에서 벤치마크 초과' 를 합격선으로 쓰면 **아무것도 통과하지 못한다**(12-10 실측:
    #   상승장에서는 10종목+현금이 지수를 못 이긴다 — v1.9 자신도 -37%p). 아무도 못 넘는 선은
    #   다 넘는 선과 똑같이 쓸모없다. 그래서 자리표는 0 이 아니라 **지금 실제로 쓰는 규칙**이다.
    u0 = dict(uid=f'{PLAN_VER}|0|{market}|base', stage=0, market=market, name='출발 v1.9', spec=base)
    if u0['uid'] not in done:
        return [u0]

    # ── 1단계: 단일 팩터 분위 구간
    s1 = []
    for g, f in FIELDS:
        bb = bucket_bounds(P, f)
        for i, (lo, hi) in enumerate(bb):
            s1.append(dict(uid=f'{PLAN_VER}|1|{market}|{f}|{i}/{len(bb)}', stage=1, market=market,
                           name=f'{f} {i + 1}/{len(bb)}분위', 묶음=g, 필드=f, 구간=i, 구간수=len(bb),
                           하한=lo, 상한=hi,
                           spec=_spec_bucket(base, f, lo, hi, i, len(bb))))
    units += [u for u in s1 if u['uid'] not in done]
    if units:
        return units

    # ── 2단계: 팩터 2~3개 조합 (1단계 상위 필드의 최량 구간)
    tops = top_fields(done, market, k=8)
    s2 = []
    if tops:
        for a, b in [(x, y) for i, x in enumerate(tops) for y in tops[i + 1:]]:
            s2.append(_combo_unit(market, base, [a, b], rng, 2))
        trip = [tuple(sorted(rng.sample(range(len(tops)), 3))) for _ in range(40)] if len(tops) >= 3 else []
        for t in sorted(set(trip)):
            s2.append(_combo_unit(market, base, [tops[i] for i in t], rng, 3))
        # 난수 표본 — 최량 구간이 아닌 **다른 구간** 짝도 본다(최량만 보면 봉우리만 보고 모양을 못 본다)
        alt = alt_buckets(done, market)
        for _ in range(60):
            if len(alt) < 2:
                break
            s2.append(_combo_unit(market, base, rng.sample(alt, 2), rng, 2, tag='alt'))
    units += [u for u in s2 if u['uid'] not in done]
    if units:
        return units

    # ── 3단계: 이산 필터 조합 (2단계 최량 위에 더한다)
    bestspec = best_spec(done, market, 2) or base
    s3 = []
    names = [d[0] for d in DIGITAL]
    sets: list[tuple] = []
    for i, a in enumerate(names):
        sets.append((a,))
        for b in names[i + 1:]:
            sets.append((a, b))
    for i, a in enumerate(names):
        for j in range(i + 1, len(names)):
            for k in range(j + 1, len(names)):
                sets.append((a, names[j], names[k]))
    D = {d[0]: d for d in DIGITAL}
    for s in sets:
        conds = [dict(field=D[n][1], op=D[n][2], value=D[n][3]) for n in s]
        s3.append(dict(uid=f'{PLAN_VER}|3|{market}|{"+".join(s)}', stage=3, market=market,
                       name='+'.join(s), 필터=list(s), spec=_spec_add(bestspec, conds)))
    units += [u for u in s3 if u['uid'] not in done]
    if units:
        return units

    # ── 4단계: 포트폴리오 규칙 (3단계 최량 위에)
    _UQ, QS = _uq()
    S = _mod('sweep')
    b3 = best_spec(done, market, 3) or bestspec
    s4 = []
    for k in AX_ORDER:
        for v in S.SENS.get(k, []):
            if k not in QS.AXES:
                continue
            s4.append(dict(uid=f'{PLAN_VER}|4a|{market}|{k}={v}', stage=4, market=market,
                           name=f'{k}={v}', 축=k, 값=v, spec=QS.apply(b3, {k: v})))
    # 4b(난수 조합)는 **4a 민감도가 다 끝난 뒤에만** 짠다. 4a 가 한 칸이라도 남아 있으면
    #   `moved` 가 더 늘어날 수 있고, moved 가 바뀌면 rng 가 다른 150칸을 뽑아 계획표가
    #   영원히 늘어난다(12-10 실측: 한 실행이 4b 47칸을 새로 만들었다).
    if [u for u in s4 if u['uid'] not in done]:
        return [u for u in s4 if u['uid'] not in done]
    moved = moved_axes(done, market)
    for n in range(S4_RANDOM):
        if len(moved) < 2:
            break
        ks = rng.sample(moved, rng.randint(2, min(4, len(moved))))
        combo = {k: rng.choice(S.SENS[k]) for k in ks}
        uid = f'{PLAN_VER}|4b|{market}|' + ','.join(f'{k}={combo[k]}' for k in sorted(combo))
        s4.append(dict(uid=uid, stage=4, market=market, name=uid.split('|')[-1],
                       조합=combo, spec=QS.apply(b3, combo)))
    units += [u for u in s4 if u['uid'] not in done]
    return units


def _combo_unit(market, base, picks, rng, size, tag='grid'):
    FS = _mod('factor_search')
    conds, names = [], []
    for f, i, nb, lo, hi in picks:
        if i > 0:
            conds.append(dict(field=f, op='>=', value=lo))
        if i < nb - 1:
            conds.append(dict(field=f, op='<=', value=hi))
        names.append(f'{f}[{i + 1}/{nb}]')
    s = copy.deepcopy(base)
    s['filters'] = FS._liq_filter(base) + conds
    s['logic'] = ''
    return dict(uid=f'{PLAN_VER}|2|{market}|{tag}|{"+".join(sorted(names))}', stage=2, market=market,
                name='+'.join(names), 팩터=names, spec=s)


def top_fields(done: dict, market: str, k: int = 8) -> list[tuple]:
    """1단계에서 **필드마다 가장 좋았던 구간**을 골라 상위 k개 필드."""
    best: dict[str, tuple] = {}
    for r in done.values():
        if r.get('stage') != 1 or r.get('market') != market:
            continue
        s = scored(r)
        if s is None:
            continue
        f = r.get('필드')
        # 동점이면 **구간 번호가 작은 쪽**을 고른다 — '먼저 읽은 쪽'을 고르면 장부 순서로 갈린다
        key = (s, -int(r.get('구간') or 0))
        if f not in best or key > best[f][0]:
            best[f] = (key, (f, r['구간'], r['구간수'], r['하한'], r['상한']))
    # ⚠️ 정렬에 **필드 이름**을 같이 넣는다 — 점수가 같을 때 dict 순서로 갈리면 계획표가
    #   기계마다 달라진다(12-10: CI 가 내 로컬에 없던 209칸을 새로 만들었다).
    return [v[1] for _k, v in sorted(best.items(), key=lambda kv: (-kv[1][0][0], kv[1][0][1], kv[0]))[:k]]


def alt_buckets(done: dict, market: str) -> list[tuple]:
    """1단계에서 성적이 난 **모든** (필드, 구간) — 난수 짝 표본용.

    ⚠️ 반드시 **정렬**해서 돌려준다. rng.sample 은 입력 순서에 따라 다른 짝을 고르므로,
    dict 순서(= 장부를 읽은 순서)가 섞이면 같은 PLAN_VER 인데도 기계마다 계획표가 달라진다.
    """
    out = []
    for r in done.values():
        if r.get('stage') == 1 and r.get('market') == market and scored(r) is not None:
            out.append((r['필드'], r['구간'], r['구간수'], r['하한'], r['상한']))
    return sorted(out)


def baseline(done: dict, market: str) -> dict | None:
    """0단계 출발 v1.9 — 장세별 초과수익의 자리표."""
    return done.get(f'{PLAN_VER}|0|{market}|base')


def regime_pass(r: dict, base: dict | None) -> bool | None:
    """세 장세 **전부**에서 출발 v1.9 만큼은 되는가(벤치마크 0 이 아니라 v1.9 기준).

    자리표가 없으면 판정하지 않는다 — None 은 '모른다' 지 '실패' 가 아니다.
    """
    g, b = r.get('장세') or {}, (base or {}).get('장세') or {}
    if not b:
        return None
    for k in ('상승', '횡보', '하락'):
        if g.get(k) is None or b.get(k) is None:
            return None
        if g[k] < b[k]:
            return False
    return True


def best_spec(done: dict, market: str, stage: int) -> dict | None:
    rows = [r for r in done.values()
            if r.get('stage') == stage and r.get('market') == market and scored(r) is not None]
    if not rows:
        return None
    # 동점이면 uid 로 가른다 — max() 가 dict 순서로 갈리면 다음 단계 전체가 달라진다
    return max(rows, key=lambda r: (scored(r), r.get('uid', ''))).get('spec')


def moved_axes(done: dict, market: str) -> list[str]:
    """4a 민감도에서 **성적을 움직인** 축만 4b 난수 조합에 넣는다.
    안 움직이는 축을 넣으면 시도 수(= DSR 의 N)만 늘어 합격선을 혼자 올린다."""
    by: dict[str, list[float]] = {}
    for r in done.values():
        if r.get('stage') == 4 and r.get('market') == market and r.get('축'):
            s = scored(r)
            if s is not None:
                by.setdefault(r['축'], []).append(s)
    S = _mod('sweep')
    # AX_ORDER 순서로 돌려준다(dict 순서가 아니다) — 위 alt_buckets 와 같은 이유.
    return [k for k in AX_ORDER
            if k in by and len(by[k]) > 2 and (max(by[k]) - min(by[k])) > 0.05 and k in S.SENS]


# ── 장부 ────────────────────────────────────────────────────────────
def load() -> dict:
    done: dict[str, dict] = {}
    if not os.path.exists(TRIALS):
        return done
    with open(TRIALS, encoding='utf-8') as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if r.get('uid'):
                done[r['uid']] = r               # 같은 uid 가 또 있으면 나중 줄이 이긴다
    return done


def save_all(done: dict):
    os.makedirs(OUT, exist_ok=True)
    tmp = TRIALS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for r in sorted(done.values(), key=lambda x: (x.get('stage', 0), x.get('market', ''), x.get('uid', ''))):
            f.write(json.dumps(r, ensure_ascii=False, default=float) + '\n')
    os.replace(tmp, TRIALS)


def compact(done: dict) -> int:
    """상위 KEEP_SPEC 개만 **명세**를 남긴다 — 저장소 경량화(CLAUDE.md 2026-11-16).

    ⚠️ 월간곡선(`m`)은 **지우지 않는다.** PBO 를 상위 몇 개로만 재면 '고른 것들만' 보게 되어
    과적합이 작아 보인다 — 자기기만이다. 계획표가 유한하므로(1,260칸) 파일도 유한하다.
    """
    n = 0
    for mk in MARKETS:
        for st in (1, 2, 3, 4):
            rows = [r for r in done.values() if r.get('stage') == st and r.get('market') == mk]
            if len(rows) <= KEEP_SPEC:
                continue
            keep = {id(r) for r in sorted(rows, key=lambda r: -(scored(r) if scored(r) is not None else -9))[:KEEP_SPEC]}
            for r in rows:
                if id(r) not in keep and r.get('spec'):
                    r.pop('spec', None)
                    r['명세생략'] = True
                    n += 1
    return n


# ── 검증 ────────────────────────────────────────────────────────────
def validate(done: dict, panels: dict) -> dict:
    """PBO · DSR · 종목 반분할 · 장세별 초과수익. 단순 시계열 반분할은 쓰지 않는다."""
    OV = _mod('overfit')
    out: dict = {'방법': {'PBO': 'CSCV 16조각 · 월간 수익률', 'DSR': '시도 수 보정 샤프',
                        '종목반분할': '종목 코드 해시 A/B',
                        '장세': '벤치마크 13주 수익률 ±5% · 합격선은 0 이 아니라 **출발 v1.9**',
                        '안 쓰는 것': '단순 시계열 반분할(2017~21 vs 22~26) — 차니 금지 2026-12-10'},
                 '단계': {}}
    for mk in MARKETS:
        for st in (1, 2, 3, 4):
            rows = [r for r in done.values() if r.get('stage') == st and r.get('market') == mk and r.get('m')]
            if len(rows) < 6:
                continue
            M, keep = _matrix(rows)
            key = f'{mk}/{st}단계'
            d: dict = {'시도': len(rows), '월': int(M.shape[0]) if M.size else 0}
            try:
                if M.shape[0] >= 32 and M.shape[1] >= 4:
                    d['PBO'] = OV.pbo(M, s=16)
            except Exception as e:
                d['PBO오류'] = f'{type(e).__name__}: {e}'[:120]
            try:
                if M.size:
                    sr = np.asarray([OV.sharpe(M[:, j]) for j in range(M.shape[1])], float)
                    j = int(np.nanargmax(sr))
                    d['DSR'] = OV.dsr(M[:, j], sr)
                    d['DSR최량'] = rows[keep[j]].get('이름')
            except Exception as e:
                d['DSR오류'] = f'{type(e).__name__}: {e}'[:120]
            out['단계'][key] = d
    # 결선 — 단계마다 상위 5개에만 종목 반분할(한 건에 백테스트 2회라 비싸다)
    fin = []
    for mk in MARKETS:
        P = panels.get(mk)
        for st in (1, 2, 3, 4):
            rows = [r for r in done.values()
                    if r.get('stage') == st and r.get('market') == mk and scored(r) is not None and r.get('spec')]
            for r in sorted(rows, key=lambda r: -scored(r))[:5]:
                e = dict(market=mk, stage=st, 이름=r.get('이름'), 점수=scored(r),
                         CAGR=r.get('CAGR'), MDD=r.get('MDD'), 승률=r.get('승률'),
                         Sharpe=r.get('Sharpe'), 장세=r.get('장세'),
                         장세합격=regime_pass(r, baseline(done, mk)))
                if P is not None:
                    e['반분할'] = r.setdefault('반분할', half_check(mk, r['spec'], P))
                else:
                    e['반분할'] = r.get('반분할')
                fin.append(e)
    out['결선'] = fin
    out['기준선'] = {mk: {k: (baseline(done, mk) or {}).get(k)
                       for k in ('CAGR', 'MDD', 'Sharpe', '승률', '점수', '장세')}
                  for mk in MARKETS if baseline(done, mk)}
    return out


# ── 보고서 ──────────────────────────────────────────────────────────
def _n(x, d='-'):
    return d if x is None else (f'{x:,.2f}' if isinstance(x, float) else str(x))


def _mark(v) -> str:
    """합격 표시. None 은 '모른다' 이지 '실패' 가 아니다 - ❌ 로 찍으면 거짓 보고가 된다."""
    return {True: '✅', False: '❌'}.get(v, '-')


def report(done: dict, val: dict, prog: dict) -> str:
    L: list[str] = []
    A = L.append
    A('# 무인 전수 백테스트 — 누적 보고서')
    A('')
    A(f"마지막 갱신 {time.strftime('%Y-%m-%d %H:%M')} UTC · 계획표 {PLAN_VER} · "
      f"누적 시도 {len(done):,}건 · 원천 `results/exhaustive/trials.jsonl`")
    A('')
    A('> 점수 = **최소 레짐 Calmar**(두 레짐 중 나쁜 쪽). 매도 '
      f'{MIN_SELL}건 미만은 성적으로 세지 않는다. 1단계는 시총 하한만 남기고 그 구간으로 **갈아치운** 성적이고, '
      '3·4단계는 앞 단계 최량 위에 **더한** 성적이다 — 섞어 읽으면 틀린다.')
    A('')
    for mk, b in sorted((val.get('기준선') or {}).items()):
        g = b.get('장세') or {}
        A(f"**자리표 {mk} 출발 v1.9** — CAGR {_n(b.get('CAGR'))}% · MDD {_n(b.get('MDD'))}% · "
          f"승률 {_n(b.get('승률'))}% · 점수 {_n(b.get('점수'))} · "
          f"장세초과 {_n(g.get('상승'))}/{_n(g.get('횡보'))}/{_n(g.get('하락'))}%p")
        A('')
    A('## 진행')
    A('')
    A('| 시장 | 단계 | 끝낸 칸 | 남은 칸 |')
    A('|---|---|---|---|')
    for k, v in sorted(prog.items()):
        A(f"| {v['market']} | {v['stage']}단계 | {v['done']:,} | {v['left']:,} |")
    A('')

    # 1단계
    A('## 1단계 — 단일 팩터 분위 구간별')
    A('')
    for mk in MARKETS:
        rows = [r for r in done.values() if r.get('stage') == 1 and r.get('market') == mk]
        if not rows:
            continue
        A(f'### {mk}')
        A('')
        A('| 필드 | 구간 | 범위 | CAGR(%) | MDD(%) | 승률(%) | Sharpe | 점수 | 매도 | 비고 |')
        A('|---|---|---|---|---|---|---|---|---|---|')
        for f in [x[1] for x in FIELDS]:
            fr = sorted([r for r in rows if r.get('필드') == f], key=lambda r: r.get('구간', 0))
            for r in fr:
                A(f"| {f} | {r.get('구간', 0) + 1}/{r.get('구간수')} | "
                  f"{_n(r.get('하한'))}~{_n(r.get('상한'))} | {_n(r.get('CAGR'))} | {_n(r.get('MDD'))} | "
                  f"{_n(r.get('승률'))} | {_n(r.get('Sharpe'))} | {_n(scored(r))} | "
                  f"{_n(r.get('매도'))} | {THIN.get(f, '')} |")
        A('')

    # 2~4단계 상위
    for st, title in ((2, '2단계 — 팩터 조합'), (3, '3단계 — 이산 필터 조합'), (4, '4단계 — 포트폴리오 규칙')):
        A(f'## {title}')
        A('')
        for mk in MARKETS:
            rows = [r for r in done.values() if r.get('stage') == st and r.get('market') == mk]
            if not rows:
                continue
            rows = sorted(rows, key=lambda r: -(scored(r) if scored(r) is not None else -9))[:15]
            A(f'### {mk} (상위 15 · 전체 {len([1 for r in done.values() if r.get("stage") == st and r.get("market") == mk]):,}건)')
            A('')
            A('| 조합 | 점수 | CAGR(%) | MDD(%) | 승률(%) | Sharpe | 매도 | 장세초과 상승/횡보/하락(%p) |')
            A('|---|---|---|---|---|---|---|---|')
            for r in rows:
                g = r.get('장세') or {}
                A(f"| {r.get('이름')} | {_n(scored(r))} | {_n(r.get('CAGR'))} | {_n(r.get('MDD'))} | "
                  f"{_n(r.get('승률'))} | {_n(r.get('Sharpe'))} | {_n(r.get('매도'))} | "
                  f"{_n(g.get('상승'))} / {_n(g.get('횡보'))} / {_n(g.get('하락'))} |")
            A('')

    # 검증
    A('## 검증')
    A('')
    A('단순 시계열 반분할(2017~21 vs 22~26)은 **쓰지 않는다**(차니 2026-12-10) — '
      '짧은 표본의 뒷 토막은 검증이 아니라 다른 한 장세다. 대신 PBO·DSR·종목 반분할·장세별 초과수익.')
    A('')
    A('| 단계 | 시도 | 월 | PBO | DSR | SR | 보정 SR0 |')
    A('|---|---|---|---|---|---|---|')
    for k, d in sorted(val.get('단계', {}).items()):
        p, s = d.get('PBO') or {}, d.get('DSR') or {}
        A(f"| {k} | {d.get('시도')} | {d.get('월')} | {_n(p.get('pbo'))} | {_n(s.get('dsr'))} | "
          f"{_n(s.get('sr'))} | {_n(s.get('sr0'))} |")
    A('')
    A('### 결선 — 종목 반분할 · 장세별')
    A('')
    A('| 시장 | 단계 | 조합 | 점수 | 반쪽A CAGR | 반쪽B CAGR | 둘다양수 | 장세 3개 전부 v1.9 이상 |')
    A('|---|---|---|---|---|---|---|---|')
    for e in val.get('결선', []):
        h = e.get('반분할') or {}
        A(f"| {e['market']} | {e['stage']} | {e.get('이름')} | {_n(e.get('점수'))} | "
          f"{_n((h.get('A') or {}).get('CAGR'))} | {_n((h.get('B') or {}).get('CAGR'))} | "
          f"{'✅' if h.get('둘다양수') else '❌'} | "
          f"{_mark(e.get('장세합격'))} |")
    A('')
    A('> 장세 합격선은 **출발 v1.9** 이다(벤치마크 0 이 아니다) — 상승장에서는 10종목+현금이 '
      '지수를 못 이기니(v1.9 자신도 -37%p) 0 을 선으로 쓰면 아무것도 통과하지 못한다. 12-10 실측.')
    A('')
    A('> 반분할 주의: RS 백분위는 각 반쪽 안에서 다시 매겨진다(분모가 반) — '
      "'같은 규칙' 이 아니라 '같은 뜻의 규칙' 이다.")
    A('')
    return '\n'.join(L)


def _write_if_changed(path: str, text: str, drop) -> bool:
    """내용이 같으면 쓰지 않는다 — 시각만 바뀐 파일을 매번 커밋하면 저장소가 불어난다
    (CLAUDE.md 2026-11-16). 12-10 실측: 계획표를 다 끝낸 실행이 '마지막 갱신' 한 줄 때문에
    6시간마다 커밋을 하나씩 남겼다. `drop` 은 비교에서 뺄 줄을 고르는 함수다."""
    old = ''
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            old = f.read()
    keep = lambda t: '\n'.join(ln for ln in t.splitlines() if not drop(ln))
    if old and keep(old) == keep(text):
        return False
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return True


# ── 실행 ────────────────────────────────────────────────────────────
def run(budget: float = 1080, markets=MARKETS, preset: str = 'v19', report_only: bool = False) -> dict:
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    done = load()
    n0 = len(done)
    panels: dict = {}
    prog: dict = {}
    times: list[float] = []
    S = _mod('sweep')
    run_id = time.strftime('%Y%m%dT%H%M%S')
    led: list[dict] = []

    for mk in ([] if report_only else list(markets)):
        left_budget = budget - (time.time() - t0)
        if left_budget < 25:
            print(f'⏱  {mk}: 남은 시간 {left_budget:.0f}s — 건너뜀', flush=True)
            break
        share = left_budget / max(1, len(markets) - list(markets).index(mk))
        try:
            UQ, _QS = _uq()
            panels[mk] = UQ._panel(mk)
        except Exception as e:
            print(f'⚠️  {mk} 패널을 못 읽었다: {type(e).__name__}: {e}', flush=True)
            continue
        P = panels[mk]
        t_mk = time.time()
        # 한 단계가 예산 중간에 끝나면 **다시 계획표를 받아** 다음 단계를 이어 돌린다.
        #   2026-12-10 첫 CI 실행: US 0단계(자리표 1칸)만 22초에 끝내고 18분 예산을 버렸다 —
        #   관문에 걸릴 때마다 한 번의 실행이 통째로 날아간다(6시간마다니 하루 4번).
        while True:
            left = min(share - (time.time() - t_mk), budget - (time.time() - t0))
            est = float(np.median(times)) if len(times) >= 3 else 3.0
            if left < est:
                break
            units = plan(mk, P, done)
            if not units:
                print(f'✓ {mk} 계획표를 다 끝냈다', flush=True)
                break
            st_now = units[0]['stage']
            k = f'{mk}|{st_now}'
            prog.setdefault(k, dict(market=mk, stage=st_now, done=0, left=len(units)))
            prog[k]['left'] = len(units)
            print(f'▶ {mk} {st_now}단계 · 할 일 {len(units):,}칸 · 남은 예산 {left:.0f}s', flush=True)
            for u in units:
                est = float(np.median(times)) if len(times) >= 3 else 3.0
                if time.time() - t_mk + est > share or time.time() - t0 + est > budget:
                    break
                t1 = time.time()
                try:
                    r = evaluate(mk, u['name'], u['spec'], P,
                                 {kk: v for kk, v in u.items() if kk not in ('spec', 'name')})
                    r['spec'] = u['spec']
                    r['run'] = run_id
                except Exception as e:               # 한 칸이 죽어도 계획표는 계속 간다 — 이유를 장부에 남긴다
                    r = dict(u, 오류=f'{type(e).__name__}: {e}'[:200], run=run_id)
                    r.pop('spec', None)
                times.append(time.time() - t1)
                done[u['uid']] = r
                prog[k]['done'] += 1
                prog[k]['left'] -= 1
                led.append(dict(fam=S._fam(mk, preset, 'none(CSCV)+종목반분할', {}), run=run_id,
                                tag=f'exhaustive:{u["stage"]}', market=mk, preset=preset,
                                split='none(CSCV)+종목반분할', combo={'이름': u['name'], 'uid': u['uid']},
                                spec_id=S._spec_id(u['spec']), CAGR=r.get('CAGR'), MDD=r.get('MDD'),
                                Calmar=r.get('Calmar'), 최소레짐_Calmar=r.get('점수'), 매도=r.get('매도')))
                if prog[k]['done'] % 25 == 0:
                    print(f"  … {prog[k]['done']}/{len(units)} · {time.time() - t_mk:.0f}s · "
                          f"한 칸 {np.median(times):.2f}s", flush=True)
            if prog[k]['left'] > 0:                  # 예산이 떨어져 멈춘 것 — 다음 실행이 이어 돌린다
                break
        print(f"✓ {mk} {sum(v['done'] for v in prog.values() if v['market'] == mk)}칸 · "
              f"{time.time() - t_mk:.0f}s", flush=True)

    if led:
        S.ledger_append(led)
    nc = compact(done)
    val = validate(done, panels)
    save_all(done)
    summary = dict(run=run_id, plan=PLAN_VER, 끝낸칸=len(done), 이번칸=len(done) - n0,
                   압축=nc, elapsed_s=round(time.time() - t0, 1), 진행=prog, 검증=val,
                   남은칸={mk: len(plan(mk, panels[mk], done)) for mk in panels} if panels else {})
    # 실행마다 달라지는 줄(run·경과·시각)은 비교에서 뺀다 — 그것만 다르면 파일을 건드리지 않는다
    _sum_skip = ('"run":', '"elapsed_s":', '"이번칸":', '"압축":')
    w1 = _write_if_changed(SUMMARY, json.dumps(summary, ensure_ascii=False, indent=1, default=float),
                           lambda ln: ln.strip().startswith(_sum_skip))
    w2 = _write_if_changed(REPORT, report(done, val, prog),
                           lambda ln: ln.startswith('마지막 갱신'))
    print(f"→ {REPORT}{'' if w2 else '(그대로)'} · {SUMMARY}{'' if w1 else '(그대로)'} · "
          f"이번 {summary['이번칸']}칸 · 누적 {len(done):,}칸 · {summary['elapsed_s']}s", flush=True)
    return summary


def main():
    ap = argparse.ArgumentParser(description='1~4단계 무인 전수 백테스트')
    ap.add_argument('--budget', type=float, default=float(os.environ.get('EX_BUDGET', 1080)),
                    help='이번 실행에 쓸 초(기본 1080 = 18분)')
    ap.add_argument('--market', default='both', choices=['both', 'KR', 'US'])
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--report-only', action='store_true', help='돌리지 않고 보고서만 다시 쓴다')
    ap.add_argument('--restart', action='store_true', help='계획표를 처음부터(trials.jsonl 을 비운다)')
    a = ap.parse_args()
    if a.restart and os.path.exists(TRIALS):
        os.replace(TRIALS, TRIALS + f".{time.strftime('%Y%m%dT%H%M%S')}.bak")
        print('계획표를 처음부터 — 옛 장부는 .bak 으로')
    mks = MARKETS if a.market == 'both' else (a.market,)
    run(a.budget, mks, a.preset, a.report_only)


if __name__ == '__main__':
    main()
