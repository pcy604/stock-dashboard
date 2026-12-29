# 대상 A: 연구실의 지수보다 우수한 전략을 각자의 규칙으로 다시 돌려 주간 자산곡선을 남긴다. main 체크아웃에서 python curves_a.py KR|US 조각 전체조각 개수 초 출력폴더
import sys,os,time,json;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,warnings,logging;warnings.filterwarnings('ignore');logging.disable(50)
m,a,n,N,LIM,out=sys.argv[1],*map(int,sys.argv[2:6]),sys.argv[6]
import ui_exhaustive as U,ui_steps as X
D=U._shared();v=U._valid(D['tried'],30);v=v[v.market==m];x,y=U._bm(v,D,m);w=v[(v.CAGR>x)&(v.MDD>y)].drop_duplicates(['CAGR','MDD','매도']).sort_values('uid').sample(frac=1,random_state=1);tot=len(w);w=w.head(N).iloc[a::n]
EX=U._ex_mod();E={};I={};bad=0;T=time.time();M=[]
for u,c,d in zip(w.uid,w.CAGR,w.MDD):
    if time.time()-T>LIM:break
    try:_,eq,bm,H=X.trades(EX,u,m)
    except Exception as e:bad+=1;print(type(e).__name__,str(e)[:90]);continue
    E[u]=eq;g=H.groupby('주')['비중'].sum() if len(H) else pd.Series(dtype=float);I[u]=g.reindex(eq.index).fillna(0);M.append((u,c,d))
pd.DataFrame(E).to_parquet(f'{out}/A_{m}_{a}.parquet');pd.DataFrame(I).to_parquet(f'{out}/Ai_{m}_{a}.parquet');pd.DataFrame(M,columns=['uid','CAGR','MDD']).to_parquet(f'{out}/Am_{m}_{a}.parquet');print(m,a,'우수 전체(겹침 제외)',tot,'돌린 것',len(E),'실패',bad,'초',round(time.time()-T))
