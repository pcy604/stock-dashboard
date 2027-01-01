# 네 개 조합: 담는 방법 8가지 모두에서 지수를 이긴 세 개 조합에 항목 하나를 '모두 만족'으로 더한 모든 경우. python run4.py 조각 조각수 씨앗폴더 [시험용 씨앗 수]
import sys;sh,ns,SF=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3];LIM=int(sys.argv[4]) if len(sys.argv)>4 else 0
import os,glob;exec(open(os.path.dirname(os.path.abspath(__file__))+'/core3.py').read())
fs=sorted(glob.glob(f'{SF}/**/s3_{m}_*.npz',recursive=True),key=lambda f:int(f.split('_')[-1][:-4]));FS_=[np.load(f) for f in fs];assert len(fs)==int(os.environ['NS3']),len(fs);SD=np.concatenate([f['P'][f['up']==8] for f in FS_]).astype(np.int64);SD=SD[np.random.default_rng(11).permutation(len(SD))];n=len(IT)
def key(a,b,c,r):                                       # 모두 만족 = 세 개를 정렬, 또는 = (둘),더한 것
    a,b,c=(np.broadcast_to(x,np.broadcast(a,b,c).shape) for x in(a,b,c))
    if r:return n**3+np.minimum(a,b)*n*n+np.maximum(a,b)*n+c
    s=np.sort(np.stack([a,b,c]),0);return s[0]*n*n+s[1]*n+s[2]
al=np.where(SD[:,2]>0,key(SD[:,0],SD[:,1],SD[:,3],1),key(SD[:,0],SD[:,1],SD[:,3],0));o_=np.argsort(al);sk=al[o_];assert len(np.unique(al))==len(al)
def rank(k):i=np.minimum(np.searchsorted(sk,k),len(sk)-1);return np.where(sk[i]==k,o_[i],1<<60)
CP_=np.ones((n,n),bool);CP_[np.arange(n),np.arange(n)]=False;CP_&=~((kd3[:,None]==0)&(kd3[None]==0)&(f3[:,None]==f3[None]));CP_&=~((kd3[:,None]==kd3[None])&((kd3==1)|(kd3==2))[:,None]&(a3[:,None]==a3[None]))
def more(q):                                            # 씨앗 q 에 더할 항목. 같은 네 개가 다른 씨앗에서도 나오면 번호가 가장 작은 씨앗에서만 잰다
    i,j,r,t=SD[q];k=CP_[i,USE]&CP_[j,USE]&CP_[t,USE]
    if sum(kd3[x]==1 for x in(i,j,t))==2:k=k&(kd3[USE]!=1)
    k=k&(rank(key(i,j,USE,1))>q) if r else k&(rank(key(i,j,USE,0))>q)&(rank(key(i,t,USE,0))>q)&(rank(key(j,t,USE,0))>q)
    return USE[k]
if __name__=='__main__':
    mine=np.arange(len(SD))[sh::ns]
    if LIM:mine=mine[:LIM]
    BS=32;K=400;H=np.zeros((9,3),np.int64);TP=[[] for _ in range(6)];lo=np.full(6,-1e8);T0=time.time();last=T0;N=0;buf=[];print(m,'씨앗',len(SD),'이 조각',len(mine),flush=True)
    def flush(B):
        global N
        sp=[spec3(p) for p in B];L=len(B);v,o,s,I,_,_=measure(sp,W8);c,ok,be=crit(v,o,s,I);x=be.reshape(L,8).sum(1);y=(be&(v[:,1]>I[:,1])).reshape(L,8).sum(1);H[:,0]+=np.bincount(x,minlength=9);H[:,1]+=np.bincount(y,minlength=9);H[0,2]+=int(ok.reshape(L,8).any(1).sum());b=c.reshape(L,8,6).max(1);N+=L
        for k in range(6):
            for a in np.flatnonzero(b[:,k]>lo[k]):TP[k].append((float(b[a,k]),tuple(B[a]),b[a]))
            if len(TP[k])>2*K:TP[k].sort(key=lambda u:-u[0]);del TP[k][K:];lo[k]=TP[k][-1][0]
    for c_,q in enumerate(mine):
        buf+=[(*SD[q],int(x)) for x in more(q)]
        while len(buf)>=BS:flush(buf[:BS]);buf=buf[BS:]
        if time.time()-last>60:last=time.time();print(c_,len(mine),N,round(last-T0),round(N/(last-T0)),'조합/초',flush=True)
    if buf:flush(buf)
    D_={}
    for k in range(6):
        for u in sorted(TP[k],key=lambda u:-u[0])[:K]:D_[u[1]]=u[2]
    P4=np.array(list(D_),int).reshape(-1,5);np.savez_compressed(f't3_{m}_{sh}.npz',P=P4,best=np.array([D_[tuple(p)] for p in P4.tolist()],'float32').reshape(-1,6),H=H,cnt=np.array([-1,N]));print('끝',m,sh,N,round(time.time()-T0),'초',round(N/(time.time()-T0)),'조합/초',H.tolist(),flush=True)
