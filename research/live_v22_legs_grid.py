# -*- coding: utf-8 -*-
"""v2.2 — 문의 '이익 다리'를 다른 다리로 바꿔 보기 (2026-12-21 차니 "다 넣어보자").

사전 등록: research/live_v22_prereg_2026-12-21.md — 합격 기준 5개와 고르는 규칙을
결과 보기 전에 고정했다. 여기서 기준을 고치지 않는다.

문 = 시총 1,000억+ AND RS 80+ AND 5주선 위 AND (다리들의 OR)
다리 5개의 공집합 아닌 부분집합 31개 전부. 나머지 규칙은 현행 v1.10 그대로.
"""
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'research'))
import live_v18_test as V8                                   # noqa: E402
import live_v19_test as V9                                   # noqa: E402

S2 = dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]])        # v1.9 실전 진입
BASE = [dict(field='marcap', op='>=', value=1e11),
        dict(field='rs', op='>=', value=80),
        dict(field='ma_gap:5', op='>', value=0)]
#  다리 — 각각 '조건 하나 이상'. E 는 두 조건의 OR 이라 묶음으로 둔다.
LEGS = {
    'E 이익':   [dict(field='op_turn', op='==', value=1), dict(field='oi_g', op='>=', value=10)],
    'N 신고가': [dict(field='nh:52', op='==', value=1)],
    'V 거래량': [dict(field='vol_x:4', op='>=', value=2)],
    'A RS가속': [dict(field='rs_chg:13', op='>', value=0)],
    'G 매출':   [dict(field='rev_yoy', op='>=', value=20)],
}
#  c5 이웃 — 손잡이를 하나씩 흔든다
NEIGHBOUR = {
    'N 신고가': [dict(field='nh:26', op='==', value=1)],
    'V 거래량': [dict(field='vol_x:4', op='>=', value=1.5)],
    'A RS가속': [dict(field='rs_chg:26', op='>', value=0)],
    'G 매출':   [dict(field='rev_yoy', op='>=', value=10)],
}
BASEPT = dict(cagr=22.8, mdd=-29.7, p1=8.8, p2=34.3, calmar=0.768)   # W10_n10
C4_MAX, C5_MIN, C5_NEED = 120.0, 0.700, 3


def build(names, swap=None):
    """고른 다리들을 BASE 뒤에 붙이고 logic 문자열을 만든다 — BASE 는 AND, 다리들은 통째로 OR."""
    conds = list(BASE)
    parts = []
    for nm in names:
        legs = NEIGHBOUR[nm] if (swap == nm and nm in NEIGHBOUR) else LEGS[nm]
        ids = []
        for c in legs:
            conds.append(c); ids.append(str(len(conds)))
        parts.append(' OR '.join(ids) if len(ids) == 1 else '(' + ' OR '.join(ids) + ')')
    logic = ' AND '.join(str(i + 1) for i in range(len(BASE))) + ' AND (' + ' OR '.join(parts) + ')'
    return conds, logic


def pool_size(P, conds, logic):
    """주 평균 후보 수 — 선별력(c4). 엔진과 같은 식으로 센다."""
    import quant_engine as Q
    live = np.isfinite(P.base('close').values)
    masks = [np.asarray(Q._cond(P.get(f['field']), f['op'], f['value']).fillna(False).values, bool) & live
             for f in conds]
    ok = eval(Q.parse_logic(logic, len(masks)), {'__builtins__': {}},
              {'c': masks, 'True': np.ones(masks[0].shape, bool)})
    rows = ok.sum(1)
    d = pd.DatetimeIndex(P.dates)
    return float(rows[d >= pd.Timestamp(V8.START)].mean())


