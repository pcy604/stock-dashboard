# 해마다 고른 것만 비용을 바꿔 다시 잰다(고르는 기준은 원래 비용). python cost.py KR 폴더
import sys,re,numpy as np,pandas as pd,itertools,json
m,out=sys.argv[1:3];src=open(__file__.replace('cost.py','sim.py')).read().split('\nJ=[')[0];sys.argv=['',m,'0','1',out];exec(src)
RR=np.concatenate([np.load(f'{out}/R_{m}_{k}.npy') for k in range(4)]);I=np.concatenate([np.load(f'{out}/I_{m}_{k}.npy') for k in range(4)]);D=pd.DatetimeIndex(z['D'])[t0+1:];b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;st=I[:,5]
E=(RR-b.astype('float32')).astype('float64');C1=np.cumsum(E,1);C2=np.cumsum(E**2,1);CL=np.cumsum(np.log1p(RR.astype('float64')),1);del E
Y0={'KR':2012,'US':2015}[m];rs={(c,k):[] for c in(.003,.006,.01) for k in(0,1)};memo={}
def one(i,c):
    if (i,c) in memo:return memo[i,c]
    a,bb,n,sq,H,_=I[i];pk=np.zeros((len(dec),50),'int64');cnt=np.zeros(len(dec),'int64');res=np.zeros(W);top(np.ascontiguousarray(Z[a]),U[a],np.array(SUB[bb]),pk,cnt);run(pk,n,sq,H//4,O,LC,M,dec,t0,W,c,res);memo[i,c]=res;return res
for y in range(Y0,2027):
    c,e=[int((D<f'{q}-01-01').sum()) for q in(y,y+1)];L=(c-st).clip(1);f=lambda A:A[:,c-1]-np.where(st>0,A[np.arange(len(st)),st-1],0);ok=(c-st)>=260;mu=f(C1)/L
    for k,s in((0,np.where(ok,mu/np.sqrt(f(C2)/L-mu**2),-9)),(1,np.where(ok,f(CL)/L,-9))):
        o=np.argsort(-s)[:20]
        for co in(.003,.006,.01):rs[co,k].append(np.mean([one(i,co)[c:e] for i in o],0))
for (c,k),v in rs.items():
    r=np.concatenate(v);q=np.cumprod(1+r);print(m,('초과÷흔들림','수익률')[k],'한쪽 비용 %.1f%%'%(c*100),'연 %.1f'%(q[-1]**(52/len(r))*100-100),'낙폭 %.1f'%((q/np.maximum.accumulate(q)-1).min()*100))
