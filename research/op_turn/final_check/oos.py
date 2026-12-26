import pandas as pd,numpy as np,json
for m in ('KR','US'):
    d=pd.read_parquet(f'/home/user/sd-main/results/lab_real/{m}.parquet').set_index('uid');ys=[int(c[1:]) for c in d.columns if c[0]=='r' and c[1:].isdigit()]
    J=json.load(open(f'/home/user/sd-main/results/lab_real/{m}.json'));bn=J['bench']
    if m=='KR':print(str(J['bench'])[:400])
    v=d[(d['매도']>=100)&d.CAGR.notna()];R=(1+v[[f'r{y}' for y in ys]].astype(float)/1e4).fillna(1.);R.columns=ys;DD=v[[f'dd{y}' for y in ys]].astype(float)/100;DD.columns=ys
    fr=lambda y:(.94 if y==2026 else .38 if m=='KR' and y==2004 else .84 if m=='US' and y==2014 else 1)
    cg=lambda X,Y:(X[Y].prod(axis=1)**(1/sum(map(fr,Y)))-1)*100
    try: b=pd.DataFrame({y:[1+bn[str(y)][0]/1e4 if isinstance(bn[str(y)],list) else 1+(bn[str(y)]['r'] if isinstance(bn[str(y)],dict) else bn[str(y)])/100] for y in ys})
    except Exception as e: print(repr(e),list(bn)[:5]);continue
    fam=pd.Series([u.split('|')[3].split('~')[0] for u in v.index],v.index);lead={'KR':'rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10,max_w=0.15,rebalance=1,trail=20','US':'max_pos=5,max_w=0.25,rebalance=1,trail=17'}[m];L=[u for u in v.index if lead in u]
    for cut in ((2012,2014,2016,2018,2020,2022) if m=='KR' else (2018,2020,2022)):
        A=[y for y in ys if y<cut];B=[y for y in ys if y>=cut];a,bb=cg(R,A),cg(R,B);cal=a/DD[A].min(axis=1).abs().clip(lower=5);o=[]
        for k in (a,cal):
            t=k.sort_values(ascending=False);t=t[~fam.loc[t.index].duplicated()].index[:30];o.append(f'이전 {a[t].median():.1f} 이후 {bb[t].median():.1f} 지수초과 {(bb[t]>cg(b,B)[0]).mean():.0%}')
        print(m,cut,'지수 이전/이후 %.1f/%.1f'%(cg(b,A)[0],cg(b,B)[0]),'| 수익순',o[0],'| 수익/낙폭순',o[1],'| 후보(대표) 이전 %.1f(상위 %.2f%%) 이후 %.1f'%(a[L[0]],(a>a[L[0]]).mean()*100,bb[L[0]]) if L else '')
