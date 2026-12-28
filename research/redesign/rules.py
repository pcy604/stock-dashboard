# 매매 규칙 전면 시험(탐색): 매수 조건과 규칙을 처음부터 함께 뽑는다. python rules.py KR|US 범위번호 모드(cell|multi) 씨앗 초 P폴더 X폴더
# pure = 규칙 없이: 조건에 맞는 종목(50개까지 무작위)을 같은 금액으로 전부 투자, 4·12·26·52주마다 교체
# cell = 팩터 1·2개 구간 전부(순서만 섞음), multi = 팩터 3~6개 무작위 구간. 조건마다 기본 규칙 1번 + 무작위 규칙 REP번. 한 조건도 규칙도 성적을 보고 고르지 않는다.
import sys,json,time,itertools,numpy as np,numba as nb,pandas as pd
m,ui,mode,seed,sec,pd_,xd=sys.argv[1],int(sys.argv[2]),sys.argv[3],int(sys.argv[4]),float(sys.argv[5]),sys.argv[6],sys.argv[7];REP=3
z=np.load(f'{pd_}/P_{m}.npz');O,LC,t0=z['O'],z['LC'],int(z['t0']);L=np.load(f'{pd_}/L_{m}.npy').astype(float);x_=np.load(f'{xd}/X_{m}_{ui}.npz');B,RS=x_['B'],x_['rs'].astype('float32');I=json.load(open(f'{xd}/X_{m}_{ui}.json'));NB=I['NB']
W=LC.shape[0]-t0-1;D=pd.DatetimeIndex(z['D']);b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;yr=np.asarray(D[t0+1:].year);Y0=int(yr[0]);yi=(yr-Y0).astype(np.int64);NY=int(yi.max())+1
fin=O>0;last=np.array([np.flatnonzero(f).max() if f.any() else -1 for f in fin.T]);px=pd.Series(z['px']);MA=[np.ones(len(px),bool)]+[(px>=px.rolling(w).mean()).to_numpy() for w in(5,20,40)]
mon=np.append(np.asarray(D[1:].month),12);MO=[np.ones(len(D),bool),~np.isin(np.roll(mon,1),(5,6,7,8,9,10)),np.roll(mon,1)!=9] # 그 주의 달
COST=(.003 if ui==0 else .005) # 전체 범위도 0.5%
import os
FAKE=int(os.environ.get('FAKE',0))
def fake(K):  # 신호를 엉뚱한 종목에 붙인다: 매주 구간별 종목 수·빈칸·주간 자기상관은 진짜와 같고 누가 받는지만 천천히 변하는 난수
    global RS
    g=np.random.default_rng(900+FAKE);n,N=K.shape[1:];Uq=x_['U'];K=np.array(K);RS=RS.copy();B2=B.copy()
    for k in range(23):
        a=np.nanmean([pd.Series(K[k,q]).corr(pd.Series(K[k,q+1])) for q in range(100,n-2,40)]);x=g.normal(size=N);h=g.normal(size=N)
        for q in range(n):
            x=a*x+np.sqrt(max(1-a*a,0))*g.normal(size=N);mm=np.flatnonzero(Uq[q]);v=K[k,q,mm];f=np.isfinite(v);o=mm[f][np.argsort(v[f],kind='stable')];c=mm[np.argsort(-h[mm])[:len(o)]];c=c[np.argsort(x[c])];kv=K[k,q,o].copy();K[k,q]=np.nan;K[k,q,c]=kv
            if k<22:
                bv=B[k,q,o].copy();rest=mm[~f];bn=B[k,q,rest].copy();oth=np.setdiff1d(mm,c);B2[k,q]=-1;B2[k,q,c]=bv;B2[k,q,oth[:len(bn)]]=bn
            if k==10:rv=RS[t0+q,o].copy();RS[t0+q]=np.nan;RS[t0+q,c]=rv
    B[:]=B2;return K
def orders():
    K=np.load(f'{xd}/K_{m}_{ui}.npy',mmap_mode='r');K=fake(K) if FAKE else K;g=np.random.default_rng(0);n=K.shape[1];A=np.empty((24,n,K.shape[2]),'int16');C=np.empty((24,n),'int32')
    for k in range(23):q=np.where(np.isfinite(K[k]),K[k],9.);A[k]=np.argsort(q,axis=1,kind='stable');C[k]=(q<9).sum(1)
    A[23]=np.argsort(g.random((n,K.shape[2])),axis=1);C[23]=K.shape[2];return A,C
