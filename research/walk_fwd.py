# -*- coding: utf-8 -*-
"""S8 — 시간으로 자른 검증 (walk-forward).

**왜 이게 필요한가.** S5 의 조밀한 곡선도, S7 의 2팩터 격자도, 레짐을 나눠 '나쁜 쪽'을
보는 선택 기준도, 전부 **전 구간을 보고 고른다.** 레짐 분리는 "두 레짐 다 좋은 것"을
고르는 것이지 "안 본 구간에서도 좋은 것"을 고르는 게 아니다. 2026-12-07 robust_one 에서
KR 이 12/12 로 전부 통과한 것이, 정말 단단해서인지 **같은 표본 위의 12번이라서**인지
가를 방법은 하나뿐이다 — 앞 절반만 보고 고르고, 뒷 절반에서 쓰기만 해 본다.

**설계.**
  · 한 번만 돌린다. 자본곡선을 두 창으로 잘라 IS/OOS 성적을 함께 적는다
    (포지션이 창을 넘어 이어진다 — 실제 운용과 같다).
  · 고르는 눈은 **IS 뿐**이다. 뒤는 안 본다.
  · 보고하는 것: 'IS 최고점의 OOS 성적' vs 'OOS 최고점'(= 사후에 알았다면).
    둘의 차 = **고른 값이 미래에 얼마나 손해였나**.
  · 같이 적는 것: IS→OOS 순위상관(ρ). 음수면 IS 에서 잘 고를수록 OOS 가 나쁘다 —
    그 팩터는 고를 가치가 없다(CSCV 의 slope 와 같은 뜻, 시간 축으로).

**읽는 법.** `OOS(IS선택)` 이 `OOS(출발)` 보다 꾸준히 높아야 그 팩터를 채택한다.
그게 아니라 `OOS(최고)` 만 높으면 그건 **지금 와서 보니** 좋았던 값이고, 2021년의
우리는 그 값을 고를 수 없었다.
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
    sp = importlib.util.spec_from_file_location(f'_wf_{name}', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# 앞 절반 / 뒷 절반. OOS 가 2022 폭락 + 2023~25 폭등을 **둘 다** 품게 잘랐다 —
# 한쪽 장세만 든 OOS 는 외표본이 아니라 그냥 다른 레짐이다.
WINDOW = {
    'KR': (('2017-06-01', '2021-12-31'), ('2022-01-01', None)),
    'US': (('2017-06-01', '2021-12-31'), ('2022-01-01', None)),
}


def _pick(rows, key='Calmar'):
    """IS 성적이 가장 좋은 점. 동점이면 더 느슨한(= 후보가 많은) 쪽 — 과적합 쪽으로 안 기울게."""
    ok = [r for r in rows if r['IS'].get(key) is not None and r['IS'].get('weeks', 0) > 20]
    if not ok:
        return None
    best = max(r['IS'][key] for r in ok)
    cands = [r for r in ok if r['IS'][key] >= best - 1e-9]
    return max(cands, key=lambda r: (r.get('매도') or 0))


def run(market='KR', preset='v19', fields=None, points=20, mode='add', tag=None) -> dict:
    S, FS, FC = _mod('sweep'), _mod('factor_search'), _mod('factor_curve')
    QS, _UQ = S._mods()
    (a0, a1), (b0, b1) = WINDOW[market]
    tag = tag or f'wf_{market}' + ('_add' if mode == 'add' else '')
    picks = [f for f in FC.FIELDS if not fields or f[1] in fields]
    digs = [d for d in FC.DIGITAL if not fields or d[1] in fields]
    base, _idx, P, runner, t0, _ = S._prep(market, preset, 'none(CSCV)', None, None,
                                           max(1, (len(picks) * points + len(digs)) // 2))

    def ev(spec):
        r = runner(copy.deepcopy(spec))
        eq = r.get('equity')
        st = QS._row(r.get('stats'))
        return dict(IS=FS._seg(eq, a0, a1), OOS=FS._seg(eq, b0, b1),
                    전체=FS._seg(eq), 매도=S._py(st.get('n')))

    b = ev(base)
    res = dict(run=time.strftime('%Y%m%dT%H%M%S'), tag=tag, kind='walk_fwd', market=market,
               preset=preset, mode=mode, points=int(points),
               창=dict(IS=[a0, a1], OOS=[b0, b1]), base=b, 곡선=[], case=[])
    print(f"  출발 v1.9  IS {b['IS']['CAGR']}% (Calmar {b['IS']['Calmar']}) → "
          f"OOS {b['OOS']['CAGR']}% (Calmar {b['OOS']['Calmar']})", flush=True)

    for g, f, op in picks:
        gq = FC.grid_q(P, f, points)
        rows = []
        for v, q in gq:
            spec = FC._with(FS, base, [(g, f, op, v)], mode)
            r = ev(spec)
            if FC._dead(dict(매도=r['매도'], CAGR=r['전체']['CAGR'], MDD=r['전체']['MDD'])):
                continue                       # 후보 0종목 — 성적이 아니다
            rows.append(dict(임계=v, 분위=q, **r))
        if len(rows) < 5:
            print(f'  ⏭  {f}: 쓸 점이 {len(rows)}개뿐', flush=True)
            continue
        pk = _pick(rows)
        oos_best = max(rows, key=lambda r: (r['OOS'].get('Calmar') if r['OOS'].get('Calmar') is not None else -9))
        xs = pd.Series([r['IS'].get('Calmar') for r in rows], dtype=float)
        ys = pd.Series([r['OOS'].get('Calmar') for r in rows], dtype=float)
        rho = xs.rank().corr(ys.rank()) if xs.notna().sum() > 4 and ys.notna().sum() > 4 else None
        res['곡선'].append(dict(묶음=g, 필드=f, 방향=op, 점=rows, n=len(rows),
                               IS선택=dict(임계=pk['임계'], 분위=pk['분위'], IS=pk['IS'], OOS=pk['OOS']) if pk else None,
                               OOS최고=dict(임계=oos_best['임계'], OOS=oos_best['OOS']),
                               IS_OOS_rho=(round(float(rho), 3) if rho is not None and np.isfinite(rho) else None)))
        c = res['곡선'][-1]
        s = c['IS선택']
        print(f"  ✓ {f:12s} IS 고른값 {s['임계']:.4g} → OOS Calmar {s['OOS']['Calmar']} "
              f"(출발 {b['OOS']['Calmar']} · 사후최고 {oos_best['OOS']['Calmar']}) · ρ {c['IS_OOS_rho']}", flush=True)

    for g, f in digs:
        r = ev(FC._with(FS, base, [(g, f, '==', 1)], mode))
        res['case'].append(dict(묶음=g, 필드=f, **r))
        print(f"  ✓ {f:12s} case — IS Calmar {r['IS']['Calmar']} → OOS {r['OOS']['Calmar']}", flush=True)

    res['elapsed_s'] = round(time.time() - t0, 1)
    out = os.path.join(ROOT, 'results', f'walk_fwd_{market}' + ('_add' if mode == 'add' else '') + '.json')
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'→ {out}')
    return res


def report(res: dict):
    b = res['base']
    print(f"\n## S8 — 앞 절반에서 고르고, 뒷 절반에서 쓰기만 한다 ({res['market']} · 모드 {res['mode']})")
    print(f"  IS {res['창']['IS'][0]}~{res['창']['IS'][1]}  ·  OOS {res['창']['OOS'][0]}~")
    print(f"  출발 v1.9 — IS CAGR {b['IS']['CAGR']}% Calmar {b['IS']['Calmar']} "
          f"│ OOS CAGR {b['OOS']['CAGR']}% Calmar {b['OOS']['Calmar']} MDD {b['OOS']['MDD']}%")
    print(f"\n  {'필드':14s}{'IS고른값':>10}{'분위':>6}{'IS Cal':>8}{'OOS Cal':>9}{'OOS CAGR':>10}"
          f"{'출발대비':>9}{'사후최고':>9}{'놓친폭':>8}{'ρ':>7}  판정")
    bo = b['OOS']['Calmar'] or 0
    rows = [c for c in res['곡선'] if c.get('IS선택')]
    for c in sorted(rows, key=lambda c: -((c['IS선택']['OOS'].get('Calmar')) or -9)):
        s, h = c['IS선택'], c['OOS최고']
        oc = s['OOS'].get('Calmar')
        hc = h['OOS'].get('Calmar')
        d = (oc - bo) if oc is not None else None
        miss = (hc - oc) if (oc is not None and hc is not None) else None
        rho = c['IS_OOS_rho']
        if oc is None:
            vd = '판정불가'
        elif d is not None and d > 0 and (rho or 0) > 0:
            vd = '통과 — 골랐고 먹혔다'
        elif d is not None and d > 0:
            vd = f'보류 — 먹혔지만 ρ {rho} (운일 수 있다)'
        else:
            vd = '기각 — 고른 값이 출발만 못하다'
        g = lambda v, w, p: ('-'.rjust(w) if v is None else f'{v:{w}.{p}f}')
        print(f"  {c['필드']:14s}{s['임계']:>10.4g}{g(s.get('분위'), 6, 2)}{g(s['IS'].get('Calmar'), 8, 3)}"
              f"{g(oc, 9, 3)}{g(s['OOS'].get('CAGR'), 10, 2)}{g(d, 9, 3)}{g(hc, 9, 3)}{g(miss, 8, 3)}"
              f"{g(rho, 7, 2)}  {vd}")
    if res.get('case'):
        print(f"\n  ── 0/1 필드")
        for c in sorted(res['case'], key=lambda x: -((x['OOS'].get('Calmar')) or -9)):
            oc = c['OOS'].get('Calmar')
            print(f"  {c['필드']:14s} IS Calmar {c['IS'].get('Calmar')} → OOS {oc} "
                  f"(출발 {bo:.3f}) · OOS CAGR {c['OOS'].get('CAGR')}%")
    print("\n  읽는 법 — **'출발대비'가 양수**여야 채택한다. 그래야 '2021년의 우리가 고를 수 있었고,")
    print("           그 뒤 5년 동안 실제로 도움이 됐다' 는 뜻이다.")
    print("           **ρ 가 음수**면 IS 에서 좋을수록 OOS 가 나빴다는 뜻 — 출발대비가 양수여도 운이다.")
    print("           **놓친폭**이 크면 그 팩터는 임계값에 민감하다(사후 최고점은 못 고른다 — 정상).")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--points', type=int, default=20)
    ap.add_argument('--mode', default='add', choices=['add', 'replace'])
    ap.add_argument('--fields', default='')
    ap.add_argument('--load', default='')
    a = ap.parse_args()
    if a.load:
        report(json.load(open(a.load, encoding='utf-8')))
        return
    res = run(a.market, a.preset, [x for x in a.fields.split(',') if x] or None, a.points, a.mode)
    report(res)


if __name__ == '__main__':
    main()
