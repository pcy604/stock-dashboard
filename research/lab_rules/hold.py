# 추세가 꺾일 때까지 보유하는 방식으로 두 개 조합 전부. python hold.py KR|US 조각 조각수 입력폴더 [시험용 쌍 수]
import sys,os,json,time,numpy as np,numba as nb
m,sh,ns,Q=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4];ARG=(sh,ns);LIM=int(sys.argv[5]) if len(sys.argv)>5 else 0;PY=52.1775;HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
src=open(f'{HERE}/pair.py').read().split('\nN=len(my)')[0].replace('sim3 as Z','simh as Z');sys.argv=['x',m,'0','1'];G=dict(__name__='g',__file__=f'{Q}/x.py');exec(src,G);globals().update({k:v for k,v in G.items() if k[:2]!='__' and k not in('m','sh','ns','Q','LIM')});assert (sh,ns)==ARG   # 조각 번호를 덮어쓰지 않게(12-31: 덮어써서 조각마다 전체를 돌았다)
bad=np.array([t[0]=='R' and t[1] in(6,7,8,9) for t in IT]);k=~((P[:,:2]>=0)&bad[np.maximum(P[:,:2],0)]).any(1);my=np.flatnonzero(k)[sh::ns]
if LIM:my=my[:LIM]
SL=[(a,0) for a in range(1,6)];WY=[(o,c,a,b) for o in(0,1) for c in range(1,6) for a,b in SL];NW=len(WY);assert NW==50   # 2026-12-31 차니: RS 는 뺀다 — 담는 순서(RS 높은 순)와 매도(RS 미만) 둘 다. 매도는 고점 대비 10·15·20·25·30%만
@nb.njit
def win(e,a):                                           # a 부터 끝까지 연수익률·최대 낙폭
    y=(len(e)-1-a)/PY;b=e[-1]/e[a] if e[a]>0 else 0.;p=0.;d=0.
    for t in range(a,len(e)):p=max(p,e[t]);d=min(d,e[t]/p-1)
    return ((b**(1/y)-1)*100 if b>0 else -100.),d*100
@nb.njit(parallel=True)
def met(EQ,s0,ix,ye):                                   # 0 전체수익 1 전체낙폭 2·3 최근5년 4·5 최근3년 6 이긴 해 7 해 수 8 가장 좋은 해 뺀 초과(연 %p) 9 5년 들고 있을 때 지수를 이긴 비율
    n,W=EQ.shape;o=np.full((n,10),np.nan);h=int(round(5*PY))
    for g in nb.prange(n):
        e=EQ[g];s=s0[g];o[g,0],o[g,1]=win(e,s);o[g,2],o[g,3]=win(e,max(s,W-1-h));o[g,4],o[g,5]=win(e,max(s,W-1-int(round(3*PY))))
        a=s;w=0;c=0;le=0.;li=0.;bd=-1e9;be=0.;bi=0.
        for k in range(len(ye)):
            if ye[k]<=a or (c==0 and ye[k]-a<PY/4):continue
            x=np.log(max(e[ye[k]],1e-12)/max(e[a],1e-12));i=np.log(ix[ye[k]]/ix[a]);a=ye[k];c+=1;w+=x>i;le+=x;li+=i
            if x-i>bd:bd=x-i;be=x;bi=i
        o[g,6]=w;o[g,7]=c
        if c>1:o[g,8]=(np.exp((le-be)/(c-1))-np.exp((li-bi)/(c-1)))*100
        q=0;r=0
        for t in range(s,W-h):r+=1;q+=e[t+h]/max(e[t],1e-12)>ix[t+h]/ix[t]
        if r:o[g,9]=q/r
    return o
