"""발표 카드에 들어갈 숫자를 지금 사이트에 걸린 성적에서 뽑는다. python report/cards/data.py 나갈.json — 글은 cards.py, 숫자는 여기서만."""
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
import ui_fill as F  # noqa: E402


def pct(a, b):
    return round(float(a) / max(float(b), 1) * 100, 1)


def rules(m: str) -> dict:
    """조건 개수마다: 측정 수, 수익률과 낙폭이 모두 지수보다 나은 비율, 매매 규칙·시장 신호별 차이."""
    L = F.load(m, 'all')
    it = L['meta']['it']
    sig = np.array([t[0] == 'S' for t in it] + [False])
    o = dict(n=int(L['meta']['n']), end=L['meta']['end'], ix=L['meta']['ix'][min(L['meta']['ix'], key=int)], k={})
    for s in L['src']:
        P, c, d, u = s['P'].astype(int), np.asarray(s['c']), np.asarray(s['d']), np.asarray(s['u'])
        ok = c > -32768
        w = ok & ((u & 3) == 3)
        h = sig[P].any(1)
        r = dict(n=len(P), ok=int(ok.sum()), win=pct(w.sum(), ok.sum()), ret=pct((ok & ((u & 1) > 0)).sum(), ok.sum()),
                 sig={k: dict(n=int(q.sum()), win=pct(w[q].sum(), ok[q].sum()), mdd=round(-float(np.median(d[q][ok[q]])) / 10, 1), cagr=round(float(np.median(c[q][ok[q]])) / 10, 1)) for k, q in (('있음', h), ('없음', ~h))})
        if s['k'] == 2:
            r['way'] = [dict(w=F.way(x), win=pct(w[:, j].sum(), ok[:, j].sum()), cagr=float(np.median(c[:, j][ok[:, j]])) / 10, mdd=-float(np.median(d[:, j][ok[:, j]])) / 10) for j, x in enumerate(s['W'])]
        o['k'][s['k']] = r
    return o


def best(m: str, band: str) -> list:
    """화면 '상위 전략'의 수익÷낙폭 1위와 수익률 1위(매도 50건 이상)와 그 자산 흐름."""
    import fill_deals as FD  # noqa: F401
    L, v, top = F.load(m, band), F.ver(m, band), F._top(m)
    R = F.collect.__wrapped__(m, band, (), 'AND', (), (), (), 0, (), None, (None, None, 50), v, top)
    o = []
    for key, tag in (('eff', '수익÷낙폭 1위'), ('ret', '수익률 1위')):
        a = R[key][0]
        x = F.detail(L, a)
        s = next(s for s in L['src'] if s['k'] == a[2])
        T, eq, ix, H, G = F._deal.__wrapped__(m, L['meta'].get('band') or '', v, tuple(tuple(L['meta']['it'][int(i)]) for i in s['P'][a[3]] if i >= 0), bool(s['orr'][a[3]]), tuple(int(z) for z in s['W'][a[4]]), int(s['s'][a[3]]))
        inv = H.groupby('주')['비중'].sum().reindex(eq.index).fillna(0)
        n = H.groupby('주').size().reindex(eq.index).fillna(0)
        q = eq.resample('ME').last() if len(eq) > 400 else eq
        e, i = q / eq.iloc[0] * 100, ix.reindex(q.index, method='ffill') / ix.iloc[0] * 100
        o.append(dict(tag=tag, name=F.name(L, a[2], a[3]), way=F.way(x['w']), c=float(x['c']), d=float(x['d']), c5=float(x['c5']), c3=float(x['c3']), n=int(x['n']), b=[float(z) for z in x['b']], start=x['start'], k=int(x['k']),
                      inv=round(float(inv.mean()), 0), hold=round(float(n[n > 0].mean()), 1), t=[str(z)[:10] for z in q.index], e=[round(float(z), 1) for z in e], i=[round(float(z), 1) for z in i], last=[round(float(eq.iloc[-1] / eq.iloc[0] * 100)), round(float(ix.iloc[-1] / ix.iloc[0] * 100))]))
    return [dict(tried=int(L['meta'].get('tried') or 0), ways=len(L['src'][0]['W']), n=int(R['n']), win=int(R['win']), med=float(R['med'])), *o]


def relation() -> dict:
    """13주 뒤 수익률이 전체 평균보다 높은 구간을 팩터마다 하나씩. 기준(방향 일치·통계·최근·과반 연도)을 통과한 것 먼저."""
    d = json.load(open(F.REL, encoding='utf-8'))
    o = {}
    for m, x in d.items():
        b = {}
        for r in x['rows']:
            if r['f'] == '신호' or r['x'][1] is None or r['x'][1] <= 0:
                continue
            k = (bool(r['ok']), r['x'][1])
            if r['f'] not in b or k > b[r['f']][0]:
                b[r['f']] = (k, r)
        y = [r for _, r in sorted(b.values(), key=lambda z: (-z[0][0], -z[0][1]))][:6]
        z = [r for r in sorted((r for r in x['rows'] if r['ok'] and r['f'] != '신호'), key=lambda r: r['x'][1])][:40]
        bad = [r for i, r in enumerate(z) if r['x'][1] < 0 and r['f'] not in [q['f'] for q in z[:i]]][:4]
        o[m] = dict(low=[dict(t=F.NM[r['f']][0] + ' ' + str(r['b']), f=r['f'], b=r['b'], a=r['a'][1], x=r['x'][1], y=r['y'], ok=r['ok']) for r in bad], up=sum(r['ok'] and r['x'][1] > 0 for r in x['rows']), n=x['n'], ok=x['ok'], avg=x['avg'][1], start=x['start'], end=x['end'], rows=[dict(t=F.NM[r['f']][0] + ' ' + str(r['b']), f=r['f'], b=r['b'], a=r['a'][1], x=r['x'][1], y=r['y'], w=r['w'][1], n=r['n'], ok=r['ok']) for r in y], groups=x['groups'])
    return o


if __name__ == '__main__':
    o = {m: dict(rules=rules(m), best=best(m, 'all'), turn=best(m, 't_all')) for m in ('KR', 'US')}
    o['rel'], o['tested'] = relation(), F.TESTED
    json.dump(o, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print({m: [(b['tag'], b['name'], b['c'], b['d'], b['inv'], b['last']) for b in o[m]['best'][1:] + o[m]['turn'][1:]] for m in ('KR', 'US')})
