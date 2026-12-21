# -*- coding: utf-8 -*-
"""대박주를 왜 못 샀나 — 한 종목씩 '어디서 걸렸는지' 센다 (2026-12-21).

물음: results/winners_reverse.json 의 KR 대박주(103종) 중 v1.9 가 실제로 산 것은 23종뿐이다
      (results/winners_v19_capture.json). 나머지 80종은 **조건을 못 넘은 것**인가, 아니면
      **후보엔 올랐는데 칸·현금·지수 게이트 때문에 못 산 것**인가?
      이 답에 따라 '칸을 늘려 펼치기'가 의미가 있는지 없는지가 갈린다.

세는 법: 종목의 돌파(bo) 4주 전 ~ 고점(peak) 구간에서, 교집합 필터 4개를
      **한 주라도 동시에 통과한 적이 있는지** 본다. 통과한 적이 없으면 어느 조건에서
      막혔는지(조건별 통과 주 수)까지 분해한다. 통과한 적이 있으면 **그 주의 RS 순위**를
      보고 상위 10칸 안이었는지까지 본다.

주의: 이것은 '사고 나서 어떻게 됐나'가 아니라 '살 기회가 있었나'만 센다. 수익 추정 아님.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import quant_engine as Q                                      # noqa: E402

PANEL = os.path.join(ROOT, 'results', 'quant_panel_KR.parquet')
FLOOR = 5e10                                                   # research/quant_panel.py KR 하한과 같아야 함

# v1.9 교집합 — live/plan.py RULE · research/live_v18_test.LIVE 와 같은 값
FILTERS = [dict(field='marcap', op='>=', value=1e11),
           dict(field='rs',     op='>=', value=80),
           dict(field='op_turn', op='==', value=1),
           dict(field='ma_gap:5', op='>', value=0)]
LAB = ['시총 1,000억+', 'RS 80+', '영업 흑자전환', '5주선 위']
SLOTS = 10


def _panel():
    d = pd.read_parquet(PANEL)
    P = Q.Panel(d)
    P.univ_floor = FLOOR
    return P


def main():
    P = _panel()
    dates = pd.DatetimeIndex(P.dates)
    syms = list(P.base('close').columns)
    at = {s: j for j, s in enumerate(syms)}
    C = P.base('close').values
    live = np.isfinite(C)

    # 조건별 통과 행렬
    masks = []
    for f in FILTERS:
        M = P.get(f['field'])
        masks.append(np.asarray(Q._cond(M, f['op'], f['value']).fillna(False).values, bool) & live)
    ok = masks[0] & masks[1] & masks[2] & masks[3]
    rs = P.get('rs').values

    W = json.load(open(os.path.join(ROOT, 'results', 'winners_reverse.json'), encoding='utf-8'))
    winners = W['markets']['KR']['winners']
    bought = {}
    cap = os.path.join(ROOT, 'results', 'winners_v19_capture.json')
    if os.path.exists(cap):
        B = json.load(open(cap, encoding='utf-8'))
        for r in B.get('rows') or []:
            bought[str(r.get('코드') or r.get('sym'))] = r

    out, miss_by_cond = [], {l: 0 for l in LAB}
    for w in winners:
        s, nm = str(w['sym']), w['name']
        j = at.get(s)
        if j is None:
            out.append(dict(sym=s, name=nm, cls='패널에 없음', weeks_ok=0, best_rank=None, total=w['total']))
            continue
        a = int(np.searchsorted(dates, pd.Timestamp(w['bo']))) - 4
        b = int(np.searchsorted(dates, pd.Timestamp(w['peak']), side='right'))
        a = max(a, 0)
        sl = slice(a, b)
        n_ok = int(ok[sl, j].sum())
        per = {l: int(m[sl, j].sum()) for l, m in zip(LAB, masks)}
        best = None
        if n_ok:
            # 통과한 주마다, 그 주 전체 후보 중 이 종목의 RS 순위
            ws = np.where(ok[sl, j])[0] + a
            rks = []
            for t in ws:
                pool = np.where(ok[t] & np.isfinite(rs[t]))[0]
                if not len(pool):
                    continue
                order = pool[np.argsort(-rs[t, pool], kind='stable')]
                rks.append(int(np.where(order == j)[0][0]) + 1)
            best = min(rks) if rks else None
        cls = ('매수함' if s in bought else
               ('후보엔 올랐으나 미매수' if n_ok else '조건 미통과'))
        if not n_ok:
            for l, v in per.items():
                if v == 0:
                    miss_by_cond[l] += 1
        out.append(dict(sym=s, name=nm, cls=cls, weeks_ok=n_ok, best_rank=best,
                        total=round(w['total'], 1), run_wk=w['run_wk'], **per))

    df = pd.DataFrame(out)
    res = dict(run='2026-12-21', window=W['markets']['KR']['window'], n=len(df),
               by_class=df.cls.value_counts().to_dict(),
               miss_by_cond=miss_by_cond,
               rows=df.sort_values('total', ascending=False).to_dict('records'))
    p = os.path.join(ROOT, 'results', 'winners_miss_why.json')
    json.dump(res, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('구간', res['window'], '· 대박주', len(df), '종')
    print('\n[분류]')
    for k, v in res['by_class'].items():
        print(f'  {k:<22} {v:>3}종')
    print('\n[조건 미통과 종목이 걸린 조건 — 0주 통과한 조건 수]')
    nmiss = int((df.cls == '조건 미통과').sum())
    for k, v in miss_by_cond.items():
        print(f'  {k:<14} {v:>3}종 / {nmiss}  ({v / max(nmiss,1) * 100:4.0f}%)')
    pas = df[df.cls == '후보엔 올랐으나 미매수']
    print(f'\n[후보엔 올랐으나 미매수 {len(pas)}종 — 최고 RS 순위]')
    if len(pas):
        print(f'  10칸 안에 든 적 있음: {int((pas.best_rank <= SLOTS).sum())}종 · '
              f'11~30위 {int(pas.best_rank.between(SLOTS+1,30).sum())}종 · 31위+ {int((pas.best_rank > 30).sum())}종')
        for r in pas.sort_values("total", ascending=False).head(15).itertuples():
            print(f'  {r.name:<12} 총{r.total:>8.0f}% · 통과 {r.weeks_ok:>3}주 · 최고 {r.best_rank}위')
    print('\n→', p)


if __name__ == '__main__':
    main()
