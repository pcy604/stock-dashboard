# -*- coding: utf-8 -*-
"""S10 — 밴드 **두 개**를 조합한다 (2026-12-07 차니 6번).

> "아, per이라는 팩터는 대게 어디에서 어디 사이일 때 괜찮구나, 그런데 여기서 팩터 n=2로
>  늘리면, per이랑 opm이랑 이래이래 조화하면 요런 결과가 나오더라."

S9(`band_sweep.py`)가 팩터 하나의 '어디부터 어디까지'를 찾는다면, 여기서는 **S9 를 통과한
밴드만** 가지고 둘씩 묶는다. 중요한 설계가 셋이다.

**① 전수를 돌리지 않는다.** 밴드 45칸 × 45칸 = 2,025 조합/쌍이고, 19팩터면 쌍이 171개다.
   전부면 34만 회 — 4일이 걸리고, 그보다 **DSR 합격선이 혼자 올라가 아무것도 못 고른다.**
   그래서 **S9 에서 1σ 초과 덩어리 ≥3 인 팩터**만 올리고(2026-12-07 KR 기준 몇 개뿐),
   각 팩터는 **자기 덩어리 안의 밴드**만 후보로 쓴다. 이미 혼자서 읽을 수 있는 신호를 낸
   밴드끼리만 묶는다는 뜻이다. 사전 등록(`prereg`)에 그 목록을 그대로 적어 둔다.

**② 시너지를 센다.** 2팩터 최고 − (각각 혼자일 때 중 좋은 쪽). 0 근처면 **좋은 쪽 하나만
   걸면 된다.** 조건이 적을수록 과적합이 적다.

**③ 1σ 로 읽는다.** 그 종목 수에서 잰 σ(`results/noise_<시장>_<칸수>.json`)를 넘는 칸이
   **한 덩어리로 3칸 이상**이어야 '이 둘을 같이 걸 만하다'고 말한다. 2026-12-07 1차에서
   `vol:26 × dist_hi:52` 의 CAGR 38.25% 가 **덩어리 1칸**이었다 — 섬을 능선으로 읽고
   차니에게 잘못 보고했다. 같은 실수를 안 하려고 덩어리를 점수별로 따로 찍는다.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

MIN_BLOB = 3          # S9 에서 이만큼은 돼야 '혼자서도 읽히는 밴드'로 친다
MAX_CAND = 6          # 팩터당 올릴 밴드 수 상한 — 많이 올릴수록 DSR 합격선이 올라간다


def _mod(name):
    sp = importlib.util.spec_from_file_location(f'_bp_{name}', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def passed(band_res: dict, posn: int, min_blob: int = MIN_BLOB, max_cand: int = MAX_CAND) -> dict:
    """S9 결과에서 **1σ 덩어리 ≥ min_blob** 인 팩터와, 그 덩어리 안의 밴드를 뽑는다.

    덩어리 안의 밴드만 쓰는 게 핵심이다. 최고점 한 칸만 쓰면 그 한 칸의 운을 그대로
    2팩터로 끌고 간다 — 1차의 38.25% 섬이 그렇게 생겼다.
    """
    out = {}
    for r in band_res.get('밴드', []):
        if int(r['종목']) != int(posn):
            continue
        blob = (r.get('1σ덩어리') or {}).get('최대덩어리') or 0
        if blob < min_blob:
            continue
        Z = np.asarray(r['CAGR'], float)
        thr = (r['기준']['CAGR'] or 0) + (r.get('1σ') or 0)
        los, his = r['하한'], r['상한']
        cand = [(los[i], his[j], float(Z[i, j]))
                for i in range(Z.shape[0]) for j in range(Z.shape[1])
                if np.isfinite(Z[i, j]) and Z[i, j] >= thr]
        cand.sort(key=lambda x: -x[2])
        out[r['필드']] = dict(묶음=r['묶음'], 덩어리=blob, 모양=('한쪽 끝' if r['한쪽'] else '가운데 띠'),
                             밴드=[[a, b] for a, b, _c in cand[:max_cand]],
                             혼자={f'{a}_{b}': round(c, 2) for a, b, c in cand[:max_cand]})
    return out


def run(market='KR', preset='v19', posn=30, min_blob=MIN_BLOB, max_cand=MAX_CAND,
        pairs=None) -> dict:
    S, FS, BS = _mod('sweep'), _mod('factor_search'), _mod('band_sweep')
    QS, _UQ = S._mods()
    bp = os.path.join(ROOT, 'results', f'band_{market}.json')
    if not os.path.exists(bp):
        raise SystemExit(f'S9 결과가 없습니다: {bp} — 먼저 research/band_sweep.py 를 돌리세요')
    band = json.load(open(bp, encoding='utf-8'))
    pre = passed(band, posn, min_blob, max_cand)
    names = sorted(pre)
    if pairs:
        want = {tuple(sorted(p.split('>'))) for p in pairs}
        pr = [p for p in want if all(x in pre for x in p)]
    else:
        pr = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    n_cells = sum(len(pre[a]['밴드']) * len(pre[b]['밴드']) for a, b in pr)
    sg = (band.get('sigma') or {}).get(str(posn))
    print(f"  S9 통과(1σ 덩어리 ≥{min_blob}): {len(names)}개 — {', '.join(names) or '없음'}")
    print(f"  쌍 {len(pr)}개 · 칸 {n_cells}개 · σ {sg}%p", flush=True)
    if not pr:
        print('  → 올릴 쌍이 없습니다. S9 에서 혼자서도 읽히는 밴드가 모자랍니다.')
        return dict(market=market, posn=posn, prereg=pre, 쌍=[], 시도=0, elapsed_s=0.0, sigma=sg)

    base, _i, P, runner, t0, _ = S._prep(market, preset, 'none(CSCV)', None, None, max(1, n_cells // 2))
    base = copy.deepcopy(base)
    base['max_pos'] = int(posn)

    def ev(spec):
        r = runner(copy.deepcopy(spec))
        eq = r.get('equity')
        st = QS._row(r.get('stats'))
        whole = FS._seg(eq)
        regs = [FS._seg(eq, a, b) for _nm, a, b in FS.REGIMES.get(market, FS.REGIMES['KR'])]
        cals = [g['Calmar'] for g in regs if g['Calmar'] is not None]
        return dict(CAGR=whole['CAGR'], MDD=whole['MDD'], Calmar=whole['Calmar'],
                    최소레짐=(round(min(cals), 3) if len(cals) == len(regs) else None),
                    매도=S._py(st.get('n')), 연도=FS._years(eq))

    b0 = ev(base)
    res = dict(run=time.strftime('%Y%m%dT%H%M%S'), kind='band_pair', market=market, preset=preset,
               posn=int(posn), sigma=sg, base=b0, prereg=pre,
               설계='S9 에서 1σ 덩어리 ≥3 인 팩터의 **덩어리 안 밴드**만 조합한다', 쌍=[])
    print(f"  출발 v1.9({posn}칸) CAGR {b0['CAGR']}% · MDD {b0['MDD']}%", flush=True)

    for a, b in pr:
        A, B = pre[a]['밴드'], pre[b]['밴드']
        Z = np.full((len(A), len(B)), np.nan)
        pts = {}
        for i, (a0, a1) in enumerate(A):
            for j, (b0_, b1) in enumerate(B):
                sp = copy.deepcopy(base)
                sp['filters'] = list(base.get('filters') or []) + [
                    dict(field=a, op='pct_between', value=[a0, a1]),
                    dict(field=b, op='pct_between', value=[b0_, b1])]
                sp['logic'] = ''
                r = ev(sp)
                if not r['매도'] and not (r['CAGR'] or 0) and not (r['MDD'] or 0):
                    continue
                Z[i, j] = r['CAGR'] if r['CAGR'] is not None else np.nan
                pts[f'{a0}_{a1}|{b0_}_{b1}'] = r
        if not np.isfinite(Z).any():
            print(f'  ⏭  {a} × {b}: 쓸 칸이 없다(교집합이 비었다)', flush=True)
            continue
        i, j = np.unravel_index(int(np.nanargmax(Z)), Z.shape)
        best = float(Z[i, j])
        solo = max(max(pre[a]['혼자'].values()), max(pre[b]['혼자'].values()))
        bc = b0['CAGR'] or 0
        row = dict(A=a, B=b, A밴드=A, B밴드=B, CAGR=Z.tolist(), 점=pts,
                   최고=round(best, 2), 최고칸=[A[i], B[j]],
                   혼자최고=round(solo, 2), 시너지=round(best - solo, 2),
                   이웃평균=(round(float(np.mean(BS._nbrs(Z, i, j))), 2) if BS._nbrs(Z, i, j) else None),
                   덩어리=BS._blob(Z, bc + (sg or 0)),
                   중앙=round(float(np.nanmedian(Z)), 2))
        res['쌍'].append(row)
        d = row['덩어리']
        print(f"  ✓ {a:12s}× {b:12s} 최고 {row['최고']:6.2f} (혼자 {row['혼자최고']:6.2f}) "
              f"시너지 {row['시너지']:+6.2f} · 1σ초과 {d['초과칸']}칸/덩어리 {d['최대덩어리']} "
              f"· 이웃 {row['이웃평균']}", flush=True)

    res['시도'] = sum(len(r['점']) for r in res['쌍'])
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'band_pair_{market}.json')
    json.dump(p and res, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def report(res: dict):
    print(f"\n## S10 밴드 2개 조합 — {res['market']} · 종목 {res['posn']}칸 "
          f"({res.get('시도', 0)}칸 · {res.get('elapsed_s', 0)}s)")
    print(f"  {res.get('설계', '')}")
    print(f"  **1σ = {res.get('sigma')}%p.** 이보다 작은 차이는 읽지 않는다.")
    pre = res.get('prereg') or {}
    print(f"\n  ── 사전 등록 — S9 를 통과해 여기 올라온 밴드")
    for f, v in sorted(pre.items()):
        bands = ' · '.join(f"{a:.1f}~{b:.1f}" for a, b in v['밴드'])
        print(f"  {f:14s} 덩어리 {v['덩어리']:2d} · {v['모양']:6s} · {bands}")
    if not res.get('쌍'):
        print('\n  (올릴 쌍이 없다 — S9 에서 혼자서도 읽히는 밴드가 모자랐다.)')
        return
    b = res['base']
    print(f"\n  ── 출발 v1.9 CAGR {b['CAGR']}% · MDD {b['MDD']}%")
    print(f"  {'A':14s}{'B':14s}{'최고':>8}{'혼자':>8}{'시너지':>8}{'중앙':>8}"
          f"{'1σ초과':>8}{'덩어리':>8}{'이웃':>8}  판정")
    for r in sorted(res['쌍'], key=lambda r: -r['덩어리']['최대덩어리']):
        d = r['덩어리']
        if d['최대덩어리'] >= 3 and r['시너지'] > (res.get('sigma') or 0):
            vd = '통과 — 같이 걸 만하다'
        elif r['시너지'] <= (res.get('sigma') or 0):
            vd = '기각 — 시너지가 1σ 안이다(좋은 쪽 하나만 걸면 된다)'
        else:
            vd = f"기각 — 덩어리 {d['최대덩어리']}칸(섬)"
        print(f"  {r['A']:14s}{r['B']:14s}{r['최고']:>8.2f}{r['혼자최고']:>8.2f}"
              f"{r['시너지']:>+8.2f}{r['중앙']:>8.2f}{d['초과칸']:>8d}{d['최대덩어리']:>8d}"
              f"{(r['이웃평균'] if r['이웃평균'] is not None else 0):>8.2f}  {vd}")
    print("\n  읽는 법 — **시너지가 1σ 를 넘고 덩어리가 3칸 이상**이어야 둘을 같이 건다.")
    print("           시너지가 1σ 안이면 좋은 쪽 하나만 걸면 된다 — 조건이 적을수록 과적합이 적다.")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--posn', type=int, default=30)
    ap.add_argument('--min-blob', type=int, default=MIN_BLOB)
    ap.add_argument('--max-cand', type=int, default=MAX_CAND)
    ap.add_argument('--pairs', default='', help="'a>b,c>d' 꼴")
    ap.add_argument('--load', default='')
    a = ap.parse_args()
    if a.load:
        report(json.load(open(a.load, encoding='utf-8')))
        return
    report(run(a.market, a.preset, a.posn, a.min_blob, a.max_cand,
               [x for x in a.pairs.split(',') if x] or None))


if __name__ == '__main__':
    main()
