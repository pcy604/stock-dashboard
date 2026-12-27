# 소형주까지 넣은 전략 전부(팩터 1~4개 × 범위 4 × 교체 4·12·26·52주 × 20·50종목 × 탈락 기준 2). python small.py 폴더 범위번호 real|site
# real = 다음 주 시가 · 한쪽 0.5% · 거래정지면 못 판다(상장폐지는 마지막 거래가). site = 신호 난 종가에 바로 · 비용 0
import sys,itertools,numpy as np,numba as nb,pandas as pd,time
out,ui,mode=sys.argv[1],int(sys.argv[2]),sys.argv[3];PK=150
z=np.load(f'{out}/P_KR.npz');O,LC,t0=z['O'],z['LC'],int(z['t0']);W=LC.shape[0]-t0-1;ND=len(z['dec']);D=pd.DatetimeIndex(z['D']);b=z['ix'][t0+1:]/z['ix'][t0:-1]-1
fin=O>0;last=np.array([np.flatnonzero(f).max() if f.any() else -1 for f in fin.T])
if mode=='site':O=np.where(fin,np.vstack([LC[:1],LC[:-1]]),np.nan)
L=np.zeros((1,1));NM=np.ones(len(D),bool);SUB=[s for r in range(1,5) for s in itertools.combinations(range(12),r)];RL=[(R,n,bf) for R in(4,12,26,52) for n in(20,50) for bf in(1,3)]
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
def run(last,pk,R,n,bf,st,x,p0,pa,ps,pn,mk,fill,eq,O,LC,L,t0,W,cost,res):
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
                    if id_[i]>=0 and (O[u,id_[i]]>0 or u>last[id_[i]]):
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
def picks(Z,U,fs,sg=None):
    pk=np.full((ND,PK),-1,'int64');cnt=np.zeros(ND,'int64');top(Z,U,np.array(fs),np.array(sg or (0,)*len(fs)),pk,cnt,np.ones(ND,bool));return pk,cnt
def go(pk,rl,cost):
    r=np.zeros(W);run(last,pk,rl[0],rl[1],rl[2],0,0.,1.,0.,0.,1,NM,0,1,O,LC,np.zeros((1,1)),t0,W,cost,r);return r
if __name__=='__main__':
    T=time.time();Z=np.ascontiguousarray(np.load(f'{out}/Z_KR.npy',mmap_mode='r')[ui]);U=np.load(f'{out}/U_KR.npy')[ui];A=np.lib.format.open_memmap(f'{out}/{mode}_{ui}.npy','w+','float32',(len(SUB),len(RL),W))
    for i,s in enumerate(SUB):
        pk,cnt=picks(Z,U,s);bad=np.flatnonzero(cnt<60);q=int(bad.max()+1) if len(bad) else 0
        for c,rl in enumerate(RL):r=go(pk,rl,.005 if mode=='real' else 0.);r[:q]=np.nan;A[i,c]=r
    A.flush();print(ui,mode,A.shape,round(time.time()-T),'초',flush=True)
