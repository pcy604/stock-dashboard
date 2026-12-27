# 넷으로 나눠 매주 1/4씩(계산에 쓴 방식) vs 4주마다 한 번에. 해마다 과거만 보고 고른 1등·20종목 규칙. python small_off.py 폴더 KODEX200 지수파일
import sys,inspect,json;out,K2,MX=sys.argv[1:4];sys.argv=['',out,'0','real']
import small as Sm
from small import *
src=open(Sm.__file__,encoding='utf-8').read();f=src[src.index('def run('):src.index('def picks(')].replace('def run(last','def one(S0,last').replace('T=min(R,4)','T=1').replace('off=s*(R//T)','off=S0').replace('return','return');exec('@nb.njit(cache=False)\n'+f)
U=np.load(f'{out}/U_KR.npy')[0];Zs=np.ascontiguousarray(np.load(f'{out}/Z_KR.npy',mmap_mode='r')[0]);Dw=D[t0+1:];Y=np.asarray(Dw.year);s=Y>=2012;e=Y[s];A=np.load(f'{out}/real_0.npy',mmap_mode='r')
cg=lambda r:(np.prod(1+r)**(52/len(r))-1)*100
def md(r):x=np.cumprod(1+r);return (x/np.maximum.accumulate(np.maximum(x,1))-1).min()*100
sh=lambda n,r:print(f'{n:28} 연 {cg(r):5.1f} 낙폭 {md(r):4.0f} | 2017~ {cg(r[e>=2017]):5.1f} | 2022~ {cg(r[e>=2022]):5.1f} 낙폭 {md(r[e>=2022]):4.0f}',flush=True)
P={y:next((SUB[i],RL[c]) for i,c in [(None,None)]) if 0 else None for y in range(2012,2027)}
for y in P:
    h=Y<y;S_=np.asarray(A[:,:,h],float);x=S_-b[h];n=np.isfinite(x).sum(2);x=np.nan_to_num(x);mu=x.sum(2)/np.maximum(n,1);sd=np.sqrt((x**2).sum(2)/np.maximum(n,1)-mu**2);t=np.where(n>=260,mu/np.maximum(sd,1e-9),-9);t[:,[i for i,r in enumerate(RL) if r[1]!=20]]=-9;i,c=divmod(int(t.argmax()),len(RL));P[y]=(SUB[i],RL[c])
K={}
def wf(fn):
    o=[]
    for y in P:
        k=(P[y],fn);
        if k not in K:
            r=np.zeros(W);pk,_=picks(Zs,U,P[y][0]);a=(last,pk,*P[y][1],0,0.,1.,0.,0.,1,NM,0,1,O,LC,np.zeros((1,1)),t0,W,.005,r)
            run(*a) if fn<0 else one(fn,*a);K[k]=r
        o.append(K[k][Y==y])
    return np.concatenate(o)
k2=pd.read_parquet(K2)['야후배당'].reindex(Dw).ffill().pct_change().fillna(0).to_numpy()[s];m=pd.read_parquet(MX);m.index=pd.to_datetime(m.index);g=lambda c:m[c].dropna().resample('W-MON',label='left',closed='left').last().reindex(Dw).ffill();us=(g('SPXTR')*g('USDKRW')).pct_change().fillna(0).to_numpy()[s]
def mix(r1,cost=.002):
    X=np.stack([r1,k2,us]);w=np.full(3,.25);v=w.copy();c=.25;o=[]
    for t in range(X.shape[1]):
        a=v.sum()+c
        if t%12==0 and t:q=w*a;f=cost*abs(q-v).sum();c=a-q.sum()-f;v=q
        v=v*(1+X[:,t]);o.append((v.sum()+c)/a-1)
    return np.array(o)
J={}
for n,fn in [('넷으로 나눔',-1)]+[(f'한 번에 · {i+1}번째 주 시작',i) for i in range(4)]:r=wf(fn);sh(n,r);q=mix(r);sh('   → 25%씩 넣은 계좌',q);J[n]=[[round(float(v),1) for v in(cg(x),md(x),cg(x[e>=2022]))] for x in(r,q)]
json.dump(J,open(f'{out}/off.json','w'))
C,V=[pd.read_parquet(p) if 0 else None for p in(0,0)];pk,_=picks(Zs,U,(8,10))
for y in(2017,2022,2026):
    w=np.flatnonzero(Y==y);print(y,'서로 다른 종목 수(4주 겹침, 상위 20 기준)',round(np.mean([len(set(pk[t-3:t+1,:20].ravel())-{-1}) for t in w])))
