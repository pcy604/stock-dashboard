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
print('528개 다 있는 조합',D.u[full].nunique());AX=['trail','out','idx','buy','n_','reb','cap'];D=D.rename(columns={})

T=[]
for a in AX:
    o=[b for b in AX if b!=a]
    for v,g in D.groupby(a):T.append((a,v,len(g),g.c.median(),g.c.quantile(.9),g.d.median(),g.ex.mean(),g.n.median(),g.w.mean()*100,g.g.mean()*100,g.w1.mean()*100,g.w2.mean()*100,g.w12.mean()*100))
print(pd.DataFrame(T,columns=['축','값','칸','중앙','상위10','낙폭','주식비중','매도','이김%','낙폭도%','앞%','뒤%','앞뒤%']).round(2).to_string(index=False))
# 짝지은 비교: 다른 축이 모두 같을 때 기준값 → 다른 값의 CAGR 차이(중앙) · 나아진 비율
print('짝 비교');base=dict(trail='20',out='RS70',idx='5',buy='나눠',n_='10',reb='1',cap='0.3')
for a in AX:
    P=D.pivot_table(index=['u']+[b for b in AX if b!=a],columns=a,values='c')
    print(a,{v:(round((P[v]-P[base[a]]).median(),2),round((P[v]>P[base[a]]).mean()*100)) for v in P.columns if v!=base[a]})
G=D.groupby('r').agg(중앙=('c','median'),낙폭=('d','median'),비중=('ex','mean'),이김=('w','mean'),낙폭도=('g','mean'),앞=('w1','mean'),뒤=('w2','mean'),앞뒤=('w12','mean'));print('규칙 순위 상관 앞↔뒤(중앙 초과)',round(D.assign(e1=D.h1c-D.h1bc,e2=D.h2c-D.h2bc).groupby('r')[['e1','e2']].median().corr('spearman').iloc[0,1],3))
print(G.sort_values('이김',ascending=False).head(12).round(3).to_string());print('지금 규칙',G.loc['trail=20,out=RS70,idx=5,buy=나눠,n=10,reb=1,cap=0.3'].round(3).to_dict() if 'trail=20,out=RS70,idx=5,buy=나눠,n=10,reb=1,cap=0.3' in G.index else '-')
U=D.groupby('u').agg(이긴규칙=('w','mean'),앞뒤=('w12','mean'),중앙=('c','median'),최고=('c','max'),y0=('y0','first'));print('조합별 이긴 규칙 비율 분포',U.이긴규칙.describe(percentiles=[.5,.75,.9,.95]).round(3).to_dict());print(U.sort_values('이긴규칙',ascending=False).head(12).round(2).to_string())
