# -*- coding: utf-8 -*-
"""S9 — 팩터 **밴드** 지도 (2026-12-07 차니).

> "per < x 인 거에 대해 검증하는 거랑, x1 < per < x2 로 검증하는 게 천지차이이지 않을까?"

맞다. 그리고 이유가 셋이다.

 ① **많은 팩터가 단조롭지 않다.** PER 이 너무 낮으면 저평가가 아니라 망해가는 회사다(가치 함정).
    너무 높으면 비싸다. 진짜 최적은 가운데 띠인데, 한쪽만 거는 필터는 그 모양을 **표현할 수 없다.**
    변동성도 같다 — 너무 낮으면 안전한 게 아니라 죽은 주식이다.
 ② 1차원 곡선은 '고원이냐 뾰족한 점이냐'를 30점으로 본다. 밴드는 **2차원 지도**를 준다.
    진짜 효과는 거기서 **삼각형 고원**으로 보이고 과적합은 외딴 칸으로 보인다 — 판별이 훨씬 낫다.
 ③ 값이 아니라 **그 주의 분위**로 건다(차니 질문 2번). 'PSR 1.681 이하'는 시장마다 뜻이 다르고
    (한국 하위 30% ≈ 미국 하위 3%) 시간이 가면 또 변한다. 'PSR 하위 20~50%' 는 둘 다에 중립이다.
    모수 = **다른 조건을 전부 통과한 종목들**(quant_engine._pct_cond).

**종목 수는 30으로 찾는다.** 2026-12-07 오차 측정(research/noise_check.py): 10종목이면 임계값을
한 칸 움직일 때 옆칸차가 중앙 1.72%p · 최대 10.63%p 였는데, 30종목이면 0.69 / 4.24 로 **0.40배**가
됐다(예측 10/30=0.33). 톱니의 원인은 팩터가 아니라 **칸 수**다 — 10칸에서 한 칸 주인이 바뀌면
10% 가 통째로 바뀐다. 10종목에서 밴드를 찾으면 밴드가 아니라 **종목을 고르게 된다.**
찾은 뒤에 10종목으로 옮겨도 살아남는지는 따로 본다(`--posns 30,10`).

**1σ 를 들고 읽는다.** noise_KR.json 의 σ(무작위 탈락 2.92%p)보다 작은 차이는 읽지 않는다.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# 밴드 격자 — 하한·상한을 분위로. 폭이 MIN_W 미만인 칸은 돌리지 않는다(종목이 모자란다).
STEP = 0.1
MIN_W = 0.2


def _mod(name):
    sp = importlib.util.spec_from_file_location(f'_bs_{name}', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def cells(step=STEP, min_w=MIN_W):
    """(하한, 상한) 쌍. 0~1 을 step 으로 끊고 폭 ≥ min_w 만."""
    g = [round(x, 4) for x in np.arange(0.0, 1.0 + 1e-9, step)]
    return [(lo, hi) for lo in g for hi in g if hi - lo >= min_w - 1e-9]


def _blob(Z, thr):
    """thr 를 넘는 칸의 **최대 연결 덩어리**(4방향 BFS). 1 이면 섬 = 과적합."""
    G = np.isfinite(Z) & (Z >= thr)
    seen = np.zeros_like(G, bool)
    best = 0
    for i0 in range(G.shape[0]):
        for j0 in range(G.shape[1]):
            if not G[i0, j0] or seen[i0, j0]:
                continue
            st, n = [(i0, j0)], 0
            seen[i0, j0] = True
            while st:
                i, j = st.pop()
                n += 1
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a, b = i + di, j + dj
                    if 0 <= a < G.shape[0] and 0 <= b < G.shape[1] and G[a, b] and not seen[a, b]:
                        seen[a, b] = True
                        st.append((a, b))
            best = max(best, n)
    return dict(초과칸=int(G.sum()), 전체칸=int(np.isfinite(Z).sum()), 최대덩어리=int(best))


def _nbrs(Z, i, j):
    out = []
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, b = i + di, j + dj
        if 0 <= a < Z.shape[0] and 0 <= b < Z.shape[1] and np.isfinite(Z[a, b]):
            out.append(float(Z[a, b]))
    return out


def run(market='KR', preset='v19', fields=None, posns=(30,), step=STEP, min_w=MIN_W,
        sigma=None, out=None) -> dict:
    S, FS, FC = _mod('sweep'), _mod('factor_search'), _mod('factor_curve')
    QS, UQ = S._mods()
    picks = [f for f in FC.FIELDS if not fields or f[1] in fields]
    cs = cells(step, min_w)
    base, _idx, P, runner, t0, _ = S._prep(market, preset, 'none(CSCV)', None, None,
                                           max(1, len(picks) * len(cs) * len(posns) // 2))
    def _sigma(np_):
        """σ 는 **그 종목 수에서** 잰 것을 쓴다. 10칸 σ(2.92%p)를 30칸 지도에 들이대면
        30칸은 한 종목의 무게가 1/3 이라 과하게 엄한 잣대가 된다(12-07 실측 0.74%p)."""
        if sigma is not None:
            return sigma
        for nm in (f'noise_{market}_{np_}.json', 'noise_' + market + '.json'):
            try:
                nz = json.load(open(os.path.join(ROOT, 'results', nm), encoding='utf-8'))
            except Exception:
                continue
            if nm.endswith(f'_{np_}.json') or int(nz.get('base_pos') or 10) == int(np_):
                return max((nz[k]['통계'].get('표준편차') or 0) for k in ('시작주', '무작위탈락'))
        return None
    los = sorted({lo for lo, _ in cs})
    his = sorted({hi for _, hi in cs})
    res = dict(run=time.strftime('%Y%m%dT%H%M%S'), kind='band', market=market, preset=preset,
               격자=dict(step=step, min_w=min_w, 칸=len(cs)), sigma={},
               하한=los, 상한=his, 질문='분위 밴드 — 이 팩터는 어디부터 어디 사이가 좋은가',
               밴드=[])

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

    for np_ in posns:
        bb = copy.deepcopy(base)
        bb['max_pos'] = int(np_)
        b0 = ev(bb)
        sg = _sigma(np_)
        res['sigma'][str(np_)] = sg
        print(f"\n  [종목 {np_}] σ {sg}%p · 출발 v1.9 CAGR {b0['CAGR']}% · MDD {b0['MDD']}% "
              f"· 최소레짐 {b0['최소레짐']}", flush=True)
        for g, f, _op in picks:
            Z = np.full((len(los), len(his)), np.nan)
            ZM = np.full_like(Z, np.nan)
            ZN = np.full_like(Z, np.nan)
            pts = {}
            for lo, hi in cs:
                sp = copy.deepcopy(bb)
                sp['filters'] = list(bb.get('filters') or []) + [
                    dict(field=f, op='pct_between', value=[lo, hi])]
                sp['logic'] = ''
                r = ev(sp)
                if not r['매도'] and not (r['CAGR'] or 0) and not (r['MDD'] or 0):
                    continue                        # 후보 0종목 — 성적이 아니다
                i, j = los.index(lo), his.index(hi)
                Z[i, j] = r['CAGR'] if r['CAGR'] is not None else np.nan
                ZM[i, j] = r['최소레짐'] if r['최소레짐'] is not None else np.nan
                ZN[i, j] = r['매도'] if r['매도'] is not None else np.nan
                pts[f'{lo}_{hi}'] = r
            if not np.isfinite(Z).any():
                print(f'  ⏭  {f}: 쓸 칸이 없다', flush=True)
                continue
            i, j = np.unravel_index(int(np.nanargmax(Z)), Z.shape)
            nb = _nbrs(Z, i, j)
            best = float(Z[i, j])
            bc = b0['CAGR'] or 0
            row = dict(종목=np_, 묶음=g, 필드=f, 하한=los, 상한=his,
                       CAGR=Z.tolist(), 최소레짐=ZM.tolist(), 매도=ZN.tolist(), 점=pts,
                       기준=b0, 최고=round(best, 2), 최고밴드=[los[i], his[j]],
                       이웃평균=(round(float(np.mean(nb)), 2) if nb else None),
                       이웃안정=(round(float(np.mean(nb)) / best, 3) if nb and best > 0 else None),
                       덩어리=_blob(Z, bc * 1.2), 중앙=round(float(np.nanmedian(Z)), 2),
                       한쪽=bool(los[i] <= 1e-9 or his[j] >= 1 - 1e-9))
            # 1σ 를 넘는 칸이 몇 개이고 그게 한 덩어리인가 — 읽을 수 있는 차이만 센다
            row['1σ'] = sg
            row['1σ덩어리'] = _blob(Z, bc + sg) if sg else None
            res['밴드'].append(row)
            s1 = row['1σ덩어리'] or {}
            print(f"  ✓ {f:12s} 최고 {row['최고']:6.2f} @ 분위 {los[i]:.1f}~{his[j]:.1f}"
                  f" (이웃 {row['이웃평균']}) · 1σ초과 {s1.get('초과칸', '-')}칸/덩어리 "
                  f"{s1.get('최대덩어리', '-')} · {'한쪽끝' if row['한쪽'] else '**가운데 띠**'}", flush=True)

    res['시도'] = sum(len(r['점']) for r in res['밴드'])
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = out or os.path.join(ROOT, 'results', f'band_{market}.json')
    if not os.path.isabs(p): p = os.path.join(ROOT, p)
    json.dump(res, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def report(res: dict, top: int = 30):
    sgs = res.get('sigma') or {}
    print(f"\n## S9 밴드 지도 — {res['market']} {res['preset']} "
          f"({res['시도']}칸 · {res['elapsed_s']}s · 격자 {res['격자']['칸']}칸/팩터)")
    print(f"  분위 밴드로 건다 — 값이 아니라 **그 주에 다른 조건을 통과한 종목들 사이의 순위**.")
    blob = ' · '.join(f'{k}칸 {v}%p' for k, v in sorted(sgs.items(), key=lambda kv: int(kv[0])))
    print(f"  **1σ(종목 수마다 따로 쟀다) — {blob}.** 이보다 작은 차이는 읽지 않는다.")
    for np_ in sorted({r['종목'] for r in res['밴드']}):
        rows = [r for r in res['밴드'] if r['종목'] == np_]
        b = rows[0]['기준']
        print(f"\n  ── 종목 {np_}칸 · σ {sgs.get(str(np_))}%p "
              f"· 출발 v1.9 CAGR {b['CAGR']}% · MDD {b['MDD']}%")
        print(f"  {'필드':14s}{'최고CAGR':>9}{'밴드(분위)':>13}{'이웃':>8}{'중앙':>8}"
              f"{'1σ초과':>8}{'덩어리':>8}{'모양':>12}")
        for r in sorted(rows, key=lambda r: -((r['1σ덩어리'] or {}).get('최대덩어리') or 0)):
            s1 = r['1σ덩어리'] or {}
            band = f"{r['최고밴드'][0]:.1f}~{r['최고밴드'][1]:.1f}"
            kind = '한쪽 끝' if r['한쪽'] else '가운데 띠'
            print(f"  {r['필드']:14s}{r['최고']:>9.2f}{band:>13}"
                  f"{(r['이웃평균'] if r['이웃평균'] is not None else 0):>8.2f}{r['중앙']:>8.2f}"
                  f"{s1.get('초과칸', 0):>8d}{s1.get('최대덩어리', 0):>8d}{kind:>12}")
    print("\n  읽는 법 — **1σ 초과 칸이 한 덩어리로 3칸 이상**이어야 '이 팩터는 여기부터 여기가 좋다'")
    print("           고 말할 수 있다. 1칸이면 그건 밴드가 아니라 **섬**이다.")
    print("           '가운데 띠'면 그 팩터는 단조롭지 않다 — 한쪽만 거는 필터로는 못 잡는다.")
    print("           '한쪽 끝'이면 밴드로 만들 이유가 없다. 한쪽 조건 하나로 충분하다.")


def chart(res: dict, path: str | None = None, cols: int = 5):
    """밴드 지도를 한 장에. x = 상한 분위 · y = 하한 분위 · 색 = CAGR."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    for np_ in sorted({r['종목'] for r in res['밴드']}):
        rows = [r for r in res['밴드'] if r['종목'] == np_]
        if not rows:
            continue
        b = rows[0]['기준']['CAGR']
        n = len(rows)
        rr = (n + cols - 1) // cols
        fig = make_subplots(rows=rr, cols=cols,
                            subplot_titles=[f"{r['필드']}  최고 {r['최고']:.1f}" for r in rows],
                            vertical_spacing=0.08, horizontal_spacing=0.05)
        for k, r in enumerate(rows):
            Z = np.asarray(r['CAGR'], float)
            fig.add_trace(go.Heatmap(z=Z, x=r['상한'], y=r['하한'], coloraxis='coloraxis',
                                     hovertemplate='하한 %{y:.1f} ~ 상한 %{x:.1f}<br>CAGR %{z:.2f}%<extra></extra>'),
                          row=k // cols + 1, col=k % cols + 1)
        fig.update_layout(height=250 * rr, width=330 * cols, template='plotly_white',
                          coloraxis=dict(colorscale='RdYlGn', cmid=b),
                          title=f"S9 밴드 지도 — {res['market']} · 종목 {np_}칸 · "
                                f"가운데 = 출발 v1.9 ({b}%) · x 상한분위 · y 하한분위",
                          margin=dict(l=40, r=20, t=70, b=40), font=dict(size=10))
        p = path or os.path.join(ROOT, 'results', f"band_{res['market']}_{np_}.png")
        fig.write_image(p, scale=2)
        print(f'→ {p}')
    return True


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--fields', default='')
    ap.add_argument('--posns', default='30')
    ap.add_argument('--step', type=float, default=STEP)
    ap.add_argument('--min-width', type=float, default=MIN_W)
    ap.add_argument('--load', default='')
    ap.add_argument('--chart', action='store_true')
    ap.add_argument('--out', default='')   # 다른 종목 수로 다시 돌릴 때 band_KR.json 을 덮지 않게
    a = ap.parse_args()
    if a.load:
        r = json.load(open(a.load, encoding='utf-8'))
        report(r)
        if a.chart:
            chart(r)
        return
    r = run(a.market, a.preset, [x for x in a.fields.split(',') if x] or None,
            tuple(int(x) for x in a.posns.split(',')), a.step, a.min_width,
            out=a.out or None)
    report(r)
    chart(r)


if __name__ == '__main__':
    main()
