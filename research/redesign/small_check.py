# 소형주 결과 검산. python small_check.py 폴더 KODEX200 원자료폴더
import sys,os;out,K2,PX=sys.argv[1:4];sys.argv=['',out,'0','real']
import small as Sm
from small import *
sym=z['sym'];M=z['M'];Dw=D[t0+1:];Y=np.asarray(Dw.year);U=np.load(f'{out}/U_KR.npy');k2=pd.read_parquet(K2)['야후배당'].reindex(Dw).ffill().pct_change().fillna(0).to_numpy()
cg=lambda r:(np.prod(1+r)**(52/len(r))-1)*100
def md(r):e=np.cumprod(1+r);return (e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
print('① 거래소 공식 일간 등락률을 곱한 연간 수익 vs 우리 주가표 (그해 하위 20% 종목)')
for y in(2013,2015,2016,2020,2024):
    p=pd.read_parquet(f'{PX}/px-{y}.parquet');p['Date']=pd.to_datetime(p['Date']);p=p[p.Volume>0];g=pd.DatetimeIndex(D);a=int(np.searchsorted(D,pd.Timestamp(f'{y}-01-12')));c=int(np.searchsorted(D,pd.Timestamp(f'{y}-12-14')))
    p=p[(p.Date>=D[a+1])&(p.Date<D[c]+pd.Timedelta(7,'D'))];off=(np.log1p(p.set_index('Code').ChangesRatio/100).groupby(level=0).sum());off=np.exp(off)-1
    u=U[0][a-t0];j=[i for i in np.flatnonzero(u) if sym[i] in off.index];our=np.array([LC[c,i]/LC[a,i]-1 for i in j]);of=off.reindex(sym[j]).to_numpy();e=our-of
    print(y,'종목',len(j),'평균 우리 %.1f%% 공식 %.1f%%'%(our.mean()*100,of.mean()*100),'5%p 넘게 다른 종목',(abs(e)>.05).sum(),'우리가 30%p 넘게 높음',[(sym[j[i]],round(our[i]*100),round(of[i]*100)) for i in np.argsort(-e)[:4] if e[i]>.3])
A=[np.load(f'{out}/real_{u}.npy',mmap_mode='r') for u in range(1)]
def pick(y,k=20):
    h=Y<y;S_=np.asarray(A[0][:,:,h],float);e=S_-b[h];n=np.isfinite(e).sum(2);e=np.nan_to_num(e);mu=e.sum(2)/np.maximum(n,1);sd=np.sqrt((e**2).sum(2)/np.maximum(n,1)-mu**2);t=np.where(n>=260,mu/np.maximum(sd,1e-9),-9);return [divmod(int(j),len(RL)) for j in np.argsort(-t.ravel())[:k]]
P={y:pick(y) for y in range(2012,2027)};Zs=np.ascontiguousarray(np.load(f'{out}/Z_KR.npy',mmap_mode='r')[0]);need={x for v in P.values() for x in v};O0,L0=O.copy(),LC.copy()
def res(U_=None,cost=.005):
    C={};pk_={}
    for i,c in need:
        if i not in pk_:pk_[i]=picks(Zs,U[0] if U_ is None else U_,SUB[i])[0]
        r=np.zeros(W);rl=RL[c];run(last,pk_[i],rl[0],rl[1],rl[2],0,0.,1.,0.,0.,1,NM,0,1,Sm.O,Sm.LC,np.zeros((1,1)),t0,W,cost,r);C[i,c]=r
    return np.concatenate([np.mean([C[x][Y==y] for x in P[y]],0) for y in P])
s=Y>=2012;e=Y[s]
def show(n,r):print(f'   {n:44} 연 {cg(r):5.1f} 낙폭 {md(r):4.0f} | ~2016 {cg(r[e<2017]):5.1f} 2017~ {cg(r[e>=2017]):5.1f} 2022~ {cg(r[e>=2022]):5.1f}',flush=True)
print('② 하위 20%, 해마다 과거만 보고 고른 상위 20개를 조건을 까다롭게 바꿔 다시 계산');show('KODEX 200',k2[s]);show('그대로(비용 0.5%)',res())
lim=np.where(D<pd.Timestamp('2015-06-15'),1.13,1.27)[:,None];gap=np.vstack([np.ones((1,O.shape[1])),O0[1:]/L0[:-1]]);Sm.O=np.where(gap>=lim,np.nan,O0);show('시가가 상한가 근처면 못 삼·못 팖',res())
Sm.O=np.where((gap>=lim)|(gap<=2-lim),np.nan,O0);show('+ 하한가 근처도 매매 불가',res())
# 멈췄다 다시 열린 종목의 상승은 0
tr=np.isfinite(O0)&(O0>0);lc=L0.copy();o=Sm.O.copy();cnt=0
for j in range(tr.shape[1]):
    a=np.flatnonzero(tr[:,j]);x=np.flatnonzero(np.diff(a)>2)
    for q in x:
        u,v=a[q],a[q+1];f=lc[v,j]/lc[u,j]
        if f>1:lc[v:,j]/=f;o[v:,j]/=f;cnt+=1
Sm.O,Sm.LC=o,lc;show(f'+ 거래정지 뒤 재개 때 오른 몫 삭제({cnt}건)',res())
r=res(cost=.01);show('+ 비용 한쪽 1%',r)
tv=pd.DataFrame(np.nan_to_num(P_V:=0*L0)) if False else None
w=np.vstack([np.ones((1,lc.shape[1])),lc[1:]/lc[:-1]]);capw=np.minimum(w,1.3);Sm.LC=lc[0]*np.nancumprod(np.where(np.isfinite(capw),capw,1),0);Sm.O=np.where(np.isfinite(o),o/lc*Sm.LC,np.nan);show('+ 한 주 상승을 30%까지만 인정',res(cost=.01))
