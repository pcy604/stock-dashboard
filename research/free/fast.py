# 조건 없이 재기 — 고속판. 조합 하나마다 담을 종목 7 × 비중 3 × 교체 5 = 105가지를 모두 돌린다. 사이트 엔진(full)과 같은 순서로 체결한다.
# python fast.py KR 폴더 조각/전체 [개수] → W_{tag}_{조각}.npz
import sys,json,time,numpy as np,pandas as pd,numba as nb
YK=('r','hi','lo','dd','n');HN=[('all',0),('big10',10),('big20',20),('big50',50),('small10',10),('small20',20),('small50',50)];WT=('equal','mcap','score');EV=(1,4,13,26,52)
def load(tag,out):
    z=np.load(f'{out}/D_{tag}.npz');A,U,O,C,M,ix,D,t0=z['A'],z['U'],z['O'],z['C'],z['M'],z['ix'],pd.DatetimeIndex(z['D']),int(z['t0']);W=A.shape[1];N=C.shape[1]
    un=np.unpackbits(U.view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);c=pd.DataFrame(C);f=c.ffill(limit=4);x=((f.shift(4)/f.shift(52)-1)/f.pct_change(fill_method=None).rolling(52,min_periods=45).std()).to_numpy()[t0:]
    G=np.ones((W,N))
    for w in range(W):
        v=np.where(un[w],x[w],np.nan);k=np.isfinite(v)
        if k.sum()>=2:q=np.clip((v-v[k].mean())/max(v[k].std(),1e-12),-3,3);G[w]=np.where(np.isfinite(q),np.where(q>0,1+q,1/(1-np.minimum(q,0))),1.)
    big=np.full((W,un.sum(1).max()),-1,'int32');cn=un.sum(1).astype('int64');m=M[t0:]
    for w in range(W):k=np.flatnonzero(un[w]);big[w,:len(k)]=k[np.argsort(-m[w,k],kind='stable')]
    C,O=C[t0:].copy(),O[t0:].copy();F=pd.DataFrame(z['C']).ffill().to_numpy()[t0:]
    dead=np.zeros((W,N),bool);E=z['Cx'][t0:] if 'Cx' in z else C                     # 가격 끊김 = 그 주와 뒤 4주에 값이 없다
    fin=np.isfinite(E);L=len(fin)
    for w in range(W):
        if w+1<L:dead[w]=~fin[w:min(w+5,L)].any(0)
    yr=D[t0:].year.to_numpy();return A,big,cn,m,G,O,C,F,dead,yr-yr[0],ix[t0:]/ix[t0],float(z['cost']),D[t0:]
@nb.njit
def members(A,p,big,cn,mem,mc_):
    for w in range(len(cn)):
        c=0
        for i in range(cn[w]):
            j=big[w,i];g=True
            for x in p:
                if x<0:break
                if not (A[x,w,j>>6]>>np.uint64(j&63))&np.uint64(1):g=False;break
            if g:mem[w,c]=j;c+=1
        mc_[w]=c
@nb.njit
def sim(mem,cnt,small,n,wt,R,M,G,O,C,F,dead,yr,cost,eq,sells,u,av,inb,ids,pk,tw,st):
    W=len(cnt);cash=1.;nh=0;hasp=False;wt_=False;np_=0;Ep=1.;sells[:]=0;win=0;hc=0.;inv=0.;tn=0.
    for t in range(W):
        if wt_ and not hasp:                                  # 거래정지로 못 판 종목 — 풀린 주의 시가에
            k=0;wt_=False
            for i in range(nh):
                j=ids[i];px=O[t,j]
                if inb[j]==-1 and px>0:amt=u[j]*px;cash+=amt*(1-cost);tn+=amt/Ep;sells[yr[t]]+=1;win+=px/av[j]-1>.0005;u[j]=0.;inb[j]=0
                else:
                    if inb[j]==-1:wt_=True
                    ids[k]=j;k+=1
            nh=k
        if hasp:                                              # 시가 체결: 팔기 → 덜기 → 더 사기 → 새로 사기
            for i in range(nh):inb[ids[i]]=0
            for a in range(np_):inb[pk[a]]=a+1
            k=0;wt_=False
            for i in range(nh):
                j=ids[i];px=O[t,j]
                if inb[j]==0 and px>0:
                    amt=u[j]*px;cash+=amt*(1-cost);tn+=amt/Ep;sells[yr[t]]+=1;win+=px/av[j]-1>.0005;u[j]=0.
                else:
                    if inb[j]==0:inb[j]=-1;wt_=True
                    ids[k]=j;k+=1
            nh=k
            for a in range(np_):
                j=pk[a]
                if u[j]>0 and tw[a]<0:
                    px=O[t,j]
                    if px>0:
                        cut=max(0.,u[j]*px+tw[a]*Ep)
                        if cut>0:u[j]-=cut/px;cash+=cut*(1-cost);tn+=cut/Ep
            need=0.
            for a in range(np_):
                if tw[a]>0 and O[t,pk[a]]>0:need+=tw[a]
            need*=Ep*(1+cost);sc=min(1.,cash/need) if need>0 else 1.
            for ph in range(2):
                for a in range(np_):
                    j=pk[a]
                    if tw[a]<=0 or (ph==0)!=(st[a]==1):continue
                    px=O[t,j]
                    if not px>0:continue
                    amt=min(tw[a]*Ep*sc,cash/(1+cost))
                    if amt<=Ep*1e-4:continue
                    cash-=amt*(1+cost)
                    if u[j]>0:av[j]=(av[j]*u[j]+amt)/(u[j]+amt/px);u[j]+=amt/px
                    else:u[j]=amt/px;av[j]=px;ids[nh]=j;nh+=1
            for a in range(np_):inb[pk[a]]=0
            hasp=False
        v=cash;k=0
        for i in range(nh):
            j=ids[i]
            if dead[t,j]:cash+=u[j]*F[t,j]*(1-cost);v=v+u[j]*F[t,j]*(1-cost);sells[yr[t]]+=1;win+=F[t,j]/av[j]-1>.0005;u[j]=0.;inb[j]=0
            else:v+=u[j]*F[t,j];ids[k]=j;k+=1
        nh=k;eq[t]=v;hc+=nh;inv+=1-cash/v
        if t+1>=W:break
        if t%R==0:
            c=cnt[t];np_=c if n==0 else min(n,c);s=0.
            for a in range(np_):
                j=mem[t,c-1-a] if small else mem[t,a];pk[a]=j;x=1. if wt==0 else (M[t,j] if wt==1 else M[t,j]*G[t,j]);tw[a]=x;s+=x
            for a in range(np_):
                j=pk[a];x=tw[a]/s;st[a]=0
                if u[j]>0:
                    cur=u[j]*C[t,j]/v
                    if cur>x:tw[a]=-x
                    else:tw[a]=x-cur;st[a]=1
                else:tw[a]=x
            hasp=True;Ep=v
    for i in range(nh):u[ids[i]]=0.;inb[ids[i]]=0
    return win,hc/W,inv/W,tn/2/W*52
