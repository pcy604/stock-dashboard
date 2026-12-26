# -*- coding: utf-8 -*-
"""자료가 있는 해부터, 같은 기간의 지수와 견준다(2026-12-26). 전에는 자료가 없어 한 주도 못 산 해를 현금으로 치고 그 해 지수 상승분까지 진 것으로 셌다.
기준 = 그 팩터 값이 있는 종목이 10%(그해 평균)를 넘고 그 뒤로 줄곧 넘은 첫 해(결과가 아니라 자료로 정한다). 미국은 순위에 쓰는 상대강도가 2015년부터다."""
import pandas as pd,numpy as np,json,sys
sys.path[:0]=['.','research']
import exhaustive_years as Y
ST={'KR':{'roe':2016,'debt':2016,'pbr:0':2016,'ni_yoy':2009,'per':2005,'psr':2005,'opm':2005},'US':{'pbr:0':2018,'per:0':2018}}
B={'KR':2004,'US':2015}
def y0(m,u):
    b=u.split('|')[-1].split('~')[0];r=B[m]
    if b=='base':return r
    for x in b.split('+'):
        f=x.split(':pct')[0] if ':pct' in x else x.rpartition(':')[0];r=max(r,ST[m].get(f,0),ST[m].get(x,0))
    return r
def fair(m,d,J):
    ys=J['years'];d=d.reset_index(drop=True);d['y0']=[y0(m,u) for u in d.uid];A={c:d[[f'{c}{y}' for y in ys]].to_numpy() for c in Y.COLS}
    bb={k:np.array([[J['bench'][str(y)][j] for y in ys]]) for j,k in enumerate(('r','hi','lo','dd'))};bb['n']=np.zeros((1,len(ys)),int)
    d['fC']=np.nan;d['fD']=np.nan;d['bC']=np.nan;d['bD']=np.nan
    for a in sorted(d.y0.unique()):
        i=np.flatnonzero(d.y0==a);sp=Y.span_days(J,a,ys[-1]);c,x,_=Y.period({k:v[i] for k,v in A.items()},ys,a,ys[-1],sp);bc,bx,_=Y.period(bb,ys,a,ys[-1],sp)
        d.loc[i,'fC']=c;d.loc[i,'fD']=x;d.loc[i,'bC']=bc[0];d.loc[i,'bD']=bx[0]
    return d
if __name__=='__main__':
    for m in('KR','US'):
        J=json.load(open(f'results/lab_real/{m}.json'));d=pd.read_parquet(f'results/lab_real/{m}.parquet');d['tag']=d.uid.str.split('|').str[1];d=fair(m,d,J);v=d[d['매도'].fillna(0)>=30]
        print(m,'시작연도별 지수',v.groupby('y0')[['bC','bD']].first().round(1).to_dict('index'))
        o=v.CAGR>J['BM_CAGR'];f=v.fC>v.bC
        print('  지수보다 수익 높음: 전',int(o.sum()),f'{o.mean():.1%}','→ 고친 뒤',int(f.sum()),f'{f.mean():.1%}','| 수익·낙폭 둘 다',int((o&(v.MDD>J['BM_MDD'])).sum()),'→',int((f&(v.fD>v.bD)).sum()))
        for t in('1b','2a','2b'):
            q=v[v.tag==t];print('  ',t,'전',int((q.CAGR>J['BM_CAGR']).sum()),'→',int((q.fC>q.bC).sum()),'/',len(q))
        b=d[d.tag=='0'].iloc[-1];print('  기준규칙',b.CAGR,'→',round(b.fC,2),'지수',round(b.bC,2))
