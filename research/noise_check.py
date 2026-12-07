# -*- coding: utf-8 -*-
"""오차막대 — 곡선의 울퉁불퉁함 중 얼마가 '신호'이고 얼마가 '운'인가.

**왜 이게 먼저인가.** 2026-12-07 차니: "어떻게 수익률 곡선이 정규분포를 하나도 안 닮을 수가 있지?"
두 가지를 답해야 한다.

  ① 그 그림은 **분포가 아니라 반응 곡선**이다. x 가 확률변수가 아니라 내가 고른 설정값이니
     정규분포가 될 이유가 없다. 기대할 모양은 종이 아니라 **혹** 이다(조일수록 좋아지다가,
     너무 조이면 종목이 모자라 나빠지는).
  ② 그런데 혹이 아니라 **톱니**다. 원인 후보가 셋인데, **우리는 지금까지 오차막대를 한 번도
     안 쟀다.** 38.25% 와 옆칸 20% 의 차이가 몇 시그마인지 모르면 곡선을 읽을 수 없다.

**재는 법 — 전략을 안 바꾸고 흔든다.**

  A. `시작주` — 시작일을 1~N 주 밀어 돌린다. 전략은 그대로다. 창이 조금 짧아지는 것 말고는
     달라지는 게 없는데 CAGR 이 움직인다면 그만큼이 **경로의 운**이다.
  B. `종목수` — 같은 곡선을 max_pos 10 과 30 으로 돌린다. 톱니가 **포트폴리오의 이산성**
     때문이라는 가설의 검증이다(10종목 중 1종목 교체 = 10% 가 통째로 바뀜 · 30종목이면 3%).
     30종목에서 곡선이 매끄러워지면 톱니의 원인은 팩터가 아니라 **칸 수**다.
  C. `상폐충격` — 이미 있는 shock 손잡이를 아주 작게(0.1%) 걸고 seed 를 바꾼다.
     종목 몇 개가 무작위로 빠질 때 성적이 얼마나 흔들리나 = 한 종목의 무게.

결론을 쓰는 법: **옆칸과의 차이가 1σ 를 못 넘으면 그 차이는 읽지 않는다.**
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


def _mod(name):
    sp = importlib.util.spec_from_file_location(f'_nz_{name}', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _stat(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    if len(xs) < 2:
        return dict(n=len(xs))
    a = np.asarray(xs, float)
    return dict(n=len(a), 평균=round(float(a.mean()), 2), 표준편차=round(float(a.std(ddof=1)), 2),
                최소=round(float(a.min()), 2), 최대=round(float(a.max()), 2),
                폭=round(float(a.max() - a.min()), 2))


def run(market='KR', preset='v19', field='psr', points=30, offsets=12, seeds=8,
        posns=(10, 30), base_pos=None, cand=None, out=None) -> dict:
    """cand=[dict(field=..., op='pct_between', value=[lo,hi])] 로 **후보를 얹은 상태**의 σ.

    ⛔ 2026-12-07 차니 — **시계열을 잘라 비교하지 않는다.** 2017~2021 과 2022~2026 은
       시대가 다르다. 앞 구간에서 고른 것을 뒤 구간에 대보는 검증은 '팩터가 좋나'가 아니라
       '두 시대가 같나'를 재고, 시대는 늘 다르다. 여기에 구간 자르기 옵션을 두지 않는다
       (한 번 넣었다가 지웠다 — research/band_wf.py 와 함께 폐기).
    """
    S, FS, FC = _mod('sweep'), _mod('factor_search'), _mod('factor_curve')
    QS, UQ = S._mods()
    n_units = (offsets + seeds + len(posns) * points) // 2 + 2
    base, _idx, P, runner, t0, _ = S._prep(market, preset, 'none(CSCV)', None, None, n_units)
    if base_pos:
        # ⚠️ σ 는 **그 종목 수에서** 재야 한다. 10칸에서 잰 σ(2.92%p)를 30칸 지도에 들이대면
        #    30칸은 한 종목의 무게가 1/3 이라 σ 도 작아지는데, 과하게 엄한 잣대가 된다(12-07).
        base['max_pos'] = int(base_pos)
    res = dict(base_pos=base.get('max_pos'), run=time.strftime('%Y%m%dT%H%M%S'), kind='noise', market=market, preset=preset,
               field=field, points=int(points))

    if cand:
        base['filters'] = list(base.get('filters') or []) + [dict(c) for c in cand]
        base['logic'] = ''
        res['cand'] = [dict(c) for c in cand]
    def cagr(spec, **kw):
        r = UQ.run_raw(market, copy.deepcopy(spec), P, **kw)
        st = QS._row(r.get('stats'))
        return (S._py(st.get('CAGR')), S._py(st.get('MDD')))

    b0 = cagr(base)
    res['base'] = dict(CAGR=b0[0], MDD=b0[1], start=base.get('start'))
    print(f"  출발 v1.9  CAGR {b0[0]}% · MDD {b0[1]}%", flush=True)

    # ── A. 시작주를 민다 ────────────────────────────────────────────
    s0 = pd.Timestamp(base['start'])
    rows = []
    for k in range(int(offsets)):
        sp = dict(copy.deepcopy(base), start=(s0 + pd.Timedelta(weeks=k)).strftime('%Y-%m-%d'))
        c, m = cagr(sp)
        rows.append(dict(주=k, start=sp['start'], CAGR=c, MDD=m))
    res['시작주'] = dict(점=rows, 통계=_stat([r['CAGR'] for r in rows]))
    st = res['시작주']['통계']
    print(f"  A 시작주 {offsets}개 — CAGR {st.get('최소')}~{st.get('최대')} "
          f"(σ {st.get('표준편차')} · 폭 {st.get('폭')})", flush=True)

    # ── C. 아주 작은 상폐 충격, seed 만 바꾼다 ──────────────────────
    rows = []
    for sd in range(int(seeds)):
        c, m = cagr(base, shock=0.001, seed=sd)
        rows.append(dict(seed=sd, CAGR=c, MDD=m))
    res['무작위탈락'] = dict(확률='주당 0.1%', 점=rows, 통계=_stat([r['CAGR'] for r in rows]))
    st = res['무작위탈락']['통계']
    print(f"  C 무작위 탈락(주당 0.1%) seed {seeds}개 — CAGR {st.get('최소')}~{st.get('최대')} "
          f"(σ {st.get('표준편차')})", flush=True)

    # ── B. 같은 곡선을 종목 수 바꿔 가며 ───────────────────────────
    g, f, op = next(x for x in FC.FIELDS if x[1] == field)
    gq = FC.grid_q(P, f, points)
    res['곡선'] = {}
    for np_ in posns:
        bb = copy.deepcopy(base)
        bb['max_pos'] = int(np_)
        pts = []
        for v, q in gq:
            spec = FC._with(FS, bb, [(g, f, op, v)], 'add')
            c, m = cagr(spec)
            pts.append(dict(임계=v, 분위=q, CAGR=c, MDD=m))
        ys = [p['CAGR'] for p in pts if p['CAGR'] is not None]
        d = np.abs(np.diff(ys)) if len(ys) > 2 else np.array([0.0])
        sh = FC._shape([p['임계'] for p in pts], [p['CAGR'] for p in pts])
        res['곡선'][str(np_)] = dict(max_pos=np_, 점=pts, 모양=sh,
                                    옆칸차_중앙=round(float(np.median(d)), 2),
                                    옆칸차_최대=round(float(d.max()), 2),
                                    기준=cagr(bb)[0])
        r = res['곡선'][str(np_)]
        print(f"  B max_pos {np_:2d} — 옆칸차 중앙 {r['옆칸차_중앙']}%p (최대 {r['옆칸차_최대']}) "
              f"· 톱니 {sh.get('톱니')} · 최고 {sh.get('최고')} · 출발 {r['기준']}", flush=True)

    res['elapsed_s'] = round(time.time() - t0, 1)
    p = out or os.path.join(
        ROOT, 'results', f'noise_{market}' + (f'_{base_pos}' if base_pos else '') + '.json')
    if not os.path.isabs(p):
        p = os.path.join(ROOT, p)
    json.dump(res, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'→ {p}')
    return res


def report(res: dict):
    print(f"\n## 오차막대 — {res['market']} · {res['field']} · 종목 {res.get('base_pos')}칸 ({res['elapsed_s']}s)")
    print(f"  출발 v1.9 CAGR {res['base']['CAGR']}%")
    for k in ('시작주', '무작위탈락'):
        s = res[k]['통계']
        print(f"  {k:8s} n={s.get('n')} · 평균 {s.get('평균')}% · **σ {s.get('표준편차')}%p** "
              f"· 폭 {s.get('폭')}%p ({s.get('최소')}~{s.get('최대')})")
    sig = max((res[k]['통계'].get('표준편차') or 0) for k in ('시작주', '무작위탈락'))
    print(f"\n  → **1σ ≈ {sig}%p.** 곡선에서 옆칸과의 차이가 이보다 작으면 읽지 않는다.")
    print(f"\n  {'max_pos':>8}{'옆칸차 중앙':>12}{'옆칸차 최대':>12}{'톱니':>7}{'고원폭':>8}{'최고':>8}{'출발':>8}")
    for k, c in sorted(res['곡선'].items(), key=lambda kv: int(kv[0])):
        m = c['모양']
        g = lambda v, w, p=2: ('-'.rjust(w) if v is None else f'{v:{w}.{p}f}')
        print(f"  {c['max_pos']:>8d}{c['옆칸차_중앙']:>12.2f}{c['옆칸차_최대']:>12.2f}"
              f"{g(m.get('톱니'), 7)}{g(m.get('고원폭'), 8)}{g(m.get('최고'), 8)}{g(c['기준'], 8)}")
    ks = sorted(res['곡선'], key=int)
    if len(ks) > 1:
        a, b = res['곡선'][ks[0]], res['곡선'][ks[-1]]
        r = (b['옆칸차_중앙'] / a['옆칸차_중앙']) if a['옆칸차_중앙'] else None
        print(f"\n  → 종목 수를 {a['max_pos']}→{b['max_pos']} 로 늘리면 옆칸차가 "
              f"{'×%.2f' % r if r else '-'} 가 된다.")
        print("     1 보다 많이 작으면 톱니의 원인은 팩터가 아니라 **포트폴리오의 칸 수**다")
        print(f"     ({a['max_pos']}종목에서 한 종목 교체 = {100 / a['max_pos']:.0f}% 가 통째로 바뀜).")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--field', default='psr')
    ap.add_argument('--points', type=int, default=30)
    ap.add_argument('--offsets', type=int, default=12)
    ap.add_argument('--seeds', type=int, default=8)
    ap.add_argument('--posns', default='10,30')
    ap.add_argument('--base-pos', type=int, default=0)
    ap.add_argument('--load', default='')
    ap.add_argument('--cand', default='', help="'dist_hi:52=0.7~1.0' — 후보를 얹은 σ")
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if a.load:
        report(json.load(open(a.load, encoding='utf-8')))
        return
    cand = []
    for c in (a.cand.split(',') if a.cand else []):
        f, bd = c.rsplit('=', 1)
        lo, hi = bd.split('~')
        cand.append(dict(field=f, op='pct_between', value=[float(lo), float(hi)]))
    report(run(a.market, a.preset, a.field, a.points, a.offsets, a.seeds,
               tuple(int(x) for x in a.posns.split(',') if x), a.base_pos or None,
               cand=cand or None, out=a.out or None))


if __name__ == '__main__':
    main()
