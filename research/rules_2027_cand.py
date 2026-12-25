# -*- coding: utf-8 -*-
"""전수 백테스트(p3 한국) 상위 후보를 고친 자료 · 봇 손절로 다시 잰다 — research/rules_2027_prereg.md '보충 등록 (2026-12-25)'.
  python research/rules_2027_cand.py <px 폴더> [--pick]   → results/rules_2027_cand.json   (--pick = 고르기만)"""
import copy
import json
import os
import sys

import numpy as np

import rules_2027 as R
import rules_2027_bot as B

X = R.X
OLD = 'results/exhaustive/archive_p3_KR/'


def rows(f):
    return [json.loads(x) for x in open(OLD + f, encoding='utf-8') if x.strip()]


def pick(n=10):
    al = {r['uid']: r for r in rows('tried.KR.jsonl')}
    b0 = al['p3|0|KR|base']
    win = [r for r in al.values() if (r.get('매도') or 0) >= 30 and r.get('CAGR') is not None and r['CAGR'] > b0['CAGR'] and r['MDD'] > b0['MDD']]
    curve = {r['uid']: r for r in rows('cand.KR.jsonl') if r.get('m')}
    win.sort(key=lambda r: (-(r['CAGR'] / abs(r['MDD'])), r['uid']))
    miss = [r['uid'] for r in win if r['uid'] not in curve]
    out = []
    for r in win:
        c = curve.get(r['uid'])
        if not c:
            continue
        cor = [np.corrcoef(np.asarray(c['m'][-min(len(c['m']), len(q['m'])):], float), np.asarray(q['m'][-min(len(c['m']), len(q['m'])):], float))[0, 1] for q, _ in out]
        if all(x < 0.8 for x in cor):
            out.append((c, r))
            if len(out) == n:
                break
    return out, dict(지배=len(win), 곡선없음=len(miss), 전체=len(al), 기준=[b0['CAGR'], b0['MDD']])


def spec(uid):
    s = X.spec_of(uid, X.base_spec('KR', start=R.START, end=R.END))
    return dict(s, cost=0.003)


def neighbours(uid):
    """uid 의 이웃 uid 들 — 팩터 구간 ±1 · 포트폴리오 축 옆 값."""
    m = X._uid_meta(uid); head = uid.split('|')[:3]; lay = uid.split('|', 3)[3].split('~'); out = []
    parts = lay[0].split('+')
    for i, (f, v) in enumerate(zip(m['팩터'], m['조건'])):
        if isinstance(v, int):
            alt = [k for k in (v - 1, v + 1) if 0 <= k < len(X.bins_of(f, 'p3'))]
        else:
            op = v[:5]; alt = [f'{op}{round(float(v[5:]) + d, 1)}' for d in (-0.1, 0.1) if 0 < round(float(v[5:]) + d, 1) < 1]
        for a in alt:
            out.append('|'.join(head + ['~'.join(['+'.join(parts[:i] + [f'{f}:{a}'] + parts[i + 1:])] + lay[1:])]))
    if len(lay) > 2:
        S = X._mod('sweep'); kv = [x.split('=') for x in lay[2].split(',')]
        for i, (k, v) in enumerate(kv):
            g = [str(x) for x in S.SENS[k]]; at = g.index(v)
            for a in (at - 1, at + 1):
                if 0 <= a < len(g) and k not in ('weight', 'trim'):
                    out.append('|'.join(head + ['~'.join(lay[:2] + [','.join('='.join(y) for y in kv[:i] + [[k, g[a]]] + kv[i + 1:])])]))
    return out


def job(a):
    name, s, kind = a
    if kind == 'engine':                                    # 고치기 전후 비교용 — 원래 엔진 · 2004 부터
        return name, kind, R.perf(PLAIN(s))
    return R.job(a)


def PLAIN(s):
    keep, R.Q = R.Q, QE
    try:
        return R.run(s)['equity']
    finally:
        R.Q = keep


