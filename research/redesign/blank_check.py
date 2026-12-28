# 느린 별도 계산기와 대조. python blank_check.py KR|US 범위 P폴더 X폴더
import sys;m,ui,p_,xd=sys.argv[1:5];SD=int(sys.argv[5]) if len(sys.argv)>5 else 5;sys.argv=['',m,ui,'1',p_,xd]
from blank import *
K=np.load(f'{xd}/K_{m}_{ui}.npy',mmap_mode='r')[22];kk=np.where(np.isfinite(K),K,9.);A2=np.argsort(kk,axis=1,kind='stable').astype('int32');C2=(kk<9).sum(1);g=np.random.default_rng(SD);E_=list(itertools.islice(entries(None),32597));bad=0;mxd=0
def slow(f,j,s,n,R):
    T=min(R,4);out=np.zeros(W)
    for t in range(T):
        h={};cash=1.;v0=1.
        for q in range(W):
            u=t0+1+q
            for k in list(h):
                p=O[u,k] if O[u,k]>0 else LC[u,k];x=p/LC[u-1,k];h[k]*=x if np.isfinite(x) else 1
                if u>last[k]:cash+=h.pop(k)*(1-COST)
            if q==0 or q%R==t*(R//T):
                c=[int(k) for k in np.flatnonzero(np.isfinite(K[q])) if all(B[a,q,k]==e for a,e in zip(f,j))];c=sorted(c,key=lambda k:(K[q,k],k))
                if s==1:c=c[-n:]
                if s==2:c=c[:n]
                c=[k for k in c if O[u,k]>0];lk={k:v for k,v in h.items() if not O[u,k]>0};tot=cash+sum(h.values());free=tot-sum(lk.values());c=[] if free<1e-9*tot else c;x=free/len(c) if c else 0
                W_={k:(float(MC[q,k]) if MC is not None else 1.) for k in c};z=sum(W_.values());fee=COST*sum(abs((free*W_[k]/z if k in c else 0)-h.get(k,0)) for k in set(c)|(set(h)-set(lk)));free-=fee;h=dict(lk)
                for k in c:h[k]=free*W_[k]/z
                cash=0. if c else free
            for k in h:
                x=LC[u,k]/(O[u,k] if O[u,k]>0 else LC[u,k]);h[k]*=x if np.isfinite(x) else 1
            v=cash+sum(h.values());out[q]+=(v/v0-1)/T;v0=v
    return out
pk=np.empty((W,A2.shape[1]),'int32');cn=np.zeros(W,'int64');r=np.zeros(W);f3=np.zeros(3);k=0;T=time.time()
while time.time()-T<45:
    f,lo,_=E_[g.integers(len(E_))];s,n=SEL[g.integers(7)];R=RR[g.integers(5)];baskets(B,np.array(f),np.array(lo),A2,C2,pk,cn);sim(pk,cn,s,n,R,O,LC,last,t0,W,COST,r,f3);d=abs(r-slow(f,lo,s,n,R)).max();mxd=max(mxd,d);bad+=d>1e-9;d>1e-9 and print('   어긋남',f,lo,s,n,R,d);k+=1
print(m,ui,'대조',k,'불일치',bad,'최대 차이 %.1e'%mxd)
