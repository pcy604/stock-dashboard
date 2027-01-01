# 시총 구간 하나에서 두 개 조합 전부를 담는 방법 8가지로. M=KR Q=입력 BAND='하한 상한' CLEAN=1 python runb.py 조각 조각수 [시험용 개수]
import sys;sh,ns=int(sys.argv[1]),int(sys.argv[2]);LIM=int(sys.argv[3]) if len(sys.argv)>3 else 0
import os;exec(open(os.path.dirname(os.path.abspath(__file__))+'/core3.py').read());assert CLEAN and CB and z['st'].shape[1]==W
no=isrs|bad;T=P[~((P[:,:2]>=0)&no[np.maximum(P[:,:2],0)]).any(1)];T=np.column_stack([T,np.full(len(T),-1)]);NT=len(T);T=T[np.random.default_rng(11).permutation(NT)[sh::ns]]
if LIM:T=T[:LIM]
BS=32;K=400;H=np.zeros((9,3),np.int64);BEST=np.full((len(T),6),-1e9,'float32');MED=np.zeros((len(T),2),'float32');T0=time.time();last=T0;print(m,CB,'전체',NT,'이 조각',len(T),flush=True)
for b in range(0,len(T),BS):
    g=T[b:b+BS];sp=[spec3(p) for p in g];L=len(g);v,o,s,I,_,_=measure(sp,W8);c,ok,be=crit(v,o,s,I);x=be.reshape(L,8).sum(1);y=(be&(v[:,1]>I[:,1])).reshape(L,8).sum(1);e=ok.reshape(L,8).any(1);H[:,0]+=np.bincount(x,minlength=9);H[:,1]+=np.bincount(y,minlength=9);H[0,2]+=int(e.sum());BEST[b:b+L]=c.reshape(L,8,6).max(1);MED[b:b+L]=np.median((v[:,:2]-I[:,:2]).reshape(L,8,2),1)
    if time.time()-last>60:last=time.time();print(b,len(T),round(last-T0),round(b*8/(last-T0)),'개/초',flush=True)
u=set()
for k in range(6):
    q=np.argsort(-BEST[:,k])[:K];u|=set(q[BEST[q,k]>-1e8].tolist())
u=np.array(sorted(u),int);np.savez_compressed(f't3_{m}_{sh}.npz',P=T[u],best=BEST[u],H=H,cnt=np.array([NT,len(T)]),med=np.percentile(MED,(10,25,50,75,90),axis=0),IT=np.array(json.dumps(IT)),nu=np.unpackbits(A[U].view('uint8'),axis=1).sum(1));print('끝',m,CB,sh,len(T),round(time.time()-T0),'초',round(len(T)*8/(time.time()-T0)),'개/초',H.tolist(),flush=True)
