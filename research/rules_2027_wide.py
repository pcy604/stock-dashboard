# -*- coding: utf-8 -*-
"""3단계 확대 — research/rules_2027_prereg.md '3단계 확대 등록 (2026-12-25)'.
  python research/rules_2027_wide.py <px 폴더> <base|1|2|3> [i/n]   → 결과를 RULES_WIDE(기본 results/_rules_2027_wide.jsonl)에 덧붙인다. 끊겨도 이어서 돈다."""
import glob
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

import rules_2027 as R
import rules_2027_bot as B
import rules_2027_cand as K

X = R.X
CK = os.environ.get('RULES_WIDE', 'results/_rules_2027_wide.jsonl')


def bases():
    r = K.rows('tried.KR.jsonl'); b = next(x for x in r if x['uid'] == 'p3|0|KR|base')
    return sorted(x['uid'] for x in r if x['uid'].split('|')[1] in ('1b', '1c', '2a', '2b') and (x.get('매도') or 0) >= 30
                  and x['CAGR'] > b['CAGR'] and x['MDD'] > b['MDD'])


def cells(phase):
    if phase == 'base':
        return ['v1.9', 'livermore'] + bases()
    return [f"p3|3|KR|{u.split('|', 3)[3]}~{'+'.join(c)}" for c in itertools.combinations([d[0] for d in X.DIGITAL], int(phase)) for u in bases()]


def spec(u):
    if u in ('v1.9', 'livermore'):
        return R.variants()['현행 v1.9' if u == 'v1.9' else '리버모어 랩'][2]
    return K.spec(u)


def locked(folder):
    """(주 × 요일 5 × 종목) 하한가로 잠긴 날 — 시가=고가=저가=종가이고 전일 종가보다 14% 이상 하락."""
    P = R.P; wk = {d: i for i, d in enumerate(P.dates)}; sj = {str(s): i for i, s in enumerate(P.syms)}
    d = pd.concat([pd.read_parquet(f, columns=['Code', 'Date', 'Open', 'High', 'Low', 'Close']) for f in sorted(glob.glob(os.path.join(folder, 'px-*.parquet'))) if int(f[-12:-8]) >= 2009])
    d = d[d.Code.isin(sj)].sort_values(['Code', 'Date'])
    d['pc'] = d.groupby('Code').Close.shift()
    d = d[(d.Open > 0) & (d.Open == d.High) & (d.High == d.Low) & (d.Low == d.Close) & (d.Close <= d.pc * 0.86)]
    t = (d.Date - pd.to_timedelta(d.Date.dt.weekday, unit='D')).map(wk); k = (t.notna() & (d.Date.dt.weekday < 5)).to_numpy()
    out = np.zeros((len(P.dates), 5, len(P.syms)), bool)
    out[t[k].astype(int).to_numpy(), d.Date.dt.weekday.to_numpy()[k], d.Code.map(sj).to_numpy()[k]] = True
    return out


def engine(folder):
    """봇 손절 엔진 + 하한가로 잠긴 날에는 팔지 못한다."""
    B.O5, B.C5, B.L5 = B.build(folder); L = locked(folder)
    m = B.engine(); real = open(B.__file__, encoding='utf-8').read()
    a = "if p.get('flag') and np.isfinite(o[w]):"; assert real.count(a) == 1
    import types
    g = types.ModuleType('bot_lock'); g.__dict__.update(__file__=B.__file__, __name__='bot_lock')
    exec(compile(real.replace(a, "if p.get('flag') and np.isfinite(o[w]) and not LOCK[t, w, j]:"), 'bot_lock', 'exec'), g.__dict__)
    g.O5, g.C5, g.L5 = B.O5, B.C5, B.L5; m = g.engine(); m.LOCK = L
    print('잠긴 하한가 날', int(L.sum()), flush=True)
    return m


def one(u):
    r = R.run(spec(u)); e = r['equity']; t = r['trades']
    return dict(u=u, n=int((t['구분'] == '매도').sum()) if len(t) else 0, x=round(float(r['exposure'].mean()) * 100, 1), a=list(R.perf(e).values()),
                g=[list(R.perf(e[(e.index >= x) & (e.index < y)]).values()) for x, y in R.SEG.values()])


def setup(folder):
    m = json.load(open(X.MANIFEST, encoding='utf-8')); R.P = R.UQ._panel('KR')
    assert X.data_fp(R.P, m['end']) == 'cedda6813a4910bc', '자료 지문이 다르다'
    R.Q = engine(folder)


def main(folder, phase, part='1/1'):
    setup(folder); i, n = map(int, part.split('/')); al = cells(phase)
    done = {json.loads(x)['u'] for x in open(CK, encoding='utf-8')} if os.path.exists(CK) else set()
    todo = [u for u in al[len(al) * (i - 1) // n:len(al) * i // n] if u not in done]
    print(phase, part, '남은 칸', len(todo), flush=True)
    for u in ('v1.9', 'livermore') + tuple(bases()[::12]) + tuple(cells('1')[::288]):   # 지표를 부모에서 한 번 계산해 자식이 나눠 쓴다
        R.run(spec(u))
    with R.mp.get_context('fork').Pool(4, maxtasksperchild=400) as p, open(CK, 'a', encoding='utf-8') as f:
        for k, o in enumerate(p.imap_unordered(one, todo, chunksize=4), 1):
            f.write(json.dumps(o, ensure_ascii=False, default=float) + '\n'); f.flush()
            if k % 200 == 0:
                print(k, '/', len(todo), flush=True)
    print('끝', flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
