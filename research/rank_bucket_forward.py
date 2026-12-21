# -*- coding: utf-8 -*-
"""11등은 아쉬워할 일인가 — RS 순위 구간별로 '그 뒤'를 센다 (2026-12-21 차니 질문).

물음: "2주 연속 11등이라 못 산 종목이 있다면 아쉬울 것 같다."
세는 법: 매주 교집합 후보를 RS 로 줄 세우고 1~10 · 11~20 · 21~30 · 31+ 구간별로
        그 뒤 4·13·26주 수익률과 '그 뒤 26주 안에 +100% 간 비율'을 센다.
        순위가 제값을 하면 구간이 내려갈수록 성적이 나빠야 한다. 비슷하면 순위는 뜻이 없고
        '다 사야 한다'가 되고, 확실히 나쁘면 11등은 아쉬워할 필요가 없다.
주의: 이것은 '살 기회의 질'만 센다. 매매·비용·현금 제약은 안 본다.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import quant_engine as Q                                         # noqa: E402

BUCKETS = [(1, 10), (11, 20), (21, 30), (31, 999)]
HOR = (4, 13, 26)


def main():
    P = Q.Panel(pd.read_parquet(os.path.join(ROOT, 'results', 'quant_panel_KR.parquet')))
    P.univ_floor = 5e10
    dates = pd.DatetimeIndex(P.dates)
    C = P.base('close').values
    live = np.isfinite(C)

    def m(f, o, v):
        return np.asarray(Q._cond(P.get(f), o, v).fillna(False).values, bool) & live
    base = m('marcap', '>=', 1e11) & m('rs', '>=', 80) & m('ma_gap:5', '>', 0)
    gates = {'현행 문 (흑자전환)': base & m('op_turn', '==', 1),
             '넓힌 문 (OR oi_g>=10)': base & (m('op_turn', '==', 1) | m('oi_g', '>=', 10))}
    rs = P.get('rs').values
    t0 = int(np.searchsorted(dates, pd.Timestamp('2018-06-01')))
    out = {}
    for nm, ok in gates.items():
        acc = {b: {h: [] for h in HOR} for b in BUCKETS}
        big = {b: [] for b in BUCKETS}
        for t in range(t0, len(dates) - max(HOR)):
            pool = np.where(ok[t] & np.isfinite(rs[t]))[0]
            if not len(pool):
                continue
            order = pool[np.argsort(-rs[t, pool], kind='stable')]
            for lo, hi in BUCKETS:
                js = order[lo - 1:hi]
                if not len(js):
                    continue
                for h in HOR:
                    fwd = C[t + h, js] / C[t, js] - 1
                    acc[(lo, hi)][h].extend(fwd[np.isfinite(fwd)].tolist())
                path = C[t + 1:t + 27, js] / C[t, js] - 1          # 26주 안 최대 상승
                mx = np.nanmax(path, axis=0) if path.size else np.array([])
                big[(lo, hi)].extend((mx[np.isfinite(mx)] >= 1.0).tolist())
        rows = []
        for b in BUCKETS:
            r = dict(구간=f'{b[0]}~{b[1] if b[1] < 999 else ""}위', n=len(acc[b][4]))
            for h in HOR:
                a = np.array(acc[b][h])
                r[f'{h}주 중앙(%)'] = round(float(np.median(a)) * 100, 1) if len(a) else None
                r[f'{h}주 평균(%)'] = round(float(np.mean(a)) * 100, 1) if len(a) else None
            bg = np.array(big[b])
            r['26주내 +100%(%)'] = round(float(bg.mean()) * 100, 1) if len(bg) else None
            rows.append(r)
        out[nm] = rows
        print(f'\n[{nm}]')
        print(pd.DataFrame(rows).to_string(index=False))
    p = os.path.join(ROOT, 'results', 'rank_bucket_forward.json')
    json.dump(dict(made='2026-12-21', buckets=[list(b) for b in BUCKETS], markets=out),
              open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n→', p)


if __name__ == '__main__':
    main()
