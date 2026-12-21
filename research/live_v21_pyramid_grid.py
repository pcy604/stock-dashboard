# -*- coding: utf-8 -*-
"""v2.1 피라미딩 문법 격자 — 리버모어식(직전 매수가 대비) 간격 × 조각 배분 (2026-12-21 차니 설계).

구조는 고정: 보유 40 · 주간 신규 10 · 맛보기 → 불타기 3회 · 매수상한(cap) · 고점−20% 손절 ·
            30% 트림 · **4주 무신호 퇴출**(exit.max_idle, 오늘 신설).
변수: ① 불타기 간격 n1/n2/n3 (직전 매수가 대비) ② 조각 배분(첫/2/3/4, 합 = cap)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'research'))
import live_v18_test as V8                                   # noqa: E402
import live_v19_test as V9                                   # noqa: E402

CAP = 0.15
#  조각 배분 — 첫 조각 + 불타기 3회, 합계가 cap 이 된다 (단위 %)
SPLIT = {'차니 3/4/5/3':   [3, 4, 5, 3],
         '균등 3.75x4':    [3.75, 3.75, 3.75, 3.75],      # 리버모어 원안(4등분)
         '체감 6/4/3/2':   [6, 4, 3, 2],                  # 오닐형(추가는 첫 조각보다 작게)
         '체증 2/3/4/6':   [2, 3, 4, 6]}
#  불타기 간격 — entry.on='last' 이므로 '직전 매수가 대비 +n%'
GAP = {'좁게 7/7/7':    [7, 7, 7],
       '중간 10/10/10': [10, 10, 10],
       '넓게 15/15/15': [15, 15, 15],
       '체증 10/15/20': [10, 15, 20],
       '체감 20/15/10': [20, 15, 10]}


def spec(split, gap, cap=CAP, idle=4, scope='probe', **over):
    f = [w / 100 / cap for w in split]                       # cap 대비 비율로 환산
    s = dict(max_pos=40, max_new=10, max_w=0.30, trim='cap',
             entry=dict(init=f[0], pyramid=[[gap[i], f[i + 1]] for i in range(3)], cap=cap, on='last'),
             exit=dict(stop=0, trail=[[0, 20]], cooldown=2, signals=[], max_idle=idle, idle_scope=scope))
    s.update(over)
    return s


def main(path):
    P, _ = V9.load(path)
    import quant_engine as Q
    blk = Q.market_block(P, P.sym_market, {'KOSPI': V8.index_w('KOSPI'), 'KOSDAQ': V8.index_w('KOSDAQ')}, 5)
    bench = V8.index_w('KOSPI')
    R = {}

    def go(k, **o):
        R[k] = V8.run(P, blk, bench, **o)
        r = R[k]
        print(f'{k:34s} CAGR {r["cagr"]:>6.1f}  MDD {r["mdd"]:>7.1f}  p1 {r["p1"]:>6.1f}  p2 {r["p2"]:>6.1f}  '
              f'Calmar {r["calmar"]:>6.3f}  거래 {r["trades"]}', flush=True)

    go('A 현행 v1.9 (10칸)', max_pos=10, entry=dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]]))
    for sn, sv in SPLIT.items():
        for gn, gv in GAP.items():
            go(f'{sn} | {gn}', **spec(sv, gv))
    # 퇴출 범위 대조군 — 'all'(누구든 마지막 매수 후 4주) vs 'probe'(맛보기만)
    go('차니 | 중간 | 퇴출 all', **spec(SPLIT['차니 3/4/5/3'], GAP['중간 10/10/10'], scope='all'))
    go('차니 | 중간 | 퇴출 끄기', **spec(SPLIT['차니 3/4/5/3'], GAP['중간 10/10/10'], idle=0))

    json.dump(dict(made='2026-12-21', cap=CAP, splits=SPLIT, gaps=GAP, results=R),
              open(os.path.join(ROOT, 'results', 'v21_pyramid_grid.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n→ results/v21_pyramid_grid.json')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'results', 'quant_panel_KR.parquet'))