def main(folder):
    global QE
    P0, info = pick()
    print(info)
    for c, r in P0:
        print(r['uid'], c['이름'], r['CAGR'], r['MDD'], r['매도'])
    if '--pick' in sys.argv:
        return
    m = json.load(open(X.MANIFEST, encoding='utf-8'))
    R.P = R.UQ._panel('KR')
    fp = X.data_fp(R.P, m['end']); assert fp == 'cedda6813a4910bc' == m['data']['KR'], f'자료 지문이 다르다 {fp}'
    ix = X.ix_fp(m['end'], X._index_series(), m['start']); assert ix == m['index'], f'지수 지문이 다르다 {ix}'
    V = R.variants(); base = {k: V[k] for k in ('현행 v1.9', '리버모어 랩')}
    QE = R.Q
    B.O5, B.C5, B.L5 = B.build(folder); R.Q = B.engine()
    J = [(k, v[2], q) for k, v in base.items() for q in ['main', 'cost'] + [f's{i}' for i in R.SEEDS]]
    nb = {}
    for c, r in P0:
        u = r['uid']; J += [(u, spec(u), q) for q in ['main', 'cost'] + [f's{i}' for i in R.SEEDS]]
        J.append((u, dict(X.spec_of(u, X.base_spec('KR', start='2004-08-16', end=R.END))), 'engine'))
        nb[u] = neighbours(u); J += [(n, spec(n), 'main') for n in nb[u]]
    J.append(('현행 v1.9', dict(R.base(), start='2004-08-16'), 'engine'))
    J = list({(n, k): (n, s, k) for n, s, k in J}.values())
    R.run(base['현행 v1.9'][2]); R.run(base['리버모어 랩'][2])
    for c, r in P0:
        R.run(spec(r['uid']))
    print('실행', len(J), flush=True)
    D = {}
    with R.mp.get_context('fork').Pool(4) as pool:
        for n, k, v in pool.imap_unordered(job, J, chunksize=2):
            d = D.setdefault(n, dict(shake={}))
            (d['shake'] if k[0] == 's' and k[1:].isdigit() else d)[k] = v
    eq = lambda n: np.asarray(D[n]['main']['eq'], float)
    dates = D['현행 v1.9']['main']['dates']
    import pandas as pd
    ser = lambda n: pd.Series(eq(n), index=pd.to_datetime(dates[-len(eq(n)):]))
    ks = R.UQ._index('KOSPI'); ks = ks.reindex(ks.index.union(pd.to_datetime(dates))).ffill().reindex(pd.to_datetime(dates))
    lv = ser('리버모어 랩').pct_change().fillna(0)
    def mix(s, w=0.25):                                     # 반기마다 75:25 (rules_2027_mix.py 와 같은 식)
        r = s.pct_change().reindex(lv.index).fillna(0) if s is not None else lv * 0
        v, x, y, last = [1.0], w, 1 - w, None
        for t in lv.index[1:]:
            x *= 1 + r[t]; y *= 1 + lv[t]; h = (t.year, t.month > 6)
            if last and h != last:
                z = x + y; x, y = z * w, z * (1 - w)
            last = h; v.append(x + y)
        return R.perf(pd.Series(v, index=lv.index))
    ref = dict(코스피=R.perf(ks), 리버모어=D['리버모어 랩']['main']['all'], v19=D['현행 v1.9']['main']['all'],
               섞기_현금=mix(None), 섞기_코스피=mix(ks), 섞기_v19=mix(ser('현행 v1.9')))
    C = D['현행 v1.9']; c0 = C['main']['all']['calmar']; out = []
    for c, r in P0:
        u = r['uid']; d = D[u]; a = d['main']; w = sum(d['shake'][k] > C['shake'][k] for k in C['shake'])
        t = dict(전체=a['all']['calmar'] > c0 and d['cost']['calmar'] > C['cost']['calmar'],
                 구간=all(a[g]['cagr'] >= C['main'][g]['cagr'] - 2 and a[g]['mdd'] >= C['main'][g]['mdd'] - 3 for g in R.SEG),
                 이웃=all((D[n]['main']['all']['calmar'] or -9) > c0 for n in nb[u]), 흔들기=w >= 14)
        mx = mix(ser(u))
        rep = (a['all']['calmar'] > max(ref['코스피']['calmar'], ref['리버모어']['calmar'])) or mx['calmar'] > max(ref['섞기_현금']['calmar'], ref['섞기_코스피']['calmar'])
        out.append(dict(uid=u, 이름=c['이름'], 옛엔진=[r['CAGR'], r['MDD']], 새엔진=d['engine'], 봇=a['all'], 구간=[{g: a[g]} for g in R.SEG], 비용05=d['cost'],
                        매도=a['sells'], 투자비중=a['expo'], 흔들기=int(w), 이웃=[[n.split('|')[3], D[n]['main']['all']] for n in nb[u]],
                        시험=t, 통과=all(t.values()), 섞기=mx, 교체후보=bool(all(t.values()) and rep), 흔들기값=sorted(d['shake'].values())))
    fail = sum(C['shake'][k] < ref['코스피']['calmar'] for k in C['shake'])
    json.dump(dict(made='2026-12-25', prereg='research/rules_2027_prereg.md 보충 등록', 고르기=info, 기준=ref, v19=dict(C['main'], eq=None, dates=None), v19_새엔진=C['engine'],
                   v19_흔들기_코스피보다_낮은_벌=int(fail), 후보=out), open('results/rules_2027_cand.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)


if __name__ == '__main__':
    main(sys.argv[1])
