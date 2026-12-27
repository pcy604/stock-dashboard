# 실제로 따라 할 수 있는 형태 · 섞기. python small_mix.py 폴더 KODEX200
import sys;out,K2=sys.argv[1:3];sys.argv=['',out,'0','real']
from small import *
Dw=D[t0+1:];Y=np.asarray(Dw.year);U=np.load(f'{out}/U_KR.npy')[0];Zs=np.ascontiguousarray(np.load(f'{out}/Z_KR.npy',mmap_mode='r')[0]);k2=pd.read_parquet(K2)['야후배당'].reindex(Dw).ffill().pct_change().fillna(0).to_numpy();A=np.load(f'{out}/real_0.npy',mmap_mode='r');s=Y>=2012;e=Y[s]
cg=lambda r:(np.prod(1+r)**(52/len(r))-1)*100
def md(r):x=np.cumprod(1+r);return (x/np.maximum.accumulate(np.maximum(x,1))-1).min()*100
def show(n,r):print(f'{n:34} 연 {cg(r):5.1f} 낙폭 {md(r):4.0f} | ~2016 {cg(r[e<2017]):5.1f} 2017~ {cg(r[e>=2017]):5.1f} 2022~ {cg(r[e>=2022]):5.1f} 낙폭 {md(r[e>=2022]):4.0f}',flush=True)
def pick(y,k,only=None):
    h=Y<y;S_=np.asarray(A[:,:,h],float);x=S_-b[h];n=np.isfinite(x).sum(2);x=np.nan_to_num(x);mu=x.sum(2)/np.maximum(n,1);sd=np.sqrt((x**2).sum(2)/np.maximum(n,1)-mu**2);t=np.where(n>=260,mu/np.maximum(sd,1e-9),-9)
    if only:t[:,[i for i,r in enumerate(RL) if r[1]!=only]]=-9
    return [divmod(int(j),len(RL)) for j in np.argsort(-t.ravel())[:k]]
def wf(k,only=None):return np.concatenate([np.mean([A[i,c][Y==y] for i,c in pick(y,k,only)],0) for y in range(2012,2027)]).astype(float)
k=k2[s];r20=wf(20);r1=wf(1,20);show('KODEX 200',k);show('소형주 상위 20개 전략 평균',r20);show('소형주 1등 전략 하나 · 20종목',r1)
rng=np.random.default_rng(0);x=[]
for _ in range(10):
    pk=np.full((ND,PK),-1,'int64')
    for d in range(ND):
        j=rng.permutation(np.flatnonzero(U[d]))[:PK];pk[d,:len(j)]=j
    x.append(go(pk,(4,20,1),.005)[s])
show('같은 소형주에서 아무거나 20종목',np.mean(x,0))
print('상관 %.2f'%np.corrcoef(r20,k)[0,1])
for w in(.25,.5):
    for q in(1.,.7):show(f'소형주 {w*100:.0f}% + KODEX {100-w*100:.0f}% (주식 {q*100:.0f}%)',q*(w*r1+(1-w)*k))
