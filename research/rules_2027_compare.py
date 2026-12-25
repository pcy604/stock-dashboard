# -*- coding: utf-8 -*-
"""통과 전략을 리버모어와 비교(상관 · 26주 묶음 재추출 2,000번). 판정 기준이 아니라 결과를 본 뒤의 참고 분석이다.
  python research/rules_2027_compare.py <RULES_WIDE 와 *.judge 가 있는 폴더>"""
import json,sys,numpy as np,pandas as pd
import rules_2027 as R, rules_2027_judge as J, rules_2027_cand as K
S=sys.argv[1]; M={}
for l in open(S+'/wide.jsonl.judge'):
    u,k,v=json.loads(l); M[(u,k)]=v
d=json.load(open('results/rules_2027_judge.json'))
L=M[('livermore','main')]['eq']; 
P=[o['uid'] for o in d['후보'] if o['통과']]
P.append([o['uid'] for o in d['사단계'] if o['uid'].endswith('max_pos=5') and 'vol:26:5' in o['uid']][0])
n=len(L); W=pd.DataFrame({u:pd.Series(M[(u,'main')]['eq']).tail(n).to_numpy() for u in ['livermore']+P}).pct_change().fillna(0)
T=len(W); ix=pd.date_range(end='2026-12-04',periods=T,freq='W-FRI'); MO=ix.to_period('M')
print(W.groupby(MO).apply(lambda x:(1+x).prod()-1).corr().round(2).iloc[0].tolist())
rng=np.random.default_rng(1); A=W.to_numpy(); B=26
def cm(r):
    e=np.cumprod(1+r,0); dd=(e/np.maximum.accumulate(e,0)-1).min(0); c=e[-1]**(52/len(r))-1; return c,c/-dd
print('daily52 base',cm(A))
w=[];wc=[];mx=[]
for _ in range(2000):
    i=np.concatenate([np.arange(s,s+B) for s in rng.integers(0,T-B,T//B+1)])[:T]; r=A[i]; c,k=cm(r); w.append(k[1:]>k[0]); wc.append(c[1:]>c[0])
    q=cm(np.column_stack([.75*r[:,0]]+[.75*r[:,0]+.25*r[:,j] for j in range(1,A.shape[1])]))[1]; mx.append(q[1:]>q[0])
print('P calmar>LV',np.mean(w,0),'P cagr>LV',np.mean(wc,0),'P mix>cashmix',np.mean(mx,0))
OV=R.X._mod('overfit'); sh=pd.to_numeric(pd.DataFrame(K.rows('tried.KR.jsonl'))['Sharpe'],errors='coerce').dropna().to_numpy()/np.sqrt(12)
m=W['livermore'].groupby(MO).apply(lambda x:(1+x).prod()-1).to_numpy()
print('LV DSR',R.X._dsr_true(OV,m,sh,d['시도수']), 'sd trials',sh.std())
for t in (100,1000): print(t,R.X._dsr_true(OV,m,sh,t))
