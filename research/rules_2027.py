# -*- coding: utf-8 -*-
"""실전 규칙 재검증 — research/rules_2027_prereg.md 그대로.  python research/rules_2027.py  → results/rules_2027.json
패널은 results/quant_panel_KR.parquet(GitHub Release quant-panel). 엔진은 고치지 않는다."""
import copy
import json
import multiprocessing as mp
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, 'research')]
import exhaustive_search as X                                # noqa: E402

START, END = '2010-05-24', '2026-12-07'
SEG = {'a': ('2010-05-24', '2017-06-01'), 'b': ('2017-06-01', '2023-01-01'), 'c': ('2023-01-01', '2027-01-01')}
SEEDS, DROP = range(1, 21), 0.10
CKPT = os.environ.get('RULES_CKPT', 'results/_rules_2027_ckpt.jsonl')   # 임시 — 커밋하지 않는다
UQ, _ = X._uq()
import quant_engine as Q                                     # noqa: E402

MC, RS, OP, MA = range(4)                                    # v1.9 필터 순서


def base():
    s = UQ._fill(UQ.PRESETS[next(k for k in UQ.PRESETS if '지금 실전 규칙 (v1.9' in k)], 'KR')
    return dict(s, start=START, end=END, cost=0.003)


def variants():
    """이름 → (줄, 순서, 명세). 순서 = 이웃을 찾는 자리(None = 유무 비교라 이웃 없음)."""
    out = {'현행 v1.9': ('현행', None, base())}

    def add(row, pos, name, fn):
        s = base(); s = copy.deepcopy(s); fn(s); out[f'{row} {name}'] = (row, pos, s)

    def drop(i):
        return lambda s: s['filters'].pop(i)
    for v in (15, 17, 22, 25, 30):
        add('손절', v, f'{v}%', lambda s, v=v: s['exit'].update(trail=[[0, v]]))
    add('손절', None, '없음', lambda s: s['exit'].update(trail=[]))
    for v in (3, 8, 10):
        add('지수 게이트', v, f'{v}주선', lambda s, v=v: s['exposure'].update(ma=v))
        add('종목 추세', v, f'{v}주선', lambda s, v=v: s['filters'][MA].update(field=f'ma_gap:{v}'))
    add('지수 게이트', None, '없음', lambda s: s['exposure'].update(index=''))
    add('종목 추세', None, '없음', drop(MA))
    for v in (5, 7, 8, 12, 15, 20):
        add('보유', v, f'{v}종목', lambda s, v=v: s.update(max_pos=v))
    for p, n, e in ((34, '34/33/33', dict(init=0.34, pyramid=[[10, 0.33], [20, 0.33]])),
                    (75, '75+25', dict(init=0.75, pyramid=[[10, 0.25]])), (100, '한 번에', dict(init=1.0, pyramid=[]))):
        add('매수 방식', p, n, lambda s, e=e: s.update(entry=e))
    for v in (50, 60, 80):
        add('RS 매도', v, f'<{v}', lambda s, v=v: s['exit']['signals'][0].update(value=v))
    add('RS 매도', None, '없음', lambda s: s['exit'].update(signals=[]))
    for v in (70, 90):
        add('RS 하한', v, f'{v}', lambda s, v=v: s['filters'][RS].update(value=v))
    add('RS 하한', None, '없음', drop(RS))
    for v in (0, 1, 4, 8):
        add('재매수 금지', v, f'{v}주', lambda s, v=v: s['exit'].update(cooldown=v))
    for v in (20, 40, 100):
        add('종목 한도', v, f'{v}%' if v < 100 else '없음', lambda s, v=v: s.update(max_w=v / 100))
    for v in (5, 7.5, 10, 12.5, 15, 20):
        def wide(s, v=v):
            s['filters'].insert(OP + 1, dict(field='oi_g', op='>=', value=v)); s['logic'] = '1 AND 2 AND (3 OR 4) AND 5'
        add('이익 조건', v, f'전환 또는 개선폭≥{v}', wide)
    add('이익 조건', None, '없음', drop(OP))

    def lv(trail=15, vol=0.6, rev=20):
        s = copy.deepcopy(base())
        return dict(s, filters=[s['filters'][MC], dict(field='vol:26', op='pct<=', value=vol), dict(field='rev_yoy', op='>=', value=rev)],
                    entry=dict(init=0.25, pyramid=[[5, 0.25], [10, 0.25], [15, 0.25]], on='nh', cap=0.2),
                    exit=dict(stop=0, trail=[[0, trail]], cooldown=2, min_hold=0, signals=[dict(type='ma_break', n=10)]), max_new=2)
    out['리버모어 랩'] = ('리버모어', None, lv())
    for n, k in (('손절 12%', dict(trail=12)), ('손절 20%', dict(trail=20)), ('변동성 50%', dict(vol=0.5)), ('변동성 70%', dict(vol=0.7)),
                 ('매출 10%', dict(rev=10)), ('매출 30%', dict(rev=30))):
        out[f'리버모어 {n}'] = ('리버모어', None, lv(**k))
    return out


