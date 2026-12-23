# -*- coding: utf-8 -*-
"""두 랩을 섞은 계좌와 중단선 — python research/rules_2027_mix.py  (results/rules_2027_bot.json 의 주간 평가액, 반기마다 비중 맞춤)"""
import json

import pandas as pd

from rules_2027_stop import halt, perf                      # 저장소 최상위로 이동까지 한다

d = json.load(open('results/rules_2027_bot.json', encoding='utf-8'))['results']
ix = pd.to_datetime(d['현행 v1.9']['main']['dates'])
a, b = [pd.Series(d[n]['main']['eq'], index=ix).pct_change().fillna(0) for n in ('현행 v1.9', '리버모어 랩')]
out = {'상관': round(float(a.corr(b)), 2)}
for w in (1, .75, .5, .25, 0):
    v, x, y, last = [1.0], w, 1 - w, None
    for t in ix[1:]:
        x *= 1 + a[t]; y *= 1 + b[t]; h = (t.year, t.month > 6)
        if last and h != last:
            s = x + y; x, y = s * w, s * (1 - w)
        last = h; v.append(x + y)
    e = pd.Series(v, index=ix)
    out[f'v1.9 {int(w * 100)}%'] = {'2010-05~': perf(e), '2017-06~': perf(e[e.index >= '2017-06-01']),
                                    **{f'−{q}% 중단 · {h}': halt(e, -q / 100, h) for q in (20, 25, 30) for h in ('13주 뒤', '10주 평균 회복', '신고점')}}
json.dump(out, open('results/rules_2027_mix.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
