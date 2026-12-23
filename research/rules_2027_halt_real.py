# -*- coding: utf-8 -*-
"""계좌 −20% 중단을 실전처럼 — 재개하면 두 랩 모두 **현금에서 새로** 산다(rules_2027_mix 는 멈춘 적 없는 포트폴리오로 복귀한다고 봤다).
판정 = 주 마지막 종가, 매도 = 다음 주 반영(delay=1, 늦은 쪽) 또는 그 주 종가(delay=0).  python research/rules_2027_halt_real.py <일봉 폴더>"""
import json
import multiprocessing as mp
import sys

import pandas as pd

import rules_2027 as R
import rules_2027_bot as B
from rules_2027_stop import perf

V = {}


def legs(start):
    out = []
    for n in ('현행 v1.9', '리버모어 랩'):
        out.append(R.run(dict(V[n], start=str(start)[:10]))['equity'].pct_change().fillna(0))
    return out


def sim(a):
    w, line, weeks, delay = a
    ix = V['ix']; v, peak, n, i = [1.0], 1.0, 0, 0
    a_, b_ = legs(ix[0]); x, y, last, off, trig = w, 1 - w, None, 0, None
    log = []
    for i in range(1, len(ix)):
        t = ix[i]
        if off:                                             # 쉬는 중
            v.append(v[-1]); off -= 1
            if not off:
                a_, b_ = legs(t); x, y, last, peak = v[-1] * w, v[-1] * (1 - w), None, v[-1]
            continue
        x *= 1 + a_.get(t, 0.0); y *= 1 + b_.get(t, 0.0); h = (t.year, t.month > 6)
        if last and h != last:
            s = x + y; x, y = s * w, s * (1 - w)
        last = h; s = x + y
        if trig is not None or (line and s / max(peak, s) - 1 <= line and delay == 0):
            s *= 1 - R.base()['cost']; n += 1; off, trig = weeks, None; log.append(str(t)[:10])
        elif line and s / max(peak, s) - 1 <= line:
            trig = t
        peak = max(peak, s); v.append(s)
    e = pd.Series(v, index=ix)
    return dict(v19=w, line=line, weeks=weeks, delay=delay, n=n, days=log, **{'2010-05~': perf(e), '2017-06~': perf(e[e.index >= '2017-06-01'])})


if __name__ == '__main__':
    R.load(); B.O5, B.C5, B.L5 = B.build(sys.argv[1]); R.Q = B.engine()
    sp = R.variants(); V.update({k: sp[k][2] for k in ('현행 v1.9', '리버모어 랩')}); V['ix'] = R.run(V['현행 v1.9'])['equity'].index
    R.run(V['리버모어 랩'])
    jobs = [(w, l, k, d) for w in (.25, .5) for l, k, d in ((None, 13, 0), (-.2, 13, 0), (-.2, 13, 1), (-.2, 4, 1), (-.2, 26, 1), (-.15, 13, 1), (-.25, 13, 1), (-.3, 13, 1))]
    with mp.get_context('fork').Pool(4) as p:
        out = p.map(sim, jobs, chunksize=1)
    json.dump(out, open('results/rules_2027_halt_real.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    for o in out:
        print(o['v19'], o['line'], f"{o['weeks']}주", 'delay', o['delay'], '중단', o['n'], *map(float, o['2010-05~'].values()), '|', *map(float, o['2017-06~'].values()), o['days'])
