# -*- coding: utf-8 -*-
"""v2.0 후보 검증 — research/live_v20_prereg_2026-12-21.md 의 기준 그대로.

  python research/live_v20_test.py [quant_panel_KR.parquet 경로]
결과: results/live_v20_test_2026-12-21.json

재는 것: 현행 v1.9(A) vs 이익 조건만 `op_turn OR oi_g>=θ` 로 넓힌 W(θ).
        칸 10 에서 θ 를 6개 돌려 **민감도부터** 보고, 그 다음 주 기준·구간·이웃.
        (11-08 의 θ 스윕은 전부 5칸이었다 — 넓은 문 × 많은 칸은 측정이 없다.)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'research'))
import live_v18_test as V8                                  # noqa: E402
import live_v19_test as V9                                  # noqa: E402

S2 = dict(init=0.5, pyramid=[[10, 0.25], [20, 0.25]])        # v1.9 실전 진입
THETAS = [5, 7.5, 10, 12.5, 15, 20]
MID = 10                                                     # 채택값은 최고점이 아니라 중앙값(사전 등록 ①)
SPREAD_MAX, DC, DM = 15.0, 3.0, 3.0                          # 사전 등록 ①②③ 의 문턱


def gate(th):
    return [dict(field='marcap', op='>=', value=1e11), dict(field='rs', op='>=', value=80),
            dict(field='op_turn', op='==', value=1), dict(field='oi_g', op='>=', value=th),
            dict(field='ma_gap:5', op='>', value=0)]


def main(path):
    P, _ = V9.load(path)                                     # acc + oi_g 를 같은 정의로 다시 붙인 패널
    import quant_engine as Q
    blk = Q.market_block(P, P.sym_market, {'KOSPI': V8.index_w('KOSPI'), 'KOSDAQ': V8.index_w('KOSDAQ')}, 5)
    bench = V8.index_w('KOSPI')
    R = {}

    def go(k, **o):
        R[k] = V8.run(P, blk, bench, **o)
        print(f'{k:14s} {R[k]}', flush=True)

    go('A', max_pos=10, entry=S2)
    for th in THETAS:
        go(f'W{th}_n10', max_pos=10, entry=S2, filters=gate(th), logic='1 AND 2 AND (3 OR 4) AND 5')
    for n in (8, 12):
        go(f'W{MID}_n{n}', max_pos=n, entry=S2, filters=gate(MID), logic='1 AND 2 AND (3 OR 4) AND 5')

    A, B = R['A'], R[f'W{MID}_n10']
    cs = [R[f'W{t}_n10']['cagr'] for t in THETAS]
    spread = round(max(cs) - min(cs), 1)

    def main_ok(x):
        return bool(x['cagr'] >= A['cagr'] and x['mdd'] - A['mdd'] >= -DM)

    V = dict(
        c1_theta=dict(spread=spread, limit=SPREAD_MAX, by_theta=dict(zip(map(str, THETAS), cs)),
                      passed=bool(spread <= SPREAD_MAX)),
        c2_main=dict(cagr=[A['cagr'], B['cagr']], mdd=[A['mdd'], B['mdd']], passed=main_ok(B)),
        c3_periods=dict(
            p1=[A['p1'], B['p1']], p1_mdd=[A['p1_mdd'], B['p1_mdd']],
            p2=[A['p2'], B['p2']], p2_mdd=[A['p2_mdd'], B['p2_mdd']],
            passed=bool(A['p1'] - B['p1'] <= DC and A['p2'] - B['p2'] <= DC
                        and B['p1_mdd'] - A['p1_mdd'] >= -DM and B['p2_mdd'] - A['p2_mdd'] >= -DM)),
        c4_neighbors=dict(n8=main_ok(R[f'W{MID}_n8']), n12=main_ok(R[f'W{MID}_n12']),
                          passed=bool(main_ok(R[f'W{MID}_n8']) and main_ok(R[f'W{MID}_n12']))))
    V['adopt'] = bool(all(v['passed'] for v in V.values() if isinstance(v, dict)))
    V['theta'] = MID if V['adopt'] else None

    out = dict(made='2026-12-21', prereg='research/live_v20_prereg_2026-12-21.md',
               panel=os.path.basename(path), entry=S2, thetas=THETAS, results=R, verdict=V)
    p = os.path.join(ROOT, 'results', 'live_v20_test_2026-12-21.json')
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n[판정]', json.dumps(V, ensure_ascii=False, indent=1))
    print('\n→', p)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'results', 'quant_panel_KR.parquet'))
