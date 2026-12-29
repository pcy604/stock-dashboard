# 큰 승자를 키우는 구조 — 전 조합 시뮬레이션. python sim.py KR|US 범위(0 큰 종목 · 2 전체) 작업폴더 출력폴더
import sys,itertools,time,numpy as np,pandas as pd,numba as nb,warnings;warnings.filterwarnings('ignore')
m,ui,S,out=sys.argv[1:5];SX={'KR':'2','US':'0'}[m]
z=np.load(f'{S}/rw/P_{m}.npz');O,LC,ix,t0=z['O'].astype(float),z['LC'].astype(float),z['ix'].astype(float),int(z['t0']);D=pd.DatetimeIndex(z['D']);x=np.load(f'{S}/rr/X_{m}_{ui}.npz');U=x['U'];W,N=U.shape;B=np.load(f'{S}/rs10/X_{m}_{SX}.npz')['B']
C=pd.DataFrame(np.where(LC>0,LC,np.nan)).ffill();last=np.array([np.flatnonzero(z['M'][:,j]>0)[-1] if (z['M'][:,j]>0).any() else -1 for j in range(N)]) if z['M'].dtype!=bool else np.array([np.flatnonzero(z['M'][:,j])[-1] if z['M'][:,j].any() else -1 for j in range(N)])
vol=C.pct_change(fill_method=None).rolling(26,min_periods=20).std().to_numpy();rel=C.div(ix,axis=0)
A40=(C<C.rolling(40,min_periods=40).mean()).to_numpy();R40=(rel<rel.rolling(40,min_periods=40).mean()).to_numpy();MC=np.nan_to_num(np.load(f'{S}/rr/MC_{m}.npy').astype(float));rs=np.nan_to_num(x['rs'].astype(float),nan=-1);rnd=np.random.default_rng(1).random(U.shape)
SIG=['없음','흑자전환','이익가속','52주신고가','정배열','5주선 위','20주선 위','거래량 1.5배','13주 양수','흑자전환QoQ','이익가속QoQ'];ORD=['RS','시총','저변동','무작위'];NN=[10,20,30,50];WT=['같은 금액','변동성 역비례'];ADD=['없음','10·20%p','25·50%p'];CAP=[.10,.25,9.];EX=['-20%','-30%','-40%','40주선','상대 40주선','52주 보유'];ID=['현금','지수']
K=250;PK=np.full((len(SIG),len(ORD),W,K),-1,'int32');SC=np.ones((W,N))
for q in range(W):
    t=t0+q;ok=U[q]&(LC[t]>0)&np.isfinite(vol[t])&(vol[t]>0);md=np.median(vol[t][ok]) if ok.any() else 1;SC[q]=np.clip(md/np.where(vol[t]>0,vol[t],md),.5,2)
    for si in range(len(SIG)):
        k=np.flatnonzero(ok&(B[si-1,q]==0 if si else True))
        for oi,key in enumerate((-rs[t],-MC[t],vol[t],rnd[q])):
            a=k[np.argsort(key[k],kind='stable')][:K];PK[si,oi,q,:len(a)]=a
