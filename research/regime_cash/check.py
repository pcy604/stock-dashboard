# 합격 신호 · 묶음 신호 · 하락장별 손실, 그리고 judge.py 와 다른 방법(pandas)의 검산. python check.py 폴더
import sys,numpy as np,pandas as pd;d=sys.argv[1]
cols=['signal','level','base_c','base_d','c','d','fix_c','fix_d','both','p','nb','ok']
for m in('KR','US'):
    Z=pd.read_parquet(f'{d}/Z_{m}.parquet');b=np.load(f'{d}/B_{m}.npz');wk=Z.index;c=.005 if m=='KR' else .003
    for k in 'ABC':
        J=pd.read_parquet(f'{d}/J_{m}_{k}.parquet');print('##',m,k);print(J[J.ok|J.signal.str.startswith('묶음')|J.signal.isin(['ma5w|5','ma20w|20','ma200|200'])&(J.level==50)][cols].round(2).to_string(index=False))
    A=pd.concat([pd.read_parquet(f'{d}/A_{m}_{a}.parquet') for a in range(4)],axis=1).reindex(wk);V=pd.concat([pd.read_parquet(f'{d}/Ai_{m}_{a}.parquet') for a in range(4)],axis=1).reindex(wk)[A.columns]
    r=A.pct_change(fill_method=None);J=pd.read_parquet(f'{d}/J_{m}_A.parquet').set_index(['signal','level'])
    for s,l in(('ma200|200',50),('nfci|0',0)):          # 검산
        e=1-Z[s].fillna(0)*(1-l/100);o=[]
        for u in r:
            x=r[u];i=x[x.fillna(0)!=0].index[0];x=x[i:].fillna(0);q=e[i:];y=q*x-q.diff().abs().fillna(abs(q.iloc[0]-1))*(V[u].shift(1)[i:].fillna(0)/100)*c;v=(1+y).cumprod();o.append((v.iloc[-1]**(52/len(v))-1,(v/v.cummax().clip(lower=1)-1).min()))
        print('검산',m,s,l,np.round(np.median(o,axis=0)*100,3),J.loc[(s,l),['c','d']].round(3).tolist())
    ix=pd.Series(np.cumprod(1+b['b']),wk);dd=ix/ix.cummax()-1;ep=[];i=0
    while i<len(dd):
        if dd.iloc[i]<0:
            j=i
            while j<len(dd) and dd.iloc[j]<0:j+=1
            if dd.iloc[i:j].min()<=-.2:t=int(dd.iloc[i:j].values.argmin())+i;ep.append((i,t))
            i=j
        else:i+=1
    top=['묶음_전체|평균','묶음_지수|평균','묶음_매크로|평균','season|v2','nfci|0','distday|5','ma200|200','breadth|40w/40%','ma5w|5'];T_={}
    for i,t in ep:
        n=f'{wk[i].date()}~{wk[t].date()}';R=r.iloc[i:t+1].dropna(axis=1,how='any').loc[:,lambda z:(z!=0).any()]
        T_[n]={'지수':((1+b['b'][i:t+1]).prod()-1)*100,'우수 전략 그대로':((1+R).prod()-1).median()*100,**{s+' 50%':((1+R.mul(1-.5*Z[s].fillna(0).iloc[i:t+1],axis=0)).prod()-1).median()*100 for s in top}}
    print(pd.DataFrame(T_).round(1).to_string())