@nb.njit
def cut(eq,yr,ny,out):
    K=1e4;W=len(eq);a=0
    for y in range(ny):
        i0=a
        while a<W and yr[a]==y:a+=1
        b=max(i0-1,0);l0=np.log(max(eq[b]/eq[0],1e-9));B=np.rint(l0*K);hi=-1e9;lo=1e9;pk=-1e9;dd=0.;l=l0
        for t in range(b,a):
            l=np.log(max(eq[t]/eq[0],1e-9));hi=max(hi,l);lo=min(lo,l);pk=max(pk,l);dd=min(dd,l-pk)
        q=(np.rint(l*K)-B,np.rint(hi*K)-B,np.rint(lo*K)-B,np.rint(dd*K))
        for i in range(4):out[y,i]=max(-32000.,min(32000.,q[i]))
@nb.njit(parallel=True)
def work(Pc,A,big,cn,M,G,O,C,F,dead,yr,ny,cost,reg,bm,NS,Y,X):
    # Y [조합, 방법, 해, 5], X [조합, 방법, (샤프, 승률, 종목, 투자, 회전, 상승, 횡보, 하락)]
    N=O.shape[1];W=len(cn);KM=big.shape[1]
    for g in nb.prange(len(Pc)):
        mem=np.empty((W,KM),np.int32);cnt=np.empty(W,np.int64);members(A,Pc[g],big,cn,mem,cnt);mx=cnt.max();eq=np.empty(W);se=np.zeros(ny,np.int64);u=np.zeros(N);av=np.zeros(N);inb=np.zeros(N,np.int64);ids=np.empty(N,np.int64);pk=np.empty(KM,np.int64);tw=np.empty(KM);st=np.empty(KM,np.int64);tmp=np.zeros((ny,4))
        for h in range(7):
            for w in range(3):
                for e in range(5):
                    k=h*15+w*5+e
                    if h>0 and mx<=NS[h]:Y[g,k]=Y[g,w*5+e];X[g,k]=X[g,w*5+e];continue
                    win,hc,inv,tn=sim(mem,cnt,h>=4,NS[h],w,(1,4,13,26,52)[e],M,G,O,C,F,dead,yr,cost,eq,se,u,av,inb,ids,pk,tw,st);cut(eq,yr,ny,tmp)
                    for y in range(ny):
                        for i in range(4):Y[g,k,y,i]=np.int16(tmp[y,i])
                        Y[g,k,y,4]=min(se[y],32000)
                    s=0.;s2=0.;q=np.zeros(3);c3=np.zeros(3)
                    for t in range(1,W):
                        r=eq[t]/eq[t-1]-1;s+=r;s2+=r*r
                        if reg[t]>=0:q[reg[t]]+=r-bm[t];c3[reg[t]]+=1
                    m_=s/(W-1);sd=np.sqrt(max((s2-(W-1)*m_*m_)/(W-2),0));ts=se.sum()
                    X[g,k,0]=m_/sd*np.sqrt(52.) if sd>0 else np.nan;X[g,k,1]=win/ts*100 if ts else np.nan;X[g,k,2]=hc;X[g,k,3]=inv*100;X[g,k,4]=tn
                    for i in range(3):X[g,k,5+i]=q[i]/c3[i]*5200 if c3[i] else np.nan
def regs(ix):
    r=pd.Series(ix).pct_change(13).to_numpy();return np.where(~np.isfinite(r),-1,np.where(r>=.05,0,np.where(r<=-.05,2,1))),pd.Series(ix).pct_change().to_numpy()
