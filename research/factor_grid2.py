# -*- coding: utf-8 -*-
"""S7 2팩터 조밀 격자 — "두 팩터의 숫자 조합을 조밀하게 조합해서 수익률 곡선" (2026-12-07 차니)

> "팩터 2개라 하면 그 두 개의 팩터의 숫자 조합을 조밀한 분해능으로 조합해서 수익률 곡선을
>  그려보고, 이렇게 하나씩 팩터를 늘려서 최적 조합을 찾아야지."

맞다. 다만 **19×19 전면 격자는 돌리지 않는다.** 이유를 적어 둔다:

- S5(1팩터 30점)에서 KR 19개 중 **18개가 노이즈**로 판명됐다(출발선 초과 연속 0~1점).
  노이즈 축을 격자에 넣으면 조합 수(= DSR 의 N)만 커져 **합격선을 혼자 올린다.** 더 나쁜 것은
  2팩터 격자에서 1등이 나오는데, 그 1등이 노이즈 두 개가 우연히 겹친 칸일 수 있다는 점이다.
- 19개를 12×12 로 짝지으면 171쌍 × 144칸 = 24,624회 ≈ 7시간. 그 비용으로 얻는 것은
  "24,624개 중 1등" 이고, 그건 S6 에서 PBO 0.49 · IS→OOS 기울기 −1.05 로 무의미했던 짓이다.

그래서 **S5 를 통과한 축만** 2팩터로 올린다(KR: `vol:26` · `dist_hi:52`).
짝은 그 둘끼리, 그리고 그 둘 × 1팩터에서 '모양은 있었으나 출발선은 못 넘은' 축들.
이게 차니가 말한 "하나씩 팩터를 늘려서" 의 올바른 순서다 — **1팩터를 통과한 것만 2팩터로.**

## 보는 것

한 쌍마다 n×n 표를 만들고, 수익률(CAGR)과 최소레짐 Calmar 둘 다 본다. 1팩터와 같은 질문:

  ① **섬이냐 능선이냐** — 좋은 칸이 한 칸 고립(섬 = 과적합)인지, 이어진 띠(능선 = 신호)인지.
     최고 칸의 8방향 이웃 평균 ÷ 최고 칸 (`이웃안정`) · 출발선 1.5배를 넘는 칸의
     **최대 연결 덩어리** 크기(`최대덩어리`, 4방향 연결).
  ② **상호작용** — 두 축을 같이 걸어서 얻는 것이, 각각 혼자 걸었을 때 중 좋은 쪽보다 나은가.
     `시너지 = 최고(2팩터) − max(최고(A 혼자), 최고(B 혼자))`. 음수면 **같이 걸 이유가 없다.**
  ③ 커버리지 — 두 축 모두 비어 있지 않은 종목만 남는다. 교집합 커버리지를 적는다.

실행:  python research/factor_grid2.py --market KR --points 12
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod(name):
    sp = importlib.util.spec_from_file_location(f'_{name}_g2', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# (묶음, 필드, 연산) — factor_curve.FIELDS 와 같은 뜻
AX = {
    'vol:26': ('위험', 'vol:26', '<='),
    'dist_hi:52': ('모멘텀', 'dist_hi:52', '>='),
    'opm': ('질', 'opm', '>='),
    'per': ('가치', 'per', '<='),
    'psr': ('가치', 'psr', '<='),
    'oi_g': ('전환', 'oi_g', '>='),
    'rev_yoy': ('성장', 'rev_yoy', '>='),
    'op_yoy': ('성장', 'op_yoy', '>='),
    'ma_gap:5': ('모멘텀', 'ma_gap:5', '>='),
    'ret:13': ('모멘텀', 'ret:13', '>='),
}
# 1팩터(S5)를 통과한 축. 시장마다 다르다 — 통과 못 한 축을 1번 자리에 넣지 않는다.
PASSED = {
    'KR': ['vol:26', 'dist_hi:52'],
    'US': ['oi_g', 'ma_gap:5', 'ret:13', 'opm'],
}
# 2번 자리 후보 — 1팩터에서 '모양은 있었으나 출발선은 못 넘은' 축들
PARTNERS = {
    'KR': ['dist_hi:52', 'opm', 'per', 'psr', 'oi_g', 'rev_yoy'],
    'US': ['opm', 'psr', 'per', 'op_yoy', 'ma_gap:5', 'ret:13'],
}


def _island(Z: np.ndarray, thr: float) -> dict:
    """출발선 thr 를 넘는 칸의 **최대 연결 덩어리**(4방향). scipy 없이 BFS 로."""
    G = np.isfinite(Z) & (Z >= thr)
    seen = np.zeros_like(G, bool)
    best = 0
    for i in range(G.shape[0]):
        for j in range(G.shape[1]):
            if not G[i, j] or seen[i, j]:
                continue
            q, n = [(i, j)], 0
            seen[i, j] = True
            while q:
                a, b = q.pop()
                n += 1
                for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    x, y = a + da, b + db
                    if 0 <= x < G.shape[0] and 0 <= y < G.shape[1] and G[x, y] and not seen[x, y]:
                        seen[x, y] = True
                        q.append((x, y))
            best = max(best, n)
    return dict(초과칸=int(G.sum()), 전체칸=int(np.isfinite(Z).sum()), 최대덩어리=int(best))


def _shape2(Z: np.ndarray, xs, ys, base: float | None) -> dict:
    Z = np.asarray(Z, float)
    ok = np.isfinite(Z)
    if ok.sum() < 9:
        return dict(n=int(ok.sum()))
    i, j = np.unravel_index(np.nanargmax(np.where(ok, Z, -np.inf)), Z.shape)
    best = float(Z[i, j])
    nb = [Z[a, b] for a in (i - 1, i, i + 1) for b in (j - 1, j, j + 1)
          if 0 <= a < Z.shape[0] and 0 <= b < Z.shape[1] and not (a == i and b == j)
          and np.isfinite(Z[a, b])]
    out = dict(n=int(ok.sum()), 최고=round(best, 3),
               최고칸=[round(float(xs[i]), 4), round(float(ys[j]), 4)],
               이웃안정=(round(float(np.mean(nb)) / best, 3) if nb and best > 0 else None),
               중앙=round(float(np.nanmedian(Z)), 3))
    if base is not None and np.isfinite(base) and base > 0:
        out.update(_island(Z, base * 1.5))
        out['기준'] = round(float(base), 3)
    return out


def run(market='KR', preset='v19', points=12, pairs=None, start=None, end=None, tag=None) -> dict:
    S, FS, FC = _mod('sweep'), _mod('factor_search'), _mod('factor_curve')
    QS, _UQ = S._mods()
    tag = tag or f'g2_{market}'
    split = 'none(CSCV)'
    ps = pairs or [(a, b) for a in PASSED.get(market, []) for b in PARTNERS.get(market, []) if a != b]
    base, _idx, P, runner, t0, _ = S._prep(market, preset, split, start, end,
                                           max(1, (len(ps) * points * points + 2 * len(AX) * points) // 2))
    fam = S._fam(market, preset, split, {})
    run_id = time.strftime('%Y%m%dT%H%M%S')
    b_row, b_wk = FS._eval(market, '출발 v1.9', base, {}, runner, S, QS)
    bC, bM = b_row.get('CAGR'), b_row.get('최소레짐_Calmar')
    res = dict(run=run_id, tag=tag, kind='g2', market=market, preset=preset, points=int(points),
               설계='S5 를 통과한 축만 1번 자리에 — 전면 격자는 안 돌린다',
               prereg='docs/research/2026-12-07_S5_팩터곡선_S6_집중도.md',
               base=b_row, 쌍=[])
    led = []
    solo: dict[str, dict] = {}       # 혼자 걸었을 때의 최고 — 시너지 계산에 쓴다
    grids: dict[str, list] = {}

    def grid(f):
        if f not in grids:
            grids[f] = FC.grid_q(P, f, points)
        return grids[f]

    def one(name, conds, meta, kind):
        spec = FS._spec_with(base, conds)
        row, wk = FS._eval(market, name, spec, meta, runner, S, QS)
        led.append(dict(fam=fam, run=run_id, tag=f'{tag}:{kind}', market=market, preset=preset,
                        split=split, combo=dict(이름=name), spec_id=S._spec_id(spec),
                        sharpe=(float(QS._overfit().sharpe(np.asarray(wk, float))) if len(wk) > 2 else None),
                        CAGR=row['CAGR'], MDD=row['MDD'], Calmar=row['Calmar'],
                        최소레짐_Calmar=row['최소레짐_Calmar'], 매도=row['매도']))
        return row

    def solo_best(f):
        """같은 격자에서 **혼자** 걸었을 때의 최고 — 시너지의 기준선."""
        if f in solo:
            return solo[f]
        g, fl, op = AX[f]
        cs, ms = [], []
        for v, _q in grid(f):
            r = one(f'{fl}{op}{v:g}', [(g, fl, op, v)], {}, 'solo')
            cs.append(r['CAGR'])
            ms.append(r['최소레짐_Calmar'])
        f_ = lambda xs: (max([x for x in xs if x is not None]) if any(x is not None for x in xs) else None)
        solo[f] = dict(CAGR=f_(cs), 최소레짐=f_(ms))
        return solo[f]

    for a, b in ps:
        ga, gb = grid(a), grid(b)
        if not ga or not gb:
            print(f'  ⏭  {a} × {b}: 격자 없음')
            continue
        sa, sb = solo_best(a), solo_best(b)
        xs = [v for v, _ in ga]
        ys = [v for v, _ in gb]
        ZC = np.full((len(xs), len(ys)), np.nan)
        ZM = np.full((len(xs), len(ys)), np.nan)
        ZN = np.full((len(xs), len(ys)), np.nan)
        Aa, Ab = AX[a], AX[b]
        for i, v in enumerate(xs):
            for j, w in enumerate(ys):
                r = one(f'{Aa[1]}{Aa[2]}{v:g} & {Ab[1]}{Ab[2]}{w:g}',
                        [(Aa[0], Aa[1], Aa[2], v), (Ab[0], Ab[1], Ab[2], w)],
                        {}, 'pair')
                ZC[i, j] = r['CAGR'] if r['CAGR'] is not None else np.nan
                ZM[i, j] = r['최소레짐_Calmar'] if r['최소레짐_Calmar'] is not None else np.nan
                ZN[i, j] = r['매도'] if r['매도'] is not None else np.nan
        va = np.asarray(P.get(a), float)
        vb = np.asarray(P.get(b), float)
        cov = float((np.isfinite(va) & np.isfinite(vb)).mean())
        mC, mM = _shape2(ZC, xs, ys, bC), _shape2(ZM, xs, ys, bM)
        syn = dict(CAGR=(None if mC.get('최고') is None or sa['CAGR'] is None or sb['CAGR'] is None
                         else round(mC['최고'] - max(sa['CAGR'], sb['CAGR']), 3)),
                   최소레짐=(None if mM.get('최고') is None or sa['최소레짐'] is None or sb['최소레짐'] is None
                           else round(mM['최고'] - max(sa['최소레짐'], sb['최소레짐']), 3)))
        res['쌍'].append(dict(A=a, B=b, x=xs, y=ys, 교집합커버=round(cov, 3),
                             CAGR=ZC.tolist(), 최소레짐=ZM.tolist(), 매도=ZN.tolist(),
                             모양_CAGR=mC, 모양_최소레짐=mM, 혼자={a: sa, b: sb}, 시너지=syn))
        print(f"  ✓ {a:12s}× {b:12s} 최고CAGR {mC.get('최고')} (혼자 {max(x for x in (sa['CAGR'], sb['CAGR']) if x is not None)}) "
              f"시너지 {syn['CAGR']} · 덩어리 {mM.get('최대덩어리')}/{mM.get('전체칸')} · 커버 {cov:.0%}", flush=True)

    S.ledger_append(led)
    res['시도'] = len(led)
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'factor_{tag}.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def report(res: dict) -> str:
    b = res['base']
    L = [f"## S7 2팩터 격자 — {res['market']} {res['preset']} ({res['시도']}시도 · {res['elapsed_s']}s)",
         f"출발 v1.9: CAGR {b['CAGR']}% · 최소레짐 {b['최소레짐_Calmar']}",
         '',
         '**시너지** = 2팩터 최고 − (각각 혼자 걸었을 때 중 좋은 쪽). 음수면 같이 걸 이유가 없다.',
         '**덩어리** = 출발선 1.5배를 넘는 칸의 최대 연결 덩어리 / 전체 칸. 1 이면 섬(과적합).',
         '  ⚠️ 2026-12-07: 덩어리를 **최소레짐 쪽만** 찍어 CAGR 최고점과 한 줄에 섞어 놨었다.',
         '     vol:26×dist_hi:52 의 CAGR 38.25% 는 덩어리 **1칸**(이웃이 20% 대)인데,',
         '     최소레짐 덩어리 108 이 같은 줄에 찍혀 "능선"으로 읽혔다. 점수별로 따로 찍는다.',
         '']
    hdr = (f"{'A':13s}{'B':13s}{'최고CAGR':>9}{'시너지C':>8}{'덩어리C':>9}{'이웃C':>6}"
           f"{'최고레짐':>9}{'시너지R':>8}{'덩어리R':>9}{'이웃R':>6}{'커버':>6}  최고칸(CAGR)")
    L.append(hdr)
    for p in sorted(res['쌍'], key=lambda p: -((p['시너지'] or {}).get('최소레짐') or -9)):
        mC, mM, s = p['모양_CAGR'], p['모양_최소레짐'], p['시너지']
        cell = mC.get('최고칸') or []                       # CAGR 최고점 — 같은 줄의 최고CAGR 과 맞춘다
        bl = lambda m: '{}/{}'.format(m.get('최대덩어리', 0), m.get('전체칸', 0))
        nb = lambda m: (m.get('이웃안정') if m.get('이웃안정') is not None else 0)
        L.append(f"{p['A']:13s}{p['B']:13s}{(mC.get('최고') or 0):>9.2f}"
                 f"{(s.get('CAGR') or 0):>+8.2f}{bl(mC):>9}{nb(mC):>6.2f}"
                 f"{(mM.get('최고') or 0):>9.3f}{(s.get('최소레짐') or 0):>+8.3f}"
                 f"{bl(mM):>9}{nb(mM):>6.2f}"
                 f"{p['교집합커버']:>6.0%}  "
                 + (f"{p['A']}={cell[0]:g} {p['B']}={cell[1]:g}" if len(cell) == 2 else '-'))
    L += ['', '읽는 법 — **시너지가 +이고 덩어리가 3칸 이상**이어야 "두 팩터를 같이 거는 의미"가 있다.',
          '         시너지가 0 근처면 좋은 쪽 하나만 걸면 된다(조건이 적을수록 과적합이 적다).',
          '         **덩어리C 와 덩어리R 을 따로 본다** — 한쪽만 넓은 것은 그 점수의 출발선이 낮아서다.',
          '         최소레짐의 출발선(0.183)은 낮아 1.5배를 넘기 쉽다. 덩어리R 이 넓은 것만으로는',
          '         아무 말도 못 한다. CAGR 최고점이 진짜인지는 **덩어리C** 가 말한다.']
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--points', type=int, default=12)
    # ⚠️ 필드 이름에 ':' 이 들어간다(vol:26) — 구분자는 '>' 다
    ap.add_argument('--pairs', help="쌍을 직접 지정: 'vol:26>opm,dist_hi:52>per'")
    a = ap.parse_args()
    pairs = [tuple(x.split('>', 1)) for x in a.pairs.split(',')] if a.pairs else None
    r = run(a.market, a.preset, a.points, pairs)
    print()
    print(report(r))


if __name__ == '__main__':
    main()
