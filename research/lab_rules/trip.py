# 통과한 두 개 조합에 항목을 하나씩 더해 세 개 조합을 전부 잰다. python trip.py R|H KR|US 조각 조각수 입력폴더 통과파일 [시험용 개수]
#  R = 교체일마다 바꾸는 방식(sim3), H = 추세가 꺾일 때까지 보유(simh). 담는 방법은 그 두 개 조합이 통과한 방법만 쓴다.
#  더하는 항목은 '모두 만족'으로 붙인다. 원래 조합도 같은 방법으로 함께 재어, 더해서 나아졌는지(수익률과 낙폭 모두)를 센다.
import sys,os,json,time,numpy as np,numba as nb
K_,m,sh,ns,Q,SF=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),sys.argv[5],sys.argv[6];ARG=(K_,m,sh,ns);LIM=int(sys.argv[7]) if len(sys.argv)>7 else 0;PY=52.1775;HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
h=open(f'{HERE}/pair.py').read().split('\nN=len(my)')[0]
if K_=='H':h=h.replace('sim3 as Z','simh as Z')
sys.argv=['x',m,'0','1'];G=dict(__name__='g',__file__=f'{Q}/x.py');exec(h,G);globals().update({k:v for k,v in G.items() if k[:2]!='__' and k not in('m','sh','ns')});assert (K_,m,sh,ns)==ARG
e=open(f'{HERE}/hold.py').read();exec(e[e.index('@nb.njit\ndef win'):e.index('wy=np.array(WY)')],globals())   # 채점 함수는 두 개 조합과 같은 것을 쓴다
SD=json.load(open(SF));assert [tuple(x) for x in SD['IT']]==IT;seed=SD['통과'];WY=[tuple(x) for x in SD['WY']]
bad=lambda t:K_=='H' and IT[t][0]=='R' and IT[t][1] in(6,7,8,9)
def ok3(p,t):                                           # 두 개 조합을 만들 때와 같은 제외: 같은 항목, 같은 팩터의 다른 칸, 같은 상태, 같은 규칙. 시장 상태 셋은 계산기가 둘까지만 받아 뺀다
    if bad(t):return False
    k,a,_=IT[t];n=0
    for x in p[:2]:
        if x<0:continue
        if x==t:return False
        kx,ax,_=IT[x];n+=kx=='S'
        if k==kx=='C' and fa[a]==fa[ax]:return False
        if k==kx and k in 'SR' and a==ax:return False
    return not(k=='S' and n==2)
TR=[(i,-1) for i in range(len(seed))]+[(i,t) for i,s in enumerate(seed) for t in range(len(IT)) if ok3(s[0],t)];TR=[TR[0]]*0+TR
o=np.random.default_rng(7).permutation(len(TR));mine=o[sh::ns]
if LIM:mine=mine[:LIM]
def rules(p,t):
    r=np.zeros(16,int);r[4]=r[14]=-1;s=0;mk=None;s0=0
    for x in p[:2]:
        if x<0:continue
        k,a,b=IT[x]
        if k=='C':mk=A[a] if mk is None else (mk|A[a] if p[2] else mk&A[a]);s0=max(s0,S0[a])
    for x in [*p[:2],t]:
        if x<0:continue
        k,a,b=IT[x]
        if k=='S':
            if s:r[14],r[15]=a,b
            else:r[4],r[5]=a,b
            s+=1
        elif k=='R':r[a]=b
        elif k=='M':r[13]|=a
    if t>=0 and IT[t][0]=='C':a=IT[t][1];mk=A[a] if mk is None else mk&A[a];s0=max(s0,S0[a])
    return (A[U] if mk is None else mk),r,s0
def setway(r,w):
    if K_=='H':r[:,0]=w[:,0];r[:,1]=w[:,1];r[:,2]=0;r[:,3]=0;r[:,7]=w[:,2];r[:,8]=w[:,3]
    else:r[:,:4]=w
