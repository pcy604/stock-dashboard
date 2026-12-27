# 점수 상위 n개 · 4주마다 나눠 담기. python sim.py KR 조각 전체 폴더 → R_{시장}_{조각}.npy (주간 수익률)
import sys,json,itertools,numpy as np,numba as nb,time
m,k,K,out=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
z=np.load(f'{out}/P_{m}.npz');O,LC,M,dec,t0=z['O'],z['LC'],z['M'],z['dec'],int(z['t0']);Z=np.load(f'{out}/Z_{m}.npy',mmap_mode='r');U=np.load(f'{out}/U_{m}.npy')
NF=Z.shape[1];SUB=[s for r in range(1,6) for s in itertools.combinations(range(NF),r)];NS=np.array([10,20,30,50]);HK=np.array([1,3,6,13]);W=LC.shape[0]-t0-1
@nb.njit(cache=False)
def top(z,u,fs,out_,cnt):
    for d in range(u.shape[0]):
        N=u.shape[1];s=np.full(N,-1.);c=0
        for j in range(N):
            if not u[d,j]:continue
            a=0.;h=0
            for f in fs:
                v=z[f,d,j]
                if np.isfinite(v):a+=v;h+=1
                else:a+=.5
            if h*2>=len(fs):s[j]=a/len(fs)+j*1e-9;c+=1
        cnt[d]=c;o=np.argsort(-s)[:50]
        for i in range(50):out_[d,i]=o[i] if i<c else -1
@nb.njit(cache=False,fastmath=False)
def run(pk,n,sq,H,O,LC,M,dec,t0,W,cost,res):
    N=O.shape[1];res[:]=0.;w=np.zeros(50);id_=np.full(50,-1);nw=np.zeros(50);G=len(dec);old=np.zeros(N)
    for s in range(H):
        id_[:]=-1;w[:]=0.;cash=1.;v0=1.
        for q in range(W):
            u=t0+1+q;g=q//4
            if q%4==0 and g<G and (g==0 or g%H==s):
                # 시가까지 옛 묶음, 그다음 새 묶음
                tot=cash
                for i in range(50):
                    if id_[i]>=0:
                        j=id_[i];p=O[u,j];p=p if p>0 else LC[u,j];x=p/LC[u-1,j];w[i]*=x if np.isfinite(x) else 1.;tot+=w[i];old[j]=w[i]
                ws=0.;c=0
                for i in range(n):
                    j=pk[g,i];nw[i]=0.
                    if j>=0 and O[u,j]>0:nw[i]=np.sqrt(M[dec[g],j]) if sq else 1.;ws+=nw[i];c+=1
                tr=0.;use=c/n
                for i in range(n):
                    if nw[i]>0:nw[i]=nw[i]/ws*use*tot;j=pk[g,i];tr+=abs(nw[i]-old[j]);old[j]=0.
                for i in range(50):
                    if id_[i]>=0:tr+=old[id_[i]];old[id_[i]]=0.
                f=1-cost*tr/tot;cash=tot*(1-use)*f;v=cash
                for i in range(50):
                    if i<n and nw[i]>0:j=pk[g,i];id_[i]=j;x=LC[u,j]/O[u,j];w[i]=nw[i]*f*(x if np.isfinite(x) else 1.);v+=w[i]
                    else:id_[i]=-1;w[i]=0.
            else:
                v=cash
                for i in range(50):
                    if id_[i]>=0:
                        j=id_[i];x=LC[u,j]/LC[u-1,j];w[i]*=x if np.isfinite(x) else 1.;v+=w[i]
            res[q]+=(v/v0-1)/H;v0=v
J=[(a,b) for a in range(Z.shape[0]) for b in range(len(SUB))][k::K];per=len(NS)*2*len(HK)
R=np.lib.format.open_memmap(f'{out}/R_{m}_{k}.npy','w+','float32',(len(J)*per,W));I=np.zeros((len(J)*per,6),'int32');T=time.time();res=np.zeros(W);r=0;pk=np.zeros((len(dec),50),'int64');cnt=np.zeros(len(dec),'int64');cur=-1
for a,b in sorted(J):
    if a!=cur:z_=np.ascontiguousarray(Z[a]);cur=a
    top(z_,U[a],np.array(SUB[b]),pk,cnt);bad=np.flatnonzero(cnt<50);st=int((bad.max()+1)*4) if len(bad) else 0
    for n in NS:
        for sq in(0,1):
            for H in HK:run(pk,n,sq,H,O,LC,M,dec,t0,W,.003,res);R[r]=res;I[r]=(a,b,n,sq,H*4,st);r+=1
R.flush();np.save(f'{out}/I_{m}_{k}.npy',I);print(m,k,r,round(time.time()-T),'초',flush=True)
