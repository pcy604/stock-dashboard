# -*- coding: utf-8 -*-
"""'보유 기간별 수익률' 화면 자료(data/research/hold_map.json)를 만든다.

  python tools/hold_map.py KR=동일가중.parquet,시총비중.parquet,낙폭.parquet US=동일가중.parquet,시총비중.parquet,낙폭.parquet 2026-12-07
신호(흑자 전환·52주 신고가처럼 해당/해당 안 함으로 나뉘는 것)까지 넣으려면 시장마다 신호용 파일 셋을 뒤에 더 적는다(자료는 research/redesign/sig_data.py, 구간 0 = 해당 · 1 = 해당 안 함).
입력 = 연구 브랜치 research/redesign/hold_ret.py(팩터·구간·보유 주별 평균 수익률, 같은 주의 지수 평균)와 hold_mdd_day.py(매일 종가로 잰 보유 중 최대 낙폭)의 출력. 종목별 값은 담지 않는다.
"""
import json
import sys

import pandas as pd

H = [1, 2, 4, 8, 13, 26, 52, 104]
FEW = 10                                                      # 평균 종목 수가 이보다 적은 구간은 몇 종목에 좌우돼 싣지 않는다


def market(*a) -> dict:
    """앞의 셋 = 팩터, 뒤의 셋 = 신호. 전 종목·지수 값이 두 묶음에서 같아야 한다(같은 주·같은 대상)."""
    out = pack(*a[:3])
    if len(a) > 3:
        s = pack(*a[3:])
        assert all(s[k] == out[k] for k in out if k != 'f'), '신호 자료의 전 종목·지수 값이 팩터 자료와 다릅니다'
        out['s'] = s['f']
    return out


def pack(d: pd.DataFrame, w: pd.DataFrame, x: pd.DataFrame) -> dict:
    g = lambda q, c: [round(float(q[c][r]), 2) if r in q.index else None for r in H]
    one = lambda f: d[d['f'] == f].set_index('R')
    d = d.merge(w[['f', 'j', 'R', 'ret']], on=['f', 'j', 'R'], suffixes=('', '_w'))      # ret_w = 시총 비중으로 샀을 때
    med = ['ret_m', 'ix_m', 'mdd_m', 'dx_m']                                             # 매주 매수한 결과들의 가운데 값
    for k, c in ((0, 'mdd'), (1, 'mdd_w')):
        d = d.merge(x[x['w'] == k][['f', 'j', 'R', 'mdd', 'dx', *med]].rename(columns={'mdd': c, 'dx': f'dx{k}', **{q: f'{q}{k}' for q in med}}), on=['f', 'j', 'R'])
    out = {'avg': g(one('전체'), 'ret'), 'avg_w': g(one('전체'), 'ret_w'), 'idx': g(one('지수'), 'ret'), 'mdd': g(one('전체'), 'mdd'), 'mdd_w': g(one('전체'), 'mdd_w'), 'idx_mdd': g(one('지수'), 'mdd'),
           'med': [g(one('전체'), c) for c in ('ret_m0', 'ret_m1', 'mdd_m0', 'mdd_m1')], 'idx_med': [g(one('지수'), c) for c in ('ix_m0', 'dx_m0')], 'f': {}}
    for f, z in d[~d['f'].isin(['전체', '지수']) & (d['hold'] >= FEW)].groupby('f', sort=False):
        out['f'][f] = {str(int(j)): [g(q.set_index('R'), c) for c in ('ret', 'ix', 'ret_w', 'mdd', 'dx0', 'mdd_w', 'ret_m0', 'ix_m0', 'ret_m1', 'mdd_m0', 'dx_m0', 'mdd_m1')] for j, q in z.groupby('j')}
    return out


if __name__ == '__main__':
    m = {k: market(*map(pd.read_parquet, p.split(','))) for k, p in (a.split('=', 1) for a in sys.argv[1:-1])}
    with open('data/research/hold_map.json', 'w', encoding='utf-8') as f:
        json.dump({'asof': sys.argv[-1], 'weeks': H, 'few': FEW, **m}, f, ensure_ascii=False, separators=(',', ':'))