wy=np.array(WY);MAXS=2400;ixm={};OUT=[];ID=[];T0=time.time();nT=nS_=0;FN=np.zeros(9,np.int64);IM=np.zeros((len(IT)+1,5));BASE={}
def go(B):                                              # B=[(두 개 조합 번호,더한 항목)] → 전략마다 v(14열)·s0·지수
    ms=[];rr=[];ss=[];kk=[];ww=[]
    for c,(i,t) in enumerate(B):
        mk,r,s=rules(seed[i][0],t);w=np.array(seed[i][2]);ms.append(mk);R_=np.repeat(r[None],len(w),0);setway(R_,wy[w]);rr.append(R_);ss.append(np.full(len(w),s));kk.append(np.full(len(w),c));ww.append(w)
    r=np.concatenate(rr);s=np.concatenate(ss).astype(int);k=np.concatenate(kk);w=np.concatenate(ww);n=len(k);AA=np.stack(ms);o=np.zeros((n,6));E=np.zeros((n,W));y=np.full((n,NY),np.nan);d=np.zeros((n,NY))
    if K_=='H':
        CA=np.full((len(B),3,W,od.shape[2]),-1,od.dtype);Z.cand(AA,np.arange(len(B))[:,None],np.zeros(len(B),int),od[:3].copy(),CA);nb.set_parallel_chunksize(12);Z.runk(CA,k,r,D,cost,s,ye,o,y,d,E);nb.set_parallel_chunksize(0)
    else:
        PP=np.full((n,6),-1);PP[:,0]=k;Z.run(AA,PP,PP,np.zeros(n,int),np.full((n,2),-1),od,r,D,cost,1,s,ye,o,y,d,E)
    v=met(E,s,ix,ye)
    for q in np.unique(s):
        if int(q) not in ixm:ixm[int(q)]=met(ix[None],np.array([q]),ix,ye)[0]
    return v,o,s,k,w,np.array([ixm[int(q)] for q in s])
def grade(v,o,I):
    k=v[:,7]>=8;S=[k]
    for q in(v[:,0]>I[:,0],v[:,1]>I[:,1],(v[:,2]>I[:,2])&(v[:,4]>I[:,4]),(o[:,2]>=30)&(o[:,4]>=5),v[:,6]>v[:,7]/2,v[:,9]>.5,v[:,8]>0):k=k&q;S.append(k)
    return S
def base(i):
    if i not in BASE:v,o,*_=go([(i,-1)]);BASE[i]=(v[:,:6].copy(),o[:,2].copy())
    return BASE[i]
b=0;last=time.time();skip=0
while b<len(mine):
    B=[];n=0
    while b<len(mine) and n<MAXS and len(B)<64:
        i,t=TR[mine[b]];b+=1;mk=rules(seed[i][0],t)[0]
        if t>=0 and IT[t][0]=='C':
            c=np.bitwise_count(mk).sum(1).max()
            if c==0 or (K_=='R' and c<5):skip+=1;continue   # 해당 종목이 가장 많은 주에도 5개가 안 되면 평균 5종목 기준을 넘을 수 없다
        B.append((i,t));n+=len(seed[i][2])
    if not B:continue
    v,o,s,k,w,I=go(B);S=grade(v,o,I);FN[:8]+=[int(x.sum()) for x in S];nT+=len(B);nS_+=len(v)
    bs=[base(i) for i,_ in B];bv=np.concatenate([x[0] for x in bs]);t_=np.array([B[c][1] for c in k]);up=(v[:,0]>bv[:,0])&(v[:,1]>bv[:,1]);FN[8]+=int((S[7]&up).sum())
    np.add.at(IM,t_,np.column_stack([np.ones(len(v)),v[:,0]-bv[:,0],v[:,1]-bv[:,1],up,S[7]&up]))
    q=S[7]&up
    if q.any():OUT.append(np.column_stack([v,o[:,2:],s,I[:,:6],bv])[q].astype('float32'));ID.append(np.column_stack([np.array([B[c][0] for c in k]),t_,w])[q].astype('int32'))
    if time.time()-last>60:last=time.time();print(b,len(mine),round(last-T0),nS_,FN.tolist(),flush=True)
np.savez_compressed(f't_{K_}{m}_{sh}.npz',v=np.concatenate(OUT) if OUT else np.zeros((0,27),'float32'),id=np.concatenate(ID) if ID else np.zeros((0,3),'int32'),FN=FN,IM=IM,cnt=np.array([len(TR),len(mine),nT,nS_,skip]))
print('끝',K_,m,sh,f'전체 {len(TR)} 이 조각 {len(mine)} 건너뜀 {skip} 전략 {nS_}',round(time.time()-T0),'초',round(nS_/(time.time()-T0)),'개/초',FN.tolist(),flush=True)