wy=np.array(WY);BS=8;od3=od[:3].copy();CA=np.full((BS,3,W,od.shape[2]),-1,od.dtype);OUT=[];ID=[];T0=time.time();ixm={};N=len(my);F=np.zeros((N,6),'float32');WC=np.zeros((len(KT),NW,3));FN=np.zeros(9,np.int64);FP=np.zeros(9,np.int64);PT={}
for b in range(0,N,BS):
    g=my[b:b+BS];sp=[spec(P[x]) for x in g];L=len(g);PP=np.repeat(np.array([s[0] for s in sp]),NW,0);r=np.repeat(np.array([s[2] for s in sp]),NW,0);w=np.tile(wy,(L,1));r[:,0]=w[:,0];r[:,1]=w[:,1];r[:,2]=0;r[:,3]=0;r[:,7]=w[:,2];r[:,8]=w[:,3];s=np.where(PP>=0,S0[PP],0).max(1);t=len(PP);o=np.zeros((t,6));E=np.zeros((t,W));y=np.full((t,NY),np.nan);d=np.zeros((t,NY))
    Z.cand(A,PP[::NW],np.array([s_[1] for s_ in sp]),od3,CA[:L]);nb.set_parallel_chunksize(10);Z.run(CA[:L],NW,r,D,cost,s,ye,o,y,d,E);nb.set_parallel_chunksize(0);v=met(E,s,ix,ye);assert np.allclose(v[:,:2],o[:,:2],atol=1e-6)
    for q in np.unique(s):
        if q not in ixm:ixm[int(q)]=met(ix[None],np.array([q]),ix,ye)[0]
    I=np.repeat(np.array([ixm[int(q)] for q in s[::NW]]),NW,0);up=v[:,0]>I[:,0];bo=up&(v[:,1]>I[:,1]);n5=o[:,4]>=5;C2=lambda x:x.reshape(L,NW);nbr=np.repeat(C2(up).mean(1),NW)
    F[b:b+L]=np.stack([C2(up).mean(1),C2(bo).mean(1),np.median(C2(v[:,0]-I[:,0]),1),np.median(C2(v[:,1]),1),C2(up&n5).mean(1),C2(bo&n5).mean(1)],1)
    for c in range(L):WC[pk[g[c]]]+=np.stack([np.ones(NW),C2(up)[c],C2(bo)[c]],1)
    k=v[:,7]>=8;S=[k]
    for q in(up,v[:,1]>I[:,1],(v[:,2]>I[:,2])&(v[:,4]>I[:,4]),(o[:,2]>=30)&n5,v[:,6]>v[:,7]/2,v[:,9]>.5,v[:,8]>0,nbr>.5):k=k&q;S.append(k)
    FN+=[int(x.sum()) for x in S];FP+=[int(C2(x).any(1).sum()) for x in S];k=S[4];ids=np.repeat(g,NW)*NW+np.tile(np.arange(NW),L);OUT.append(np.column_stack([v,o[:,2:],nbr,s,I[:,:6]])[k].astype('float32'));ID.append(ids[k])
    yr=(ye[None]-s[:,None])/PY;yy=np.where(yr>0,y,np.nan)
    with np.errstate(all='ignore'):cg=(np.maximum(yy,1e-9)**(1/np.maximum(yr,.25))-1)*100;nx=np.full_like(yy,np.nan);nx[:,1:]=(yy[:,1:]/np.maximum(yy[:,:-1],1e-12)-1)*100
    for k in range(1,NY):                                   # 해마다 그때까지 성적만 보고 고르기(5년 이상, 5종목 이상)
        q5=(yr[:,k-1]>=5)&n5&np.isfinite(cg[:,k-1])&np.isfinite(nx[:,k])
        if not q5.any():continue
        v0=np.where(q5,cg[:,k-1],-9.);dd=d[:,k-1]
        for nm,u in(('수익',v0),('수익÷낙폭',np.where(q5,cg[:,k-1]/np.maximum(-dd,1),-9.)),('낙폭 30% 이내 수익',np.where(dd>-30,v0,-9.))):
            a=PT.setdefault(f'{nm}|{k}',[]);lo=a[-1][0] if len(a)>=100 else -9.;q=np.flatnonzero(u>lo)
            if len(q):q=q[np.argsort(-u[q])[:100]];a+=[(float(u[i]),float(nx[i,k]),int(ids[i])) for i in q];a.sort(reverse=True);del a[100:]
    if b%(BS*100)==0:print(b,N,round(time.time()-T0),sum(map(len,ID)),flush=True)
np.savez_compressed(f'h_{m}_{sh}.npz',id=np.concatenate(ID),v=np.concatenate(OUT),my=my,P=P[my],pk=pk[my],F=F,WC=WC,FN=FN,FP=FP);u=np.unique(np.concatenate(ID)//NW);need=set(map(int,u))|{x[2]//NW for a in PT.values() for x in a}
json.dump(dict(쌍=N,IT=IT,WY=WY,NW=NW,KT=list(map(str,KT)),P={a:[int(x) for x in P[a]] for a in need},pick=PT,지수={k:list(map(float,x)) for k,x in ixm.items()}),open(f'h_{m}_{sh}.json','w'),ensure_ascii=False);print('끝',m,sh,N,round(time.time()-T0),round(N*NW/(time.time()-T0)),FN.tolist(),FP.tolist(),flush=True)
