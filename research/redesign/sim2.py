# 손절·불타기·심사·시장 거르기. python sim2.py KR 조각 전체 폴더 [시험용 개수]
import sys,itertools,numpy as np,numba as nb,pandas as pd,time
m,k,K,out=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
z=np.load(f'{out}/P_{m}.npz');O,LC,dec,t0=z['O'],z['LC'],z['dec'],int(z['t0']);L=np.load(f'{out}/L_{m}.npy');Z=np.load(f'{out}/Z_{m}.npy',mmap_mode='r');U=np.load(f'{out}/U_{m}.npy');W=LC.shape[0]-t0-1
D=pd.DatetimeIndex(z['D']);px=pd.Series(z['px']);up=(px>=px.rolling(40).mean()).to_numpy();b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;yr=np.asarray(D[t0+1:].year)-int(D[t0+1].year);NY=int(yr.max())+1
SUB=[s for r in range(1,6) for s in itertools.combinations(range(Z.shape[1]),r)];UU={'KR':(0,2),'US':(0,1)}[m]
ST=[(0,0.),(1,.1),(1,.2),(2,.15),(2,.2),(2,.3),(2,.4)];PY=[(1.,0.,0.,1),(.5,.25,.1,3),(1/3,1/3,.2,3),(.5,.5,.2,4)]  # 시작 비중, 보탤 비중, 간격, 단계 수
RL=np.array([(st,x,p0,pa,ps,pn,H,bf,mf,n) for st,x in ST for p0,pa,ps,pn in PY for H in(4,12,52) for bf in(1,3) for mf in(0,1) for n in(10,20)])
@nb.njit(cache=True)
def top(z,u,fs,pk,cnt):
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
        cnt[d]=c;o=np.argsort(-s)[:60]
        for i in range(60):pk[d,i]=o[i] if i<c else -1
@nb.njit(cache=True)
def run(pk,rl,O,LC,L,up,t0,W,cost,res):
    st,x,p0,pa,ps,pn,H,bf,mf=rl[0],rl[1],rl[2],rl[3],rl[4],rl[5],int(rl[6])//4,int(rl[7]),rl[8]>0;n=int(rl[9]);T=min(H,4);G=pk.shape[0];res[:]=0.
    id_=np.empty(n,np.int64);w=np.empty(n);ep=np.empty(n);lb=np.empty(n);pe=np.empty(n);lv=np.empty(n)
    for s in range(T):
        id_[:]=-1;w[:]=0.;cash=1.;v0=1.;off=s*(H//T)
        for q in range(W):
            u=t0+1+q;g=q//4;reb=q%4==0 and g<G
            # 시가 평가
            tot=cash
            for i in range(n):
                j=id_[i]
                if j>=0:
                    p=O[u,j];r=(p if p>0 else LC[u,j])/LC[u-1,j];w[i]*=r if np.isfinite(r) else 1.;tot+=w[i]
            if reb and g%H==off:
                for i in range(n):
                    if id_[i]>=0:
                        ok=False
                        for a in range(n*bf):
                            if pk[g,a]==id_[i]:ok=True;break
                        if not ok:cash+=w[i]*(1-cost);id_[i]=-1;w[i]=0.
            buyok=(not mf) or up[u-1]
            if pn>1 and buyok:
                for i in range(n):
                    j=id_[i]
                    if j>=0 and lv[i]<pn and O[u,j]>0 and LC[u-1,j]>=ep[i]*(1+ps*lv[i]):
                        a=min(pa*tot/n,cash/(1+cost))
                        if a>1e-6*tot:cash-=a*(1+cost);w[i]+=a;lv[i]+=1;lb[i]=O[u,j]
            if reb and buyok:
                a=0
                for i in range(n):
                    if id_[i]>=0:continue
                    while a<n:
                        j=pk[g,a];a+=1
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
@nb.njit(cache=True)
def stat(r,b,yr,S,q0):
    e=0.;pk=0.;dd=0.
    for i in range(len(r)):
        if i>=q0:
            y=yr[i];x=r[i]-b[i];S[y,0]+=x;S[y,1]+=x*x;l=np.log1p(r[i]);S[y,2]+=l;e+=l;pk=max(pk,e);dd=min(dd,e-pk);S[y,3]=dd
if __name__=='__main__':
    J=[(a,s) for a in UU for s in range(len(SUB))][k::K]
    if len(sys.argv)>5:J=J[:int(sys.argv[5])]
    A=np.lib.format.open_memmap(f'{out}/S2_{m}_{k}.npy','w+','float32',(len(J),len(RL),NY,4));Q=np.zeros(len(J),'int32');T=time.time();res=np.zeros(W);pk=np.zeros((len(dec),60),'int64');cnt=np.zeros(len(dec),'int64');cur=-1
    for i,(a,s) in enumerate(sorted(J)):
        if a!=cur:z_=np.ascontiguousarray(Z[a]);cur=a
        top(z_,U[a],np.array(SUB[s]),pk,cnt);bad=np.flatnonzero(cnt<60);Q[i]=(bad.max()+1)*4 if len(bad) else 0
        for c in range(len(RL)):
            run(pk,RL[c],O,LC,L,up,t0,W,.003,res);B=np.zeros((NY,4));stat(res,b,yr,B,Q[i]);A[i,c]=B
    A.flush();np.savez(f'{out}/J2_{m}_{k}.npz',J=np.array(sorted(J)),Q=Q);print(m,k,len(J)*len(RL),round(time.time()-T),'초',flush=True)
