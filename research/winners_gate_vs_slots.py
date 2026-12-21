# -*- coding: utf-8 -*-
"""문이냐 칸이냐 — "계속 오르는 놈이면 조건에 무조건 걸린다" 를 센다 (2026-12-21 차니).

차니 주장: 40종 상한이 중요한 게 아니라 **계속 신규를 발굴하는 것**이 중요하다.
          어차피 계속 오르는 종목이면 조건에 걸릴 테니, 칸보다 **문**을 고치는 게 맞다.

이 주장이 사실이면 ① 대박주는 대부분 문을 통과한 적이 있어야 하고
                 ② 통과한 종목은 대부분 **한 번쯤은 RS 상위 10위 안**에 들어와야 한다
                 (그러면 10칸으로도 잡힌다 = 칸을 늘릴 이유가 없다).
거짓이면 '문은 넘었는데 끝내 10위 안에 못 든' 종목이 수북해야 한다.

세는 법: winners_miss_why.py 와 같은 구간(돌파 4주 전 ~ 고점). 다른 점은
        ⓐ 문을 **넓힌 문**(흑자전환 OR 이익개선폭 ≥ 10%p)으로도 같이 재고
        ⓑ '한 번이라도 통과' 가 아니라 **통과한 주마다 그 주의 RS 순위**를 전부 모아
          10위 / 20위 / 40위 안에 든 주 수를 센다.

주의: 살 기회가 있었나만 센다. 수익 추정이 아니다.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'research'))
import quant_engine as Q                                      # noqa: E402
import live_v19_test as V9                                    # noqa: E402

PANEL = os.path.join(ROOT, 'results', 'quant_panel_KR.parquet')
BASE = [dict(field='marcap', op='>=', value=1e11), dict(field='rs', op='>=', value=80),
        dict(field='ma_gap:5', op='>', value=0)]
CUTS = (10, 20, 40)


def _mask(P, f, live):
    M = P.get(f['field'])
    return np.asarray(Q._cond(M, f['op'], f['value']).fillna(False).values, bool) & live


def main():
    P, _ = V9.load(PANEL)                                     # oi_g 를 같은 정의로 붙여 준다
    dates = pd.DatetimeIndex(P.dates)
    syms = list(P.base('close').columns)
    at = {s: j for j, s in enumerate(syms)}
    live = np.isfinite(P.base('close').values)
    rs = P.get('rs').values

    base = _mask(P, BASE[0], live) & _mask(P, BASE[1], live) & _mask(P, BASE[2], live)
    turn = _mask(P, dict(field='op_turn', op='==', value=1), live)
    oig = _mask(P, dict(field='oi_g', op='>=', value=10), live)
    GATES = {'현행 문(흑자전환)': base & turn, '넓힌 문(흑자전환 OR 이익개선 10%p)': base & (turn | oig)}
    #  문을 끝내 못 넘은 종목이 **어느 다리**에서 걸렸는지 — 다음에 어디를 손볼지 고르려고
    LEGS = {'시총 1,000억+': _mask(P, BASE[0], live), 'RS 80+': _mask(P, BASE[1], live),
            '5주선 위': _mask(P, BASE[2], live), '이익(흑전 or 개선 10%p)': turn | oig}

    W = json.load(open(os.path.join(ROOT, 'results', 'winners_reverse.json'), encoding='utf-8'))
    winners = W['markets']['KR']['winners']

    res = {}
    for gname, ok in GATES.items():
        rows = []
        for w in winners:
            s, j = str(w['sym']), at.get(str(w['sym']))
            if j is None:
                continue
            a = max(int(np.searchsorted(dates, pd.Timestamp(w['bo']))) - 4, 0)
            b = int(np.searchsorted(dates, pd.Timestamp(w['peak']), side='right'))
            ws = np.where(ok[a:b, j])[0] + a
            rks = []
            for t in ws:
                pool = np.where(ok[t] & np.isfinite(rs[t]))[0]
                if len(pool):
                    order = pool[np.argsort(-rs[t, pool], kind='stable')]
                    rks.append(int(np.where(order == j)[0][0]) + 1)
            rks = np.array(rks, int)
            rows.append(dict(sym=s, name=w['name'], total=round(w['total'], 1),
                             weeks_ok=len(rks), best=int(rks.min()) if len(rks) else None,
                             **{f'wk_top{c}': int((rks <= c).sum()) for c in CUTS}))
        df = pd.DataFrame(rows)
        passed = df[df.weeks_ok > 0]
        r = dict(n=len(df), 문_통과=len(passed), 문_미통과=int((df.weeks_ok == 0).sum()))
        for c in CUTS:
            r[f'통과종목_중_{c}위안_든적있음'] = int((passed[f'wk_top{c}'] > 0).sum())
        r['통과주_중앙'] = float(passed.weeks_ok.median()) if len(passed) else 0.0
        r['10위안_주수_중앙'] = float(passed.wk_top10.median()) if len(passed) else 0.0
        res[gname] = dict(summary=r, rows=df.sort_values('total', ascending=False).to_dict('records'))

        print(f'\n=== {gname} ===')
        print(f'  대박주 {r["n"]}종 → 문 통과 {r["문_통과"]}종 · 끝내 미통과 {r["문_미통과"]}종')
        for c in CUTS:
            v = r[f'통과종목_중_{c}위안_든적있음']
            print(f'  문을 넘은 {r["문_통과"]}종 중 **{c}위 안에 든 적 있음** {v}종 '
                  f'({v / max(r["문_통과"], 1) * 100:.0f}%)')
        print(f'  통과 주 수 중앙 {r["통과주_중앙"]:.0f}주 · 그중 10위 안 {r["10위안_주수_중앙"]:.0f}주')
        if '넓힌' in gname:                                    # 미통과 39종이 어느 다리에서 걸렸나
            miss = set(df.loc[df.weeks_ok == 0, 'sym'])
            cnt = {k: 0 for k in LEGS}
            for w in winners:
                s, j = str(w['sym']), at.get(str(w['sym']))
                if j is None or s not in miss:
                    continue
                a = max(int(np.searchsorted(dates, pd.Timestamp(w['bo']))) - 4, 0)
                b = int(np.searchsorted(dates, pd.Timestamp(w['peak']), side='right'))
                for k, m in LEGS.items():
                    if int(m[a:b, j].sum()) == 0:
                        cnt[k] += 1
            r['미통과_걸린_다리'] = cnt
            print(f'  [문을 끝내 못 넘은 {len(miss)}종이 **0주 통과**한 다리]')
            for k, v in cnt.items():
                print(f'    {k:<22} {v:>3}종 / {len(miss)}  ({v / max(len(miss),1) * 100:4.0f}%)')
        never = passed[passed.wk_top10 == 0].sort_values('total', ascending=False)
        print(f'  [문은 넘었는데 10위 안에 한 번도 못 든 {len(never)}종]')
        for t in never.head(10).itertuples():
            print(f'    {t.name:<14} 총{t.total:>7.0f}% · 통과 {t.weeks_ok:>3}주 · 최고 {t.best}위 · 20위안 {t.wk_top20}주')

    p = os.path.join(ROOT, 'results', 'winners_gate_vs_slots.json')
    json.dump(dict(run='2026-12-21', window=W['markets']['KR']['window'], gates=res),
              open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n→', p)


if __name__ == '__main__':
    main()