CUR = {'손절': 20, '지수 게이트': 5, '종목 추세': 5, '보유': 10, '매수 방식': 50, 'RS 매도': 70, 'RS 하한': 80, '재매수 금지': 2, '종목 한도': 30}
P = None


def perf(e):
    e = e.dropna()
    y = (e.index[-1] - e.index[0]).days / 365.25
    c, m = (e.iloc[-1] / e.iloc[0]) ** (1 / y) - 1, (e / e.cummax() - 1).min()
    return dict(cagr=round(c * 100, 2), mdd=round(m * 100, 2), calmar=round(c / abs(m), 3) if m else None)


def run(spec, seed=0, slow_stop=False):
    """ui_quant.run_raw 와 같은 호출. seed>0 이면 종목 10% 매수 금지. slow_stop = 주봉 종가로 손절 판정 → 다음 주 시가."""
    s = copy.deepcopy(spec); ex = s['exposure']; blk = None
    if ex.get('index') == 'MKT':
        blk = Q.market_block(P, P.sym_market, {'KOSPI': UQ._index('KOSPI'), 'KOSDAQ': UQ._index('KOSDAQ')}, int(ex['ma'])); ex['index'] = ''
    if seed:
        off = np.random.default_rng(seed).random(len(P.syms)) < DROP
        blk = np.broadcast_to(off, (len(P.dates), len(off))) if blk is None else (np.asarray(blk) | off)
    return (SLOW if slow_stop else Q).run(P, s, bench_px=UQ._index('KOSPI'), entry_block=blk)


def _slow():
    """엔진 사본(메모리) — 손절선을 주중 저가 대신 주봉 종가로 보고 다음 주 시가에 판다."""
    import types
    src = open('quant_engine.py', encoding='utf-8').read()
    a = "and np.isfinite(L[t, j]) and L[t, j] <= p['stop'] and t - p['t0'] >= 0:\n                closed, dpx = True, (min(O[t, j], p['stop']) if np.isfinite(O[t, j]) else p['stop'])"
    b = "and t - 1 >= p['t0'] and np.isfinite(C[t - 1, j]) and C[t - 1, j] <= p['stop'] and np.isfinite(O[t, j]) and O[t, j] > 0:\n                closed, dpx = True, O[t, j]"
    assert src.count(a) == 1
    m = types.ModuleType('qe_slow'); m.__dict__['__file__'] = 'quant_engine.py'
    exec(compile(src.replace(a, b), 'qe_slow', 'exec'), m.__dict__)
    return m


def job(a):
    name, spec, kind = a
    if kind == 'main':
        r = run(spec); e = r['equity']; t = r['trades']
        return name, kind, dict(all=perf(e), **{k: perf(e[(e.index >= x) & (e.index < y)]) for k, (x, y) in SEG.items()},
                                sells=int((t['구분'] == '매도').sum()), expo=round(float(r['exposure'].mean()) * 100, 1),
                                eq=[round(float(v), 5) for v in e], dates=[str(d)[:10] for d in e.index] if name == '현행 v1.9' else None)
    if kind == 'cost':
        return name, kind, perf(run(dict(spec, cost=0.005))['equity'])
    if kind == 'slow':
        return name, kind, perf(run(spec, slow_stop=True)['equity'])
    if kind.startswith('lot'):
        return name, kind, perf(run(dict(spec, lot_capital=float(kind[3:]), start='2017-06-01'))['equity'])
    return name, kind, perf(run(spec, seed=int(kind[1:]))['equity'])['calmar']


