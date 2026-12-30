# 무작위로 뽑은 전략(조합×방법)의 주간 평가액을 만든다
import sys,time,numpy as np,numba as nb
sys.path.insert(0,'/tmp/claude-0/s/669558434916/scratchpad/wt_res/research/free')
import fast as F
S='/tmp/claude-0/s/669558434916/scratchpad/free';tag=sys.argv[1];n=int(sys.argv[2])
A,big,cn,M,G,O,C,FF,dead,yr,ix,cost,D=F.load(tag,S);P=np.load(f'{S}/P_{tag}.npy').astype('int64');rng=np.random.default_rng(20261230)
q=rng.choice(len(P)*105,n,replace=False);p,k=q//105,q%105;o=np.argsort(p,kind='stable');p,k=p[o],k[o];NS=np.array([x[1] for x in F.HN])
@nb.njit(parallel=True)
def go(P,p,k,A,big,cn,M,G,O,C,FF,dead,yr,cost,NS,Q):
    N=O.shape[1];W=len(cn);KM=big.shape[1];ny=yr[-1]+1
    for g in nb.prange(len(p)):
        mem=np.empty((W,KM),np.int32);cnt=np.empty(W,np.int64);F.members(A,P[p[g]],big,cn,mem,cnt);h,w,e=k[g]//15,k[g]//5%3,k[g]%5;eq=np.empty(W)
        F.sim(mem,cnt,h>=4,NS[h],w,(1,4,13,26,52)[e],M,G,O,C,FF,dead,yr,cost,eq,np.zeros(ny,np.int64),np.zeros(N),np.zeros(N),np.zeros(N,np.int64),np.empty(N,np.int64),np.empty(KM,np.int64),np.empty(KM),np.empty(KM,np.int64))
        for t in range(W):Q[g,t]=eq[t]
Q=np.zeros((n,len(cn)),'float32');T=time.time();go(P,p,k,A,big,cn,M,G,O,C,FF,dead,yr,cost,NS,Q)
np.savez(f'{S}/E_{tag}.npz',E=Q,p=p,k=k,ix=ix,D=np.array(D.values),cost=cost)
yrs=(len(cn)-1)/52.1775;c=Q[:,-1]**(1/yrs)-1;Y=np.load(f'{S}/Y_{tag}.npy',mmap_mode='r');chk=[(round(float(np.log(max(Q[i,-1],1e-9))),3),round(float(Y[p[i],k[i],:,0].astype(float).sum()/1e4),3)) for i in(5,500,5000)]
print(tag,Q.shape,round(time.time()-T),'초 · 지수',round((ix[-1]**(1/yrs)-1)*100,2),'· 지수보다 높음 %.1f%%'%((c>ix[-1]**(1/yrs)-1).mean()*100),'· 전수 결과와 대조',chk)
