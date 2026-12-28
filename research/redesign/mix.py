# 종목 조건과 운용 조건을 한 번에 뽑는 시험(사전등록 docs/research/2026-12-28_통합무작위_사전등록.md). python mix.py KR|US 씨앗 초 [가짜번호]
# 폴더: 환경변수 S 아래 rw(P·L), rr(X·K), mx(W)
import sys,os,json,time,numpy as np,numba as nb,pandas as pd
S=os.environ['S'];m=sys.argv[1];ui={'KR':2,'US':0}[m];z=np.load(f'{S}/rw/P_{m}.npz');O,LC,t0=z['O'],z['LC'],int(z['t0']);L=np.load(f'{S}/rw/L_{m}.npy').astype(float);x_=np.load(f'{S}/rr/X_{m}_{ui}.npz');B=x_['B'];I=json.load(open(f'{S}/rr/X_{m}_{ui}.json'));NB=I['NB'];F=I['F']
w_=np.load(f'{S}/mx/W_{m}.npz');U,M,SG,XD,br,RS,RI,MC,HI,WM=(w_[k] for k in('U','M','SG','X','br','rs','rsi','macd','hi','wm'))
T,N=O.shape;W=T-t0-1;D=pd.DatetimeIndex(z['D']);b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;yr=np.asarray(D[t0+1:].year);yi=(yr-yr[0]).astype(np.int64);NY=int(yi.max())+1;COST={'KR':.005,'US':.003}[m]
fin=O>0;last=np.array([np.flatnonzero(f).max() if f.any() else -1 for f in fin.T]);px=pd.Series(z['px']);MON=np.asarray(D.month)
A=C=None
def orders(fake=0):
    global A,C,B,RS
    K=np.load(f'{S}/rr/K_{m}_{ui}.npy',mmap_mode='r');n=K.shape[1];A=np.empty((24,n,N),'int16');C=np.empty((24,n),'int32')
    for k in range(23):q=np.where(np.isfinite(K[k]),K[k],9.);A[k]=np.argsort(q,axis=1,kind='stable');C[k]=(q<9).sum(1)
    A[23]=np.argsort(np.random.default_rng(0).random((n,N)),axis=1);C[23]=N
