# -*- coding: utf-8 -*-
"""상위 10% 방식의 최종 후보 고르기·판정 — research/rules_2027_prereg.md '상위 10% 방식 등록 (2026-12-25)' 그대로.
  python research/rules_2027_judge.py <px 폴더> [최대 후보 수=30]   → results/rules_2027_judge.json
중간 계산은 RULES_WIDE 옆 *.judge 에 쌓여 끊겨도 이어서 돈다. 판정 뒤 통과한 전략에는 4단계(운용 규칙 13축)를 하나씩 붙여 같은 판정을 한다."""
import json
import os
import sys

import numpy as np
import pandas as pd

import rules_2027 as R
import rules_2027_cand as K
import rules_2027_wide as W

X, CK = R.X, W.CK + '.judge'
MEMO = {}


def work(a):
    u, k = a
    s = W.spec(u)
    e = R.run(dict(s, cost=0.005) if k == 'cost' else s, seed=int(k[1:]) if k[0] == 's' else 0)['equity']
    return u, k, dict(all=R.perf(e), g=[R.perf(e[(e.index >= x) & (e.index < y)]) for x, y in R.SEG.values()],
                      eq=[round(float(v), 5) for v in e] if k == 'main' else None)


def need(jobs):
    """(전략, 종류) 들을 4개씩 나눠 계산해 MEMO 에 채운다."""
    todo = [j for j in dict.fromkeys(jobs) if j not in MEMO]
    if not todo:
        return
    with R.mp.get_context('fork').Pool(4, maxtasksperchild=100) as p, open(CK, 'a', encoding='utf-8') as f:
        for u, k, v in p.imap_unordered(work, todo, chunksize=2):
            MEMO[(u, k)] = v; f.write(json.dumps([u, k, v], ensure_ascii=False, default=float) + '\n'); f.flush()


def cal(p):
    return p['calmar'] if p and p['calmar'] is not None else -9.0


def beats(p, g, ks, kg):
    """① 의 비용 0.3% 부분과 ② 구간."""
    return cal(p) > ks['calmar'] and all(a['cagr'] >= b['cagr'] - 2 and a['mdd'] >= b['mdd'] - 3 for a, b in zip(g, kg))


def neighbours(u):
    """지표 구간 ±1 + (4단계) 운용 규칙 옆 값."""
    lay = u.split('|', 3)[3].split('~')
    if '=' not in lay[-1]:
        return K.neighbours(u)
    head = '|'.join(u.split('|')[:3]); body, ax = '~'.join(lay[:-1]), lay[-1]
    out = [n + '~' + ax for n in K.neighbours(f'{head}|{body}')]
    k, v = ax.split('='); g = [str(x) for x in X._mod('sweep').SENS[k]]
    if k not in ('weight', 'trim') and v in g:
        out += [f'{head}|{body}~{k}={g[i]}' for i in (g.index(v) - 1, g.index(v) + 1) if 0 <= i < len(g)]
    return out


def mix(s, lv, w=0.25):
    """리버모어 75% + s 25%, 반기마다 비중을 맞춘다(rules_2027_mix.py 와 같은 식). s 가 없으면 현금."""
    r = s.pct_change().reindex(lv.index).fillna(0) if s is not None else lv * 0
    v, x, y, last = [1.0], w, 1 - w, None
    for t in lv.index[1:]:
        x *= 1 + r[t]; y *= 1 + lv[t]; h = (t.year, t.month > 6)
        if last and h != last:
            z = x + y; x, y = z * w, z * (1 - w)
        last = h; v.append(x + y)
    return R.perf(pd.Series(v, index=lv.index))


