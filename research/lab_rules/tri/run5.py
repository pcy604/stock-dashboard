# 다섯·여섯 개 조합: 씨앗(네·다섯 개 조합)에 항목 하나를 '모두 만족'으로 더한 모든 경우를 담는 방법 8가지로.
#  씨앗 고르기: python run5.py seed 조각폴더 나갈파일 [견줄 f3파일]      앞 단계 조각에 남은 상위 가운데, 담는 방법 8가지 모두에서 수익률(전체·최근 5년·최근 3년)과 최대 낙폭이 지수보다 나은 것만
#  재기:        python run5.py 조각 조각수 씨앗파일 [시험용 씨앗 수]
import sys,os,glob;exec(open(os.path.dirname(os.path.abspath(__file__))+'/core3.py').read());n=len(IT)
if sys.argv[1]=='seed':
    fs=sorted(glob.glob(f'{sys.argv[2]}/**/t3_{m}_*.npz',recursive=True));P_=np.concatenate([np.load(f)['P'] for f in fs]).astype(int);P_=np.unique(P_,axis=0);T0=time.time();ck=np.zeros((len(P_),3),int);print('조각',len(fs),'남은 상위',len(P_),flush=True)
    if len(sys.argv)>4:f=np.load(sys.argv[4]);assert json.loads(str(f['IT']))==json.loads(json.dumps(IT,default=int)),'조건 번호가 다르다'
    for b in range(0,len(P_),32):
        g=P_[b:b+32];v,o,s,I,_,_=measure([spec3(p) for p in g],W8);c,ok,be=crit(v,o,s,I);r=lambda x:x.reshape(len(g),8).sum(1);ck[b:b+len(g)]=np.stack([r(be),r(be&(v[:,1]>I[:,1])),r(c[:,2]>-1e8)],1)
    print('담는 방법 8가지 모두: 수익률',int((ck[:,0]==8).sum()),'+낙폭',int((ck[:,1]==8).sum()),'+최근 5·3년',int((ck[:,2]==8).sum()),round(time.time()-T0),'초',flush=True);np.savez_compressed(sys.argv[3],P=P_[ck[:,2]==8].astype('int16'),ck=ck,nall=len(P_));sys.exit()
sh,ns=int(sys.argv[1]),int(sys.argv[2]);SD=np.load(sys.argv[3])['P'].astype(np.int64);LIM=int(sys.argv[4]) if len(sys.argv)>4 else 0;SD=SD[np.random.default_rng(11).permutation(len(SD))]
CP_=np.ones((n,n),bool);CP_[np.arange(n),np.arange(n)]=False;CP_&=~((kd3[:,None]==0)&(kd3[None]==0)&(f3[:,None]==f3[None]));CP_&=~((kd3[:,None]==kd3[None])&((kd3==1)|(kd3==2))[:,None]&(a3[:,None]==a3[None]))
def canon(p):                                           # 순서만 다른 같은 조합을 하나로: 모두 만족 = 정렬, 또는 = (둘 정렬, 나머지 정렬)
    x=[int(v) for v in(p[0],p[1],*p[3:])];return (1,*sorted(x[:2]),*sorted(x[2:])) if p[2] else (0,*sorted(x))
RK={canon(p):i for i,p in enumerate(SD)};assert len(RK)==len(SD)
def more(q):                                            # 씨앗 q 에 더할 항목. 같은 조합이 다른 씨앗에서도 나오면 번호가 가장 작은 씨앗에서만 잰다
    p=SD[q];x=[int(v) for v in(p[0],p[1],*p[3:])];k=np.logical_and.reduce([CP_[v,USE] for v in x]);
    if sum(kd3[v]==1 for v in x)==2:k=k&(kd3[USE]!=1)
    o=[]
    for t in USE[k]:
        t=int(t);dup=False
        for d in range(2 if p[2] else 0,len(x)):          # '또는' 두 개는 빼면 다른 종류라 씨앗이 될 수 없다
            y=x[:d]+x[d+1:]+[t];c=(1,*sorted(y[:2]),*sorted(y[2:])) if p[2] else (0,*sorted(y))
            if RK.get(c,1<<60)<q:dup=True;break
        if not dup:o.append(t)
    return o
if __name__=='__main__':
    mine=np.arange(len(SD))[sh::ns]
    if LIM:mine=mine[:LIM]
    BS=32;K=400;H=np.zeros((9,3),np.int64);TP=[[] for _ in range(6)];lo=np.full(6,-1e8);T0=time.time();last=T0;N=0;buf=[];print(m,'씨앗',len(SD),SD.shape,'이 조각',len(mine),flush=True)
    def flush(B):
        global N
        sp=[spec3(p) for p in B];L=len(B);v,o,s,I,_,_=measure(sp,W8);c,ok,be=crit(v,o,s,I);x=be.reshape(L,8).sum(1);y=(be&(v[:,1]>I[:,1])).reshape(L,8).sum(1);H[:,0]+=np.bincount(x,minlength=9);H[:,1]+=np.bincount(y,minlength=9);H[0,2]+=int(ok.reshape(L,8).any(1).sum());b=c.reshape(L,8,6).max(1);N+=L
        for k in range(6):
            for a in np.flatnonzero(b[:,k]>lo[k]):TP[k].append((float(b[a,k]),tuple(B[a]),b[a]))
            if len(TP[k])>2*K:TP[k].sort(key=lambda u:-u[0]);del TP[k][K:];lo[k]=TP[k][-1][0]
    for c_,q in enumerate(mine):
        buf+=[(*(int(v) for v in SD[q]),t) for t in more(q)]
        while len(buf)>=BS:flush(buf[:BS]);buf=buf[BS:]
        if time.time()-last>60:last=time.time();print(c_,len(mine),N,round(last-T0),round(N/(last-T0)),'조합/초',flush=True)
    if buf:flush(buf)
    D_={}
    for k in range(6):
        for u in sorted(TP[k],key=lambda u:-u[0])[:K]:D_[u[1]]=u[2]
    P5=np.array(list(D_),int).reshape(-1,SD.shape[1]+1);np.savez_compressed(f't3_{m}_{sh}.npz',P=P5,best=np.array([D_[tuple(p)] for p in P5.tolist()],'float32').reshape(-1,6),H=H,cnt=np.array([-1,N]));print('끝',m,sh,N,round(time.time()-T0),'초',round(N/(time.time()-T0)),'조합/초',H.tolist(),flush=True)
