# 조건 × 운용 규칙 전체 측정. python all.py KR|US 층 조각 조각수 [층3 개수]
#  1 = 조건 1·2개 전부 × 담는 순서·종목 수·비중·교체 주기 전부(335) / 2 = 규칙을 하나씩 넣었을 때와 뺐을 때 / 3 = 조건 1~6개·모든 규칙을 무작위로 섞음
import sys,os,json,time,itertools
import numpy as np,sim2 as Z
m,ly,sh,ns=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]);H=os.path.dirname(os.path.abspath(__file__));z=dict(np.load(f'{H}/L_{m}.npz'));J=json.load(open(f'{H}/L_{m}.json'));A=z['A'];R=J['rows'];nr=int(z['nr']);S0=z['s0'].astype(int);ye=z['ye'].astype(int);W=A.shape[1];NY=len(ye);D=Z.pack(z);cost=float(z['cost']);od=z['od'];ix=z['ix'].astype(float);ma0=nr
ixs=lambda s:Z.score(ix/ix[s],s,ye,np.zeros(NY),np.zeros(NY));IX={}
def index(s):
    if s not in IX:
        a,b=np.zeros(NY),np.zeros(NY);c,d=Z.score(ix,s,ye,a,b);IX[s]=(c,d,a/1.,b)
    return IX[s]
def go(PP,PH,OR,MB,RL):
    n=len(PP);s=np.where(PP>=0,S0[PP],0).max(1);o=np.zeros((n,6));y=np.full((n,NY),np.nan);d=np.zeros((n,NY));Z.run(A,PP,PH,OR,MB,od,RL,D,cost,1,s,ye,o,y,d,np.zeros((0,W)));return s,o,y,d
class Pick:                                              # 해마다 그 전까지의 성적만 보고 고른 앞 순위와 그 다음 해 수익
    K=100
    def __init__(s):s.t={}
    def add(s,ids,s0,y,d,n):
        for k in range(1,NY):
            yr=(ye[k-1]-s0)/52.1775;ok=(yr>=5)&(n>=5)
            if not ok.any():continue
            c=np.where(ok,np.maximum(y[:,k-1],1e-9)**(1/np.maximum(yr,1))-1,-9)*100;nx=(y[:,k]/np.maximum(y[:,k-1],1e-12)-1)*100
            for nm,v in(('수익',c),('수익÷낙폭',np.where(ok,c/np.maximum(-d[:,k-1],1),-9)),('낙폭 30% 이내 수익',np.where(ok&(d[:,k-1]>-30),c,-9))):
                i=np.argpartition(-v,min(s.K,len(v)-1))[:s.K];i=i[v[i]>-9];a=s.t.setdefault((nm,k),[]);a+=[(float(v[q]),float(nx[q]),int(ids[q])) for q in i];a.sort(reverse=True);del a[s.K:]
    def out(s):return {f'{a}|{b}':v for (a,b),v in s.t.items()}
fac=np.array([0]*nr);nm=[r[0] if r[0]!='신호' else f'신호{i}' for i,r in enumerate(R[:nr])];uf=sorted(set(nm));fid=np.array([uf.index(x) for x in nm]);T0=time.time();P=Pick()
one=np.arange(nr);av1=Z.avg(A,one[:,None],one[:,None],np.zeros(nr,int),np.full((nr,2),-1),S0[:nr],1);ok1=np.flatnonzero(av1>=5)
if ly==1:
    WY=[(o,c,w,e) for c in range(1,6) for o in(0,1) for w in range(6) for e in range(5)]+[(o,0,w,e) for w in range(6) for o in((0,1) if w==5 else (0,)) for e in range(5)]
    C=[(i,-1) for i in ok1]+[(a,b) for a,b in itertools.combinations(ok1,2) if fid[a]!=fid[b]];C=np.array(C)
    s=np.where(C>=0,S0[C],0).max(1);a=np.concatenate([Z.avg(A,C[i:i+20000],C[i:i+20000],np.zeros(len(C[i:i+20000]),int),np.full((len(C[i:i+20000]),2),-1),s[i:i+20000],1) for i in range(0,len(C),20000)]) if len(C) else [];C=C[a>=5];nC=len(C);my=np.arange(sh,nC,ns)
    rl=np.zeros((len(WY),14),int);rl[:,4]=-1
    for i,(o,c,w,e) in enumerate(WY):rl[i,:4]=o,c,w,e
    X=np.zeros((len(my),len(WY),3),'float32')
    for b in range(0,len(my),16):
        g=my[b:b+16];q=np.repeat(g,len(WY));PP=np.full((len(q),6),-1);PP[:,:2]=C[q];s,o,y,d=go(PP,PP,np.zeros(len(q),int),np.full((len(q),2),-1),np.tile(rl,(len(g),1)));X[b:b+16]=o[:,[0,1,4]].reshape(len(g),len(WY),3);P.add(q*len(WY)+np.tile(np.arange(len(WY)),len(g)),s,y,d,o[:,4])
        if b%1600==0:print(b,len(my),round(time.time()-T0),flush=True)
    np.savez_compressed(f'out_{m}_1_{sh}.npz',C=C[my],my=my,X=X,WY=np.array(WY),nC=nC,s0=np.where(C[my]>=0,S0[C[my]],0).max(1),ixc=np.array([[s,*index(s)[:2]] for s in np.unique(S0)]))
