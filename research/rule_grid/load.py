"""규칙 528가지 결과 분석. 축마다 '다른 축은 똑같이 두고' 값만 바꿨을 때 팩터 조합 전체가 어떻게 달라지나. python ana.py KR 파일.gz"""
import sys,gzip,json,pickle;sys.path[:0]=['.','research']
import numpy as np,pandas as pd,exhaustive_years as Y
m,p=sys.argv[1:3];op=gzip.open if p.endswith('gz') else open;R=[];B=None;er={}
for l in op(p,'rt'):
    r=json.loads(l)
    if 'err' in r:er[r['err']]=er.get(r['err'],0)+1;continue
    if 'b' in r:B=r['b']
    R.append(r)
print(m,'행',len(R),'오류',er);YS=sorted(int(a) for a in B);n=len(R)
A={c:np.zeros((n,len(YS))) for c in Y.COLS}
for i,r in enumerate(R):
    for a,v in r['y'].items():
        j=YS.index(int(a))
        for k,c in enumerate(Y.COLS):A[c][i,j]=v[k]
BA={c:np.array([[B[str(a)][k] for a in YS]]) for k,c in enumerate(Y.COLS[:4])};BA['n']=np.zeros((1,len(YS)))
D=pd.DataFrame(dict(u=[r['u'].split('|')[-1] for r in R],y0=[r['y0'] for r in R],ex=[r['ex'] for r in R]))
X=pd.DataFrame([dict(x.split('=') for x in r['r'].split(',')) for r in R]).rename(columns={'n':'n_'});D=pd.concat([D,X],axis=1);D['r']=[r['r'] for r in R]
print('중복',int(D.duplicated(['u','r']).sum()),'조합',D.u.nunique(),'규칙',D.r.nunique())
def per(a,b,pre):
    for k in('c','d','n','bc','bd'):D[pre+k]=np.nan
    st=np.maximum(D.y0,a)
    for s in np.unique(st):
        if s>b:continue
        i=np.flatnonzero(st==s);a0=pd.Timestamp('2004-08-16') if (m,s)==('KR',2004) else pd.Timestamp(f'{s-1}-12-31');days=((pd.Timestamp(f'{b}-12-31') if b<2026 else pd.Timestamp('2026-12-07'))-a0).days
        c,d,q=Y.period({k:v[i] for k,v in A.items()},YS,int(s),b,days);e,f,_=Y.period(BA,YS,int(s),b,days)
        for k,v in zip(('c','d','n','bc','bd'),(c,d,q,np.full(len(i),e[0]),np.full(len(i),f[0]))):D.loc[i,pre+k]=v
mid={'KR':2015,'US':2018}[m]
per(YS[0],2026,'');per(YS[0],mid,'h1');per(mid+1,2026,'h2')
D['w']=D.c>D.bc;D['w1']=D.h1c>D.h1bc;D['w2']=D.h2c>D.h2bc;D['w12']=D.w1&D.w2;D['g']=D.w&(D.d>D.bd)
D.to_pickle(p.split('.jsonl')[0]+'.pkl');full=D.u.map(D.u.value_counts())==528


G=D.groupby("r").agg(중앙=("c","median"),평균=("c","mean"),낙폭=("d","median"),비중=("ex","mean"),이김=("w","mean"),앞뒤=("w12","mean"));print(G.round(3).to_string())