# P: 숫자 규칙 묶음. 순서는 PN 과 같다
PN=('n','w0','cap','new','adds','astep','asize','R','fill','order','ofk','stop','trail','target','hold','dma','wma','rs','macd','rsi','hi','rank','cond','act')
@nb.njit(cache=True)
def run(ok,key,rev,P,mk,ho,A,C,O,LC,L,XD,RS,RI,MC,HI,WM,last,t0,W,cost,res,info):
    n=int(P[0]);w0,cap,nw,ad,ast,asz=P[1],P[2],int(P[3]),int(P[4]),P[5],P[6];R=int(P[7]);fill=P[8]>0;st,tr,tg,hd,dm,wm_,rx,mc,ri,hi,rk,cx,act=P[11],P[12],P[13],int(P[14]),int(P[15]),int(P[16]),P[17],P[18]>0,P[19],P[20],P[21],P[22]>0,P[23]>0
    TT=min(R,4);res[:]=0.;N=O.shape[1];Mx=int(min(max(n*max(1.,rk),n),250));pk=np.empty(Mx,np.int64);id_=np.empty(n,np.int64);w=np.empty(n);ep=np.empty(n);pe=np.empty(n);lv=np.empty(n);age=np.empty(n);due=np.zeros(n,np.bool_);sell=0;hold=0.;inv=0.;turn=0.;info[:]=0.
    for s in range(TT):
        id_[:]=-1;w[:]=0.;cash=1.;v0=1.;off=s*(R//TT);c=0
        for q in range(W):
            u=t0+1+q;rv=q%R==off or q==0;tot=cash
            for i in range(n):
                j=id_[i]
                if j>=0:
                    p=O[u,j];r=(p if p>0 else LC[u,j])/LC[u-1,j];w[i]*=r if np.isfinite(r) else 1.;tot+=w[i]
            if rv:
                c=0;nv=C[key,q]
                for a in range(N):
                    j=A[key,q,nv-1-a] if (rev and a<nv) else A[key,q,a]
                    if ok[q,j]:
                        pk[c]=j;c+=1
                        if c==Mx:break
            can=mk[u-1] and ho[u]
            for i in range(n):
                j=id_[i]
                if j<0:continue
                age[i]+=1;k=u>last[j]
                if not k and O[u,j]>0:
                    pc=LC[u-1,j]
                    k=(not ho[u]) or (act and not mk[u-1]) or due[i] or (tg>0 and pc>=ep[i]*(1+tg)) or (hd>0 and age[i]>=hd) or (wm_>=0 and WM[wm_,u-1,j]) or (rx>0 and RS[u-1,j]<rx) or (mc and MC[u-1,j]) or (ri>0 and RI[u-1,j]>ri) or (hi>0 and HI[u-1,j]<-hi) or (cx and rv and not ok[q,j])
                    if not k and rk>0 and rv:
                        k=True
                        for a in range(min(c,int(n*rk))):
                            if pk[a]==j:k=False;break
                if k:cash+=w[i]*(1-cost);turn+=w[i]/tot;id_[i]=-1;w[i]=0.;sell+=1
            if rv and cap<1:
                for i in range(n):
                    if id_[i]>=0 and w[i]>cap*tot and O[u,id_[i]]>0:d=w[i]-cap*tot;cash+=d*(1-cost);turn+=d/tot;w[i]-=d
            if can and ad>0:
                for i in range(n):
                    j=id_[i]
                    if j>=0 and lv[i]<=ad and O[u,j]>0 and LC[u-1,j]>=ep[i]*(1+ast*lv[i]) and w[i]<cap*tot:
                        a=min(asz*w0*tot,cash/(1+cost),cap*tot-w[i])
                        if a>1e-6*tot:cash-=a*(1+cost);w[i]+=a;lv[i]+=1
            if can and (rv or fill):
                a=0;g=0
                for i in range(n):
                    if id_[i]>=0:continue
                    if g>=nw:break
                    while a<c and a<n:
                        j=pk[a];a+=1
                        if not O[u,j]>0 or not ok[q,j]:continue
                        h=False
                        for e in range(n):
                            if id_[e]==j:h=True;break
                        if h:continue
                        y=min(w0*tot,cash/(1+cost))
                        if y>.002*tot:cash-=y*(1+cost);id_[i]=j;w[i]=y;ep[i]=pe[i]=O[u,j];lv[i]=1;age[i]=0;due[i]=False;g+=1
                        break
            v=cash;h_=0
            for i in range(n):
                j=id_[i]
                if j<0:continue
                p=O[u,j] if O[u,j]>0 else LC[u,j];f=np.inf
                if O[u,j]>0 and L[u,j]>0:
                    x=max(ep[i]*(1-st) if st>0 else 0.,pe[i]*(1-tr) if tr>0 else 0.)
                    if x>0 and L[u,j]<=x:f=min(p,x)
                if dm>=0:
                    x=XD[dm,u,j]
                    if x>0 and O[u,j]>0:f=min(f,p*min(x,1.5))
                    elif x<0:due[i]=True
                if f<np.inf:y=w[i]*f/p*(1-cost);cash+=y;v+=y;id_[i]=-1;w[i]=0.;sell+=1;turn+=y/tot;continue
                r=LC[u,j]/p;w[i]*=r if np.isfinite(r) else 1.;v+=w[i];h_+=1
                if LC[u,j]>pe[i]:pe[i]=LC[u,j]
            hold+=h_;inv+=1-cash/v;res[q]+=(v/v0-1)/TT;v0=v
    info[0]=sell;info[1]=hold/W/TT;info[2]=inv/W/TT;info[3]=turn/TT/(W/52.)
@nb.njit(cache=True)
def mask(Bf,lo,hi,sg,Uo,Mo,fl,cl,out):
    n,N=Uo.shape;k=Bf.shape[0];s=sg.shape[0];cn=np.zeros(n)
    for q in range(n):
        for j in range(N):
            g=Uo[q,j] and Mo[q,j]>=fl and Mo[q,j]<cl
            for i in range(k):
                if not g:break
                g=lo[i]<=Bf[i,q,j]<=hi[i]
            for i in range(s):
                if not g:break
                g=sg[i,q,j]
            out[q,j]=g;cn[q]+=g
    return cn
@nb.njit(cache=True)
def summ(r,b,yi,s0,le,e1,e2):
    e=1.;pk=1.;dd=0.;eb=1.
    for i in range(s0,len(r)):y=yi[i];l=np.log(max(1+r[i],1e-9));le[y]+=l;x=r[i]-b[i];e1[y]+=x;e2[y]+=x*x;e*=1+r[i];eb*=1+b[i];pk=max(pk,e);dd=min(dd,e/pk-1)
    k=52./(len(r)-s0);return (e**k-1)*100,dd*100,(eb**k-1)*100
rng_=lambda g,a,b:float(np.exp(g.uniform(np.log(a),np.log(b))))
def draw(g):
    f=sorted(int(v) for v in g.choice(22,int(g.integers(1,7)),False));lo=[];hi=[]
    for i in f:w=int(g.integers(1,NB[i]));a=int(g.integers(0,NB[i]-w+1));lo.append(a);hi.append(a+w-1)
    c=dict(f=f,lo=lo,hi=hi,sg=[i for i in range(8) if g.random()<.15],fl=rng_(g,*((1e10,1e13) if m=='KR' else (3e9,1e11))));c['cl']=c['fl']*rng_(g,2,50) if g.random()<.3 else 1e18
    n=int(g.integers(5,51));w0=float(g.uniform(.01,.2));ad=int(g.integers(0,4));P=dict.fromkeys(PN,0.);P.update(n=n,w0=w0,cap=1. if g.random()<.5 else float(g.uniform(w0,.5)),new=int(g.integers(1,n+1)),adds=ad,astep=float(g.uniform(.05,.5)),asize=float(g.uniform(.25,1)),R=int(g.integers(1,53)),fill=int(g.integers(2)),order=int(g.integers(6)),ofk=int(g.integers(6)),dma=-1,wma=-1)
    SL=dict(stop=lambda:g.uniform(.05,.4),trail=lambda:g.uniform(.05,.5),target=lambda:g.uniform(.2,3),hold=lambda:g.integers(4,105),dma=lambda:g.integers(4),wma=lambda:g.integers(4),rs=lambda:g.uniform(30,90),macd=lambda:1,rsi=lambda:g.uniform(70,90),hi=lambda:g.uniform(10,50),rank=lambda:g.uniform(1,5),cond=lambda:1)
    for k in g.choice(list(SL),int(g.integers(5)),False):P[str(k)]=float(SL[k]())
    MK=dict(ma=lambda:g.integers(3,61),mom=lambda:g.integers(4,53),dd=lambda:g.uniform(5,30),br=lambda:g.uniform(30,60),vol=lambda:g.uniform(15,40));k=[str(v) for v in g.choice(list(MK),int(g.integers(3)),False)];c['mk']={a:float(MK[a]()) for a in k};P['act']=float(g.integers(2)) if k else 0.
    c['mo']=list(range(1,13)) if g.random()<.5 else sorted(int(v)+1 for v in g.choice(12,int(g.integers(1,12)),False));c['P']=P;return c
_mk={}
def market(k,v):
    if (k,v) in _mk:return _mk[k,v]
    r=px.pct_change();q=(px>=px.rolling(int(v),min_periods=1).mean()) if k=='ma' else (px>=px.shift(int(v)).fillna(0)) if k=='mom' else (px>=px.rolling(52,min_periods=1).max()*(1-v/100)) if k=='dd' else pd.Series(np.nan_to_num(br,nan=99.)>=v) if k=='br' else ((r.rolling(26,min_periods=13).std()*np.sqrt(52)*100).fillna(0)<v)
    if len(_mk)>3000:_mk.clear()
    _mk[k,v]=q.to_numpy();return _mk[k,v]
OKB=None
def conds(c):
    global OKB
    if OKB is None:OKB=np.empty((W,N),bool)
    f=c['f'];s=slice(t0,T-1);cn=mask(B[f],np.array(c['lo']),np.array(c['hi']),SG[c['sg']][:,s],U[s],M[s],c['fl'],c['cl'],OKB);return cn
def go(c,r=None,info=None,cost=None,ban=None):
    r=np.zeros(W) if r is None else r;info=np.zeros(4) if info is None else info;P=c['P'];mk=np.ones(T,bool)
    for k,v in c['mk'].items():mk&=market(k,v)
    f=c['f'][int(P['ofk'])%len(c['f'])];key,rev=((10,True),(22,False),(22,True),(f,True),(f,False),(23,False))[int(P['order'])]
    ok=OKB if ban is None else OKB&~np.isin(np.arange(N),ban)
    run(ok,key,rev,np.array([float(P[k]) for k in PN]),mk,np.isin(MON,c['mo']),A,C,O,LC,L,XD,RS,RI,MC,HI,WM,last,t0,W,COST if cost is None else cost,r,info);return r
def start(cn):
    q=np.flatnonzero(cn>0);return int(q[0]) if len(q) else W
if __name__=='__main__':
    seed,sec=int(sys.argv[2]),float(sys.argv[3]);orders();g=np.random.default_rng([seed,ui,2026]);r=np.zeros(W);info=np.zeros(4);rows=[];Y=[];re=0;c=draw(g);conds(c);go(c,r,info);t=time.time()
    while time.time()-t<sec:
        c=draw(g);cn=conds(c);s0=start(cn)
        if s0>W-260 or np.median(cn[s0:])<3:re+=1;continue
        go(c,r,info);y=np.zeros((3,NY));cg,dd,bm=summ(r,b,yi,s0,*y);rows.append((s0,float(np.median(cn[s0:])),cg,dd,bm,*info,len(c['f']),json.dumps(c)));Y.append(y.astype('float32'))
    d=pd.DataFrame(rows,columns=['s0','avail','CAGR','MDD','BM','sell','hold','inv','turn','nf','spec']);d.to_parquet(f'{S}/mx/R_{m}_{seed}.parquet');np.save(f'{S}/mx/Y_{m}_{seed}.npy',np.array(Y));print(m,seed,len(d),'다시 뽑음',re,round(time.time()-t),'초',flush=True)
