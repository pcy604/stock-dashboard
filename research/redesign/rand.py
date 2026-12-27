# 3차(탐색): 정해 둔 것을 풀고 무작위로 뽑는다 — 팩터 방향까지. python rand.py KR 씨앗 폴더(매주 순위) 초
import sys,numpy as np,numba as nb,pandas as pd,time
m,seed,out,sec=sys.argv[1],int(sys.argv[2]),sys.argv[3],float(sys.argv[4])
z=np.load(f'{out}/P_{m}.npz');O,LC,t0=z['O'],z['LC'],int(z['t0']);L=np.load(f'{out}/L_{m}.npy');Z=np.load(f'{out}/Z_{m}.npy',mmap_mode='r');U=np.load(f'{out}/U_{m}.npy');W=LC.shape[0]-t0-1;ND=len(z['dec'])
D=pd.DatetimeIndex(z['D']);px=pd.Series(z['px']);MA={w:(px>=px.rolling(w).mean()).to_numpy() for w in(5,20,40)};MA[0]=np.ones(len(px),bool);b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;yr=np.asarray(D[t0+1:].year)-int(D[t0+1].year);NY=int(yr.max())+1
UU={'KR':(0,1,3),'US':(0,1,2)}[m];NF=Z.shape[1];PK=150
RW=(1,2,4,8,12,26,52);NN=(5,10,20,30,50);ST=((0,0.),(1,.1),(1,.2),(2,.1),(2,.15),(2,.2),(2,.3),(2,.4));PY=((1.,0.,0.,1),(.5,.25,.1,3),(1/3,1/3,.2,3),(.5,.5,.2,4))
def draw(g):
    k=int(g.integers(1,6));f=g.choice(NF,k,False);return dict(u=int(g.integers(3)),f=tuple(map(int,f)),s=tuple(int(x) for x in g.integers(0,2,k)),R=int(g.choice(RW)),n=int(g.choice(NN)),bf=int(g.choice((1,2,3))),st=int(g.integers(len(ST))),py=int(g.integers(len(PY))),ma=int(g.choice((0,5,20,40))),fill=int(g.integers(2)),eq=int(g.integers(2)))
@nb.njit(cache=True)
def top(z,u,fs,sg,pk,cnt,sel):
    for d in range(u.shape[0]):
        if not sel[d]:continue
        N=u.shape[1];s=np.full(N,-1.);c=0
        for j in range(N):
            if not u[d,j]:continue
            a=0.;h=0
            for i in range(len(fs)):
                v=z[fs[i],d,j]
                if np.isfinite(v):a+=1.-v if sg[i] else v;h+=1
                else:a+=.5
            if h*2>=len(fs):s[j]=a/len(fs)+j*1e-9;c+=1
        cnt[d]=c;M=min(pk.shape[1],c)
        if M<c:
            o=np.argpartition(-s,M)[:M]
        else:o=np.flatnonzero(s>=0)
        o=o[np.argsort(-s[o])]
        for i in range(pk.shape[1]):pk[d,i]=o[i] if i<len(o) else -1
