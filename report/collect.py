"""결과 파일 → report/numbers.json. python report/collect.py [장부폴더]
 ① 장부(results/lab_real, 있을 때만): 있으면 다시 세어 data/ledger.json 에 남긴다. 없으면 마지막으로 센 값을 쓴다.
 ② report/data/*.json: 연구 시험이 남긴 요약. 파일 이름이 이름표의 앞부분이 된다(rules_KR_0.json 의 wf → rules_KR_0.wf…).
"""
import sys, os, json, glob
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); P = lambda *a: os.path.join(H, *a)


def ledger(folder):
    import pandas as pd, numpy as np
    J = {}
    for m in ('KR', 'US'):
        fs = [f for f in sorted(glob.glob(os.path.join(folder, m + '*.parquet'))) if 'pure' not in f]
        if not fs:
            return None
        d = pd.concat([pd.read_parquet(f, columns=['uid', 'CAGR', 'MDD', '매도', 'BM_CAGR', 'BM_MDD']) for f in fs]).drop_duplicates('uid'); k = d['매도'] >= 30; e = d[k]; b = (e.CAGR > e.BM_CAGR) & (e.MDD > e.BM_MDD); alt = d.uid.str.contains('~') & d.uid.str.contains(r'max_pos|trail|rebal|max_w'); me = json.load(open(os.path.join(folder, m + '.json')))
        nf = e.uid.str.split('|').str[3].str.split('~').str[0].str.count(r'\+') + 1
        J[m] = dict(stored=len(d), n=len(e), thin=len(d) - len(e), beat=int(b.sum()), beatp=b.mean() * 100, med=e.CAGR.median(), medbm=e.BM_CAGR.median(), default=(1 - alt.mean()) * 100, altcond=d.uid[alt].str.split('|').str[3].str.split('~').str[0].nunique(), hi=int(((e.CAGR >= 20) & (e.MDD >= -25)).sum()), hicond=e.uid[(e.CAGR >= 20) & (e.MDD >= -25)].str.split('|').str[3].str.split('~').str[0].nunique(), bm=me['BM_CAGR'], bmd=me['BM_MDD'], end=me['end'], start=me['start'], **{f'f{i}': int((nf == i).sum()) for i in range(1, 7)})
    return J


def flat(x, p=''):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from flat(v, f'{p}.{k}' if p else str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from flat(v, f'{p}.{i}')
    elif x is not None:
        yield p, x


def holdmap(path):
    """보유 기간별 수익률 지도(data/research/hold_map.json) → 지수·전 종목의 평균과 중앙값, 지수를 이긴 구간 수."""
    d = json.load(open(path, encoding='utf-8')); J = {'asof': d['asof']}
    for m in ('KR', 'US'):
        x = d[m]; R = [r for b in x['f'].values() for r in b.values()]
        for t, i in (('m3', 4), ('y1', 6), ('y2', 7)):
            ok = lambda a, b: [r for r in R if r[a][i] is not None and r[b][i] is not None]
            A, M = ok(0, 1), ok(6, 7)
            J[f'{m}.{t}'] = dict(idx=x['idx'][i], idxm=x['idx_med'][0][i], all=x['avg'][i], allm=x['med'][0][i], mdd=x['mdd'][i], imdd=x['idx_mdd'][i], n=len(A), win=sum(r[0][i] > r[1][i] for r in A), winm=sum(r[6][i] > r[7][i] for r in M))
        for k, f, b in (('pbr', 'pbr', '1'), ('vol', 'vol:26', '0')):
            if b in x['f'].get(f, {}):
                r = x['f'][f][b]; J[f'{m}.{k}'] = dict(avg=r[0][6], med=r[6][6], mdd=r[3][6])
    return J


def main():
    f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'results', 'lab_real'); L = ledger(f) if os.path.isdir(f) else None
    if L:
        json.dump(L, open(P('data', 'ledger.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    N = {}
    for g in sorted(glob.glob(P('data', '*.json'))):
        nm = os.path.basename(g)[:-5]
        for k, v in flat(json.load(open(g, encoding='utf-8'))):
            N[f'{nm}.{k}'] = dict(v=round(v, 4) if isinstance(v, float) else v, src=f'report/data/{nm}.json')
    hp = os.path.join(ROOT, 'data', 'research', 'hold_map.json')
    for k, v in flat(holdmap(hp)):
        N[f'hold.{k}'] = dict(v=v, src='data/research/hold_map.json')
    N['asof'] = dict(v=N['base.asof']['v'], src='report/data/base.json')
    json.dump(N, open(P('numbers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True); print('숫자', len(N), '장부 다시 셈' if L else '장부 없음 — 지난 값')


if __name__ == '__main__':
    main()
