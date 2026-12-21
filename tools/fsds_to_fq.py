"""미국 분기 재무를 SEC 일괄(FSDS)로 덮는다 (2026-12-20 · P6 — 차니 결정 'SEC 일괄로 교체').

leaders_build 는 회사별 companyfacts API 로 `data/leaders_cache/fq_{sym}.csv` 를 만들고, factor_weekly 가 그걸 읽는다.
이 도구는 그 파일을 **SEC Financial Statement Data Sets**(Release sec-fsds `fsds_q.parquet`, 2009~) 값으로 덮는다:
  · 같은 분기(기간 끝 ±15일 — companyfacts 는 실제 회계 주말 2024-09-28, FSDS 는 월말 09-30)가 FSDS 에 있으면
    **FSDS 값이 이긴다**(공시일 기준 · 수정 제출 전 첫 값 · 태그 후보가 넓다). 그 분기의 filed_at = FSDS known.
  · FSDS 에 없는 분기(가장 최근 분기 등)는 companyfacts 값을 그대로 둔다.
  · FSDS 에만 있는 분기는 새 행으로 넣는다(그래서 2014~17 매출 커버리지가 는다).
leaders_build.fetch_fund 가 120일마다 파일을 companyfacts 로 다시 쓰므로 **매 weekly-accel 에서 팩터 적재 직전에** 돈다.

    python tools/fsds_to_fq.py [--fsds PATH] [--cache DIR]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'data', 'leaders_cache')
FSDS = os.path.join(ROOT, 'data', 'sec_fsds', 'fsds_q.parquet')
MAP = {'revenue': 'revenue', 'gross': 'gross', 'opinc': 'opinc', 'netinc': 'netinc',
       'equity': 'equity', 'liab': 'liabilities'}
TOL = pd.Timedelta(days=15)


def overlay(fq: pd.DataFrame | None, fs: pd.DataFrame) -> pd.DataFrame:
    """fq(companyfacts 한 종목) 위에 fs(FSDS 한 회사)를 덮는다. 둘 다 period_end/ddate 오름차순일 필요 없음."""
    fs = fs.rename(columns=MAP).rename(columns={'ddate': '_fd'})
    fs['_fd'] = pd.to_datetime(fs['_fd']).astype('datetime64[ns]')   # 해상도 통일(ns/us 섞이면 merge_asof MergeError · 12-20)
    fs = fs.sort_values('_fd')
    cols = list(MAP.values())
    if fq is None or fq.empty:
        out = fs.assign(period_end=fs['_fd'].dt.strftime('%Y-%m-%d'),
                        filed_at=pd.to_datetime(fs['known']).dt.strftime('%Y-%m-%d'))
        return out[['period_end', 'filed_at'] + cols]
    fq = fq.copy()
    fq['_pe'] = pd.to_datetime(fq['period_end']).astype('datetime64[ns]')
    fq = fq.sort_values('_pe')
    m = pd.merge_asof(fq, fs[['_fd', 'known'] + cols].rename(columns={c: f'_s_{c}' for c in cols}),
                      left_on='_pe', right_on='_fd', direction='nearest', tolerance=TOL)
    hit = m['_fd'].notna()
    for c in cols:
        if c not in m.columns:
            m[c] = np.nan
        m[c] = m[f'_s_{c}'].where(m[f'_s_{c}'].notna(), m[c])
    m.loc[hit, 'filed_at'] = pd.to_datetime(m.loc[hit, 'known']).dt.strftime('%Y-%m-%d')
    used = set(m.loc[hit, '_fd'])
    extra = fs[~fs['_fd'].isin(used)]
    # FSDS 에만 있는 분기 — companyfacts 분기와 ±15일 안에 겹치면(merge_asof 가 다른 칸에 붙인 경우) 넣지 않는다
    if len(extra):
        near = pd.merge_asof(extra[['_fd']], fq[['_pe']].rename(columns={'_pe': '_x'}).sort_values('_x'),
                             left_on='_fd', right_on='_x', direction='nearest', tolerance=TOL)
        extra = extra[near['_x'].isna().values]
    add = extra.assign(period_end=extra['_fd'].dt.strftime('%Y-%m-%d'),
                       filed_at=pd.to_datetime(extra['known']).dt.strftime('%Y-%m-%d'))
    keep = [c for c in fq.columns if not c.startswith('_')]
    out = pd.concat([m[keep], add[[c for c in ['period_end', 'filed_at'] + cols if c in add.columns]]],
                    ignore_index=True, sort=False)
    out['_pe'] = pd.to_datetime(out['period_end'])
    order = keep + [c for c in cols if c not in keep]
    return out.sort_values('_pe').drop(columns='_pe').reset_index(drop=True)[order]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fsds', default=FSDS)
    ap.add_argument('--cache', default=CACHE)
    a = ap.parse_args()
    if not os.path.exists(a.fsds):
        print(f'::warning title=FSDS 없음::{a.fsds} — companyfacts 그대로 둔다')
        return 0
    sys.path.insert(0, ROOT)
    import leaders_build as LB
    cmap = LB.cikmap()                                   # 티커 → CIK(10자리)
    fs = pd.read_parquet(a.fsds)
    fs['cik'] = fs['cik'].astype(str).str.zfill(10)
    by = {k: g for k, g in fs.groupby('cik')}
    n_sym = n_hit = n_add = 0
    for p in sorted(glob.glob(os.path.join(a.cache, 'fq_*.csv'))):
        sym = os.path.basename(p)[3:-4]
        g = by.get(cmap.get(sym.upper(), ''))
        if g is None:
            continue
        try:
            fq = pd.read_csv(p)
        except Exception:
            fq = None
        n0 = 0 if fq is None else len(fq)
        out = overlay(fq, g.drop(columns=['cik']))
        out.to_csv(p, index=False)
        n_sym += 1
        n_add += len(out) - n0
    info = dict(asof=str(pd.Timestamp.today().date()), syms=n_sym, added_rows=n_add, fsds_ciks=len(by))
    os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
    json.dump(info, open(os.path.join(ROOT, 'results', 'fsds_to_fq.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'FSDS 덮기: {n_sym:,}종 · 새 분기 {n_add:,}행', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
