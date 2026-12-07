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

    yrs = list(range(int(a1[:4]), 2027))

    def ev(spec):
        r = runner(copy.deepcopy(spec))
        eq = r.get('equity')
        st = QS._row(r.get('stats'))
        # 매년 다시 고르기(S8b)에 필요한 두 조각 — 자본곡선을 더 자를 뿐, 런은 한 번 그대로다.
        #   누적[y] = 시작~y년말 (고르는 눈)  ·  연도[y] = y년 한 해 수익률 (성적)
        return dict(IS=FS._seg(eq, a0, a1), OOS=FS._seg(eq, b0, b1),
                    전체=FS._seg(eq), 매도=S._py(st.get('n')),
                    누적={y: FS._seg(eq, None, f'{y}-12-31') for y in yrs},
                    연도=FS._years(eq))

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


def anchored(res: dict, first: int | None = None) -> dict:
    """S8b — **매년 다시 고른다** (anchored walk-forward).

    S8 은 2021년 말에 한 번 고르고 끝이다. 고른 값이 한 번뿐이라 결과가 그 한 번의
    운에 크게 달린다. 게다가 KR 의 IS(2017-06~2021-12)는 **횡보장**이라 배울 게 적다 —
    거기서 고른 게 안 먹힌다고 '팩터가 가짜'라고 단정하면 검사가 너무 가혹하다.

    그래서 매년 말에 **그때까지만 보고** 다시 고르고, **다음 한 해**의 성적을 적는다.
    2020~2025 → 여섯 번의 독립된 선택과 여섯 해의 외표본. 런을 더 돌리지 않는다 —
    같은 자본곡선을 더 잘게 자를 뿐이다.

    적는 것: 해마다 `고른 값` · `그 해 수익률` · `출발 v1.9 의 그 해 수익률` · 차.
    여섯 해 **차의 중앙값과 몇 해나 이겼나** 가 결론이다. 평균이 아니라 중앙값을 쓴다 —
    한 해가 전부를 만드는 일(rev_yoy 가 그랬다)을 섞지 않기 위해서다.
    """
    b = res['base']
    out = []
    for c in res.get('곡선', []):
        rows = [r for r in c['점'] if r.get('누적') and r.get('연도')]
        if not rows:
            continue
        ys = sorted({int(y) for r in rows for y in r['연도']})
        y0 = first or (int(res['창']['IS'][1][:4]) - 2)      # KR 기본 2019년 말에 첫 선택
        picks, diffs = [], []
        for y in [y for y in ys if y0 <= y < ys[-1]]:
            ok = [r for r in rows
                  if (r['누적'].get(y) or r['누적'].get(str(y)) or {}).get('Calmar') is not None
                  and (r['누적'].get(y) or r['누적'].get(str(y)) or {}).get('weeks', 0) > 50]
            if not ok:
                continue
            key = lambda r: ((r['누적'].get(y) or r['누적'].get(str(y)))['Calmar'], r.get('매도') or 0)
            pk = max(ok, key=key)
            nxt = str(y + 1)
            got = pk['연도'].get(nxt, pk['연도'].get(y + 1))
            bas = b['연도'].get(nxt, b['연도'].get(y + 1))
            if got is None or bas is None:
                continue
            # ⚠️ '출발 대비'는 출발이 0 근처면 아무 말도 못 한다(US OOS CAGR -0.19% → 19개 중 15개
            #    가 '이겼다'). 진짜 질문은 **고르는 행위가 값을 만드는가** 다 — 그래서 그 해
            #    임계값 전체의 **중앙값**(= 아무거나 집었을 때)과도 견준다.
            alls = [r['연도'].get(nxt, r['연도'].get(y + 1)) for r in ok]
            alls = [v for v in alls if v is not None]
            mid = float(np.median(alls)) if alls else None
            picks.append(dict(고른해=y, 임계=pk['임계'], 분위=pk.get('분위'), 적용해=y + 1, 수익=got, 출발=bas,
                              차=round(got - bas, 2), 무작위=(None if mid is None else round(mid, 2)),
                              차무작위=(None if mid is None else round(got - mid, 2)),
                              무효=(abs(got - bas) < 1e-9)))
            diffs.append(got - bas)
        if len(picks) < 3:
            continue
        rnd = [p['차무작위'] for p in picks if p['차무작위'] is not None]
        out.append(dict(필드=c['필드'], n=len(picks), 선택=picks,
                        중앙차=round(float(np.median(diffs)), 2),
                        이긴해=int(sum(1 for d in diffs if d > 0)),
                        최악=round(float(min(diffs)), 2),
                        중앙차_무작위=(round(float(np.median(rnd)), 2) if rnd else None),
                        무작위이긴해=(int(sum(1 for d in rnd if d > 0)) if rnd else None),
                        무효선택=int(sum(1 for p in picks if p.get('무효'))),
                        # 임계변동 = 해마다 고른 값이 얼마나 춤추나. **분위수**로 잰다 —
                        #   값 그대로 std/|mean| 로 재면 평균이 0 근처인 축(ma_gap:20 은 0 언저리)에서
                        #   23.94 같은 숫자가 나와 아무 뜻이 없다(12-07). 분위는 늘 0~1 이라 비교된다.
                        임계변동=(round(float(np.std([p['분위'] for p in picks])), 3)
                              if all(p.get('분위') is not None for p in picks) else None)))
    res['매년'] = sorted(out, key=lambda r: -r['중앙차'])
    return res


