"""대표 규칙 12가지 전체 측정에서 후보 고르기. 기준은 결과를 보기 전에 고정했다(2026-12-27, docs/research/2026-12-27_후보선정_사전등록.md).
main 체크아웃에서: python pick.py KR rules_KR_full12.jsonl.gz out폴더"""
import sys, gzip, json; sys.path[:0] = ['.', 'research']
import numpy as np, pandas as pd, exhaustive_years as Y, exhaustive_search as E
m, p, out = sys.argv[1:4]; END = pd.Timestamp('2026-12-07'); U, RR, Y0, EX, V = [], [], [], [], {c: [] for c in Y.COLS}; B = None; err = 0
for l in gzip.open(p, 'rt'):
    r = json.loads(l)
    if 'err' in r: err += 1; continue
    if B is None and 'b' in r: B = r['b']; YS = sorted(map(int, B))
    U.append(r['u'].split('|')[-1]); RR.append(r['r']); Y0.append(r['y0']); EX.append(r['ex'])
    z = np.array([r['y'].get(str(a), (0,) * 5) for a in YS], np.int32)
    for k, c in enumerate(Y.COLS): V[c].append(z[:, k])
A = {c: np.array(v) for c, v in V.items()}; BA = {c: np.array([[B[str(a)][k] for a in YS]]) for k, c in enumerate(Y.COLS[:4])}; BA['n'] = np.zeros((1, len(YS)))
D = pd.DataFrame(dict(u=U, r=RR, y0=Y0, ex=EX)); print(m, '행', len(D), '오류', err, '중복', int(D.duplicated(['u', 'r']).sum()), '조합', D.u.nunique(), '규칙', D.r.nunique())
D['mid'] = np.where(D.y0 <= 2012, {'KR': 2015, 'US': 2018}[m], 2021)
def per(a, b, pre):
    for s, e in sorted(set(zip(a, b))):
        i = np.flatnonzero((a == s) & (b == e)); d0 = pd.Timestamp('2004-08-16') if (m, s) == ('KR', 2004) else pd.Timestamp(f'{s-1}-12-31'); days = (min(END, pd.Timestamp(f'{e}-12-31')) - d0).days
        c, d, n = Y.period({k: v[i] for k, v in A.items()}, YS, s, e, days); bc, bd, _ = Y.period(BA, YS, s, e, days)
        for k, v in zip(('c', 'd', 'n', 'bc', 'bd'), (c, d, n, bc[0], bd[0])): D.loc[i, pre + k] = v
y0 = D.y0.to_numpy(); mid = D.mid.to_numpy(); last = np.full(len(D), 2026); per(y0, last, 'a_'); per(y0, mid, 'f_'); per(mid + 1, last, 'b_')
for k in 'afb': D[k + 'x'] = D[k + '_c'] - D[k + '_bc']
# 이웃 = 같은 규칙에서 조건 하나를 한 칸 옮긴 것(앞 기간 성적만 본다)
key = lambda f: '+'.join(sorted(f)); D['k'] = [key(u.split('+')) for u in D.u]; nb = {}
for k in D.k.unique():
    f = k.split('+'); L = []
    for i, x in enumerate(f):
        h, _, b = x.rpartition(':')
        for q in (-1, 1):
            if 0 <= int(b) + q < len(E.bins_of(h, 'p3')): L.append(key(f[:i] + [f'{h}:{int(b)+q}'] + f[i+1:]))
    nb[k] = L
fx = D.set_index(['r', 'k']).fx.where(D.set_index(['r', 'k']).f_n >= 15); T = {r: g.droplevel(0).to_dict() for r, g in fx.groupby(level=0)}
q = [[v for v in (T[r].get(z, np.nan) for z in nb[k]) if v == v] for r, k in zip(D.r, D.k)]
D['nn'] = [len(v) for v in q]; D['nm'] = [np.median(v) if v else np.nan for v in q]; D['nw'] = [np.mean(np.array(v) > 0) if v else np.nan for v in q]
ok = (D.f_n >= 30) & (D.b_n >= 0); D['ff'] = ok & (D.fx > 0) & (D.f_d >= -25) & (D.f_d > D.f_bd) & (D.nn >= 2) & (D.nw >= .5) & (D.nm > 0)
D['rk'] = np.where(D.ff, np.minimum(D.fx, D.nm), np.nan); D['good'] = (D.bx > 0) & (D.b_d >= -25)
D.drop(columns='k').to_parquet(f'{out}/pick_{m}.parquet')
val = D[(D.f_n >= 30)]; print('기준선: 앞 30건 이상', len(val), '뒤 지수 이김 %.2f%%' % ((val.bx > 0).mean() * 100), '뒤 이김+낙폭25 %.2f%%' % (val.good.mean() * 100))
w = val[val.fx > 0]; print('앞에서 이긴 것', len(w), '→ 뒤 이김 %.1f%%' % ((w.bx > 0).mean() * 100)); F = D[D.ff].sort_values('rk', ascending=False)
print('앞 기간 기준 통과', len(F), '→ 뒤 이김 %.1f%% · 뒤 이김+낙폭25 %.1f%%' % ((F.bx > 0).mean() * 100, F.good.mean() * 100) if len(F) else '없음')
C = F.drop_duplicates('u').head(20); print('앞 기간 상위 20개(조합마다 규칙 하나)'); cols = ['u', 'r', 'y0', 'f_c', 'f_bc', 'f_d', 'f_n', 'nm', 'nn', 'b_c', 'b_bc', 'b_d', 'b_n', 'good', 'a_c', 'a_bc', 'a_d']
print(C[cols].round(1).to_string(index=False)); print('20개 중 뒤에서도 버틴 것', int(C.good.sum()))
g = val.groupby('r').agg(칸=('ax', 'size'), 이김=('ax', lambda x: (x > 0).mean() * 100), 뒤이김=('bx', lambda x: (x > 0).mean() * 100), 중앙=('a_c', 'median'), 낙폭=('a_d', 'median'), 비중=('ex', 'mean')); print(g.round(2).to_string())
z = val.assign(w=val.ax > 0).groupby('u').w.agg(['sum', 'size']); print('조합별 지수를 이긴 규칙 수(12개 중)', z['sum'].value_counts().sort_index().to_dict())
