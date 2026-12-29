# 전부 돌린다: python run.py KR 폴더 [시작 묶음] — 끊기면 이어서. 결과 Y_{tag}.npy(int16 [조합,105,해,5]) X_{tag}.npy(float32 [조합,105,8])
import sys,os,time,numpy as np,fast as F
tag,out=sys.argv[1:3];A,big,cn,M,G,O,C,FF,dead,yr,ix,cost,D=F.load(tag,out);K=np.load(f'{out}/K_{tag}.npz');L=[K[k] for k in sorted(k for k in K if k[0]=='n') if len(K[k])];n=sum(map(len,L))+1;P=np.full((n,6),-1);i=1 # 0번 = 조건 없음(대상 종목 전부)
for a in L:P[i:i+len(a),:a.shape[1]]=a;i+=len(a)
np.save(f'{out}/P_{tag}.npy',P);ny=int(yr[-1])+1;reg,bm=F.regs(ix);NS=np.array([x[1] for x in F.HN]);fy,fx,fd=(f'{out}/{k}_{tag}.npy' for k in 'YXN');new=not os.path.exists(fd)
mk=lambda f,t,s:np.lib.format.open_memmap(f,'w+' if new else 'r+',dtype=t,shape=s) if new else np.lib.format.open_memmap(f,'r+')
Y=mk(fy,'int16',(n,105,ny,5));X=mk(fx,'float32',(n,105,8));a=0 if new else int(np.load(fd));T=time.time();B=2000;o=np.random.default_rng(1).permutation(n)
while a<n:
    g=o[a:a+B];y=np.zeros((len(g),105,ny,5),'int16');x=np.zeros((len(g),105,8),'float32');F.work(P[g],A,big,cn,M,G,O,C,FF,dead,yr,ny,cost,reg,bm,NS,y,x);s=np.argsort(g);Y[g[s]]=y[s];X[g[s]]=x[s];a+=len(g);Y.flush();X.flush();np.save(fd,a);print(tag,a,'/',n,round(time.time()-T),'초',flush=True)
print('끝')
