# -*- coding: utf-8 -*-
"""팩터 구간의 **순수한** 성적 — 그 구간 종목을 전부 같은 금액으로 담고 H주마다 새로 고른다(2026-12-26).

왜: 연구실의 'PER 구간별' 그림은 RS 상위 10종목만 담고, RS 70 미만이면 팔고, 고점 -20% 에 손절하는 규칙이 붙은 성적이었다.
    한국은 22개 구간이 전부 지수에 졌다(차니: "어떻게 모든 전략이 지수에게 질 수가 있어"). 규칙을 빼면 PER 5~10 은 연 0.8% → 약 8% 다.
체결 = 고른 다음 주 시가(교체도 시가) · 비용 한쪽 0.3% · 모수 = 전수 측정과 같은 시총 하한 · 손절 없음.
시작 주 = 하나로 정하지 않는다. 돈을 여러 몫으로 나눠 교체하는 주를 서로 엇갈리게 하고 합친다(2026-12-26 — 한국 PER 0~5 · 3개월이 시작 주에 따라 연 5.6~13.9% 로 갈렸다).
          4주 = 4몫(매주) · 13주 = 13몫(매주) · 26주 = 13몫(2주마다) · 52주 = 13몫(4주마다). c0·c1 = 몫별 연 수익률의 최저·최고(전체 기간).
구간에 든 종목이 MIN(5)개 미만인 때는 시장 전체 종목을 담은 것으로 둔다 — 한국은 2004~2006년에 재무 자료가 있는 회사가 거의 없어
          PER 0~5 에 한 종목만 든 때가 있었고, 그 종목이 반년에 93% 오른 것이 22년 성적을 끌어올렸다. cnt 는 실제로 든 종목 수다.
거래가 끊긴(상장폐지) 종목은 마지막 거래 가격에 판 것으로 두고 다음 교체까지 현금으로 둔다.
  python research/lab_pure.py KR|US [조각/전체]      → results/lab_real/pure_{KR,US}.parquet  (칸 = 팩터 구간 × 신호 없음·8개 × 보유 4·13·26·52주)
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
STEP = {4: 1, 13: 1, 26: 2, 52: 4}                          # 몫 사이의 간격(주)
COST = 0.003
MIN = 5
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


def weeks(t0, t1, H, off=0):
    """고르는 주 목록. off > 0 이면 첫 묶음만 off 주 뒤에 갈고 그다음부터 H 주마다 — 어느 몫이든 첫날부터 투자한다."""
    w = np.arange(t0 + off, t1 - 1, H)
    return w if off == 0 else np.r_[t0, w]


def walk(O, C, t0, t1, H, sels, cost=COST, off=0, fill=None, since=None):
    """since = 칸마다 자료가 시작하는 주 — 평균 종목 수는 그 뒤만 센다(자료가 없던 해의 0 을 섞으면 멀쩡한 구간이 '종목 부족' 이 된다). sels = [(고른 주 목록(weeks) × 종목) bool] → (칸 × 주) 자산 곡선, 평균 종목 수. 여러 칸을 한 번에 계산한다."""
    n, T = len(sels), t1 - t0
    ts = weeks(t0, t1, H, off)
    eq = np.ones((n, T))
    v, W0, cnt = np.ones(n), np.zeros((n, C.shape[1]), 'float32'), np.zeros(n)
    since = np.zeros(n) if since is None else np.asarray(since)
    for k, t in enumerate(ts):
        e = min((ts[k + 1] if k + 1 < len(ts) else t + H) + 1, t1)                                  # 이 묶음은 t+1 주 시가 ~ e 주 시가
        X = np.stack([s[k] for s in sels]) & np.isfinite(O[t + 1]) & (O[t + 1] > 0)
        m = X.sum(1)
        cnt += m * (t >= since)
        if fill is not None:
            X[m < MIN] = fill[k] & np.isfinite(O[t + 1]) & (O[t + 1] > 0)
            m = X.sum(1)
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
    return eq, cnt / np.maximum((np.asarray(ts)[:, None] >= since).sum(0), 1)


def main(m):
    import exhaustive_search as E
    import exhaustive_years as Y
    import lab_start as LS
    import quant_engine as Q
    UQ = E._uq()[0]
    P, p, base = UQ._lab(m), PLAN[m], E.base_spec(m, start=START[m], end=END)
    liq = E._mod('factor_search')._liq_filter(base)
    O, C = (P.base(c).to_numpy(dtype='float64') for c in ('open', 'close'))
    O = np.where(np.isfinite(O), O, C)
    D = P.dates
    t0, t1 = int(np.searchsorted(D, pd.Timestamp(START[m]))), int(np.searchsorted(D, pd.Timestamp(END), side='right'))
    SG = [('', [])] + [(d[0], [dict(field=d[1], op=d[2], value=d[3])]) for d in E.DIGITAL]
    cells = [('전체', sn, sc) for sn, sc in SG] + [(f'{f}:{i}', sn, E._cond_of(f, i, p) + sc) for f in FACS for i in range(len(E.bins_of(f, p))) for sn, sc in SG]
    rows, idx = {}, D[t0:t1]
    yr = (idx[-1] - idx[0]).days / 365.25
    part, of = (int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else '0/1').split('/'))
    mine = cells[part::of]
    every = select(Q, P, liq)
    for a in range(0, len(mine), 60):
        ch = mine[a:a + 60]
        ok = [select(Q, P, liq + cs) for _, _, cs in ch]
        since = [int(np.searchsorted(D, pd.Timestamp(f"{LS.year(m, [] if c == '전체' else [c])}-01-01"))) for c, _, _ in ch]
        for H in HOLD:
            offs, eq, cnt, cg = range(0, H, STEP[H]), 0, 0, []
            for o in offs:
                w = weeks(t0, t1, H, o)
                e, n = walk(O, C, t0, t1, H, [k[w] for k in ok], off=o, fill=every[w], since=since)
                eq, cnt = eq + e / len(offs), cnt + n / len(offs)
                cg.append((np.maximum(e[:, -1], 1e-9) ** (1 / yr) - 1) * 100)
            for (c, sn, _), e, n, lo, hi in zip(ch, eq, cnt, np.min(cg, 0), np.max(cg, 0)):
                rows[(c, sn, H)] = (Y.slices(pd.Series(e, idx)), n, lo, hi)
        print(m, part, a + len(ch), '/', len(mine), flush=True)
    ys = sorted(next(iter(rows.values()))[0])
    keys = list(rows)
    V = np.array([[rows[k][0][y][:4] for y in ys] for k in keys], 'int16')
    df = pd.DataFrame({'cell': [k[0] for k in keys], 'sig': [k[1] for k in keys], 'hold': np.array([k[2] for k in keys], 'int8'), 'cnt': np.round([rows[k][1] for k in keys], 1).astype('float32'),
                       'c0': np.round([rows[k][2] for k in keys], 1).astype('float32'), 'c1': np.round([rows[k][3] for k in keys], 1).astype('float32'),
                       **{f'{c}{y}': V[:, i, j] for j, c in enumerate(('r', 'hi', 'lo', 'dd')) for i, y in enumerate(ys)}})
    out = os.path.join(ROOT, 'results', 'lab_real', f'pure_{m}.parquet')
    if of > 1:
        out = os.path.join(os.environ['PART_DIR'], f'pure_{m}_{part}.parquet')              # 나눠 잰 조각 — 합치기는 join()
    df.to_parquet(out, index=False, compression='zstd')
    print(json.dumps(dict(시장=m, 칸=len(df), 크기MB=round(os.path.getsize(out) / 1e6, 2)), ensure_ascii=False), flush=True)


def join(m, d, of):
    x = pd.concat([pd.read_parquet(os.path.join(d, f'pure_{m}_{i}.parquet')) for i in range(of)], ignore_index=True)
    assert not x.duplicated(['cell', 'sig', 'hold']).any()
    x.assign(a=x['cell'] != '전체', b=x['cell'].str.rpartition(':')[0], c=pd.to_numeric(x['cell'].str.rpartition(':')[2], errors='coerce')).sort_values(['hold', 'a', 'b', 'c', 'sig']).drop(columns=['a', 'b', 'c']).to_parquet(
        os.path.join(ROOT, 'results', 'lab_real', f'pure_{m}.parquet'), index=False, compression='zstd')
    print(m, len(x))


if __name__ == '__main__':
    join(sys.argv[2], os.environ['PART_DIR'], int(sys.argv[3])) if sys.argv[1] == 'join' else main(sys.argv[1])
