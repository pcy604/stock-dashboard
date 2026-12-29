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
저장(2026-12-26, 100만 줄에 가까워져서): 팩터 3개 이상인데 매도 30건이 안 되는 줄은 화면에 성적으로 나오지 않는다 → 파일에는 **개수만**(json 의 thin).
  팩터 4개부터는 조각 파일 {시장}_{tag}.parquet 로 나눈다(GitHub 파일 한도 100MB · 늘릴 때 앞 조각을 다시 올리지 않게). 원본 전체는 프리릴리스에 그대로 있다.
한국 배당 포함(2026-12-27): 저장된 전략 444,850개를 배당을 넣은 주가표와 코스피로 다시 쟀다(research 브랜치 kr_dividend/).
  python research/lab_real.py redo div_KR_all.jsonl.gz KR   (매도 30건이 안 돼 개수만 있던 조합은 다시 재지 않았다 — 그 수를 이어 적는다)
순위 기준 = 시장 전체(2026-12-28): 백분율 조건과 다른 조건을 섞은 전략만 다시 재서 그 줄을 **바꿔 넣는다**(나머지는 그대로. 옛 값은 깃 기록 18ed7ad 의 results/lab_real 에 그대로 있다).
  python research/lab_real.py put pctmkt_KR.jsonl.gz KR
성적 = 자료가 있는 첫 해부터, 같은 기간의 지수와(2026-12-26, lab_start.py). 있던 파일에 적용: python research/lab_real.py fair US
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


NF = {'2b': 3, '2c': 3, '2d': 4, '2e': 5, '2f': 6}          # 이 표식은 팩터 3개 이상
MIN = 30                                                     # 매도가 이보다 적은 3개 이상 조합은 개수만


def tags(uid):
    return pd.Series(uid).str.extract(r'^[^|]*\|([^|]*)\|', expand=False)


def files(mk):
    """[본 파일, 4팩터, 5팩터, …] 가운데 있는 것."""
    return [p for p in [os.path.join(OUT, f'{mk}.parquet')] + [os.path.join(OUT, f'{mk}_{t}.parquet') for t in ('2d', '2e', '2f')] if os.path.exists(p)]


def read(mk):
    return pd.concat([pd.read_parquet(p) for p in files(mk)], ignore_index=True)


