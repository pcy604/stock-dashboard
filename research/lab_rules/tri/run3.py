# 세 개 조합 전부를 담는 방법 8가지로. M=KR Q=입력 python run3.py 조각 조각수 씨앗.npz [시험용 개수]
import sys;sh,ns,SF=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3];LIM=int(sys.argv[4]) if len(sys.argv)>4 else 0
import os;exec(open(os.path.dirname(os.path.abspath(__file__))+'/core3.py').read())
z0=np.load(SF);SD=z0['P'].astype(int);assert str(z0['IT'])==json.dumps(IT);T=triples(SD);NT=len(T);T=T[np.random.default_rng(11).permutation(NT)[sh::ns]];T=T[np.argsort(T[:,0],kind='stable')]
if LIM:T=T[np.random.default_rng(1).permutation(len(T))[:LIM]]
BS=32;K=400;H=np.zeros((9,3),np.int64);BEST=np.full((len(T),6),-1e9,'float32');UP=np.zeros(len(T),'int8');nz=0;T0=time.time();last=T0;print(m,'전체',NT,'이 조각',len(T),flush=True)
for b in range(0,len(T),BS):
    g=T[b:b+BS];sp=[spec3((*SD[q],t)) for q,t in g];L=len(g);v,o,s,I,_,_=measure(sp,W8);c,ok,be=crit(v,o,s,I);x=be.reshape(L,8).sum(1);y=(be&(v[:,1]>I[:,1])).reshape(L,8).sum(1);e=ok.reshape(L,8).any(1)
    H[:,0]+=np.bincount(x,minlength=9);H[:,1]+=np.bincount(y,minlength=9);H[0,2]+=int(e.sum());UP[b:b+L]=x;BEST[b:b+L]=c.reshape(L,8,6).max(1)
    if time.time()-last>60:last=time.time();print(b,len(T),round(last-T0),round(b*8/(last-T0)),'개/초',flush=True)
u=set()
for k in range(6):
    q=np.argsort(-BEST[:,k])[:K];u|=set(q[BEST[q,k]>-1e8].tolist())
u=np.array(sorted(u),int);P3=np.array([(*SD[q],t) for q,t in T[u]]).reshape(-1,4)
np.savez_compressed(f't3_{m}_{sh}.npz',P=P3,best=BEST[u],H=H,cnt=np.array([NT,len(T)]));print('끝',m,sh,len(T),round(time.time()-T0),'초',round(len(T)*8/(time.time()-T0)),'개/초',H.tolist(),flush=True)
if os.environ.get('SEEDS'):k=UP>=5;np.savez_compressed(f's3_{m}_{sh}.npz',P=np.array([(*SD[q],t) for q,t in T[k]],'int16').reshape(-1,4),up=UP[k])   # 절반 넘게 이긴 세 개 조합(네 개 조합의 출발점 목록)
