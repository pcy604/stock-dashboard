# 조각을 모아 여섯 기준 상위 조합을 담는 방법 90가지 × 첫 매수일 12가지로 다시 잰다. M=KR Q=입력 python fin3.py 결과폴더 조각수 나갈폴더 [상위 수]
import sys;D_,ns,O_=sys.argv[1],int(sys.argv[2]),sys.argv[3];NN=int(sys.argv[4]) if len(sys.argv)>4 else 160
import os,glob;exec(open(os.path.dirname(os.path.abspath(__file__))+'/core3.py').read())
fs=sorted(glob.glob(f'{D_}/**/t3_{m}_*.npz',recursive=True));F=[np.load(f) for f in fs];P3=np.concatenate([f['P'] for f in F]).astype(int);B=np.concatenate([f['best'] for f in F]);H=sum(f['H'] for f in F);cnt=np.array([f['cnt'] for f in F]);miss=sorted(set(range(ns))-{int(f.split('_')[-1][:-4]) for f in fs});print(m,'모은 조각',len(fs),'/',ns,'빠진 조각',miss,'전체',cnt[0,0],'잰 것',cnt[:,1].sum(),H.tolist(),flush=True)
u=set()
for k in range(6):
    q=np.argsort(-B[:,k])[:NN];u|=set(q[B[q,k]>-1e8].tolist())
u=np.array(sorted(u),int);SEL=P3[u];EX=[(7,1),(7,2),(7,3),(7,4),(7,5),(9,1),(9,3),(9,4),(9,5)];W2=np.array([(o,c,a,b) for o in(0,1) for c in(1,2,3,4,5) for a,b in EX]);KS=(0,1,2,3,5,8,13,21,26,34,39,47);BS=16;n=len(SEL);RES=np.zeros((n,90,12,6),'float32');X0=np.zeros((n,90,10),'float32');T0=time.time()
for b in range(0,n,BS):
    sp=[spec3(p) for p in SEL[b:b+BS]];L=len(sp);CA=None
    for a,k in enumerate(KS):
        v,o,s,I,CA,_=measure(sp,W2,k,CA);RES[b:b+L,:,a]=np.stack([v[:,0],v[:,1],v[:,2],v[:,4],I[:,0],I[:,1]],1).reshape(L,90,6)
        if a==0:X0[b:b+L]=np.column_stack([o[:,2],o[:,3],o[:,4],s,v[:,6],v[:,7],I[:,2],I[:,4],v[:,8],v[:,9]]).reshape(L,90,10)
    if b%(BS*10)==0:print(b,n,round(time.time()-T0),flush=True)
np.savez_compressed(f'{O_}/f3_{m}{os.environ.get("TAG","")}.npz',IT=np.array(json.dumps(IT)),med=np.stack([f['med'] for f in F]) if 'med' in F[0] else 0,nu=F[0]['nu'] if 'nu' in F[0] else 0,P=SEL,best=B[u],res=RES,x=X0,W2=W2,H=H,cnt=cnt,miss=np.array(miss,int));print('끝',m,n,round(time.time()-T0),flush=True)
