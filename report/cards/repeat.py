"""해마다 지수를 이긴 횟수로 전략을 고른다. python report/cards/repeat.py KR 나갈.json [몇 번째 몫 몇 몫]

대상 = 자료가 시작된 때부터 끝까지 운용했고(가장 많은 해로 견준다), 전체 기간 수익률과 낙폭이 모두 지수보다 낫고, 매도 50건 이상.
조건 3개 이상은 전부, 조건 1~2개는 수익률 상위 3,000개와 수익÷낙폭 상위 3,000개. 순위 = 지수를 이긴 해의 비율 → 최고의 해를 뺀 연 수익률.
한 해의 수익률은 그해 첫날부터 끝날까지. 중간에 시작한 첫해는 세지 않는다."""
import glob
import json
import logging
import os
import sys
import warnings

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
logging.disable(50)
warnings.filterwarnings('ignore')
import fill_deals as FD  # noqa: E402
import ui_fill as F  # noqa: E402


def years(eq, ix) -> dict:
    """자산과 같은 날의 지수(둘 다 시작이 첫 값) → 해마다의 수익률과 그 요약."""
    t, o, p, q = eq.index, [], float(eq.iloc[0]), float(ix.iloc[0])
    for y in sorted(set(t.year)):
        a, b = float(eq[t.year == y].iloc[-1]), float(ix[t.year == y].iloc[-1])
        if y > t[0].year or t[0].dayofyear <= 15:
            o.append((int(y), round((a / p - 1) * 100, 1), round((b / q - 1) * 100, 1)))
        p, q = a, b
    g = np.log1p([r[1] / 100 for r in o])
    b = int(g.argmax())
    return dict(y=o, win=sum(r[1] > r[2] for r in o), n=len(o), best=o[b][0], ex=round(float(np.exp(np.delete(g, b).mean()) - 1) * 100, 1),
                ixx=round(float(np.exp(np.delete(np.log1p([r[2] / 100 for r in o]), b).mean()) - 1) * 100, 1), worst=min(r[1] for r in o))


def pool(L: dict) -> list:
    o = []
    for s in L['src']:
        c, u, n = np.asarray(s['c'], float), np.asarray(s['u']), np.asarray(s['n'])
        ok = (c > -32768) & ((u & 3) == 3) & (n >= 50) & (np.asarray(s['s']).astype(int) == min(map(int, L['meta']['ix'])))[:, None]
        if s['k'] <= 2:
            v, z = np.where(ok, c, -1e9).ravel(), set()
            for w in (v, np.where(ok, c / np.maximum(np.asarray(s['d'], float), 10), -1e9).ravel()):
                z |= set(np.argpartition(-w, 3000)[:3000].tolist())
            z = [q for q in z if v[q] > -1e8]
        else:
            z = np.flatnonzero(ok.ravel())
        o += [(s['k'], *map(int, np.unravel_index(int(q), c.shape))) for q in z]
    return sorted(o)


if __name__ == '__main__':
    m, out = sys.argv[1:3]
    L, X = F.load(m, 'all'), FD.Data(F.fetch(m, 'deal0', F.DEAL))
    src = {s['k']: s for s in L['src']}
    P = pool(L)
    a, b = map(int, sys.argv[3:5]) if len(sys.argv) > 3 else (0, 1)
    R = []
    for k, r, j in P[a::b]:
        s = src[k]
        _, eq, _ = FD.deals(X, [tuple(L['meta']['it'][int(i)]) for i in s['P'][r] if i >= 0], bool(s['orr'][r]), tuple(int(z) for z in s['W'][j]), int(s['s'][r]), '')
        import pandas as pd
        v = years(eq, pd.Series(np.asarray(X.ix, float)[int(s['s'][r]):], index=eq.index))
        R.append([v['win'] / v['n'], v['ex'], v['win'], v['n'], [k, r, j]])
    R.sort(key=lambda z: (-z[0], -z[1]))
    hist = np.bincount([z[2] for z in R], minlength=30).tolist()
    json.dump(dict(ver=F.ver(m), total=len(P), done=len(R), hist=hist, top=R[:50]), open(out if b == 1 else f'{out}.{a}', 'w'))
    if b > 1 and len(q := glob.glob(out + '.[0-9]*')) == b:          # 마지막 몫이 모두 모이면 합친다
        Z = [json.load(open(f)) for f in q]
        json.dump(dict(ver=Z[0]['ver'], total=len(P), done=sum(z['done'] for z in Z), hist=np.sum([z['hist'] for z in Z], 0).tolist(), top=sorted((r for z in Z for r in z['top']), key=lambda z: (-z[0], -z[1]))[:50]), open(out, 'w'))
