# 상위 조합을 담는 방법 90가지 × 첫 매수일 12가지로 다시 재서 줄 세우기
import sys,numpy as np
m=sys.argv[1];src=open('w3.py').read().split('\nbad=np')[0];sys.argv=['x',m,'0','1'];exec(src)
z3=np.load(f'w3_{m}_0.npz');P3=z3['P'].astype(int);k3=z3['k'];v3=z3['v'].astype(float)
def topp(s,n):
    u=[];q=set()
    for x in np.argsort(-s):
        if not np.isfinite(s[x]) or s[x]<-1e8:break
        a=int(k3[x,0])
        if a not in q:q.add(a);u.append(a)
        if len(u)>=n:break
    return u
r53=(v3[:,2]>0)&(v3[:,1]>v3[:,8]);NN=160;SEL=sorted(set(topp(v3[:,0],NN))|set(topp(v3[:,1],NN))|set(topp(np.where(r53,v3[:,0]/-v3[:,1],-1e9),NN))|set(topp(np.where(v3[:,6]<60,v3[:,0],-1e9),NN))|set(topp(np.where(v3[:,6]<60,v3[:,1],-1e9),60))|set(topp(np.where((v3[:,6]<60)&r53,v3[:,0]/-v3[:,1],-1e9),NN)))
EX=[(7,1),(7,2),(7,3),(7,4),(7,5),(9,1),(9,3),(9,4),(9,5)];W2=[(o,c,a,b) for o in(0,1) for c in(1,2,3,4,5) for a,b in EX];NW=90;KS=(0,1,2,3,5,8,13,21,26,34,39,47);BS=16;od3=od[:2].copy();RES=np.zeros((len(SEL),NW,len(KS),6),'float32');X0=np.zeros((len(SEL),NW,10),'float32');T0=time.time();wy=np.array(W2);ixm={}
def IXM(q):
    if q not in ixm:ixm[q]=met(ix[None],np.array([q]),ix,ye)[0]
    return ixm[q]
for b in range(0,len(SEL),BS):
    g=SEL[b:b+BS];sp=[spec(P3[x]) for x in g];L=len(g);PP=np.array([s[0] for s in sp]);r=np.repeat(np.array([s[2] for s in sp]),NW,0);w=np.tile(wy,(L,1));r[:,0]=w[:,0];r[:,1]=w[:,1];r[:,2:4]=0;r[np.arange(L*NW),w[:,2]]=w[:,3];s0=np.where(PP>=0,S0[PP],0).max(1);CA=np.full((L,2,W,od.shape[2]),-1,od.dtype);Z.cand(A,PP,np.array([s_[1] for s_ in sp]),od3,CA)
    for a,k in enumerate(KS):
        for i in range(L):CA[i,:,:s0[i]+k]=-1                       # 첫 매수를 k주 미룬다(뒤로 갈수록 더 지우므로 그대로 이어 쓴다)
        s=np.repeat(s0+k,NW);t=L*NW;o=np.zeros((t,6));E=np.zeros((t,W));Z.run(CA,NW,r,D,cost,s,ye,o,np.full((t,NY),np.nan),np.zeros((t,NY)),E);v=met(E,s,ix,ye);I=np.array([IXM(int(q)) for q in s]);RES[b:b+L,:,a]=np.stack([v[:,0],v[:,1],v[:,2],v[:,4],I[:,0],I[:,1]],1).reshape(L,NW,6)
        if a==0:X0[b:b+L]=np.column_stack([o[:,2],o[:,3],o[:,4],s,v[:,6],v[:,7],I[:,2],I[:,4],v[:,8],v[:,9]]).reshape(L,NW,10)
np.savez_compressed(f'w5_{m}.npz',P=P3[SEL],sel=np.array(SEL),res=RES,x=X0,W2=wy);print(m,len(SEL),round(time.time()-T0),'지수보다 높은 조합',int((z3['up']>0).sum()),'8가지 모두',int((z3['up']==8).sum()),'낙폭까지 8가지 모두',int((z3['bo']==8).sum()))
