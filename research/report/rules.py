import pandas as pd,numpy as np,json
S='/tmp/claude-0/s/669558434916/scratchpad/grid';O={}
AX=['trail','out','idx','buy','n_','reb','cap'];base=dict(trail='20',out='RS70',idx='5',buy='나눠',n_='10',reb='1',cap='0.3')
rng=np.random.default_rng(1);cut=rng.integers(0,200,(2000,200))
for m in('KR','US'):
    D=pd.read_pickle(f'{S}/rules_{m}_s1.pkl');us=D.u.unique();e={}
    for a in AX:
        P={c:D.pivot_table(index=['u']+[b for b in AX if b!=a],columns=a,values=c) for c in('c','d')}
        for v in P['c'].columns:
            if v==base[a]:continue
            r=[]
            for c in('c','d'):
                q=(P[c][v]-P[c][base[a]]).groupby('u').mean().reindex(us).to_numpy();b=np.nanmean(q[cut],axis=1);r+=[round(float(np.nanmean(q)),2),round(float(np.percentile(b,2.5)),2),round(float(np.percentile(b,97.5)),2)]
            e[f'{a}={v}']=r
    A=pd.concat([D,pd.read_pickle(f'{S}/rules_{m}_s2.pkl')],ignore_index=True);g=A.groupby('r').agg(w=('w','mean'),w12=('w12','mean'),c=('c','median'),d=('d','median'),ex=('ex','mean'));now=g.loc['trail=20,out=RS70,idx=5,buy=나눠,n=10,reb=1,cap=0.3']
    h=A[A.hold.notna()].groupby('hold').agg(c=('c','mean'),n=('n','median'),ex=('ex','mean'));v=(D.h1n>=15)&(D.h2n>=15);q=D[v]
    O[m]=dict(eff=e,wins=(g.w*200).round().astype(int).tolist(),now=now.round(4).to_dict(),best=int(round(g.w.max()*200)),over=int((g.w>now.w).sum()),nr=len(g),hold=h.round(2).to_dict('index'),pers=[round(q.w2[q.w1].mean()*100,1),round(q.w2[~q.w1].mean()*100,1)],allw=round(A.w.mean()*100,2),bm=[round(float(D.bc[D.y0==D.y0.min()].iloc[0]),1),round(float(D.bd[D.y0==D.y0.min()].iloc[0]),1)],ex={str(k):round(float(x.w.mean()*100),1) for k,x in A.groupby(pd.cut(A.ex,[0,.25,.5,.75,1.01]))},cells=len(A))
json.dump(O,open('/tmp/claude-0/s/669558434916/scratchpad/rep/rules.json','w'),ensure_ascii=False);
for m in O:print(m,{k:v for k,v in O[m].items() if k!='wins'},np.bincount(np.clip(np.array(O[m]['wins'])//5,0,12)))