else:
    rg=np.random.default_rng([20261230,ly,sh,{'KR':0,'US':1}[m]]);lo=np.array([np.flatnonzero(fid==f)[0] for f in range(len(uf))]);hi=np.array([np.flatnonzero(fid==f)[-1] for f in range(len(uf))])
    def cond(n):                                        # 무작위 조건 — 개수 1~6, 팩터마다 이어진 칸 하나 이상, 20%는 '하나라도 만족'
        out=[]
        while sum(len(x[0]) for x in out)<n:
            k=3*n;PP=np.full((k,6),-1);PH=PP.copy();c=rg.integers(1,7,k);f=np.argsort(rg.random((k,len(uf))),1)[:,:6];a,b=np.sort(rg.integers(0,1<<30,(2,k,6))%(hi[f]-lo[f]+1),0);PP[:]=lo[f]+a;PH[:]=lo[f]+b;x=np.arange(6)>=c[:,None];PP[x]=-1;PH[x]=-1;full=((PP==lo[f])&(PH==hi[f])&(hi[f]>lo[f])).any(1);OR=((rg.random(k)<.2)&(c>1)).astype(int)
            s=np.where(PP>=0,S0[PP],0).max(1);v=Z.avg(A,PP,PH,OR,np.full((k,2),-1),s,13);g=(v>=5)&~full;out.append((PP[g],PH[g],OR[g]))
        return [np.concatenate(x)[:n] for x in zip(*out)]
    def base(n):r=np.zeros((n,14),int);r[:,4]=-1;r[:,0]=rg.integers(0,2,n);r[:,1]=rg.integers(0,6,n);r[:,2]=rg.integers(0,6,n);r[:,3]=rg.integers(0,5,n);return r
    MM=[1<<i for i in range(12)]+[0b0111110000|(1<<9)]   # 한 달만 쉬기 12 + 5~10월 쉬기
    nst=len(J['st']);BO=len(R)-2 if m=='KR' else -1
    if ly==2:
        V=[('담는 순서',0,i) for i in range(7)]+[('종목 수',1,i) for i in range(6)]+[('비중',2,i) for i in range(6)]+[('교체 주기',3,i) for i in range(5)]+[('시장 상태',4,(g,a)) for g in range(nst) for a in(1,2,3)]+[('손절',6,i) for i in range(1,7)]+[('고점 대비 하락',7,i) for i in range(1,6)]+[('RS 하락',8,i) for i in range(1,5)]+[('보유 기간',9,i) for i in range(1,6)]+[('재매수 금지',10,i) for i in range(1,5)]+[('불타기',11,i) for i in range(1,4)]+[('종목당 상한',12,i) for i in range(1,6)]+[('쉬는 달',13,i) for i in range(13)]+[('종목 이동평균선 위',-1,i) for i in range(4)]+([('소속 시장',-2,i) for i in range(2)] if m=='KR' else [])
        N=int(sys.argv[5]);PP,PH,OR=cond(N);r=base(N);mb=np.full((N,2),-1);s,o,y,d=go(PP,PH,OR,mb,r);Q=np.zeros((len(V),N,6),'float32')
        for i,(a,k,v) in enumerate(V):
            q,b=r.copy(),mb.copy()
            if k==4:q[:,4],q[:,5]=v
            elif k==13:q[:,13]=MM[v]
            elif k==-1:b[:,0]=ma0+v
            elif k==-2:b[:,1]=BO+v
            else:q[:,k]=v
            Q[i]=go(PP,PH,OR,b,q)[1];print(a,v,round(time.time()-T0),flush=True)
        np.savez_compressed(f'out_{m}_2_{sh}.npz',B=o.astype('float32'),Q=Q,r=r,PP=PP,PH=PH,OR=OR,s=s,ix=np.array([index(x)[:2] for x in s]));json.dump(V,open(f'out_{m}_2_V.json','w'),ensure_ascii=False)
    else:
        N=int(sys.argv[5]);B=20000;K=[];O=[];n=0;lim=float(os.environ.get('LIM','1e9'))
        while n<N and time.time()-T0<lim:
            PP,PH,OR=cond(B);r=base(B);mb=np.full((B,2),-1);h=lambda p:rg.random(B)<p;u=h(.3);r[u,0]=rg.integers(2,7,u.sum())
            u=h(.5);r[u,4]=rg.integers(0,nst,u.sum());r[u,5]=rg.integers(1,4,u.sum())
            for k,x in((6,7),(7,6),(8,5),(9,6),(10,5),(11,4),(12,6)):r[:,k]=np.where(h(.5),rg.integers(1,x,B),0)       # 규칙마다 절반은 없음
            u=h(.25);r[u,13]=np.array(MM)[rg.integers(0,13,u.sum())];u=h(.3);mb[u,0]=ma0+rg.integers(0,4,u.sum())
            if BO>=0:u=h(.3);mb[u,1]=BO+rg.integers(0,2,u.sum())
            s,o,y,d=go(PP,PH,OR,mb,r);P.add(n+np.arange(B),s,y,d,o[:,4]);x=np.array([index(q)[:2] for q in s]);K.append(np.hstack([PP,PH,OR[:,None],mb,r,s[:,None]]).astype('int16'));O.append(np.hstack([o,x]).astype('float32'));n+=B;print(n,round(time.time()-T0),flush=True)
        np.savez_compressed(f'out_{m}_3_{sh}.npz',K=np.concatenate(K),O=np.concatenate(O))
json.dump(P.out(),open(f'pick_{m}_{ly}_{sh}.json','w'),ensure_ascii=False);json.dump([[int(s),*[list(map(float,v)) if np.ndim(v) else float(v) for v in index(int(s))]] for s in np.unique(S0)],open(f'ix_{m}.json','w'));print('끝',m,ly,sh,round(time.time()-T0))
