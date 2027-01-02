# 항목 두 개 조합 전부. python pair.py KR|US 조각 조각수 [시험용 최대 쌍 수]
#  항목 = 종목 조건 칸·신호, 종목 이동평균선 위, 소속 시장, 시장·매크로 상태(양쪽)×대응 3, 매매 규칙 32, 쉬는 달 13. 종류를 나누지 않고 하나짜리와 두 개짜리를 모두 만든다.
#  쌍마다 담는 순서·종목 수·비중·교체 주기 335가지를 모두 적용한다.
import sys,os,json,time,numpy as np,sim3 as Z
m,sh,ns=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);LM=int(sys.argv[4]) if len(sys.argv)>4 else 0;KO=sys.argv[5] if len(sys.argv)>5 else ''
H=os.path.dirname(os.path.abspath(__file__));z=dict(np.load(f'{H}/L_{m}.npz'));J=json.load(open(f'{H}/L_{m}.json'));z['st']=np.load(f'{H}/S_{m}.npz')['st'];R=J['rows'];nS=len(z['st']);U=len(R);CP=int(os.environ.get('CAP','0'));CB=os.environ.get('BAND','')
if CB:                                                  # BAND='하한 상한'(한국 억원, 미국 억 달러): 그 주 시총이 하한 초과·상한 이하인 종목만(2026-12-31 차니가 정한 구간). 입력은 FULL=1 로 만든 것
    N_=z['C'].shape[1];z['U']=z['U'].copy();BD_=CB in J.get('bd',[])        # BAND=KOSPI|KOSDAQ|SP500|NASDAQ 면 시총 구간이 아니라 그 시장의 종목만(입력은 시총 하한이 있는 것)
    if BD_:z['U']&=z['bd'][J['bd'].index(CB)]
    else:lo_,hi_=map(float,CB.split());g=np.zeros((len(z['U']),z['U'].shape[1]*64),bool);g[:,:N_]=(z['M']>lo_)&(z['M']<=hi_);z['U']&=np.packbits(g,axis=1,bitorder='little').view('uint64')
    z['A']=z['A']&z['U'][None];z['A'][[i for i,q in enumerate(R) if q[0]==('board' if BD_ else 'size')]]=0;u=np.unpackbits(z['U'].view('uint8'),axis=1,bitorder='little')[:,:N_].astype(bool);x=z['od'].astype(int);g=(x>=0)&u[np.arange(len(u))[None,:,None],np.maximum(x,0)];o=np.argsort(~g,axis=2,kind='stable');z['od']=np.where(np.take_along_axis(g,o,2),np.take_along_axis(x,o,2),-1)[:,:,:int(g.sum(2).max())].astype(z['od'].dtype);print('구간',CB,'주별 종목 수 평균·처음·끝',round(float(u.sum(1).mean())),int(u[0].sum()),int(u[-1].sum()),z['od'].shape,flush=True)
if CP:                                                  # CAP=1~10: 시장 전체를 시총 순으로 10등분한 칸 하나만 대상으로(1 = 가장 작은 10%). 입력은 FULL=1 로 만든 것
    k=[i for i,q in enumerate(R) if q[0]=='size'];assert len(k)==10;z['U']=z['A'][k[CP-1]].copy();z['A']=z['A']&z['U'][None];z['A'][k]=0;N_=z['C'].shape[1];u=np.unpackbits(z['U'].view('uint8'),axis=1,bitorder='little')[:,:N_].astype(bool);x=z['od'].astype(int);g=(x>=0)&u[np.arange(len(u))[None,:,None],np.maximum(x,0)];o=np.argsort(~g,axis=2,kind='stable');z['od']=np.where(np.take_along_axis(g,o,2),np.take_along_axis(x,o,2),-1)[:,:,:int(g.sum(2).max())].astype(z['od'].dtype);print('시총 칸',CP,'평균 종목',round(float(u.sum(1).mean())),z['od'].shape,flush=True)