def main(path):
    P, _ = V9.load(path)
    import quant_engine as Q
    blk = Q.market_block(P, P.sym_market, {'KOSPI': V8.index_w('KOSPI'), 'KOSDAQ': V8.index_w('KOSDAQ')}, 5)
    bench = V8.index_w('KOSPI')
    names = list(LEGS)
    R = {}

    print(f'기준점 W10_n10  CAGR {BASEPT["cagr"]}  MDD {BASEPT["mdd"]}  '
          f'p1 {BASEPT["p1"]}  p2 {BASEPT["p2"]}  Calmar {BASEPT["calmar"]}\n', flush=True)
    for k in range(1, len(names) + 1):
        for combo in itertools.combinations(names, k):
            conds, logic = build(combo)
            key = '+'.join(c.split()[0] for c in combo)
            r = V8.run(P, blk, bench, max_pos=10, entry=S2, filters=conds, logic=logic)
            r['pool'] = pool_size(P, conds, logic)
            r['has_E'] = 'E 이익' in combo
            c1 = r['calmar'] >= BASEPT['calmar']
            c2 = r['p2'] >= BASEPT['p2']
            c3 = r['p1'] >= BASEPT['p1']
            c4 = r['pool'] <= C4_MAX
            r['c'] = dict(c1=bool(c1), c2=bool(c2), c3=bool(c3), c4=bool(c4))
            R[key] = r
            flag = ''.join(n for n, v in (('1', c1), ('2', c2), ('3', c3), ('4', c4)) if v)
            print(f'{key:<12} CAGR {r["cagr"]:>6.1f}  MDD {r["mdd"]:>7.1f}  p1 {r["p1"]:>6.1f}  '
                  f'p2 {r["p2"]:>6.1f}  Calmar {r["calmar"]:>6.3f}  후보 {r["pool"]:>6.1f}  '
                  f'통과 [{flag:<4}]{"  ★" if c1 and c2 and c3 and c4 else ""}', flush=True)

    #  c5 — c1~c4 를 전부 넘은 조합만 이웃을 흔든다
    print('\n[c5 이웃 안정 — c1~c4 통과 조합만]', flush=True)
    for key, r in list(R.items()):
        if not all(r['c'].values()):
            continue
        combo = [n for n in names if n.split()[0] in key.split('+')]
        hits, det = 0, {}
        for nm in combo:
            if nm not in NEIGHBOUR:
                continue
            conds, logic = build(combo, swap=nm)
            q = V8.run(P, blk, bench, max_pos=10, entry=S2, filters=conds, logic=logic)
            det[nm] = round(q['calmar'], 3)
            hits += int(q['calmar'] >= C5_MIN)
            print(f'  {key:<12} {nm} 흔듦 → Calmar {q["calmar"]:.3f}', flush=True)
        #  흔들 손잡이가 없는 조합(E 단독 = 기준점 자신)에는 c5 를 적용하지 않는다 —
        #  c5 는 '새 다리'를 위해 만든 기준이다. 조용히 탈락시키면 판정이 거짓말이 된다.
        r['c5_detail'] = det
        r['c']['c5'] = True if not det else bool(hits >= min(C5_NEED, len(det)))
        if not det:
            print(f'  {key:<12} 흔들 손잡이 없음 — c5 해당 없음(기준점 자신)', flush=True)

    ok = {k: v for k, v in R.items() if all(v['c'].values())}
    print('\n[사전 등록 기준 전부 통과]', flush=True)
    if not ok:
        print('  없음 — 사전 등록 ③ 에 따라 채택하지 않는다.', flush=True)
    else:
        pick = sorted(ok.items(), key=lambda kv: (kv[1]['pool'], -kv[1]['calmar'], len(kv[0].split('+'))))[0]
        for k, v in sorted(ok.items(), key=lambda kv: kv[1]['pool']):
            print(f'  {k:<12} CAGR {v["cagr"]:>6.1f}  Calmar {v["calmar"]:>6.3f}  후보 {v["pool"]:>6.1f}', flush=True)
        print(f'\n  → 고르는 규칙(후보 수 최소)에 따라 **{pick[0]}**', flush=True)

    json.dump(dict(made='2026-12-21', prereg='research/live_v22_prereg_2026-12-21.md',
                   baseline=BASEPT, c4_max=C4_MAX, c5_min=C5_MIN, results=R),
              open(os.path.join(ROOT, 'results', 'v22_legs_grid.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n→ results/v22_legs_grid.json')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'results', 'quant_panel_KR.parquet'))
