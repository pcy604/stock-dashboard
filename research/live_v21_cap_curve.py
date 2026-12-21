# -*- coding: utf-8 -*-
"""종목 최대 매수비중(cap) 곡선 — '15%가 진짜 봉우리냐, 잡음이냐' (2026-12-21 차니 질문).

어제 격자는 cap 을 10/15/20/25/30 다섯 점만 쟀고 15%만 튀었다(14.0 / 19.9 / 10.0 / 11.9 / 9.5).
차니: "15% 를 중심으로 정규분포를 이룬다고 볼 수도 있지 않나?"

봉우리라면 ① 촘촘히 재도 15% 둘레가 함께 들려 있어야 하고 ② **상관없는 손잡이(불타기 간격)를
바꿔도 봉우리가 그 자리에 있어야** 한다. 봉우리가 옮겨 다니면 그건 잡음이다.

주의 — live_v21_pyramid_grid.spec 은 `f = w/100/cap` 이라 cap 을 올리면 **조각도 같이 커진다**
(cap 30% = 조각 6/8/10/6%). 그러니 이 곡선은 '천장만' 옮긴 게 아니라 '조각 크기 + 천장'을
같이 옮긴 것이다. 그게 어제 격자가 실제로 잰 것이고, 질문도 그 곡선에 대한 것이다.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'research'))
import live_v18_test as V8                                   # noqa: E402
import live_v19_test as V9                                   # noqa: E402
import live_v21_pyramid_grid as G                            # noqa: E402

CAPS = [8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 22, 25, 30]
SPLIT = G.SPLIT['차니 3/4/5/3']


def main(path):
    P, _ = V9.load(path)
    import quant_engine as Q
    blk = Q.market_block(P, P.sym_market, {'KOSPI': V8.index_w('KOSPI'), 'KOSDAQ': V8.index_w('KOSDAQ')}, 5)
    bench = V8.index_w('KOSPI')
    R = {}

    def go(k, **o):
        R[k] = r = V8.run(P, blk, bench, **o)
        print(f'{k:30s} CAGR {r["cagr"]:>6.1f}  MDD {r["mdd"]:>7.1f}  p1 {r["p1"]:>6.1f}  '
              f'p2 {r["p2"]:>6.1f}  Calmar {r["calmar"]:>6.3f}  거래 {r["trades"]}', flush=True)

    for gname in ('중간 10/10/10', '체증 10/15/20', '좁게 7/7/7'):
        print(f'\n[{gname}]', flush=True)
        for c in CAPS:
            go(f'{gname} | cap {c}%', **G.spec(SPLIT, G.GAP[gname], cap=c / 100))

    json.dump(dict(made='2026-12-21', caps=CAPS, split=SPLIT,
                   note='cap 을 올리면 조각도 비례해 커진다(cap 30% = 6/8/10/6%)', results=R),
              open(os.path.join(ROOT, 'results', 'v21_cap_curve.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n→ results/v21_cap_curve.json')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'results', 'quant_panel_KR.parquet'))