A=np.concatenate([z['A'],z['U'][None]]);S0=np.append(z['s0'].astype(int),0);ye=z['ye'].astype(int);NY=len(ye);W=A.shape[1];od=z['od'];cost=float(z['cost']);D=Z.pack(z);ix=z['ix'].astype(float)
WY=[(o,c,w,e) for c in range(1,6) for o in(0,1) for w in range(6) for e in range(5)]+[(o,0,w,e) for w in range(6) for o in((0,1) if w==5 else (0,)) for e in range(5)];NW=len(WY);assert NW==335
dup={i for i in range(U) for k in range(i) if np.array_equal(A[i],A[k])};C=[i for i in range(U) if i not in dup and A[i].any()];fid=[r[0] if r[0] not in('신호','ma') else f'{r[0]}{i}' for i,r in enumerate(R)]
IT=[('C',i,0) for i in C]+[('S',g,a) for g in range(2*nS) for a in(1,2,3)]+[('R',k,v) for k,x in((6,7),(7,6),(8,5),(9,6),(10,5),(11,4),(12,6)) for v in range(1,x)]+[('M',1<<i,0) for i in range(12)]+[('M',0b1111110000&~(1<<10),0)]
kd=np.array(['CSRM'.index(t[0]) for t in IT]);a1=np.array([t[1] for t in IT]);n=len(IT);i,j=np.triu_indices(n,1);ki,kj=kd[i],kd[j];same=(ki==kj)&(((ki==1)|(ki==2))&(a1[i]==a1[j]))          # 같은 상태의 다른 대응, 같은 규칙의 다른 값은 하나가 다른 하나를 덮으므로 뺀다
fa=np.unique(fid+['_'],return_inverse=True)[1];sf=np.zeros(len(i),bool);cc=(ki==0)&(kj==0);sf[cc]=fa[a1[i[cc]]]==fa[a1[j[cc]]]
k=~same&~sf;P=np.concatenate([np.stack([i[k],j[k],np.zeros(k.sum(),int)],1),np.stack([i[cc],j[cc],np.ones(cc.sum(),int)],1),np.stack([np.arange(n),np.full(n,-1),np.zeros(n,int)],1),[[-1,-1,0]]])
KN={(0,0,0):'종목조건×종목조건(모두 만족)',(0,0,1):'종목조건×종목조건(하나라도)',(0,1,0):'종목조건×매크로·지수',(0,2,0):'종목조건×매매규칙',(0,3,0):'종목조건×쉬는 달',(1,1,0):'매크로·지수×매크로·지수',(1,2,0):'매크로·지수×매매규칙',(1,3,0):'매크로·지수×쉬는 달',(2,2,0):'매매규칙×매매규칙',(2,3,0):'매매규칙×쉬는 달',(3,3,0):'쉬는 달×쉬는 달'}
kn=lambda p:'아무 조건 없음' if p[0]<0 else '하나만' if p[1]<0 else KN[(kd[p[0]],kd[p[1]],p[2])]
KT=np.array(sorted(set(KN.values()))+['하나만','아무 조건 없음']);code={v:i for i,v in enumerate(KT)};pk=np.where(P[:,0]<0,code['아무 조건 없음'],code['하나만']);q=P[:,1]>=0;tb=np.full((4,4,2),-1)
for (a,b,c),v in KN.items():tb[a,b,c]=code[v]
pk[q]=tb[kd[P[q,0]],kd[P[q,1]],P[q,2]]
# 모두 만족하는 종목이 한 번도 없는 쌍은 성적 자체가 없다
def spec(p):
    PP=np.full(6,-1);r=np.zeros(16,int);r[4]=r[14]=-1;c=0;s=0
    for t in p[:2]:
        if t<0:continue
        k,a,b=IT[t]
        if k=='C':PP[c]=a;c+=1
        elif k=='S':
            if s:r[14],r[15]=a,b
            else:r[4],r[5]=a,b
            s+=1
        elif k=='R':r[a]=b
        else:r[13]|=a
    if not c:PP[0]=U
    return PP,p[2],r
q=np.flatnonzero((pk==code['종목조건×종목조건(모두 만족)']));X=np.full((len(q),6),-1);X[:,0]=a1[P[q,0]];X[:,1]=a1[P[q,1]];av=Z.avg(A,X,X,np.zeros(len(q),int),np.full((len(q),2),-1),np.where(X>=0,S0[X],0).max(1),1);ok=np.ones(len(P),bool);ok[q[av<=0]]=False
cnt={v:[int((pk==c).sum()),int(((pk==c)&ok).sum())] for v,c in code.items()};P,pk=P[ok],pk[ok];o=np.random.default_rng(20261231).permutation(len(P));P,pk=P[o],pk[o]
if sh==0:print(m,'항목',n,{t:int((kd=='CSRM'.index(t)).sum()) for t in 'CSRM'},'겹치는 줄',sorted(dup),'쌍',len(P),cnt,flush=True)
my=np.arange(sh,len(P),ns)
if KO:my=np.flatnonzero(np.isin(pk,[code[x] for x in KO.split(',')]))[sh::ns]
if LM:my=my[:LM]
IX={}
def index(s):
    if s not in IX:
        a,b=np.zeros(NY),np.zeros(NY);c,d=Z.score(ix,s,ye,a,b);IX[s]=(c,d,a,b)
    return IX[s]