def write(df, meta, mk):
    """얇은 줄은 개수로 바꾸고 조각별로 저장한다. 내용이 같은 조각은 다시 쓰지 않는다(깃 이력이 커지지 않게)."""
    t = tags(df['uid'])
    out = (t.isin(NF) & (df['매도'].fillna(0) < MIN)).to_numpy()
    thin = dict(meta.get('thin') or {})
    for k, n in t[out].value_counts().items():
        thin[k] = thin.get(k, 0) + int(n)
    df, t = df[~out], t[~out]
    meta['thin'], meta['cells'] = dict(sorted(thin.items())), len(df) + sum(thin.values())
    os.makedirs(OUT, exist_ok=True)
    for k in ['', '2d', '2e', '2f']:
        d = df[t.eq(k).to_numpy() if k else ~t.isin(['2d', '2e', '2f']).to_numpy()].sort_values('uid', ignore_index=True)
        p = os.path.join(OUT, mk + (f'_{k}' if k else '') + '.parquet')
        if len(d) and not (os.path.exists(p) and pd.read_parquet(p).equals(d)):
            d.to_parquet(p, index=False, compression='zstd')
    json.dump(meta, open(os.path.join(OUT, mk + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return df


def fair(df, meta, mk):
    """성적을 '자료가 있는 첫 해부터' 로 바꾸고 같은 기간의 지수를 줄마다 적는다(lab_start). 연도별 조각에서만 계산하므로 몇 번 불러도 같다."""
    import exhaustive_years as Y
    import lab_start as L
    ys, df = meta['years'], df.reset_index(drop=True)
    y0 = np.array([L.of_uid(u) for u in df['uid']], 'int16')
    c, d, n, bc, bd = L.cut(Y, {k: df[[f'{k}{y}' for y in ys]].to_numpy() for k in L.COLS}, meta, y0)
    has = df['has_y'].to_numpy()
    late = y0 > ys[0]
    if 'y0' not in df:                                   # 샤프 = 현금으로 논 해를 뺀 값(수익·변동이 0 인 구간을 빼면 1/√(남은 비율) 배) · 장세 초과는 기간이 달라 비운다
        df['Sharpe'] = (df['Sharpe'] / np.sqrt(np.clip((ys[-1] + 1 - y0) / (ys[-1] + 1 - ys[0]), .01, 1))).round(4)
        df.loc[late, ['장세_상승', '장세_횡보', '장세_하락']] = np.nan
    for k, v in (('CAGR', c), ('MDD', d), ('매도', n)):
        df[k] = np.where(has, np.round(v, 4), df[k])
    df['y0'], df['BM_CAGR'], df['BM_MDD'] = y0, np.round(bc, 2).astype('float32'), np.round(bd, 2).astype('float32')
    meta['start'] = meta['base'][str(L.BASE[mk])]
    meta['BM_CAGR'], meta['BM_MDD'] = (round(x, 2) for x in L.index(Y, meta, L.BASE[mk]))
    return df


def main(full, years, mk='KR', add=False, redo=False, put=False):
    import exhaustive_years as Y
    rd = lambda p: {r['uid']: r for r in map(json.loads, gzip.open(p, 'rt', encoding='utf-8'))}
    A = rd(full)
    B = A if years == full else rd(years)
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
    if add or put:                                       # 같은 자료·같은 기간으로 잰 것만 이어 붙인다
        old, m0 = read(mk), json.load(open(os.path.join(OUT, mk + '.json'), encoding='utf-8'))
        w = old[old['uid'] == b0].iloc[0]
        x = df[df['uid'] == b0].iloc[0]
        if any(m0[k] != json.loads(json.dumps(meta))[k] for k in ('years', 'bench', 'base', 'last')) or not all(w[c] == x[c] for c in df.columns if df[c].dtype != float):
            sys.exit('기준 규칙이나 지수의 값이 있던 파일과 다르다 — 자료가 다른 것이니 붙이지 않는다')
        if put:
            df = df[df['uid'] != b0]
            lost = set(df['uid']) - set(old['uid'])
            if lost:
                sys.exit(f'있던 파일에 없는 전략 {len(lost)}개 — 바꿔 넣을 수 없다')
            old = old[~old['uid'].isin(set(df['uid']))]
        df = df[~df['uid'].isin(set(old['uid']))]
        print(f"{'바꿔 넣음' if put else '덧붙임'} {len(df):,}개 (그대로 {len(old):,}개)")
        df = fair(df, dict(meta), mk)
        df = pd.concat([old, df[old.columns].astype(old.dtypes)], ignore_index=True).sort_values('uid', ignore_index=True)
        uids, has, meta['thin'] = list(df['uid']), df['has_y'].to_numpy(), m0.get('thin') or {}
    if redo:                                             # 저장된 전략만 다시 쟀다 — 전에 '개수만' 남긴 조합의 수는 그대로 이어 적는다
        meta['thin'] = json.load(open(os.path.join(OUT, mk + '.json'), encoding='utf-8')).get('thin') or {}
    df = fair(df, meta, mk)
    kept = write(df, meta, mk)
    print(f"저장 {len(kept):,}개 + 개수만 {sum(meta['thin'].values()):,}개 · 연도별 {has.sum():,}개 전부 일치 · 지수 {meta['BM_CAGR']}/{meta['BM_MDD']} · "
          f"{sum(map(os.path.getsize, files(mk))) / 1e6:.1f}MB")


def refit(mk):
    meta = json.load(open(os.path.join(OUT, mk + '.json'), encoding='utf-8'))
    df = write(fair(read(mk), meta, mk), meta, mk)
    print(mk, len(df), meta['cells'], meta['start'], meta['BM_CAGR'], meta['BM_MDD'])


if __name__ == '__main__':
    if sys.argv[1] == 'fair':
        sys.exit(refit(sys.argv[2]))
    k = sys.argv[1]
    main(sys.argv[2], sys.argv[2], sys.argv[3], add=k == 'add', redo=k == 'redo', put=k == 'put') if k in ('add', 'redo', 'put') else main(*sys.argv[1:])