def report_anchored(res: dict):
    rows = res.get('매년') or []
    if not rows:
        print('\n  (매년 다시 고르기: 쓸 자료 없음 — 누적·연도 조각이 없는 옛 결과 파일)')
        return
    print(f"\n## S8b — **매년 다시 고른다** ({res['market']}) · 선택 {rows[0]['n']}회")
    print('  그 해까지만 보고 고르고, 다음 한 해를 쓰기만 한다. 차 = 그 해 수익률 − 출발 v1.9 의 그 해.')
    rows = sorted(rows, key=lambda r: -((r.get('중앙차_무작위') if r.get('중앙차_무작위') is not None else -99)))
    print(f"\n  {'필드':14s}{'vs출발':>8}{'이긴해':>8}{'vs무작위':>10}{'이긴해':>8}{'무효':>6}"
          f"{'최악':>8}{'임계변동':>9}  판정")
    for r in rows:
        vs_b = r['중앙차'] > 0 and r['이긴해'] > r['n'] / 2
        vr, kr_ = r.get('중앙차_무작위'), r.get('무작위이긴해')
        vs_r = vr is not None and vr > 0 and (kr_ or 0) > r['n'] / 2
        if r['무효선택'] >= r['n'] / 2:
            vd = f"기각 — {r['무효선택']}/{r['n']} 해는 **아무것도 안 거르는 값**을 골랐다"
        elif vs_b and vs_r:
            vd = '통과 — 고르는 행위가 값을 만든다'
        elif vs_b:
            vd = '기각 — 출발은 이겼지만 **아무 값이나 집어도 같다**(고를 이유가 없다)'
        else:
            vd = '기각 — 출발도 못 이긴다'
        g = lambda v, w, p='+': ('-'.rjust(w) if v is None else f'{v:{p}{w}.2f}')
        print(f"  {r['필드']:14s}{g(r['중앙차'], 8)}{r['이긴해']:>5d}/{r['n']:<2d}"
              f"{g(vr, 10)}{(kr_ if kr_ is not None else 0):>5d}/{r['n']:<2d}"
              f"{r['무효선택']:>4d}/{r['n']:<1d}{g(r['최악'], 8)}"
              f"{('-'.rjust(9) if r['임계변동'] is None else f"{r['임계변동']:9.2f}")}  {vd}")
    print('\n  읽는 법 — **두 칸이 다 양수**여야 한다.')
    print('           `vs출발` = 팩터가 도움이 되나. 출발의 성적이 0 근처면 이 칸은 아무 말도 못 한다')
    print('           (US OOS CAGR -0.19% → 19개 중 15개가 "이겼다").')
    print('           `vs무작위` = **고르는 행위**가 값을 만드나. 그 해 임계값 전체의 중앙값과 견준다.')
    print('           0 근처면 조밀한 격자로 고른 의미가 없다 — 아무 값이나 집어도 같았다.')
    print('           **무효** = 그 해 고른 값이 출발과 한 글자도 다르지 않았다(안 거르는 값).')
    print('           **임계변동** = 해마다 고른 값의 **분위수** 표준편차(0~1). 0.2 를 넘으면 그 팩터에는')
    print('           안정된 값이 없다 — 올해 고를 값이 작년과 다르다면 내년에도 다를 것이다.')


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
    qs = [c['IS선택'].get('분위') for c in rows if c['IS선택'].get('분위') is not None]
    if qs:
        edge = sum(1 for q in qs if q <= 0.1 or q >= 0.9)
        print(f"\n  ⚠️ **IS 가 고른 값이 격자 끝에 붙은 팩터 {edge}/{len(qs)}**(분위 ≤0.1 또는 ≥0.9).")
        print("     끝으로 달아난다는 건 IS 구간 안에 '적당한 값'이 없다는 뜻이다 — 더 조일수록")
        print("     좋아지기만 하니 격자 끝을 집는다. 고원이 아니라 **벼랑 끝**을 고른 것이다.")
    if (b['OOS'].get('CAGR') or 0) <= 2:
        print(f"\n  ⚠️ **출발 v1.9 의 OOS CAGR 가 {b['OOS'].get('CAGR')}% 다.** 바닥이 0 이면 '출발 대비 +'")
        print("     는 아무 말도 못 한다 — 무엇을 더해도 이긴다. 이 시장에서는 이 표로 고르지 말 것.")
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
        r = json.load(open(a.load, encoding='utf-8'))
        report(r)
        report_anchored(anchored(r))
        return
    res = run(a.market, a.preset, [x for x in a.fields.split(',') if x] or None, a.points, a.mode)
    report(res)
    report_anchored(anchored(res))
    out = os.path.join(ROOT, 'results', f'walk_fwd_{a.market}' + ('_add' if a.mode == 'add' else '') + '.json')
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
