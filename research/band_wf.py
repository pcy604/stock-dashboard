# -*- coding: utf-8 -*-
"""S11 — 분위 밴드의 워크포워드 (2026-12-07)

S8/S8b 는 전부 **고정값**으로 돌렸다. 그런데 12-07 에 밝혀진 것은 고정값이 시장·시간을
못 넘는다는 것이었다(`psr ≤ 1.681` 이 v1.9 모수의 35~59% 를 해마다 다르게 남긴다).
그래서 워크포워드를 **분위 밴드로 다시 돌린다.** 이게 S9/S10 의 결과에 대한 유일한
정직한 검사다 — S9·S10 의 숫자는 전부 표본 내다.

재는 것 셋.

  ① IS→OOS      IS(2017-06~2021-12) 에서만 밴드를 고르고, OOS(2022~) 성적을 본다.
                 **고른 밴드의 OOS** 를 출발 v1.9 의 OOS 와, 그리고 전체 칸의 **OOS 중앙**과
                 비교한다. 중앙을 못 넘으면 '고르는 행위'가 값을 못 보탠 것이다 —
                 밴드가 좋아서가 아니라 아무 밴드나 좋았던 것이다.
  ② 사후최고와의 거리  OOS 를 미리 알았다면 골랐을 칸. IS 선택이 여기서 얼마나 먼가.
  ③ 매년 다시 고르기   해마다 그때까지의 누적으로 다시 고르고 **다음 해**를 먹는다.
                 고른 밴드가 해마다 춤추면(임계변동) 그 팩터에는 '좋은 구간'이 없다.

⚠️ 분위는 고정값보다 **덜 흔들려야 정상이다.** 그게 분위를 쓰는 이유다. 안 그러면
   분위로 바꾼 것 자체가 헛일이었다는 뜻이니, 결과가 그렇게 나오면 그렇게 적는다.

실행:  python research/band_wf.py --market KR --fields rev_yoy,rs,dist_hi:52
       python research/band_wf.py --load results/band_wf_KR.json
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
        f'_{name}_bwf', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _key(c):
    return f'{c[0]}_{c[1]}'


def _pick(rows, key='Calmar'):
    """IS 성적으로 고른다. 동점이면 **폭이 넓은 쪽** — 좁은 밴드는 종목 수로 운을 산다."""
    ok = [r for r in rows if r['IS'].get(key) is not None]
    if not ok:
        return None
    return max(ok, key=lambda r: (r['IS'][key], r['밴드'][1] - r['밴드'][0]))


def run(market='KR', preset='v19', fields=None, posn=30, step=None, min_w=None,
        pairs=None) -> dict:
    S, FS, FC = _mod('sweep'), _mod('factor_search'), _mod('factor_curve')
    BS, WF = _mod('band_sweep'), _mod('walk_fwd')
    QS, _UQ = S._mods()
    cs = BS.cells(step if step is not None else BS.STEP,
                  min_w if min_w is not None else BS.MIN_W)
    picks = [f for f in FC.FIELDS if not fields or f[1] in fields]
    pairs = pairs or []
    (a0, a1), (b0, b1) = WF.WINDOW[market]
    yrs = list(range(int(a1[:4]), 2027))
    n_run = (len(picks) + len(pairs)) * len(cs)
    base, _idx, _P, runner, t0, _ = S._prep(market, preset, 'none(CSCV)', None, None,
                                            max(1, n_run // 2))
    base = copy.deepcopy(base)
    base['max_pos'] = int(posn)

    def ev(spec):
        r = runner(copy.deepcopy(spec))
        eq = r.get('equity')
        st = QS._row(r.get('stats'))
        return dict(IS=FS._seg(eq, a0, a1), OOS=FS._seg(eq, b0, b1), 전체=FS._seg(eq),
                    매도=S._py(st.get('n')),
                    누적={y: FS._seg(eq, None, f'{y}-12-31') for y in yrs},
                    연도=FS._years(eq))

    def _spec(flts):
        sp = copy.deepcopy(base)
        sp['filters'] = list(base.get('filters') or []) + [dict(f) for f in flts]
        sp['logic'] = ''
        return sp

    bse = ev(base)
    res = dict(run=time.strftime('%Y%m%dT%H%M%S'), kind='band_wf', market=market,
               preset=preset, posn=int(posn), 창=dict(IS=[a0, a1], OOS=[b0, b1]),
               격자=dict(칸=len(cs)), base=bse, 곡선=[])
    print(f"  출발 v1.9({posn}칸)  IS CAGR {bse['IS']['CAGR']}% (Calmar {bse['IS']['Calmar']})"
          f" → OOS {bse['OOS']['CAGR']}% (Calmar {bse['OOS']['Calmar']})", flush=True)

    jobs = [([f], f) for _g, f, _op in picks] + [(list(p), ' × '.join(p)) for p in pairs]
    for flds, nm in jobs:
        rows = []
        for c in cs:
            # 쌍이면 **같은 밴드**를 두 팩터에 건다 — 쌍마다 밴드를 따로 고르면
            # 격자가 45²=2,025 칸이 되고 DSR 합격선이 터진다. S10 이 이미 쌍별 최적을
            # 봤으니 여기서는 '밴드가 시간을 넘나'만 묻는다.
            r = ev(_spec([dict(field=f, op='pct_between', value=list(c)) for f in flds]))
            if not r['매도'] and not (r['전체']['CAGR'] or 0):
                continue                      # 후보 0종목 — 성적이 아니다
            rows.append(dict(밴드=list(c), **r))
        if len(rows) < 5:
            print(f'  ⏭  {nm}: 쓸 칸이 {len(rows)}개뿐', flush=True)
            continue
        pk = _pick(rows)
        oos_best = max(rows, key=lambda r: (r['OOS'].get('Calmar')
                                            if r['OOS'].get('Calmar') is not None else -9))
        med_c = float(np.nanmedian([r['OOS'].get('Calmar') or np.nan for r in rows]))
        med_g = float(np.nanmedian([r['OOS'].get('CAGR') or np.nan for r in rows]))
        row = dict(이름=nm, 필드=flds, n=len(rows), 점=rows,
                   IS선택=dict(밴드=pk['밴드'], IS=pk['IS'], OOS=pk['OOS']) if pk else None,
                   OOS최고=dict(밴드=oos_best['밴드'], OOS=oos_best['OOS']),
                   OOS중앙=dict(Calmar=round(med_c, 3), CAGR=round(med_g, 2)))
        if pk:
            row['차출발'] = round((pk['OOS']['CAGR'] or 0) - (bse['OOS']['CAGR'] or 0), 2)
            row['차무작위'] = round((pk['OOS']['CAGR'] or 0) - med_g, 2)
        res['곡선'].append(row)
        s = row['IS선택']
        print(f"  ✓ {nm:24s} IS 고른밴드 {s['밴드'][0]:.1f}~{s['밴드'][1]:.1f} → "
              f"OOS CAGR {s['OOS']['CAGR']} (출발 {bse['OOS']['CAGR']} · "
              f"칸중앙 {row['OOS중앙']['CAGR']} · 사후최고 {oos_best['OOS']['CAGR']}"
              f" @ {oos_best['밴드'][0]:.1f}~{oos_best['밴드'][1]:.1f})", flush=True)

    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'band_wf_{market}_{posn}.json')
    json.dump(res, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def anchored(res: dict, first: int | None = None) -> dict:
    """③ 매년 다시 고르기 — 그때까지의 누적으로 고르고 **다음 해**를 먹는다."""
    yb = res['base']['연도']
    yrs = sorted(int(y) for y in res['base']['누적'])
    first = first or (int(res['창']['IS'][1][:4]))
    out = []
    for c in res['곡선']:
        picks, gains = [], []
        for y in yrs:
            nxt = str(y + 1)
            if nxt not in yb:
                continue
            ok = [r for r in c['점'] if (r['누적'].get(str(y)) or {}).get('Calmar') is not None]
            if not ok or y < first:
                continue
            pk = max(ok, key=lambda r: (r['누적'][str(y)]['Calmar'],
                                        r['밴드'][1] - r['밴드'][0]))
            g = pk['연도'].get(nxt)
            med = float(np.nanmedian([(r['연도'].get(nxt) if r['연도'].get(nxt) is not None
                                       else np.nan) for r in ok]))
            if g is None:
                continue
            picks.append(dict(해=y, 밴드=pk['밴드'], 다음해=nxt,
                              성적=round(g, 2), 출발=round(yb[nxt], 2),
                              차=round(g - yb[nxt], 2),
                              무작위=round(med, 2), 차무작위=round(g - med, 2)))
            gains.append(g - yb[nxt])
        if not picks:
            continue
        los = [p['밴드'][0] for p in picks]
        his = [p['밴드'][1] for p in picks]
        out.append(dict(이름=c['이름'], 고른것=picks, n=len(picks),
                        중앙차=round(float(np.median(gains)), 2),
                        이긴해=sum(1 for g in gains if g > 0),
                        중앙차무작위=round(float(np.median([p['차무작위'] for p in picks])), 2),
                        이긴해무작위=sum(1 for p in picks if p['차무작위'] > 0),
                        # 임계변동 = 고른 **분위**의 표준편차(0~1 자). 값의 표준편차/|평균| 은
                        # 평균이 0 근처면 터진다(12-07 ma_gap:20 에서 23.94 가 나왔다).
                        하한변동=round(float(np.std(los)), 3),
                        상한변동=round(float(np.std(his)), 3)))
    res['매년'] = out
    return res


def report(res: dict):
    b = res['base']
    L = [f"\n## S11 분위 밴드 워크포워드 — {res['market']} · 종목 {res['posn']}칸 "
         f"({res['격자']['칸']}칸/팩터 · {res.get('elapsed_s')}s)",
         f"  IS {res['창']['IS'][0]}~{res['창']['IS'][1]} · OOS {res['창']['OOS'][0]}~",
         f"  출발 v1.9 — IS CAGR {b['IS']['CAGR']}% / OOS {b['OOS']['CAGR']}% "
         f"(Calmar IS {b['IS']['Calmar']} / OOS {b['OOS']['Calmar']})", '',
         f"  {'팩터':24s}{'IS밴드':>10}{'IS':>7}{'OOS':>7}{'출발차':>8}{'칸중앙':>8}"
         f"{'무작위차':>9}{'사후최고':>9}  판정"]
    for c in sorted(res['곡선'], key=lambda c: -(c.get('차무작위') or -99)):
        s = c['IS선택']
        bd = f"{s['밴드'][0]:.1f}~{s['밴드'][1]:.1f}"
        v = ('통과' if (c.get('차출발') or -9) > 0 and (c.get('차무작위') or -9) > 0 else
             '기각 — 고르는 행위가 값을 못 보탰다(칸중앙 이하)'
             if (c.get('차출발') or -9) > 0 else '기각 — 출발보다 나쁘다')
        L.append(f"  {c['이름']:24s}{bd:>10}{(s['IS']['CAGR'] or 0):>7.2f}"
                 f"{(s['OOS']['CAGR'] or 0):>7.2f}{(c.get('차출발') or 0):>+8.2f}"
                 f"{c['OOS중앙']['CAGR']:>8.2f}{(c.get('차무작위') or 0):>+9.2f}"
                 f"{(c['OOS최고']['OOS']['CAGR'] or 0):>9.2f}  {v}")
    L += ['', "  `칸중앙` = 45칸 전체의 OOS CAGR 중앙. **고른 밴드가 이걸 못 넘으면**",
          "  밴드가 좋아서가 아니라 아무 밴드나 좋았던 것이다 — 고르는 행위의 값이 0."]
    if res.get('매년'):
        L += ['', f"  ── ③ 매년 다시 고르기",
              f"  {'팩터':24s}{'n':>3}{'이긴해':>7}{'중앙차':>8}{'무작위이김':>11}"
              f"{'중앙차무작위':>13}{'하한변동':>9}{'상한변동':>9}"]
        for a in sorted(res['매년'], key=lambda a: -a['중앙차무작위']):
            L.append(f"  {a['이름']:24s}{a['n']:>3}{a['이긴해']:>7}{a['중앙차']:>+8.2f}"
                     f"{a['이긴해무작위']:>11}{a['중앙차무작위']:>+13.2f}"
                     f"{a['하한변동']:>9.3f}{a['상한변동']:>9.3f}")
        L += ['', "  `하한변동`·`상한변동` = 해마다 고른 밴드 끝의 표준편차(분위 0~1 자).",
              "  0.1 을 넘으면 그 팩터에 '좋은 구간'이 없다 — 해마다 다른 데를 가리킨다."]
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--fields', default='')
    ap.add_argument('--pairs', default='', help='rev_yoy+rs,oi_g+rev_yoy')
    ap.add_argument('--posn', type=int, default=30)
    ap.add_argument('--load', default='')
    a = ap.parse_args()
    if a.load:
        r = json.load(open(a.load, encoding='utf-8'))
        print(report(anchored(r)))
        return
    r = run(a.market, a.preset, [x for x in a.fields.split(',') if x] or None, a.posn,
            pairs=[p.split('+') for p in a.pairs.split(',') if p])
    r = anchored(r)
    json.dump(r, open(os.path.join(ROOT, 'results', f'band_wf_{a.market}_{a.posn}.json'),
                      'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(report(r))


if __name__ == '__main__':
    main()