@nb.njit(fastmath=False)
def run(pk,SC,O,LC,ix,A40,R40,last,t0,W,n,wt,add,cap,ex,idx,cost,icost,res,info):
    N=O.shape[1];w=np.zeros(N);p0=np.zeros(N);i0=np.zeros(N);pk_=np.zeros(N);age=np.zeros(N,np.int64);stg=np.zeros(N,np.int64);unit=np.zeros(N);sold=np.full(N,-99);ids=np.empty(200,np.int64);nh=0;cash=1.;X=0.;v0=1.;inv=hc=tn=mw=0.;f0=1. if add==0 else .5
    for q in range(W):
        t=t0+q;u=t+1;tot=cash+X;k=0
        for i in range(nh):
            j=ids[i]
            if u>last[j]:cash+=w[j]*(1-cost);tot+=w[j]*(1-cost);w[j]=0.;continue
            if O[u,j]>0:w[j]*=O[u,j]/LC[t,j]
            tot+=w[j];ids[k]=j;k+=1
        nh=k;k=0
        for i in range(nh):                                  # 매도와 덜어내기
            j=ids[i];d=LC[t,j]/pk_[j]-1
            s=(ex==0 and d<=-.2) or (ex==1 and d<=-.3) or (ex==2 and d<=-.4) or (ex==3 and A40[t,j]) or (ex==4 and R40[t,j]) or (ex==5 and age[j]>=52)
            if s and O[u,j]>0:cash+=w[j]*(1-cost);tn+=w[j]/tot;w[j]=0.;sold[j]=q;continue
            if O[u,j]>0 and w[j]>cap*1.2*tot:y=w[j]-cap*tot;w[j]-=y;cash+=y*(1-cost);tn+=y/tot
            ids[k]=j;k+=1
        nh=k;ic=icost if idx else 0.
        for i in range(nh if add else 0):                    # 이기는 종목에 더 싣기
            j=ids[i]
            if stg[j]>=2 or not O[u,j]>0:continue
            e=LC[t,j]/p0[j]-ix[t]/i0[j]
            if e<((.1 if stg[j]==0 else .2) if add==1 else (.25 if stg[j]==0 else .5)):continue
            y=unit[j]*(1. if add==2 and stg[j]==1 else .5)*tot;y=min(y,max(cap*tot-w[j],0.));av=cash+X*(1-ic);y=min(y,av/(1+cost));stg[j]+=1
            if y<=1e-6*tot:continue
            g=y*(1+cost)
            if g>cash:X-=(g-cash)/(1-ic);cash=0.
            else:cash-=g
            w[j]+=y;tn+=y/tot
        for a in range(pk.shape[1]):                         # 새로 사기
            if nh>=n:break
            j=pk[q,a]
            if j<0:break
            if w[j]>0 or not O[u,j]>0 or q-sold[j]<4 or (ex==3 and A40[t,j]) or (ex==4 and R40[t,j]):continue
            b=min((SC[q,j] if wt else 1.)/n,.1);y=b*f0*tot;av=(cash+X*(1-ic))/(1+cost)
            if av<.2*y:break
            y=min(y,av);g=y*(1+cost)
            if g>cash:X-=(g-cash)/(1-ic);cash=0.
            else:cash-=g
            w[j]=y;p0[j]=O[u,j];i0[j]=ix[t];pk_[j]=O[u,j];age[j]=0;stg[j]=0;unit[j]=b;ids[nh]=j;nh+=1;tn+=y/tot
        X*=ix[u]/ix[t];sw=0.;mx=0.
        for i in range(nh):
            j=ids[i];w[j]*=LC[u,j]/(O[u,j] if O[u,j]>0 else LC[t,j]);age[j]+=1;pk_[j]=max(pk_[j],LC[u,j]);sw+=w[j];mx=max(mx,w[j])
        if idx and cash>.005*(sw+X+cash):X+=cash*(1-icost);cash=0.
        v=sw+X+cash;res[q]=v/v0-1;v0=v;inv+=sw/v;hc+=nh;mw=max(mw,mx/v)
    info[0]=inv/W;info[1]=hc/W;info[2]=tn/2/W*52;info[3]=mw
G=np.array(list(itertools.product(range(len(SIG)),range(4),range(4),range(2),range(3),range(3),range(6),range(2))),'int64')
@nb.njit(parallel=True)
def allrun(G,PK,SC,O,LC,ix,A40,R40,last,t0,W,NN,CAP,cost,R,I):
    for g in nb.prange(len(G)):
        r=np.empty(W);i=np.empty(4);a=G[g];run(PK[a[0],a[1]],SC,O,LC,ix,A40,R40,last,t0,W,NN[a[2]],a[3],a[4],CAP[a[5]],a[6],a[7],cost,.001,r,i);R[g]=r.astype(np.float32);I[g]=i
if __name__=='__main__':
    print(m,ui,W,'조합',len(G),'주당 대상',U.sum(1).mean().round(0),'M',z['M'].dtype);R=np.zeros((len(G),W),'float32');I=np.zeros((len(G),4));T=time.time();c=.005 if m=='KR' else .003
    allrun(G,PK,SC,O,LC,ix,A40,R40,last,t0,W,np.array(NN),np.array(CAP),c,R,I);print('초',round(time.time()-T),'빈칸',int((~np.isfinite(R)).sum()))
    np.savez(f'{out}/{m}_{ui}.npz',R=R,I=I,G=G,b=(ix[t0+1:t0+1+W]/ix[t0:t0+W]-1),dt=np.array(D[t0+1:t0+1+W],'datetime64[D]'))
    e=np.cumprod(1+R,1,dtype=float);cg=(e[:,-1]**(52/W)-1)*100;print('수익 분포',np.percentile(cg,[0,10,50,90,100]).round(1),'지수',round(((ix[t0+W]/ix[t0])**(52/W)-1)*100,1))
