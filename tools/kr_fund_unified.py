"""한국 분기 재무 **통합 원장** (2026-12-20 · P6 패널 통합 — 차니 결정: 2000년~ · 상장폐지 포함).

왜 — 백테스트 패널(research/quant_panel.kr)은 `data/kr_fundamentals_q.parquet` 하나만 읽었다.
그 파일은 **지금 상장된 종목 · 2016~** 위주라, 가격은 상폐 종목까지 있는데(KRX 일별 원본)
재무가 비어 상폐 종목이 재무 조건에서 전부 탈락했다 → 생존편향. 2015 이전 재무는 아예 없었다.

원천 세 개를 한 표로 — 같은 (종목, 연도, 분기)가 겹치면 **위가 이긴다**:
  1. cur   `data/kr_fundamentals_q.parquet`      — 지금 화면이 쓰는 정본(DART + 네이버 보충) · 2016~
  2. multi Release kr-bulk `multi_acnt.parquet`   — DART 다중회사 주요계정 API · 2015~ · 상폐 1,257사 포함 · 접수일 있음
  3. hist  Release kr-bulk `dart_hist_parsed.parquet` — 공시 원문(document.xml) 파싱 · 1999~2016 · 접수일 있음
          (2015~16 겹침 검증: 매출 일치 96~99% — 2026-12-20 이 파일을 만들며 다시 잼)

규칙(전부 기존 파일과 같은 약속):
  - q=1~3 은 그 분기 3개월 값, **q=4 는 연간 합계**(패널이 kr_quarterize 로 분기화한다).
  - 12월 결산만(사업보고서 YYYY.12 · 분기 03/09 · 반기 06). 다른 결산월은 버린다(CLAUDE.md — 미래 분기가 생긴다).
  - 통화 = 원화만(외국 상장사 DART 는 달러·위안 — 12-20 950190 사고). 연결(CFS) 우선, 없으면 개별(OFS).
  - known = 접수일 **다음 날**(그날 장중엔 모른다). cur 행은 접수일이 없으면 다른 원천의 같은 칸 접수일을 빌린다.
  - 끝에 `kr_fund_guard.scrub` — 단위 오류 칸은 빈칸.

    python tools/kr_fund_unified.py [--dl DIR]   # DIR 에 multi_acnt·dart_hist_parsed 가 있으면 받지 않는다
산출: data/kr_fund_unified.parquet · results/kr_fund_unified_info.json(원천별 행·종목·기간)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, 'data', 'kr_fund_unified.parquet')
INFO = os.path.join(ROOT, 'results', 'kr_fund_unified_info.json')
CUR = os.path.join(ROOT, 'data', 'kr_fundamentals_q.parquet')
FLOW = ['revenue', 'op_income', 'net_income']
BAL = ['assets', 'liabilities', 'equity']
VALS = FLOW + BAL
KEY = ['sym', 'year', 'q']
# 2026-12-23 — 공시 원문 파싱이 손익계산서의 **주석 번호**(28 · '23,38'→2338)를 금액으로 읽은 칸이 있다
#   (삼성증권 2014~16 순이익 22원 → PER 1,600억 배가 61주). 상장사 분기 손익이 10만원 미만일 수는 없다 → 빈칸.
NOTE_MAX = 1e5
REPRT_Q = {'11013': 1, '11012': 2, '11014': 3, '11011': 4}
ACCT = {'매출액': 'revenue', '영업이익': 'op_income', '영업이익(손실)': 'op_income',
        '당기순이익(손실)': 'net_income', '당기순이익': 'net_income',
        '자산총계': 'assets', '부채총계': 'liabilities', '자본총계': 'equity'}


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(',', '', regex=False).str.strip(), errors='coerce')


def _known(d8: pd.Series) -> pd.Series:
    return pd.to_datetime(d8.astype(str).str[:8], format='%Y%m%d', errors='coerce') + pd.Timedelta(days=1)


def _pick_fs(df: pd.DataFrame) -> pd.DataFrame:
    """같은 칸에 CFS·OFS 가 다 있으면 CFS(연결)."""
    df = df.assign(_r=df['fs_div'].map({'CFS': 0, 'OFS': 1}).fillna(2))
    return df.sort_values('_r').drop_duplicates(KEY, keep='first').drop(columns='_r')


def load_multi(path: str) -> pd.DataFrame:
    m = pd.read_parquet(path, columns=['rcept_no', 'reprt_code', 'bsns_year', 'stock_code', 'fs_div',
                                       'account_nm', 'thstrm_dt', 'thstrm_amount', 'currency', 'ord'])
    m = m[m['currency'].eq('KRW') & m['account_nm'].isin(ACCT) & m['stock_code'].astype(str).str.fullmatch(r'\d{6}')]
    m = m.assign(sym=m['stock_code'].astype(str), year=pd.to_numeric(m['bsns_year'], errors='coerce'),
                 q=m['reprt_code'].map(REPRT_Q), col=m['account_nm'].map(ACCT), v=_num(m['thstrm_amount']),
                 o=pd.to_numeric(m['ord'], errors='coerce'))
    # 12월 결산: 당기 기간 끝 월 = 분기×3 (사업보고서 12월)
    #   BS 는 '2026.03.31 현재', IS 는 '2026.01.01 ~ 2026.03.31' — **마지막 날짜**가 기간 끝이다(12-20: '$' 로 묶어 BS 가 전부 빠졌었다)
    mm = m['thstrm_dt'].astype(str).str.extract(r'(\d{4})\.(\d{2})\.\d{2}(?!.*\d{4}\.\d{2}\.\d{2})')
    end_m = pd.to_numeric(mm[1], errors='coerce')
    m = m[m['q'].notna() & m['year'].notna() & (end_m == m['q'] * 3)]
    # 한 보고서 안 같은 계정 여러 줄(지배·비지배 등) → 첫 줄(ord 가장 작은 것)
    m = m.sort_values('o').drop_duplicates(['sym', 'year', 'q', 'fs_div', 'col'], keep='first')
    w = m.pivot_table(index=['sym', 'year', 'q', 'fs_div'], columns='col', values='v', aggfunc='first').reset_index()
    kn = m.groupby(['sym', 'year', 'q', 'fs_div'])['rcept_no'].min().reset_index()
    w = w.merge(kn, on=['sym', 'year', 'q', 'fs_div'])
    w['known'] = _known(w['rcept_no'])
    w = _pick_fs(w)
    w['year'], w['q'] = w['year'].astype(int), w['q'].astype(int)
    w['src'] = 'multi'
    return w[[c for c in KEY + VALS + ['fs_div', 'known', 'src'] if c in w.columns]]


def load_hist(path: str) -> pd.DataFrame:
    h = pd.read_parquet(path)
    x = h['report_nm'].astype(str).str.extract(r'^(\S+)\s*\((\d{4})\.(\d{2})\)')
    h = h.assign(kind=x[0], year=pd.to_numeric(x[1], errors='coerce'), mm=pd.to_numeric(x[2], errors='coerce'))
    h = h[h['mm'].isin([3, 6, 9, 12]) & h['stock_code'].astype(str).str.fullmatch(r'\d{6}')]
    # 외국 상장사(9xxxxx 7종)는 뺀다 — 원문 파싱에는 통화 칸이 없어 달러·위안과 원화가 섞인다(12-20 실측 900140·950130)
    h = h[~h['stock_code'].astype(str).str.startswith('9')]
    h = h[~((h['kind'] == '사업보고서') & (h['mm'] != 12))]          # 12월 결산만
    h['q'] = np.where(h['kind'] == '사업보고서', 4, h['mm'] // 3).astype(int)
    h = h[~((h['kind'] != '사업보고서') & (h['q'] == 4))]            # 분기보고서(12월)는 없다 — 결산월 다른 회사
    rows = []
    for fs in ('CFS', 'OFS'):
        mul = pd.to_numeric(h[f'{fs}_mul'], errors='coerce').fillna(1)
        part = pd.DataFrame({'sym': h['stock_code'].astype(str), 'year': h['year'].astype(int), 'q': h['q'],
                             'revenue': _num(h[f'{fs}_rev']) * mul, 'op_income': _num(h[f'{fs}_op']) * mul,
                             'net_income': _num(h[f'{fs}_ni']) * mul, 'fs_div': fs,
                             'known': _known(h['rcept_dt']), 'rcept_no': h['rcept_no'].astype(str)})
        part[FLOW] = part[FLOW].mask(part[FLOW].abs().gt(0) & part[FLOW].abs().lt(NOTE_MAX))
        rows.append(part[part[FLOW].notna().any(axis=1)])
    w = pd.concat(rows, ignore_index=True)
    # 정정공시가 여러 번이면 **처음 접수된 것**(그때 알 수 있던 값) — 뒤 정정본은 미래 정보다
    w = w.sort_values(['known', 'rcept_no']).drop_duplicates(KEY + ['fs_div'], keep='first')
    w = _pick_fs(w)
    w['src'] = 'hist'
    return w[KEY + FLOW + ['fs_div', 'known', 'src']]


def load_cur(path: str = CUR) -> pd.DataFrame:
    c = pd.read_parquet(path)
    c['sym'] = c['sym'].astype(str).str.zfill(6)
    c['src'] = 'cur'
    return c


def build(multi: pd.DataFrame, hist: pd.DataFrame, cur: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    parts = [cur.assign(_p=0), multi.assign(_p=1), hist.assign(_p=2)]
    allr = pd.concat(parts, ignore_index=True, sort=False)
    for col in VALS:                                  # 어느 원천에도 없는 열(대차 등)도 빈 열로 — 아래 채우기가 죽지 않게
        if col not in allr.columns:
            allr[col] = np.nan
    # 접수일 — cur 은 접수일이 없다 → 다른 원천의 같은 칸 중 **가장 이른** 접수일을 빌린다
    kn = allr.dropna(subset=['known']).groupby(KEY)['known'].min().rename('known_any')
    out = allr.sort_values('_p').drop_duplicates(KEY, keep='first').merge(kn, on=KEY, how='left')
    out['known'] = out['known'].fillna(out['known_any'])
    # cur 이 비워 둔 칸(대차 잔액 등)은 아래 원천에서 채운다 — 같은 보고서의 값이라 섞여도 시점이 같다
    for col in VALS:
        if col not in out.columns:
            out[col] = np.nan
        fill = allr[allr['_p'] > 0].dropna(subset=[col]).sort_values('_p').drop_duplicates(KEY)[KEY + [col]]
        out = out.merge(fill.rename(columns={col: f'_{col}'}), on=KEY, how='left')
        out[col] = out[col].fillna(out.pop(f'_{col}'))
    out = out.drop(columns=['_p', 'known_any', 'rcept_no'], errors='ignore')
    import kr_fund_guard
    out = kr_fund_guard.scrub_and_log(out)
    out = out.sort_values(KEY).reset_index(drop=True)
    info = {'rows': int(len(out)), 'syms': int(out['sym'].nunique()),
            'years': [int(out['year'].min()), int(out['year'].max())],
            'by_src': {s: dict(rows=int((out['src'] == s).sum()), syms=int(out.loc[out['src'] == s, 'sym'].nunique()))
                       for s in ('cur', 'multi', 'hist')},
            'known_real': round(float(out['known'].notna().mean()), 4),
            'hist_rows_in': int(len(hist)), 'multi_rows_in': int(len(multi))}
    return out, info


def _dl(name: str, d: str) -> str:
    p = os.path.join(d, name)
    if not os.path.exists(p):
        os.makedirs(d, exist_ok=True)
        subprocess.run(['gh', 'release', 'download', 'kr-bulk', '-p', name, '-D', d, '--clobber'], check=True)
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dl', default=os.path.join(ROOT, 'data', 'kr_bulk'))
    a = ap.parse_args()
    multi = load_multi(_dl('multi_acnt.parquet', a.dl))
    hist = load_hist(_dl('dart_hist_parsed.parquet', a.dl))
    out, info = build(multi, hist, load_cur())
    info['asof'] = str(pd.Timestamp.today().date())
    out.to_parquet(OUT, index=False, compression='zstd')
    os.makedirs(os.path.dirname(INFO), exist_ok=True)
    json.dump(info, open(INFO, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False))


if __name__ == '__main__':
    main()
