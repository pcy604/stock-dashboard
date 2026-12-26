import pandas as pd,numpy as np,json
o={}
for m in ('KR','US'):
    d=pd.read_parquet(f'/home/user/sd-main/results/lab_real/{m}.parquet').set_index('uid');ys=[int(c[1:]) for c in d.columns if c[0]=='r' and c[1:].isdigit()]
    R=(1+d[[f'r{y}' for y in ys]].astype('float64')/1e4);R.columns=ys;v=d[(d['매도']>=100)&d.CAGR.notna()].copy();R=R.loc[v.index].fillna(1.)
    yr=lambda Y:sum((.94 if y==2026 else (.38 if (m=='KR' and y==2004) else (.84 if (m=='US' and y==2014) else 1))) for y in Y)
    cg=lambda Y:(R[Y].prod(axis=1)**(1/yr(Y))-1)*100
    for n in (3,5,10):v[f'c{n}']=cg([y for y in ys if y>2026-n])
    v['cal']=v.CAGR/v.MDD.abs().clip(lower=8);v['fam']=[u.split('|')[3].split('~')[0] for u in v.index];P={}
    for k in ('CAGR','cal','c10','c5','c3'):
        for u in v.sort_values(k,ascending=False).drop_duplicates('fam').head(8).index:P.setdefault(u,[]).append(k)
    o[m]=P;print(m,'후보',len(P))
    ix=json.load(open(f'/home/user/sd-main/results/lab_real/{m}.json'));print({k:(x if not isinstance(x,(list,dict)) else type(x).__name__) for k,x in ix.items()}) if m=='KR' else 0
    # 과거로 고르고 이후를 본다
    for cut in (2014,2017,2020) if m=='KR' else (2018,2020,2022):
        A=[y for y in ys if y<cut];B=[y for y in ys if y>=cut];a,b=cg(A),cg(B);f=v.fam
        t=a.sort_values(ascending=False);t=t[~f.loc[t.index].duplicated()].index[:30]
        print(m,f'{cut} 이전 수익 상위30(조합당 1개): 이전 중앙 {a[t].median():.1f} → 이후 중앙 {b[t].median():.1f} · 전체 중앙 {b.median():.1f} · 순위상관 {a.corr(b,method="spearman"):.2f} · 이후 상위10% 문턱 {b.quantile(.9):.1f} 안에 든 비율 {(b[t]>=b.quantile(.9)).mean():.0%}')
json.dump(o,open('cand.json','w'),ensure_ascii=False)
