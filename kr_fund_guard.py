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


def scrub(df: pd.DataFrame, marcap: dict | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """불가능한 값을 NaN 으로. (정리된 표, 지운 칸 목록) — 원본 df 는 건드리지 않는다.
    ① 원천 간 통화 섞임 → ② 종목 안 1,000배 이상치(중앙값이 바뀌면 다시 — 변화가 없을 때까지)."""
    if df is None or df.empty:
        return df, []
    out = df.copy()
    gone: list[dict] = []
    _currency_mix(out, gone, _marcap() if marcap is None else marcap)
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