RW=(1,2,4,8,12,26,52);NN=(3,5,10,20,30,50);BF=(0,1,3,99) # 순위 탈락: 없음 / n위 밖 / 3n위 밖 / 조건을 벗어나면
ST=((0,0.),(1,.1),(1,.2),(2,.1),(2,.15),(2,.2),(2,.3),(2,.4));RX=(0,50,70);PY=((1.,0.,0.,1),(.5,.25,.1,3),(1/3,1/3,.2,3),(.5,.5,.2,4));CAP=(1.,.3,.15)
OD=('RS 높은 순','시총 작은 순','시총 큰 순','조건 팩터 높은 순','조건 팩터 낮은 순','무작위')
DEF=(0,2,0,0,5,2,1,1,0,1,0,1,0) # R1 · 10종목 · RS순 · 순위 탈락 없음 · 고점 -20% · RS<70 · 50/25/25 · 5주선 · 모든 달 · 매주 채움 · 맞춤 없음 · 상한 30% · 빈자리는 현금
AX=('R','n','order','bf','stop','rx','pyr','ma','mon','fill','eq','cap','dv');SZ=(7,6,6,4,8,3,4,4,3,2,2,3,2)
@nb.njit(cache=True)
def run(B,fs,lo,hi,A,C,ok_,rev,R,n,bf,st,x,rx,p0,pa,ps,pn,mk,ho,fill,eq,cap,dv,O,LC,L,RS,last,t0,W,cost,res,info):
    T=min(R,4);res[:]=0.;N=O.shape[1];nf=len(fs);M=min(n*max(1,bf if bf<99 else 1),150);pk=np.empty(M,np.int64);id_=np.empty(n,np.int64);w=np.empty(n);ep=np.empty(n);lb=np.empty(n);pe=np.empty(n);lv=np.empty(n);sell=0;hold=0.;inv=0.
    for s in range(T):
        id_[:]=-1;w[:]=0.;cash=1.;v0=1.;off=s*(R//T);c=0;k_=1./n
        for q in range(W):
            u=t0+1+q;rv=q%R==off or q==0;tot=cash
            for i in range(n):
                j=id_[i]
                if j>=0:
                    p=O[u,j];r=(p if p>0 else LC[u,j])/LC[u-1,j];w[i]*=r if np.isfinite(r) else 1.;tot+=w[i]
            can=mk[u-1] and ho[u]
            for i in range(n):
                j=id_[i]
                if j<0:continue
                dead=u>last[j];rj=RS[u-1,j]
                if dead or (O[u,j]>0 and ((not ho[u]) or (rx>0 and rj<rx))):cash+=w[i]*(1-cost);id_[i]=-1;w[i]=0.;sell+=1
            if rv:
                c=0;nv=C[ok_,q]
                for a in range(N):
                    if a<nv:j=A[ok_,q,nv-1-a] if rev else A[ok_,q,a]
                    else:j=A[ok_,q,a]
                    g=True
                    for i in range(nf):
                        e=B[fs[i],q,j]
                        if e<lo[i] or e>hi[i]:g=False;break
                    if g:
                        pk[c]=j;c+=1
                        if c==M:break
                if dv:k_=1./min(n,max(c,3))
                if bf>0:
                    for i in range(n):
                        j=id_[i]
                        if j>=0 and O[u,j]>0:
                            k=False
                            if bf==99:
                                k=True
                                for a in range(nf):
                                    e=B[fs[a],q,j]
                                    if e<lo[a] or e>hi[a]:k=False;break
                            else:
                                for a in range(c):
                                    if pk[a]==j:k=True;break
                            if not k:cash+=w[i]*(1-cost);id_[i]=-1;w[i]=0.;sell+=1
                if eq and pn==1:
                    for i in range(n):
                        if id_[i]>=0 and w[i]>tot*k_ and O[u,id_[i]]>0:
                            d=w[i]-tot*k_;cash+=d*(1-cost);w[i]-=d
                    if can:
                        for i in range(n):
                            if id_[i]>=0 and w[i]<tot*k_ and O[u,id_[i]]>0:
                                d=min(tot*k_-w[i],cash/(1+cost));cash-=d*(1+cost);w[i]+=d
                if cap<1:
                    for i in range(n):
                        if id_[i]>=0 and w[i]>cap*tot and O[u,id_[i]]>0:d=w[i]-cap*tot;cash+=d*(1-cost);w[i]-=d
            if pn>1 and can:
                for i in range(n):
                    j=id_[i]
                    if j>=0 and lv[i]<pn and O[u,j]>0 and LC[u-1,j]>=ep[i]*(1+ps*lv[i]):
                        a=min(pa*tot*k_,cash/(1+cost))
                        if a>1e-6*tot:cash-=a*(1+cost);w[i]+=a;lv[i]+=1;lb[i]=O[u,j]
            if can and (rv or fill):
                a=0
                for i in range(n):
                    if id_[i]>=0:continue
                    while a<c and a<n:
                        j=pk[a];a+=1
                        if not O[u,j]>0 or (rx>0 and RS[u-1,j]<rx):continue
                        h=False
                        for e in range(n):
                            if id_[e]==j:h=True;break
                        if h:continue
                        y=min(p0*tot*min(k_,cap),cash/(1+cost))
                        if y>1e-6*tot:cash-=y*(1+cost);id_[i]=j;w[i]=y;ep[i]=lb[i]=pe[i]=O[u,j];lv[i]=1
                        break
            v=cash;h_=0
            for i in range(n):
                j=id_[i]
                if j<0:continue
                p=O[u,j] if O[u,j]>0 else LC[u,j]
                if st>0 and L[u,j]>0:
                    lvl=(lb[i] if st==1 else pe[i])*(1-x)
                    if L[u,j]<=lvl:
                        f=min(p,lvl);y=w[i]*f/p*(1-cost);cash+=y;v+=y;id_[i]=-1;w[i]=0.;sell+=1;continue
                r=LC[u,j]/p;w[i]*=r if np.isfinite(r) else 1.;v+=w[i];h_+=1
                if LC[u,j]>pe[i]:pe[i]=LC[u,j]
            hold+=h_;inv+=1-cash/v;res[q]+=(v/v0-1)/T;v0=v
    info[0]=sell;info[1]=hold/W/T;info[2]=inv/W/T
@nb.njit(cache=True)
def summ(r,b,yi,le,e1,e2):
    e=1.;pk=1.;dd=0.
    for i in range(len(r)):
        y=yi[i];l=np.log(max(1+r[i],1e-9));le[y]+=l;x=r[i]-b[i];e1[y]+=x;e2[y]+=x*x;e*=1+r[i];pk=max(pk,e);dd=min(dd,e/pk-1)
    return (e**(52./len(r))-1)*100,dd*100
A,C=(None,None)
def go(c,rl,r=None,info=None):
    f,lo,hi=c;r=np.zeros(W) if r is None else r;info=np.zeros(3) if info is None else info;od=rl[2];e=rl[0:1]
    key,rev=((10,True),(22,False),(22,True),(f[rl[13]%len(f)],True),(f[rl[13]%len(f)],False),(23,False))[od]
    run(B,np.array(f),np.array(lo),np.array(hi),A,C,key,rev,RW[rl[0]],NN[rl[1]],BF[rl[3]],*ST[rl[4]],RX[rl[5]],*PY[rl[6]],MA[rl[7]],MO[rl[8]],rl[9],rl[10],CAP[rl[11]],rl[12],O,LC,L,RS,last,t0,W,COST,r,info);return r
def entries(g):
    if mode!='multi':
        E=[((i,),(j,),(j,)) for i in range(22) for j in range(NB[i])]+[((i,k),(a,c),(a,c)) for i in range(22) for k in range(i+1,22) for a in range(NB[i]) for c in range(NB[k])]
        for q in np.random.default_rng(77).permutation(len(E)):yield E[q]
    while True:
        k=int(g.integers(3,7));f=tuple(sorted(int(v) for v in g.choice(22,k,False)));lo=[];hi=[]
        for i in f:w_=int(g.integers(max(1,round(NB[i]*.2)),NB[i]));a=int(g.integers(0,NB[i]-w_+1));lo.append(a);hi.append(a+w_-1)
        yield f,tuple(lo),tuple(hi)
def rule(g):return tuple(int(g.integers(s)) for s in SZ)+(int(g.integers(6)),)
def full(x):  # 노는 현금을 만드는 규칙을 전부 끈다: 처음부터 전액 · 빈자리 나눔 · 상한·지수 이평·쉬는 달·RS 조건 없음 · 판 자리는 매주 채움. 교체·종목 수·순서·탈락·손절은 무작위
    x=list(x);x[5]=x[6]=x[7]=x[8]=x[11]=0;x[9]=x[12]=1;return tuple(x)
if __name__=='__main__':
    A,C=orders();g=np.random.default_rng([seed,ui,mode=='cell']);T=time.time();rows=[];Y=[];r=np.zeros(W);info=np.zeros(3);nm,k_=(int(v) for v in (sys.argv[8].split('/') if len(sys.argv)>8 else (0,1)));go(((0,),(0,),(0,)),DEF+(0,));T0=time.time();done=True
    for q,c in enumerate(entries(g)):
        if mode!='multi' and q>=32597:break
        if q%k_!=nm:continue
        if time.time()-T0>sec:done=False;break
        for h in range(REP+1):
            rl=((2,4,5,6)[h],5,5,3,0,0,0,0,0,0,1,0,1,0) if mode=='pure' else full(rule(g)) if mode=='full' else DEF+(0,) if h==0 else rule(g);go(c,rl,r,info);y=np.zeros((3,NY));cg,dd=summ(r,b,yi,y[0],y[1],y[2]);rows.append((q,h,len(c[0]),*rl,cg,dd,*info,str(c[0])+str(c[1])+str(c[2])));Y.append(y.astype('float32'))
    d=pd.DataFrame(rows,columns=['q','h','nf',*AX,'fk','CAGR','MDD','sell','hold','inv','cond']);d.to_parquet(f'{xd}/R_{m}_{ui}_{mode}_{seed+100*FAKE}_{nm}.parquet');np.save(f'{xd}/Y_{m}_{ui}_{mode}_{seed+100*FAKE}_{nm}.npy',np.array(Y));print(m,ui,mode,len(d),'초',round(time.time()-T0),'다 끝남' if done else '시간 끝',flush=True)
