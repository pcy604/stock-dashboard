"""발표 카드에 들어갈 숫자를 지금 사이트에 걸린 성적에서 뽑는다. python report/cards/data.py 나갈.json 반복성폴더 — 글은 cards.py, 숫자는 여기서만."""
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
from repeat import years  # noqa: E402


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
            a, b, al = np.zeros(len(it)), np.zeros(len(it)), ok.sum(1)
            for j in (0, 1):                                  # 조건마다: 그 조건이 든 전략 수와 그중 지수보다 나은 수
                np.add.at(a, P[:, j], al)
                np.add.at(b, P[:, j], w.sum(1))
            z = {}
            for i in np.argsort(-b / np.maximum(a, 1)):
                f = L['meta']['R'][it[i][1]][0] if it[i][0] == 'C' else None
                if f in F.NM and f not in z:                  # 팩터마다 가장 나은 구간 하나
                    z[f] = dict(t=L['text'][i], f=f, win=pct(b[i], a[i]), n=int(a[i]))
            o['ing'] = list(z.values())[:8]
        o['k'][s['k']] = r
    return o


def one(m: str, band: str, a: tuple, tag: str) -> dict:
    """전략 하나의 성적·해마다의 수익률·투자 비중. a = collect 의 줄."""
    L, v = F.load(m, band), F.ver(m, band)
    x = F.detail(L, a)
    s = next(s for s in L['src'] if s['k'] == a[2])
    T, eq, ix, H, G = F._deal.__wrapped__(m, L['meta'].get('band') or '', v, tuple(tuple(L['meta']['it'][int(i)]) for i in s['P'][a[3]] if i >= 0), bool(s['orr'][a[3]]), tuple(int(z) for z in s['W'][a[4]]), int(s['s'][a[3]]))
    inv = H.groupby('주')['비중'].sum().reindex(eq.index).fillna(0)
    n = H.groupby('주').size().reindex(eq.index).fillna(0)
    return dict(tag=tag, name=F.name(L, a[2], a[3]), way=F.way(x['w']), c=float(x['c']), d=float(x['d']), c5=float(x['c5']), c3=float(x['c3']), n=int(x['n']), b=[float(z) for z in x['b']], start=x['start'], k=int(x['k']),
                inv=round(float(inv.mean()), 0), hold=round(float(n[n > 0].mean()), 1), yr=years(eq, ix))


def pick(L: dict, k: int, r: int, j: int) -> tuple:
    s = next(s for s in L['src'] if s['k'] == k)
    return float(s['c'][r, j]) / 10, -float(s['d'][r, j]) / 10, k, r, j, True


def best(m: str, band: str, rep: str | None = None) -> list:
    """수익÷낙폭 1위와 수익률 1위(매도 50건 이상). rep 를 주면 반복성 1위(repeat.py)를 맨 뒤에 더한다."""
    L = F.load(m, band)
    R = F.collect.__wrapped__(m, band, (), 'AND', (), (), (), 0, (), None, (None, None, 50), F.ver(m, band), F._top(m))
    o = [one(m, band, R[k][0], t) for k, t in (('eff', '수익÷낙폭 1위'), ('ret', '수익률 1위'))]
    if rep:
        z = json.load(open(f'{rep}/{m}.json'))
        assert z['ver'] == F.ver(m) and z['done'] == z['total'], '반복성 계산을 다시 해야 한다'
        tie = [pick(L, *t[4]) for t in z['top'] if t[0] == z['top'][0][0]]        # 이긴 해가 같으면 낙폭이 얕은 전략
        o.append(dict(one(m, band, max(tie, key=lambda a: a[1]), '반복성 1위'), pool=z['total'], tie=len(tie)))
    return [dict(n=int(R['n']), win=int(R['win'])), *o]


def menu() -> dict:
    """측정한 팩터와 구간, 시장 신호의 목록. {팩터: [이름, 분류, 시장, 구간들]}"""
    f, g = {}, {}
    for m in ('KR', 'US'):
        M = F.load(m, 'all')['meta']
        for k, _, t in M['R']:
            if k in F.NM:
                f.setdefault(k, [F.NM[k][0], next(a for a, b in F.GROUPS.items() if k in b), {}])[2].setdefault(m, []).append(t)
        for t in M['st']:
            g[F.sig_name(t[0])[0]] = 1
    return dict(f=f, s=[[a, [x for x in b if x in g]] for a, b in F.SIGROW.items()], rest=[x for x in g if not any(x in b for b in F.SIGROW.values())])


if __name__ == '__main__':
    o = {m: dict(rules=rules(m), best=best(m, 'all', sys.argv[2]), turn=best(m, 't_all')) for m in ('KR', 'US')}
    o['tested'], o['menu'] = F.TESTED, menu()
    json.dump(o, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print({m: [(b['tag'], b['name'], b['c'], b['d'], b['inv'], b['yr']) for b in o[m]['best'][1:] + o[m]['turn'][1:]] for m in ('KR', 'US')})
