# -*- coding: utf-8 -*-
"""'보유 기간별 수익률' 화면 자료(data/research/hold_map.json)를 만든다.

  python tools/hold_map.py KR=동일가중.parquet,시총비중.parquet US=동일가중.parquet,시총비중.parquet 2026-12-07
입력 = 연구 브랜치 research/redesign/hold_ret.py 의 출력(팩터·구간·보유 주별 평균 수익률, 같은 주의 지수 평균). 종목별 값은 담지 않는다.
"""
import json
import sys

import pandas as pd

H = [1, 2, 4, 8, 13, 26, 52, 104]
FEW = 10                                                      # 평균 종목 수가 이보다 적은 구간은 몇 종목에 좌우돼 싣지 않는다


def pack(d: pd.DataFrame, w: pd.DataFrame) -> dict:
    g = lambda q, c: [round(float(q[c][r]), 2) if r in q.index else None for r in H]
    one = lambda f: d[d['f'] == f].set_index('R')
    d = d.merge(w[['f', 'j', 'R', 'ret']], on=['f', 'j', 'R'], suffixes=('', '_w'))      # ret_w = 시총 비중으로 샀을 때
    out = {'avg': g(one('전체'), 'ret'), 'avg_w': g(one('전체'), 'ret_w'), 'idx': g(one('지수'), 'ret'), 'f': {}}
    for f, z in d[~d['f'].isin(['전체', '지수']) & (d['hold'] >= FEW)].groupby('f', sort=False):
        out['f'][f] = {str(int(j)): [g(q.set_index('R'), 'ret'), g(q.set_index('R'), 'ix'), g(q.set_index('R'), 'ret_w')] for j, q in z.groupby('j')}
    return out


if __name__ == '__main__':
    m = {k: pack(*map(pd.read_parquet, p.split(','))) for k, p in (a.split('=', 1) for a in sys.argv[1:-1])}
    with open('data/research/hold_map.json', 'w', encoding='utf-8') as f:
        json.dump({'asof': sys.argv[-1], 'weeks': H, 'few': FEW, **m}, f, ensure_ascii=False, separators=(',', ':'))