def main(folder, most=30):
    W.setup(folder)
    if os.path.exists(CK):
        for ln in open(CK, encoding='utf-8'):
            try:
                u, k, v = json.loads(ln); MEMO[(u, k)] = v
            except ValueError:
                pass
    D = W.book(); lvrun = R.run(W.spec('livermore')); ix = lvrun['equity'].index
    need([('livermore', k) for k in ('main', 'cost')])
    ks = R.UQ._index('KOSPI'); ks = ks.reindex(ks.index.union(ix)).ffill().reindex(ix)
    kp, kg = R.perf(ks), [R.perf(ks[(ix >= x) & (ix < y)]) for x, y in R.SEG.values()]
    ser = lambda u: pd.Series(MEMO[(u, 'main')]['eq'], index=ix[-len(MEMO[(u, 'main')]['eq']):])
    mon = lambda u: ser(u).resample('ME').last().pct_change().dropna()
    lv = ser('livermore').pct_change().fillna(0); L = MEMO[('livermore', 'main')]['all']
    ref = dict(코스피=kp, 코스피_구간=kg, 리버모어=L, 섞기_현금=mix(None, lv), 섞기_코스피=mix(ks, lv))
    P = lambda a: dict(cagr=a[0], mdd=a[1], calmar=a[2])
    ok = [u for u, o in D.items() if u != 'livermore' and o['n'] >= 30 and o['a'][0] is not None and all(g[0] is not None and g[1] is not None for g in o['g'])
          and beats(P(o['a']), [P(g) for g in o['g']], kp, kg)]
    ok.sort(key=lambda u: (-W.cal(D[u]['a']), u))
    print('잰 칸', len(D), '· ①(0.3%)② 통과', len(ok), flush=True)
    pick, seen = [], 0
    for i in range(0, len(ok), 40):                          # Calmar 순으로 보며 비슷한 것은 버린다
        b = ok[i:i + 40]; need([(u, 'main') for u in b])
        for u in b:
            seen += 1; m = mon(u)
            if any(m.corr(mon(q)) >= 0.8 for q in pick):
                continue
            need([(u, 'cost')])
            if cal(MEMO[(u, 'cost')]['all']) > kp['calmar']:       # ① 의 0.5% 부분 — 비용은 코스피에 물리지 않는다
                pick.append(u)
            if len(pick) == most:
                break
        print('본 칸', seen, '후보', len(pick), flush=True)
        if len(pick) == most:
            break
    tried = [0]

    def judge(us):
        nb = {u: neighbours(u) for u in us}; tried[0] += len({n for v in nb.values() for n in v} - set(D))
        need([(u, k) for u in us for k in ['main', 'cost'] + [f's{i}' for i in R.SEEDS]] + [(n, 'main') for v in nb.values() for n in v])
        out = []
        for u in us:
            a, c = MEMO[(u, 'main')], MEMO[(u, 'cost')]; w = sum(cal(MEMO[(u, f's{i}')]['all']) > kp['calmar'] for i in R.SEEDS)
            t = dict(전체=cal(a['all']) > kp['calmar'] and cal(c['all']) > kp['calmar'], 구간=beats(dict(a['all'], calmar=9), a['g'], kp, kg),
                     이웃=all(cal(MEMO[(n, 'main')]['all']) > kp['calmar'] for n in nb[u]), 흔들기=w >= 14)
            mx = mix(ser(u), lv); m = mon(u).to_numpy()
            out.append(dict(uid=u, 매도=D[u]['n'] if u in D else None, 전체=a['all'], 비용05=c['all'], 구간=a['g'], 이웃=[[n, MEMO[(n, 'main')]['all']] for n in nb[u]],
                            흔들기=int(w), 흔들기값=sorted(cal(MEMO[(u, f's{i}')]['all']) for i in R.SEEDS), 시험=t, 통과=all(t.values()), 섞기=mx, 월수익=[round(float(z), 5) for z in m],
                            실전후보=bool(all(t.values()) and (cal(a['all']) > cal(L) or cal(mx) > max(cal(ref['섞기_현금']), cal(ref['섞기_코스피']))))))
        return out
    first = judge(pick); print('판정', len(first), '통과', sum(o['통과'] for o in first), flush=True)
    S, (_, QS) = X._mod('sweep').SENS, X._uq(); four = []
    for o in first:
        if o['통과']:
            four += [f"p3|4a|KR|{o['uid'].split('|', 3)[3]}~{k}={v}" for k in X.AX_ORDER if k in QS.AXES for v in S.get(k, [])]
    second = []
    if four:
        need([(u, 'main') for u in four]); good = [u for u in four if beats(MEMO[(u, 'main')]['all'], MEMO[(u, 'main')]['g'], kp, kg)]
        second = judge(good); print('4단계', len(four), '① ② 통과', len(good), '넷 통과', sum(o['통과'] for o in second), flush=True)
    OV = X._mod('overfit'); n = 63295 + len(D) - 1 + tried[0] + len(four)
    sh = pd.to_numeric(pd.DataFrame(K.rows('tried.KR.jsonl'))['Sharpe'], errors='coerce').dropna().to_numpy() / np.sqrt(12)   # 연율 → 월
    for o in first + second:
        o['DSR'] = X._dsr_true(OV, np.asarray(o.pop('월수익'), float), sh, n)
    json.dump(dict(made='2026-12-25', prereg="rules_2027_prereg.md '상위 10% 방식 등록'", 잰칸=len(D), 통과12=len(ok), 본칸=seen, 시도수=n, 기준=ref, 후보=first, 사단계=second),
              open('results/rules_2027_judge.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    print('끝', flush=True)


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30)
