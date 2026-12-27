import sys;sys.path[:0]=['.','research']
import pandas as pd,numpy as np
m=sys.argv[1];D=pd.read_pickle(f'/tmp/claude-0/s/669558434916/scratchpad/grid/rules_{m}_s1.pkl')
print('=====',m)
if m=='KR':
    import lab_real as L
    d=L.read('KR');d['k']=d.uid.str.split('|').str[-1];d=d[d.uid.str.split('|').str[1].isin(['1b','2a'])].set_index('k');c=D[D.r=='trail=20,out=RS70,idx=5,buy=나눠,n=10,reb=1,cap=0.3'].set_index('u');j=c.join(d[['CAGR','MDD','매도']],how='inner');print('저장값 대조',len(j),'CAGR 최대차',(j.c-j.CAGR).abs().max(),'MDD',(j.d-j.MDD).abs().max(),'매도',(j.n-j['매도']).abs().max())
D['al']=D.c-D.ex*D.bc   # 같은 주식 비중만큼 지수를 든 것과의 차이(대략)
AX=['trail','out','idx','buy','n_','reb','cap'];base=dict(trail='20',out='RS70',idx='5',buy='나눠',n_='10',reb='1',cap='0.3')
rng=np.random.default_rng(1);us=D.u.unique();cut=rng.integers(0,200,(2000,200))
for col in('c','al','h1c','h2c','d','w'):
    print('--',col)
    for a in AX:
        P=D.assign(x=D[col].astype(float)).pivot_table(index=['u']+[b for b in AX if b!=a],columns=a,values='x')
        for v in P.columns:
            if v==base[a]:continue
            q=(P[v]-P[base[a]]).groupby('u').mean().reindex(us).to_numpy();b=np.nanmean(q[cut],axis=1);print(f'  {a} {base[a]}→{v}: {np.nanmean(q):+.2f} [{np.percentile(b,2.5):+.2f},{np.percentile(b,97.5):+.2f}]',end='')
        print()
g=D.groupby('u').ex.max();print('조합별 최대 주식비중 분위',g.quantile([.1,.25,.5,.75]).round(2).to_dict())
f=D[(D.out=='없음')&(D.trail=='30')&(D.idx=='0')];print('손절30·매도조건없음·5주선없음:',len(f),'CAGR중앙',round(f.c.median(),2),'비중',round(f.ex.mean(),2),'al중앙',round(f.al.median(),2),'이김',round(f.w.mean()*100,1),'앞뒤',round(f.w12.mean()*100,1),'지수',f.bc.iloc[0].round(2),f.bd.iloc[0].round(1))
