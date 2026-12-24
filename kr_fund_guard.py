"""한국 분기 재무 단위 오류 가드 (2026-12-20 — 차니 "숫자·날짜 안 맞는 거 다 손 봐").

`data/kr_fundamentals_q.parquet` 에 **불가능한 값**이 섞여 있었다 — 매출 최대 9.25e16원(92경원,
삼성전자 연매출의 300배). 같은 종목 중앙값의 수천~수백만 배라 단위(천원·백만원) 오독이나
숫자 붙음으로 보이지만 **배율이 10의 거듭제곱으로 깔끔하지 않다** → 되돌릴 배율을 모른다.
그래서 고치지(추정하지) 않고 **빈칸(NaN)** 으로 만든다. 없는 숫자를 있는 척하지 않는다(CLAUDE.md).

판정 = 그 종목의 같은 열 중앙값 대비 **1,000배 초과 또는 1/1,000 미만** (종목당 4분기 이상일 때만 —
표본이 적으면 중앙값이 무의미). 매출은 추가로 **1,000조원 초과**를 무조건 오류로 본다(q=4 는 연간 합계).
손익(매출·영업·순)의 '작은 쪽'은 정상적으로 0 근처일 수 있어(적자 경계·바이오 출시 전) 보지 않는다 — 대차(자산·자본)만 본다.
한 행의 매출이 걸리면 그 행 영업·순이익도 같은 원천 오독일 가능성이 커 1,000배 판정을 같이 건다.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

RATIO = 1000.0
REV_CAP = 1e15          # 매출 1,000조원 — q=4 는 연간 합계라 삼성 2026 연간(분기 ~195조 × 4)도 넉넉히 통과하는 선
COLS_BIG = ('revenue', 'op_income', 'net_income', 'assets', 'liabilities', 'equity')
COLS_SMALL = ('assets', 'equity')   # 12-20 매출의 '작은 쪽'은 뺐다 — 바이오 출시 전 분기는 진짜로 0 근처다(신라젠 23만원)
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'kr_fund_scrubbed.json')


FLOW = ('revenue', 'op_income', 'net_income')
UNI = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'kr_universe.parquet')


def _marcap() -> dict:
    try:
        u = pd.read_parquet(UNI, columns=['sym', 'marcap'])
        return dict(zip(u['sym'].astype(str), u['marcap'].astype(float)))
    except Exception:
        return {}


def _currency_mix(out: pd.DataFrame, gone: list, mc: dict):
    """① 원천 간 단위·통화 섞임 — 외국 상장사(9xxxxx)는 DART 가 **본국 통화**(달러·위안)로 준다.
    같은 종목에서 DART 와 NAVER 의 매출 중앙값이 100배+ 다르면, **시총(원) 대비 매출 비율**이
    상식 범위(연환산 0.001~100배)이고 1에 더 가까운 쪽이 원화다. 다른 쪽 손익 칸을 비운다.
    (중앙값 다수결로 고르면 틀린다 — 950190 은 원화 5행·달러 6행이었다.)"""
    nav = out['fs_div'].astype(str).eq('NAVER') if 'fs_div' in out.columns else pd.Series(False, index=out.index)
    for sym, g in out.groupby('sym'):
        a = g['revenue'].abs()
        m_n, m_d = a[nav.loc[g.index]].median(), a[~nav.loc[g.index]].median()
        if not (np.isfinite(m_n) and np.isfinite(m_d) and m_n > 0 and m_d > 0):
            continue
        if max(m_n / m_d, m_d / m_n) < 100:
            continue
        cap = mc.get(str(sym))
        if not cap or cap <= 0:
            continue
        dist = {src: abs(np.log10(4 * m / cap)) for src, m in (('NAVER', m_n), ('DART', m_d))}
        bad_src = max(dist, key=dist.get)
        rows = g.index[nav.loc[g.index]] if bad_src == 'NAVER' else g.index[~nav.loc[g.index]]
        for i in rows:
            for c in FLOW:
                if c in out.columns and pd.notna(out.at[i, c]):
                    gone.append(dict(sym=str(sym), year=int(out.at[i, 'year']), q=int(out.at[i, 'q']), col=c,
                                     value=float(out.at[i, c]), ratio=None, why=f'통화·단위 섞임({bad_src} 쪽이 원화 아님)'))
                    out.at[i, c] = np.nan


TINY = 1e4            # 12-24 손익이 1만원 미만(0 제외) = 공시 원문 파싱이 '주석 번호'(22·28·222)를 금액으로 읽은 것
FX_BAND = (700.0, 1800.0)   # 12-24 두 무리의 배율이 이 안이면 '달러로 저장' 또는 '천원 단위 오독'(=1,000배)이다


def _tiny(out: pd.DataFrame, gone: list):
    """③ 불가능하게 작은 손익 — 2026-12-24. 공시 원문 파싱(dart_hist)이 증권사·지주사 손익계산서에서
    **주석 번호**를 금액으로 읽었다: 삼성증권 2013~2016 순이익 22원·영업이익 28원 → PER 1,200억 배.
    상장사 분기 손익이 1만원 미만인 일은 없다(0은 그대로 둔다 — 진짜 0일 수 있다)."""
    for c in FLOW:
        if c not in out.columns:
            continue
        a = out[c].abs()
        bad = (a > 0) & (a < TINY)
        for i in out.index[bad.fillna(False)]:
            gone.append(dict(sym=str(out.at[i, 'sym']), year=int(out.at[i, 'year']), q=int(out.at[i, 'q']), col=c,
                             value=float(out.at[i, c]), ratio=None, why='1만원 미만 손익(주석 번호 오독)'))
        out.loc[bad.fillna(False), c] = np.nan


def _level_shift(out: pd.DataFrame, gone: list, mc: dict):
    """④ 한 원천 안의 통화·단위 계단 — 2026-12-24. 두산밥캣(241560)은 2023 부터 **달러**로 공시해
    2023Q1~2026Q2 매출이 1.9조원이 아니라 '18.9억'으로 들어갔다(10-19 원화 가드 이전에 받은 행).
    같은 종목 안에서 값이 **두 무리**로 갈리고 그 배율이 원/달러 환율·천 배(700~1,800배)이면
    시총(원) 대비 연환산 매출이 1 에서 더 먼 무리가 틀린 쪽이다. 에프알텍 2023Q1(매출 4.9조원 ·
    평소 50억원)도 이것으로 잡힌다. 고치지(환산하지) 않고 빈칸 — 다른 원천(네이버 원화)이 채운다.
    중앙값 다수결은 쓰지 않는다 — 두산밥캣은 틀린 행(11)이 맞는 행(5)보다 많다."""
    if 'revenue' not in out.columns:
        return
    for sym, g in out.groupby('sym'):
        cap = mc.get(str(sym))
        r = g['revenue'].where(g['revenue'] > 0).dropna()
        if not cap or cap <= 0 or len(r) < 4:
            continue
        ann = r * np.where(g.loc[r.index, 'q'] == 4, 1.0, 4.0)       # q=4 는 연간 합계
        lv = np.log10(ann).sort_values()
        gaps = lv.diff()
        k = gaps.idxmax() if gaps.notna().any() else None
        if k is None or gaps[k] < 2.3:          # 200배 미만 틈은 계단이 아니다
            continue
        cut = lv[k]
        lo, hi = lv[lv < cut], lv[lv >= cut]
        #   배율은 **시기가 가까운 행끼리** 잰다 — 전 기간 중앙값끼리 재면 성장분이 섞여
        #   두산밥캣 달러(2023~)↔원화(2016~)가 660배로 나와 환율(≈1,300)과 안 맞는다.
        yr = g['year'].astype(float)
        a_lo, a_hi = (lo, hi) if len(lo) <= len(hi) else (hi, lo)          # 적은 무리 기준으로 이웃을 찾는다
        y0, y1 = yr[a_lo.index].min() - 2, yr[a_lo.index].max() + 2
        near = a_hi[(yr[a_hi.index] >= y0) & (yr[a_hi.index] <= y1)]
        if not len(near):
            continue
        ratio = 10 ** abs(near.median() - a_lo.median())
        if not (FX_BAND[0] <= ratio <= FX_BAND[1]):
            continue
        d_lo, d_hi = abs(lo.median() - np.log10(cap)), abs(hi.median() - np.log10(cap))
        bad_rows = lo.index if d_lo > d_hi else hi.index
        for i in bad_rows:
            for c in FLOW:
                if c in out.columns and pd.notna(out.at[i, c]):
                    gone.append(dict(sym=str(sym), year=int(out.at[i, 'year']), q=int(out.at[i, 'q']), col=c,
                                     value=float(out.at[i, c]), ratio=round(float(ratio), 1),
                                     why='통화·단위 계단(같은 종목 두 무리 배율 ≈ 환율·천 배)'))
                    out.at[i, c] = np.nan


def scrub(df: pd.DataFrame, marcap: dict | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """불가능한 값을 NaN 으로. (정리된 표, 지운 칸 목록) — 원본 df 는 건드리지 않는다.
    ① 원천 간 통화 섞임 → ③ 1만원 미만 손익 → ④ 통화·단위 계단 → ② 종목 안 1,000배 이상치(중앙값이 바뀌면 다시 — 변화가 없을 때까지)."""
    if df is None or df.empty:
        return df, []
    out = df.copy()
    gone: list[dict] = []
    mc = _marcap() if marcap is None else marcap
    _currency_mix(out, gone, mc)
    _tiny(out, gone)
    _level_shift(out, gone, mc)
    for _ in range(6):
        k = len(gone)
        _outliers(out, gone)
        if len(gone) == k:
            break
    return out, gone


def _outliers(out: pd.DataFrame, gone: list):
    n_by = out.groupby('sym')['sym'].transform('size')
    for c in COLS_BIG:
        if c not in out.columns:
            continue
        a = out[c].abs()
        med = a.where(a > 0).groupby(out['sym']).transform('median')
        r = a / med
        bad = (n_by >= 4) & (a > 0) & (r > RATIO)
        if c in COLS_SMALL:
            bad |= (n_by >= 4) & (a > 0) & (r < 1 / RATIO)
        if c == 'revenue':
            bad |= a > REV_CAP
        for i in out.index[bad.fillna(False)]:
            gone.append(dict(sym=str(out.at[i, 'sym']), year=int(out.at[i, 'year']), q=int(out.at[i, 'q']),
                             col=c, value=float(out.at[i, c]),
                             ratio=None if not np.isfinite(r.at[i]) else round(float(r.at[i]), 1),
                             why='종목 중앙값 대비 1,000배 이상' if c != 'revenue' or a.at[i] <= REV_CAP else '매출 1,000조원 초과'))
        out.loc[bad.fillna(False), c] = np.nan


def scrub_and_log(df: pd.DataFrame, log_path: str = LOG) -> pd.DataFrame:
    """정리하고 지운 칸을 누적 기록한다(같은 칸은 한 번만). 기록은 감사용 — 화면은 빈칸('-')만 본다."""
    clean, gone = scrub(df)
    if gone:
        try:
            old = json.load(open(log_path, encoding='utf-8')) if os.path.exists(log_path) else []
        except Exception:
            old = []
        key = {(o['sym'], o['year'], o['q'], o['col']) for o in old}
        old += [g for g in gone if (g['sym'], g['year'], g['q'], g['col']) not in key]
        old.sort(key=lambda o: (o['sym'], o['year'], o['q'], o['col']))
        json.dump(old, open(log_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print(f'🧹 단위 오류 {len(gone)}칸 → 빈칸 (기록 {os.path.basename(log_path)})', flush=True)
    return clean


if __name__ == '__main__':      # python kr_fund_guard.py — 저장된 parquet 를 한 번 정리
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'kr_fundamentals_q.parquet')
    d = pd.read_parquet(p)
    c = scrub_and_log(d)
    c.to_parquet(p, index=False)
    print(f'{p} — {len(c):,}행 (행은 지우지 않는다, 칸만 비운다)')
