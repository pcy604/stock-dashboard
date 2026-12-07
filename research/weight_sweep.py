# -*- coding: utf-8 -*-
"""S12 — 집중 투자 · 불타기 · 비중 조절 (2026-12-07 차니: "제일 중요할 수도 있어")

> "워런 버핏도 그렇고 대부분의 대가들이 확실한 종목에 크게 베팅하는게 중요하다고 하는데,
>  **최대비중종목 비중이 20%는 반드시 되어야 함** / 20% x5종목이 아니라, 최대비중 종목이
>  2~3개 있고 나머지 종목은 더 낮은 비중으로 운영하는거지. 그리고 **불타기를 언제 해야할지**
>  이런 것도 잘 정해야 하고"

규칙으로 '이 종목은 확실하다'를 표현할 재료는 **이미 오르고 있다는 사실** 하나뿐이다
(버핏은 확신으로 하지만 우리는 규칙이다). 그래서 설계는 하나로 정해진다 —
**진입은 전부 똑같이 작게, 오른 놈에만 더 붓는다.** 10개 중 크게 오르는 2~3개만 커지니
차니가 말한 '최대비중 2~3개, 나머지 낮게'가 자동으로 나오고, `20%×5` 는 구조적으로
불가능해진다. 비중을 과거 데이터로 고르는 게 아니라 규칙이 만드는 거라 과적합도 아니다.

손잡이 5개를 **하나씩**(n=1) 조밀하게 돌린다.

  A 칸수     max_pos            — 기준 비중 = cap 이 없으면 1/max_pos
  B 첫매수   entry.init         — 기준의 몇 %로 들어가나
  C 매수상한 entry.cap          — **매수로** 도달할 수 있는 상한 (주가 상승은 별개)
  D 불타기폭 pyramid 간격 g     — 진입가 대비 +g% 마다 한 단계
  E 단계수   pyramid 단계 k     — 남은 (1-init) 을 k 등분해서 올린다

재는 것: CAGR·MDD·Calmar 와 **비중 실측** — 1등 비중 중앙 / 1등이 20% 를 넘은 주의 비율 /
상위3 합 중앙 / 종목 수 중앙. 수익만 보면 차니 요구를 만족하는지 알 수 없다.

⛔ **시계열을 자르지 않는다** (2026-12-07 차니). 전부 10년 전체 한 구간이다.

실행:  python research/weight_sweep.py --market KR
       python research/weight_sweep.py --load results/weight_KR.json
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod(name):
    sp = importlib.util.spec_from_file_location(
        f'_{name}_ws', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _pyr(init, g, k):
    """남은 (1-init) 을 k 등분해 +g%, +2g%, ... 에 올린다. k=0 이면 불타기 없음."""
    if k <= 0 or init >= 1.0:
        return []
    step = round((1.0 - init) / k, 4)
    return [[round(g * (i + 1), 2), step] for i in range(int(k))]


# 손잡이 — (이름, 설명, 점들을 spec 으로 바꾸는 함수)
def axes(base):
    b_pos = int(base.get('max_pos') or 10)
    b_init = float((base.get('entry') or {}).get('init', 1.0))
    b_pyr = (base.get('entry') or {}).get('pyramid') or []
    b_g = (b_pyr[0][0] if b_pyr else 10.0)
    b_k = len(b_pyr) or 2

    def mk(**kw):
        def f(v):
            s = copy.deepcopy(base)
            e = dict(s.get('entry') or {})
            pos, init, cap, g, k = b_pos, b_init, e.get('cap'), b_g, b_k
            if 'pos' in kw:
                pos = int(v)
            if 'init' in kw:
                init = float(v)
            if 'cap' in kw:
                cap = (None if v is None else float(v))
            if 'g' in kw:
                g = float(v)
            if 'k' in kw:
                k = int(v)
            s['max_pos'] = pos
            e['init'] = init
            e['cap'] = cap
            e['pyramid'] = _pyr(init, g, k)
            s['entry'] = e
            return s
        return f

    return [
        ('A 칸수',     'max_pos',     [4, 5, 6, 7, 8, 10, 12, 15, 20, 25],            mk(pos=1)),
        ('B 첫매수',   'entry.init',  [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],  mk(init=1)),
        ('C 매수상한', 'entry.cap',   [None, 0.10, 0.125, 0.15, 0.175, 0.20, 0.225,
                                       0.25, 0.30, 0.35, 0.40],                       mk(cap=1)),
        ('D 불타기폭', 'pyramid +g%', [3, 5, 7.5, 10, 12.5, 15, 20, 25, 30, 40],      mk(g=1)),
        ('E 단계수',   'pyramid 단계', [0, 1, 2, 3, 4, 5, 6],                          mk(k=1)),
    ]


def run(market='KR', preset='v19', only=None) -> dict:
    S, FS = _mod('sweep'), _mod('factor_search')
    QS, UQ = S._mods()
    base, _idx, P, _runner, t0, _ = S._prep(market, preset, 'none(CSCV)', None, None, 6)
    AX = [a for a in axes(base) if not only or a[0][0] in only or a[1] in only]

    def ev(spec):
        r = UQ.run_raw(market, copy.deepcopy(spec), P)
        st = QS._row(r.get('stats'))
        w = r.get('비중이력')
        g = FS._seg(r.get('equity'))
        d = dict(CAGR=g.get('CAGR'), MDD=g.get('MDD'), Calmar=g.get('Calmar'),
                 매도=S._py(st.get('n')), 연도=FS._years(r.get('equity')))
        if w is not None and len(w):
            live = w[w['종목수'] > 0]
            if len(live):
                d.update(일등중앙=round(float(live['1등'].median()) * 100, 2),
                         일등최대=round(float(live['1등'].max()) * 100, 2),
                         이십넘은주=round(float((live['1등'] >= 0.20).mean()) * 100, 1),
                         상위3중앙=round(float(live['상위3'].median()) * 100, 2),
                         종목수중앙=round(float(live['종목수'].median()), 1))
        return d

    b0 = ev(base)
    res = dict(run=time.strftime('%Y%m%dT%H%M%S'), kind='weight', market=market, preset=preset,
               질문='최대비중 20%+ · 2~3개 집중 · 불타기 조건 — 어디가 좋은가',
               요구='최대비중종목 20% 이상 · 최대비중 2~3개, 나머지는 낮게 (2026-12-07 차니)',
               base=b0, 출발설정={k: base.get(k) for k in ('max_pos', 'weight', 'max_w',
                                                           'trim', 'entry')}, 축=[])
    print(f"  출발 v1.9 — CAGR {b0['CAGR']}% · MDD {b0['MDD']}% · "
          f"1등 중앙 {b0.get('일등중앙')}% · 20% 넘은 주 {b0.get('이십넘은주')}% · "
          f"상위3 {b0.get('상위3중앙')}% · 종목 {b0.get('종목수중앙')}개", flush=True)
    for nm, key, pts, f in AX:
        rows = []
        for v in pts:
            d = ev(f(v))
            if not d['매도']:
                continue
            rows.append(dict(값=v, **d))
            print(f"    {nm} {key}={v!s:7s} CAGR {d['CAGR']:6.2f} MDD {d['MDD']:7.2f} "
                  f"1등 {d.get('일등중앙'):5}% 20%↑ {d.get('이십넘은주'):5}% "
                  f"상위3 {d.get('상위3중앙'):5}% 종목 {d.get('종목수중앙')}", flush=True)
        res['축'].append(dict(이름=nm, 손잡이=key, 점=rows))
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'weight_{market}.json')
    json.dump(res, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def report(res: dict):
    b = res['base']
    L = [f"\n## S12 집중 투자 · 불타기 · 비중 — {res['market']} ({res.get('elapsed_s')}s)",
         f"  요구: {res['요구']}",
         f"  ⛔ 시계열 안 자름 — 10년 전체 한 구간",
         f"\n  출발 v1.9 — CAGR {b['CAGR']}% · MDD {b['MDD']}% · Calmar {b['Calmar']}",
         f"             1등 비중 중앙 {b.get('일등중앙')}% · **20% 넘은 주 {b.get('이십넘은주')}%** "
         f"· 상위3 합 {b.get('상위3중앙')}% · 종목 {b.get('종목수중앙')}개"]
    for ax in res['축']:
        L += ['', f"  ── {ax['이름']} ({ax['손잡이']})",
              f"  {'값':>8}{'CAGR':>8}{'MDD':>8}{'Calmar':>8}{'1등중앙':>8}"
              f"{'20%↑주':>8}{'상위3':>8}{'종목':>6}{'매도':>7}"]
        for r in ax['점']:
            L.append(f"  {str(r['값']):>8}{(r['CAGR'] or 0):>8.2f}{(r['MDD'] or 0):>8.2f}"
                     f"{(r['Calmar'] or 0):>8.3f}{(r.get('일등중앙') or 0):>8.2f}"
                     f"{(r.get('이십넘은주') or 0):>8.1f}{(r.get('상위3중앙') or 0):>8.2f}"
                     f"{(r.get('종목수중앙') or 0):>6.1f}{(r['매도'] or 0):>7.0f}")
    L += ['', "  `20%↑주` = 1등 종목 비중이 20% 를 넘은 주의 비율. **차니 요구를 만족하는 정도**다.",
          "  수익만 보면 요구를 만족하는지 알 수 없어서 같이 뽑는다."]
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--only', default='', help='A,B,C,D,E 또는 손잡이 이름')
    ap.add_argument('--load', default='')
    a = ap.parse_args()
    if a.load:
        print(report(json.load(open(a.load, encoding='utf-8'))))
        return
    print(report(run(a.market, a.preset, [x for x in a.only.split(',') if x] or None)))


if __name__ == '__main__':
    main()
