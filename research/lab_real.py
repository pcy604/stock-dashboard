# -*- coding: utf-8 -*-
"""연구실이 읽는 시장별 전 조합 결과. 한국 63,295개 = **하한가에 잠기면 못 파는** 체결로 다시 잰 값(2026-12-25).

왜: 옛 장부는 손절가를 지나 급락해도 손절가에 팔린 것으로 쳤다. 한국은 하한가에 잠기면 그 값에 못 판다.
    일봉으로 그 주에 실제로 팔 수 있던 값을 계산해 전 조합을 다시 쟀다(연구 브랜치 research/op_turn/).
원천: 프리릴리스 `remeasure-price` 의 remeasure_KR_real.jsonl.gz(전체 성적) · years_KR_real.jsonl.gz(연도별 조각).
  python research/lab_real.py <전체.jsonl.gz> <연도별.jsonl.gz>     → results/lab_real/KR.parquet · KR.json
미국 91,936개(2026-12-26): 매출 자료를 고친 패널로 전체와 연도별을 한 번에 쟀다(full_US.jsonl.gz) — 같은 파일을 두 번 준다.
  python research/lab_real.py full_US.jsonl.gz full_US.jsonl.gz US
팩터 1개 × 신호 1개(2026-12-26): 한 개도 재지 않았던 조합 2,088칸씩을 같은 방식으로 재서 **덧붙인다**(있던 줄은 그대로).
  python research/lab_real.py add pairs_KR.jsonl.gz KR
"""
import gzip
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'research')]
OUT = os.path.join(ROOT, 'results', 'lab_real')


def main(full, years, mk='KR', add=False):
    import exhaustive_years as Y
    rd = lambda p: {r['uid']: r for r in map(json.loads, gzip.open(p, 'rt', encoding='utf-8'))}
    A, B = rd(full), rd(years)
    b0 = f'p3|0|{mk}|base'
    meta = next(r['meta'] for r in map(json.loads, gzip.open(years, 'rt', encoding='utf-8')) if r.get('meta'))
    err = [u for u, r in A.items() if r.get('CAGR') is None]
    B = {u: r for u, r in B.items() if r.get('y')}          # 한 파일에 전체 성적만 있는 줄도 있다
    miss = [u for u, r in A.items() if u not in B and (u == b0 or (r.get('매도') or 0) >= 30)]
    if err or miss:
        sys.exit(f'빈 칸이 있다 — 오류 {len(err)} · 연도별 없음 {len(miss)}. 저장하지 않는다')
    ys, uids = meta['years'], sorted(A)
    V = np.array([[B[u]['y'][str(y)] for y in ys] if u in B else np.zeros((len(ys), 5), int) for u in uids], dtype='int16')
    has = np.array([u in B for u in uids])
    S = {c: V[:, :, j] for j, c in enumerate(Y.COLS)}
    c, d, n = Y.period(S, ys, ys[0], ys[-1], Y.span_days(meta, ys[0], ys[-1]))
    f = lambda k: np.array([np.nan if A[u].get(k) is None else A[u][k] for u in uids], float)
    bad = has & ((abs(c - f('CAGR')) > .03) | (abs(d - f('MDD')) > .03) | (n != np.nan_to_num(f('매도'))))          # 한 번도 안 판 칸은 매도가 빈칸이다 = 0건
    if bad.any():
        sys.exit(f'연도별 조각이 전체 성적과 다른 칸 {bad.sum()}개 — 저장하지 않는다: {[uids[i] for i in np.flatnonzero(bad)[:3]]}')
    g = lambda k: np.array([(A[u].get('장세') or {}).get(k, np.nan) for u in uids], float)
    df = pd.DataFrame({'uid': uids, 'has_y': has, **{k: f(k).round(4) for k in ('CAGR', 'MDD', 'Sharpe', '승률', '매도', '점수')},
                       **{f'장세_{k}': g(k) for k in ('상승', '횡보', '하락')},
                       **{f'{k}{y}': S[k][:, i] for k in Y.COLS for i, y in enumerate(ys)}})
    bb = {k: np.array([[meta['bench'][str(y)][j] for y in ys]]) for j, k in enumerate(('r', 'hi', 'lo', 'dd'))}
    bc, bd, _ = Y.period(dict(bb, n=np.zeros((1, len(ys)), int)), ys, ys[0], ys[-1], Y.span_days(meta, ys[0], ys[-1]))
    meta.update(market=mk, made=pd.Timestamp.now('UTC').strftime('%Y-%m-%d %H:%M UTC'), cells=len(uids), start=meta['base'][str(ys[0])],
                end=meta['last'][str(ys[-1])], BM_CAGR=round(float(bc[0]), 2), BM_MDD=round(float(bd[0]), 2))
    if add:                                              # 같은 자료·같은 기간으로 잰 것만 이어 붙인다
        old, m0 = pd.read_parquet(os.path.join(OUT, mk + '.parquet')), json.load(open(os.path.join(OUT, mk + '.json'), encoding='utf-8'))
        w = old[old['uid'] == b0].iloc[0]
        x = df[df['uid'] == b0].iloc[0]
        if any(m0[k] != json.loads(json.dumps(meta))[k] for k in ('years', 'bench', 'base', 'last')) or not all(w[c] == x[c] for c in df.columns if df[c].dtype != float):
            sys.exit('기준 규칙이나 지수의 값이 있던 파일과 다르다 — 자료가 다른 것이니 붙이지 않는다')
        df = df[~df['uid'].isin(set(old['uid']))]
        print(f'덧붙임 {len(df):,}개 (있던 {len(old):,}개)')
        df = pd.concat([old, df[old.columns].astype(old.dtypes)], ignore_index=True).sort_values('uid', ignore_index=True)
        uids, has = list(df['uid']), df['has_y'].to_numpy()
        meta['cells'] = len(uids)
    os.makedirs(OUT, exist_ok=True)
    df.to_parquet(os.path.join(OUT, mk + '.parquet'), index=False, compression='zstd')
    json.dump(meta, open(os.path.join(OUT, mk + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"저장 {len(uids):,}개 · 연도별 {has.sum():,}개 전부 일치 · 지수 {meta['BM_CAGR']}/{meta['BM_MDD']} · "
          f"{os.path.getsize(os.path.join(OUT, mk + '.parquet')) / 1e6:.1f}MB")


if __name__ == '__main__':
    main(sys.argv[2], sys.argv[2], sys.argv[3], add=True) if sys.argv[1] == 'add' else main(*sys.argv[1:])