@nb.njit(cache=True)
def run(pk,R,n,bf,st,x,p0,pa,ps,pn,mk,fill,eq,O,LC,L,t0,W,cost,res):
    T=min(R,4);res[:]=0.;id_=np.empty(n,np.int64);w=np.empty(n);ep=np.empty(n);lb=np.empty(n);pe=np.empty(n);lv=np.empty(n)
    for s in range(T):
        id_[:]=-1;w[:]=0.;cash=1.;v0=1.;off=s*(R//T);lg=0
        for q in range(W):
            u=t0+1+q;rv=q%R==off or q==0;tot=cash
            if rv:lg=q
            for i in range(n):
                j=id_[i]
                if j>=0:
                    p=O[u,j];r=(p if p>0 else LC[u,j])/LC[u-1,j];w[i]*=r if np.isfinite(r) else 1.;tot+=w[i]
            ok_=mk[u-1]
            if rv:
                for i in range(n):
                    if id_[i]>=0:
                        k=False
                        for a in range(min(n*bf,pk.shape[1])):
                            if pk[q,a]==id_[i]:k=True;break
                        if not k:cash+=w[i]*(1-cost);id_[i]=-1;w[i]=0.
                if eq and pn==1:
                    for i in range(n):
                        if id_[i]>=0 and w[i]>tot/n and O[u,id_[i]]>0:
                            d=w[i]-tot/n;cash+=d*(1-cost);w[i]-=d
                    if ok_:
                        for i in range(n):
                            if id_[i]>=0 and w[i]<tot/n and O[u,id_[i]]>0:
                                d=min(tot/n-w[i],cash/(1+cost));cash-=d*(1+cost);w[i]+=d
            if pn>1 and ok_:
                for i in range(n):
                    j=id_[i]
                    if j>=0 and lv[i]<pn and O[u,j]>0 and LC[u-1,j]>=ep[i]*(1+ps*lv[i]):
                        a=min(pa*tot/n,cash/(1+cost))
                        if a>1e-6*tot:cash-=a*(1+cost);w[i]+=a;lv[i]+=1;lb[i]=O[u,j]
            if ok_ and (rv or fill):
                a=0
                for i in range(n):
                    if id_[i]>=0:continue
                    while a<n:
                        j=pk[lg,a];a+=1
                        if j<0 or not O[u,j]>0:continue
                        h=False
                        for c in range(n):
                            if id_[c]==j:h=True;break
                        if h:continue
                        y=min(p0*tot/n,cash/(1+cost))
                        if y>1e-6*tot:cash-=y*(1+cost);id_[i]=j;w[i]=y;ep[i]=lb[i]=pe[i]=O[u,j];lv[i]=1
                        break
            v=cash
            for i in range(n):
                j=id_[i]
                if j<0:continue
                p=O[u,j] if O[u,j]>0 else LC[u,j]
                if st>0 and L[u,j]>0:
                    lvl=(lb[i] if st==1 else pe[i])*(1-x)
                    if L[u,j]<=lvl:
                        f=min(p,lvl);y=w[i]*f/p*(1-cost);cash+=y;v+=y;id_[i]=-1;w[i]=0.;continue
                r=LC[u,j]/p;w[i]*=r if np.isfinite(r) else 1.;v+=w[i]
                if LC[u,j]>pe[i]:pe[i]=LC[u,j]
            res[q]+=(v/v0-1)/T;v0=v
def picks(c):
    T=min(c['R'],4);sel=np.zeros(ND,bool);sel[0]=True
    for s in range(T):sel[s*(c['R']//T)::c['R']]=True
    pk=np.full((ND,PK),-1,'int64');cnt=np.full(ND,10**6,'int64');a=UU[c['u']];top(Z_[a],U[a],np.array(c['f']),np.array(c['s']),pk,cnt,sel);return pk,cnt
def go(c,pk,cost=.003):
    r=np.zeros(W);run(pk,c['R'],c['n'],c['bf'],*ST[c['st']],*PY[c['py']],MA[c['ma']],c['fill'],c['eq'],O,LC,L,t0,W,cost,r);return r
Z_={a:Z[a] for a in UU}
def cagr(r):return (np.prod(1+r)**(52/len(r))-1)*100
def mdd(r):e=np.cumprod(1+r);return (e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
if __name__=='__main__':
    import pickle
    g=np.random.default_rng(seed);T=time.time();rows=[];Rs=[]
    while time.time()-T<sec:
        c=draw(g);pk,cnt=picks(c);bad=np.flatnonzero(cnt<60);q=int(bad.max()+1) if len(bad) else 0;r=go(c,pk);r[:q]=np.nan;rows.append(dict(c,q=q));Rs.append(r.astype('float32'))
    pickle.dump((rows,np.array(Rs)),open(f'{out}/rand_{m}_{seed}.pkl','wb'));print(m,seed,len(rows),round(time.time()-T))