N=len(my);F=np.zeros((N,8),'float32');CM=np.full((N,NY),np.nan,'float32');YM=CM.copy();MD=CM.copy();WC=np.zeros((len(KT),NW,3));K=300;TP={'수익':[],'수익·낙폭 모두':[],'5종목 이상 수익':[],'5종목 이상 수익·낙폭 모두':[]};PT={};rl=np.zeros((NW,4),int);rl[:]=WY;T0=time.time();BS=8
for b in range(0,N,BS):
    g=my[b:b+BS];sp=[spec(P[x]) for x in g];L=len(g);PP=np.repeat(np.array([s[0] for s in sp]),NW,0);r=np.repeat(np.array([s[2] for s in sp]),NW,0);r[:,:4]=np.tile(rl,(L,1));s=np.where(PP>=0,S0[PP],0).max(1);t=len(PP);o=np.zeros((t,6));y=np.full((t,NY),np.nan);d=np.zeros((t,NY))
    Z.run(A,PP,PP,np.repeat(np.array([s_[1] for s_ in sp]),NW),np.full((t,2),-1),od,r,D,cost,1,s,ye,o,y,d,np.zeros((0,W)))
    I=np.array([index(int(x))[:2] for x in s[::NW]]);e=o[:,0].reshape(L,NW)-I[:,:1];w=e>0;dd=o[:,1].reshape(L,NW);bo=w&(dd>I[:,1:]);nn=o[:,4].reshape(L,NW)
    F[b:b+L]=np.stack([w.mean(1),bo.mean(1),np.median(e,1),np.median(dd,1),nn[:,300:].mean(1),e.max(1),(w&(nn>=5)).mean(1),(bo&(nn>=5)).mean(1)],1)
    yr=(ye[None]-s[:,None])/52.1775;yy=np.where(yr>0,y,np.nan)
    with np.errstate(all='ignore'):
        cg=(np.maximum(yy,1e-9)**(1/np.maximum(yr,.25))-1)*100;nx=np.full_like(yy,np.nan);nx[:,1:]=(yy[:,1:]/np.maximum(yy[:,:-1],1e-12)-1)*100
        h=yr[:,:]>=1;cg[~h]=np.nan;C3=lambda v:v.reshape(L,NW,NY);CM[b:b+L]=np.median(C3(cg),1);YM[b:b+L]=C3(nx).mean(1);MD[b:b+L]=np.median(C3(d),1)
    for c in range(L):WC[pk[g[c]]]+=np.stack([np.ones(NW),w[c],bo[c]],1)
    ids=np.repeat(g,NW)*NW+np.tile(np.arange(NW),L);E=e.ravel();B_=bo.ravel();n5=nn.ravel()>=5;row=lambda i:[float(E[i]),int(ids[i]),*[round(float(v),3) for v in o[i]],*[round(float(v),2) for v in I[i//NW]]]
    for nm,mk in(('수익',True),('수익·낙폭 모두',B_),('5종목 이상 수익',n5),('5종목 이상 수익·낙폭 모두',B_&n5)):
        v=np.where(mk,E,-99.);a=TP[nm];lo=a[-1][0] if len(a)>=K else 0.;q=np.flatnonzero(v>lo)
        if len(q):a+=[row(i) for i in q[np.argsort(-v[q])[:K]]];a.sort(key=lambda u:-u[0]);del a[K:]
    for k in range(1,NY):                                   # 해마다 그때까지 성적만 보고 고르기(5년 이상, 5종목 이상)
        yrs=yr[:,k-1];g5=(yrs>=5)&n5
        if not g5.any():continue
        v0=np.where(g5,cg[:,k-1],-9.);dk=np.maximum(-d[:,k-1],1)
        for nm,v in(('수익',v0),('수익÷낙폭',np.where(g5,cg[:,k-1]/dk,-9.)),('낙폭 30% 이내 수익',np.where(d[:,k-1]>-30,v0,-9.))):
            a=PT.setdefault(f'{nm}|{k}',[]);lo=a[-1][0] if len(a)>=100 else -9.;q=np.flatnonzero(v>lo)
            if len(q):q=q[np.argsort(-v[q])[:100]];a+=[(float(v[i]),float(nx[i,k]),int(ids[i])) for i in q];a.sort(reverse=True);del a[100:]
    if b==0:T1=time.time()
    if b%(BS*200)==0:print(b,N,round(time.time()-T0),flush=True)
print("속도",KO,round((N-BS)*NW/max(time.time()-T1,.01)),flush=True) if N>BS else 0
T_=f'c{CP}_' if CP else ''
np.savez_compressed(f'p_{T_}{m}_{sh}.npz',my=my,P=P[my],pk=pk[my],F=F,CM=CM,YM=YM,MD=MD,WC=WC);json.dump(dict(top=TP,pick=PT,cnt=cnt,KT=list(KT),IT=IT,ix=[[int(s),*[list(map(float,v)) if np.ndim(v) else float(v) for v in x]] for s,x in IX.items()],n=len(P)),open(f'p_{T_}{m}_{sh}.json','w'),ensure_ascii=False);print('끝',m,sh,N,round(time.time()-T0),round(N*NW/(time.time()-T0)),flush=True)