def load():
    global P, SLOW
    P = UQ._panel('KR'); m = json.load(open(X.MANIFEST, encoding='utf-8'))
    assert X.data_fp(P, m['end']) == m['data']['KR'] and X.ix_fp(m['end'], X._index_series()) == m['index'], '자료가 p3 와 다르다'
    SLOW = _slow()
    for s in (base(), ):                                     # 지표를 부모에서 한 번 계산해 자식이 나눠 쓴다
        run(s)


def execute(V, lots=('현행 v1.9', '리버모어 랩')):
    jobs = [(n, s, k) for n, (_, _, s) in V.items() for k in ['main', 'cost', 'slow'] + [f's{i}' for i in SEEDS]]
    jobs += [(n, V[n][2], f'lot{c}') for n in lots if n in V for c in (3000000, 5000000, 10000000)]
    R = {n: {'row': V[n][0], 'pos': V[n][1], 'spec': V[n][2], 'shake': {}} for n in V}
    done = {}
    if os.path.exists(CKPT):                                 # 끊겨도 이어서 — 명세가 같은 것만 쓴다
        for ln in open(CKPT, encoding='utf-8'):
            o = json.loads(ln); done[(X.spec_sig(o['spec']), o['k'])] = o['v']
    for n, s, k in jobs:
        if (X.spec_sig(s), k) in done:
            (R[n]['shake'] if k[0] == 's' and k[1:].isdigit() else R[n])[k] = done[(X.spec_sig(s), k)]
    jobs = [j for j in jobs if (X.spec_sig(j[1]), j[2]) not in done]
    print('남은 실행', len(jobs), flush=True)
    with mp.get_context('fork').Pool(4) as pool, open(CKPT, 'a', encoding='utf-8') as ck:
        for i, (n, k, v) in enumerate(pool.imap_unordered(job, jobs, chunksize=4), 1):
            (R[n]['shake'] if k[0] == 's' and k[1:].isdigit() else R[n])[k] = v
            ck.write(json.dumps(dict(k=k, spec=V[n][2], v=v), ensure_ascii=False, default=float) + '\n'); ck.flush()
            if i % 200 == 0:
                print(i, '/', len(jobs), flush=True)
    return R


def judge(R):
    C = R['현행 v1.9']; c0 = C['main']['all']['calmar']
    for n, r in R.items():
        if n == '현행 v1.9':
            continue
        r['wins'] = int(sum(r['shake'][k] > C['shake'][k] for k in C['shake']))
        t1 = r['main']['all']['calmar'] > c0 and r['cost']['calmar'] > C['cost']['calmar']
        t2 = all(r['main'][g]['cagr'] >= C['main'][g]['cagr'] - 2 and r['main'][g]['mdd'] >= C['main'][g]['mdd'] - 3 for g in SEG)
        row = sorted((x['pos'], m) for m, x in R.items() if x['row'] == r['row'] and x['pos'] is not None)
        t3 = None
        if r['pos'] is not None:
            i = [m for _, m in row].index(n)
            nb = [m for m in ([row[i - 1][1]] if i else []) + ([row[i + 1][1]] if i + 1 < len(row) else [])
                  if not (CUR.get(r['row']) is not None and min(r['pos'], R[m]['pos']) < CUR[r['row']] < max(r['pos'], R[m]['pos']))]
            t3 = all(R[m]['main']['all']['calmar'] > c0 for m in nb) if nb else None
        elif r['row'] == '리버모어':
            t3 = all(R[m]['main']['all']['calmar'] > c0 for m in R if R[m]['row'] == '리버모어')
        r['tests'] = dict(전체=t1, 구간=t2, 이웃=t3, 흔들기=r['wins'] >= 14)
        r['pass'] = all(v is not False for v in r['tests'].values())
    return R


if __name__ == '__main__':
    load()
    R = judge(execute(variants()))
    json.dump(dict(made='2026-12-23', prereg='research/rules_2027_prereg.md', start=START, end=END, results=R),
              open('results/rules_2027.json', 'w', encoding='utf-8'), ensure_ascii=False, default=float)
