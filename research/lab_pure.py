# -*- coding: utf-8 -*-
"""팩터 구간의 **순수한** 성적 — 그 구간 종목을 전부 같은 금액으로 담고 H주마다 새로 고른다(2026-12-26).

왜: 연구실의 'PER 구간별' 그림은 RS 상위 10종목만 담고, RS 70 미만이면 팔고, 고점 -20% 에 손절하는 규칙이 붙은 성적이었다.
    한국은 22개 구간이 전부 지수에 졌다(차니: "어떻게 모든 전략이 지수에게 질 수가 있어"). 규칙을 빼면 PER 5~10 은 연 0.8% → 약 8% 다.
체결 = 고른 다음 주 시가(교체도 시가) · 비용 한쪽 0.3% · 모수 = 전수 측정과 같은 시총 하한 · 손절 없음.
거래가 끊긴(상장폐지) 종목은 마지막 거래 가격에 판 것으로 두고 다음 교체까지 현금으로 둔다.
  python research/lab_pure.py KR|US      → results/lab_real/pure_{KR,US}.parquet  (칸 = 팩터 구간 × 신호 없음·8개 × 보유 4·13·26·52주)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__ == '__main__':
    sys.path[:0] = [os.path.join(os.getcwd(), 'research'), os.getcwd()]
import numpy as np
import pandas as pd

HOLD = (4, 13, 26, 52)
COST = 0.003
START, END, PLAN = {'KR': '2004-08-16', 'US': '2014-03-01'}, '2026-12-07', {'KR': 'p3', 'US': 'p4'}
FACS = ['debt', 'dist_hi:52', 'ma_gap:20', 'ma_gap:5', 'ma_x:10-40', 'macd_hist', 'ni_yoy', 'oi_g', 'op_yoy', 'opm', 'pbr', 'per', 'psr', 'ret:13',
        'rev_qoq', 'rev_yoy', 'roe', 'rs', 'rs_chg:13', 'rsi:14', 'vol:26', 'vol_x:4']


def select(Q, P, filters) -> np.ndarray:
    """조건을 만족하는 (주 × 종목). 순위 조건은 엔진과 같게 **나머지 조건을 통과한 종목 안에서** 매긴다."""
    ok = np.ones(P.base('close').shape, bool)
    for f in filters:
        if f['op'] not in Q.PCT_OPS:
            ok &= np.asarray(Q._cond(P.get(f['field']), f['op'], f['value']).fillna(False).values, bool)
    base = ok.copy()
    for f in filters:
        if f['op'] in Q.PCT_OPS:
            ok &= np.asarray(Q._pct_cond(P.get(f['field']), f['op'], f['value'], base).values, bool)
    return ok


def walk(O, C, t0, t1, H, sels, cost=COST):
    """sels = [(고른 주 목록 × 종목) bool] → (칸 × 주) 자산 곡선, 평균 종목 수. 여러 칸을 한 번에 계산한다."""
    n, T = len(sels), t1 - t0
    ts = np.arange(t0, t1 - 1, H)
    eq = np.ones((n, T))
    v, W0, cnt = np.ones(n), np.zeros((n, C.shape[1]), 'float32'), np.zeros(n)
    for k, t in enumerate(ts):
        e = min(t + 1 + H, t1)                                  # 이 묶음은 t+1 주 시가 ~ e 주 시가
        X = np.stack([s[k] for s in sels]) & np.isfinite(O[t + 1]) & (O[t + 1] > 0)
        m = X.sum(1)
        cnt += m
        W = (X / np.maximum(m, 1)[:, None]).astype('float32')
        v = v * (1 - np.abs(W - W0).sum(1) * cost)              # 사고판 금액의 0.3%
        g = C[t + 1:e] / O[t + 1]
        g = pd.DataFrame(g).ffill().fillna(1.0).to_numpy('float32')
        cash = (m == 0).astype(float)
        eq[:, t + 1 - t0:e - t0] = v[:, None] * (W @ g.T + cash[:, None])
        if e < t1:
            z = np.where(np.isfinite(O[e]) & (O[e] > 0), O[e] / O[t + 1], g[-1])
            z = np.where(np.isfinite(z), z, 1.0).astype('float32')
            G = W * z
            tot = G.sum(1) + cash
            v, W0 = v * tot, G / tot[:, None]
    return eq, cnt / max(len(ts), 1)


def main(m):
    import exhaustive_search as E
    import exhaustive_years as Y
    import quant_engine as Q
    UQ = E._uq()[0]
    P, p, base = UQ._panel(m), PLAN[m], E.base_spec(m, start=START[m], end=END)
    liq = E._mod('factor_search')._liq_filter(base)
    O, C = (P.base(c).to_numpy(dtype='float64') for c in ('open', 'close'))
    O = np.where(np.isfinite(O), O, C)
    D = P.dates
    t0, t1 = int(np.searchsorted(D, pd.Timestamp(START[m]))), int(np.searchsorted(D, pd.Timestamp(END), side='right'))
    SG = [('', [])] + [(d[0], [dict(field=d[1], op=d[2], value=d[3])]) for d in E.DIGITAL]
    cells = [('전체', sn, sc) for sn, sc in SG] + [(f'{f}:{i}', sn, E._cond_of(f, i, p) + sc) for f in FACS for i in range(len(E.bins_of(f, p))) for sn, sc in SG]
    rows = {}
    wk = {H: np.arange(t0, t1 - 1, H) for H in HOLD}
    pick = {H: [] for H in HOLD}
    for _, _, cs in cells:
        ok = select(Q, P, liq + cs)
        for H in HOLD:
            pick[H].append(ok[wk[H]])
    idx = D[t0:t1]
    for H in HOLD:
        for a in range(0, len(cells), 400):
            eq, cnt = walk(O, C, t0, t1, H, pick[H][a:a + 400])
            for (c, sn, _), e, n in zip(cells[a:a + 400], eq, cnt):
                rows[(c, sn, H)] = (Y.slices(pd.Series(e, idx)), n)
    ys = sorted(next(iter(rows.values()))[0])
    keys = list(rows)
    V = np.array([[rows[k][0][y][:4] for y in ys] for k in keys], 'int16')
    df = pd.DataFrame({'cell': [k[0] for k in keys], 'sig': [k[1] for k in keys], 'hold': np.array([k[2] for k in keys], 'int8'), 'cnt': np.round([rows[k][1] for k in keys], 1).astype('float32'),
                       **{f'{c}{y}': V[:, i, j] for j, c in enumerate(('r', 'hi', 'lo', 'dd')) for i, y in enumerate(ys)}})
    out = os.path.join(ROOT, 'results', 'lab_real', f'pure_{m}.parquet')
    df.to_parquet(out, index=False, compression='zstd')
    print(json.dumps(dict(시장=m, 칸=len(df), 크기MB=round(os.path.getsize(out) / 1e6, 2)), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
