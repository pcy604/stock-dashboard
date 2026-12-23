# -*- coding: utf-8 -*-
"""한 번 튄 종목인가, 반복해서 오르는 종목인가 — 최근 12주 동안 주간 상승률 상위에 몇 번 들었나.
시세 = Yahoo 묶음 일봉. 대상 = results/returns.json 의 종목(한국 1,000억원+, 미국 3억달러+, 오늘 기준이라 그 사이 빠진 회사는 없다).
출력 results/weekly_top.json: {asof, weeks, KR|US: {n, top20: {주: [코드]}, stocks: {코드: [상위20 횟수, 상위20% 횟수, 52주 최고 종가 대비 %]}}}"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 12


def fetch(syms: list) -> dict:
    for host in ('query1', 'query2'):
        try:
            r = requests.get(f'https://{host}.finance.yahoo.com/v8/finance/spark', params={'symbols': ','.join(syms), 'range': '1y', 'interval': '1d'}, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
            r.raise_for_status()
            return {k: pd.Series(v['close'], index=pd.to_datetime(v['timestamp'], unit='s').normalize(), dtype=float).dropna() for k, v in r.json().items() if v.get('timestamp') and v.get('close')}
        except Exception:
            continue
    return {}


def summarize(px: pd.DataFrame, today, n: int = N) -> dict:
    """px = 날짜 × 코드 종가. 끝난 주(금요일이 지난 주)만 센다."""
    wk = px.resample('W-FRI').last()
    wk = wk[wk.index < pd.Timestamp(today)]
    r = wk.pct_change(fill_method=None).iloc[-n:] * 100
    rk = r.rank(axis=1, ascending=False, method='first')
    big = r.rank(axis=1, ascending=False, pct=True) <= .2
    hi = (px.ffill().iloc[-1] / px.max() - 1) * 100
    cnt = r.notna().sum()
    return {'n': int(r.iloc[-1].notna().sum()), 'top20': {str(d.date()): list(x.nsmallest(20).index) for d, x in rk.iterrows()},
            'stocks': {s: [int((rk[s] <= 20).sum()), int(big[s].sum()), round(float(hi[s]), 1)] for s in px if cnt[s] == n}}


def main():
    st = json.load(open(os.path.join(ROOT, 'results', 'returns.json'), encoding='utf-8'))['stocks']
    mk = {str(s['sym']): s['market'] for s in st}
    ls = pd.read_csv(os.path.join(ROOT, 'data', 'krx_listing_last.csv'), dtype=str)
    c, m = next(x for x in ls if x in ('Code', 'Symbol')), next(x for x in ls if x in ('Market', 'MarketId'))
    kq = {a for a, b in zip(ls[c], ls[m]) if 'KOSDAQ' in str(b).upper() or b == 'KSQ'}
    y = {(s + ('.KQ' if s in kq else '.KS') if k == 'KR' else s.replace('.', '-')): s for s, k in mk.items()}
    ks = list(y)
    got = {}
    with ThreadPoolExecutor(8) as ex:
        for d in ex.map(fetch, [ks[i:i + 20] for i in range(0, len(ks), 20)]):
            got.update({y[k]: v for k, v in d.items() if k in y})
    today = pd.Timestamp.now(tz='UTC').tz_localize(None).normalize()
    out = {'asof': str(today.date())}
    for k in ('KR', 'US'):
        x = {s: v for s, v in got.items() if mk[s] == k}
        want = sum(v == k for v in mk.values())
        if len(x) < want * .9:
            print(f'::error::weekly_top {k} {len(x)}/{want} 종목만 받음 — 저장하지 않는다')
            sys.exit(1)
        out[k] = summarize(pd.DataFrame({s: v[~v.index.duplicated(keep='last')] for s, v in x.items()}), today)
        out['weeks'] = list(out[k]['top20'])
        print(k, len(x), '/', want, out[k]['n'])
    json.dump(out, open(os.path.join(ROOT, 'results', 'weekly_top.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
