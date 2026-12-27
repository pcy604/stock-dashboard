# 자산 배분: 소형주 1등 전략·KODEX200·S&P500(원화)·현금(이자 0). 12주마다 비중 맞춤. python alloc.py 폴더 KODEX200 지수파일
import sys as _s;MX=_s.argv.pop(3)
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

m=pd.read_parquet(MX);m.index=pd.to_datetime(m.index);g=lambda c:m[c].dropna().resample('W-MON',label='left',closed='left').last().reindex(Dw).ffill()
us=(g('SPXTR')*g('USDKRW')).pct_change().fillna(0).to_numpy()[s];X=np.stack([r1,k,us]);print('S&P 원화',end=' ');show('',us);print('상관 소형-KODEX %.2f 소형-미국 %.2f KODEX-미국 %.2f'%tuple(np.corrcoef(X)[[0,0,1],[1,2,2]]))
def mix(w,cost=.002):
    w=np.array(w)/100;v=w.copy();c=1-w.sum();o=[]
    for t in range(X.shape[1]):
        a=v.sum()+c
        if t%12==0 and t:q=w*a;f=cost*abs(q-v).sum();c=a-q.sum()-f;v=q;
        b0=a;v=v*(1+X[:,t]);o.append((v.sum()+c)/b0-1)
    return np.array(o)
print('소형/KODEX/미국/현금')
for w in((35,35,0),(0,35,35),(0,50,50),(20,25,25),(25,25,25),(35,0,35),(30,30,30),(33,33,34),(20,30,40)):
    r=mix(w);f=pd.Series(np.log1p(r)).groupby(e).sum();show('/'.join(map(str,w+(100-sum(w),))),r);print('      나쁜 해',{int(y):round((np.exp(x)-1)*100) for y,x in f.nsmallest(3).items()})
