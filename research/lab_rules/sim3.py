# 규칙까지 모두 도는 고속 계산기. 사이트 엔진(quant_engine.run, full)과 같은 순서로 체결한다.
import numpy as np,numba as nb,json
STOP=(0,5,7,10,15,20,30);TRAIL=(0,10,15,20,25,30);RSX=(0,50,60,70,80);HOLD=(0,4,8,13,26,52);COOL=(0,2,4,8,13);PYR=((),(5,10),(10,20),(20,40));MAE=(0,5,10,20,40);MW=(1.,.05,.1,.15,.2,.3);EV=(1,4,13,26,52);CNT=(5,10,20,30,50);WT=('같은 금액','시가총액','시가총액×모멘텀','시가총액 제곱근','변동성 낮을수록','앞 순위일수록')
PA=np.zeros((4,2));PN=np.array([len(p) for p in PYR])
for i,p in enumerate(PYR):PA[i,:len(p)]=p
A_=lambda x:np.array(x,float)
TB=dict(stop=A_(STOP),trail=A_(TRAIL),rsx=A_(RSX),hold=np.array(HOLD),cool=np.array(COOL),mw=A_(MW),ev=np.array(EV),cnt=np.array((0,)+CNT))
STOPa,TRAILa,RSXa,HOLDa,COOLa,MWa,EVa,CNTa=(TB[k] for k in('stop','trail','rsx','hold','cool','mw','ev','cnt'))
def load(p,m):
    z=dict(np.load(f'{p}/D2_{m}.npz'));f=np.load(f'{p}/F2_{m}.npz');z.update({k:f[k] for k in f});j=json.load(open(f'{p}/D2_{m}.json'));return {k:z[k] for k in z},j
@nb.njit(inline='always')
def bit(A,x,w,j):return (A[x,w,j>>6]>>np.uint64(j&63))&np.uint64(1)
@nb.njit(inline='always')
def on(stt,g,t):S=stt.shape[0];return stt[g,t] if g<S else not stt[g-S,t]
@nb.njit(inline='always')
def hit(bl,stt,g,t,j):S=stt.shape[0];b=g if g<S else g-S;v=bl[b,t,j] if b<4 else stt[b,t];return v if g<S else not v
@nb.njit(inline='always')
def stopb(bl,stt,g,a,g2,a2,t,j):return (g>=0 and a==1 and hit(bl,stt,g,t,j)) or (g2>=0 and a2==1 and hit(bl,stt,g2,t,j))
@nb.njit(inline='always')
def full(ba,stt,g,a,t):
    if g<0 or a!=1:return False
    S=stt.shape[0];b=g if g<S else g-S
    if b<4:return ba[0 if g<S else 1,b,t]
    return stt[b,t] if g<S else not stt[b,t]
@nb.njit
def lock(d,stop):                                       # quant_engine.fill 과 같다 — 하한가에 잠겨 못 판 날은 다음 날로
    late=False
    for i in range(len(d)):
        o,h,l,c,dn=d[i]
        if not(o>0 and h>0 and l>0):continue
        if late or l<=stop:
            if h<=l*1.0001 and dn>0:late=True;continue
            return min(o,stop) if late or not dn>0 else c
    return d[-1,3]
# r = [개수, 비중, 교체, 상태, 행동, 손절, 고점손절, RS, 보유, 재매수금지, 불타기, 상한, 쉬는 달(비트)]
@nb.njit
def sim(A,pp,pz,orp,ma,bo,od,r,D,cost,resume,eq,I,X):
    M,G,O,C,L,F,dead,rs,vol,stt,bl,mo,fs,fe,fd,ba=D
    nc=0
    for x in pp:
        if x<0:break
        nc+=1
    nw=A.shape[2];KM=od.shape[1];bw=np.empty(nw,np.uint64)
    W,N=C.shape;nmax,wt,R=CNTa[r[0]],r[1],EVa[r[2]];gs,ga=r[3],r[4];sp,tr,rx,mh,cd=STOPa[r[5]],TRAILa[r[6]],RSXa[r[7]],HOLDa[r[8]],COOLa[r[9]];py,mw,off=r[10],MWa[r[11]],r[12];g2,a2=r[13],r[14]
    u,av,en,pk,st,tw,aw=X[0],X[1],X[2],X[3],X[4],X[5],X[6];t0,ad,cl,act,ids,seen,pick=I[0],I[1],I[2],I[3],I[4],I[5],I[6]                    # act: 0 없음 1 팔기 2 덜기 3 더 사기 4 새로 사기 5 불타기 / cl 은 재매수 가능 주
    cl[:]=-1;act[:]=0;u[:]=0;cash=1.;nh=0;Ep=1.;eq[0]=1.;sells=0;tn=0.;inv=0.;hc=0;prev=1.;nb_=0;wsum=0.
    for t in range(W):
        need=0.
        for a in range(nb_):
            j=pick[a]
            if act[j]>=3 and O[t,j]>0:need+=aw[j]
        k=0;anyw=False
        for i in range(nh):
            j=ids[i]
            if act[j]==1:
                px=O[t,j]
                if px>0:cash+=u[j]*px*(1-cost);tn+=u[j]*px/Ep;sells+=1;u[j]=0.;act[j]=0;cl[j]=t+cd;continue
                anyw=True
            ids[k]=j;k+=1
        nh=k
        for i in range(nh):
            j=ids[i]
            if act[j]==2:
                px=O[t,j]
                if px>0:
                    cut=max(0.,u[j]*px-aw[j]*Ep);u[j]-=cut/px;cash+=cut*(1-cost);tn+=cut/Ep
                act[j]=0
        need*=Ep*(1+cost);sc=min(1.,cash/need) if need>0 else 1.
        for ph in range(2):
            for a in range(nb_):
                j=pick[a];q=act[j]
                if (q==3 or q==5) if ph==0 else q==4:
                    act[j]=0;px=O[t,j]
                    if not px>0:continue
                    amt=min(aw[j]*Ep*sc,cash/(1+cost))
                    if amt<=Ep*1e-4:continue
                    cash-=amt*(1+cost)
                    if u[j]>0:
                        av[j]=(av[j]*u[j]+amt)/(u[j]+amt/px);u[j]+=amt/px
                        if q==5:ad[j]+=1
                    else:u[j]=amt/px;av[j]=en[j]=pk[j]=px;t0[j]=t;ad[j]=0;st[j]=px*(1-sp/100) if sp>0 else 0.;ids[nh]=j;nh+=1
        nb_=0;v=cash;k=0
        for i in range(nh):
            j=ids[i]
            if st[j]>0 and L[t,j]<=st[j]:
                px=lock(fd[fs[t,j]:fe[t,j]],st[j]) if fe[t,j]>fs[t,j] else min(O[t,j],st[j]) if O[t,j]>0 else st[j];cash+=u[j]*px*(1-cost);v+=u[j]*px*(1-cost);tn+=u[j]*px/Ep;sells+=1;u[j]=0.;act[j]=0;cl[j]=t+cd;continue
            if C[t,j]>0:
                pk[j]=max(pk[j],C[t,j])
                if tr>0:st[j]=max(st[j],pk[j]*(1-tr/100))
            elif dead[t,j]:cash+=u[j]*F[t,j]*(1-cost);v+=u[j]*F[t,j]*(1-cost);sells+=1;u[j]=0.;act[j]=0;continue
            v+=u[j]*F[t,j];ids[k]=j;k+=1
        nh=k;eq[t]=v;inv+=1-cash/v if v>0 else 0;hc+=nh
        if t+1>=W or v<=1e-9:
            if v<=1e-9:eq[t:]=1e-9;break
            break
        Ep=v;tgt=1.
        if gs>=0 and ga>1 and on(stt,gs,t):tgt=.5 if ga==2 else 0.
        if g2>=0 and a2>1 and on(stt,g2,t):tgt=min(tgt,.5 if a2==2 else 0.)
        chg=tgt!=prev;prev=tgt
        if off>>(mo[t]-1)&1:tgt=0.
        reb=t%R==0 or (resume and chg)
        for i in range(nh):
            j=ids[i]
            if act[j]==1:
                if reb and tgt>0:act[j]=0      # 거래정지로 못 판 종목은 다시 짤 때 새로 판단
                else:continue
            if (mh and t-t0[j]>=mh-1) or (rx>0 and rs[t,j]<rx) or tgt<=0:act[j]=1
        if tgt<=0:continue
        if py:
            for i in range(nh):
                j=ids[i]
                if act[j]==0 and C[t,j]>0 and ad[j]<PN[py] and (C[t,j]/en[j]-1)*100>=PA[py,ad[j]] and not stopb(bl,stt,gs,ga,g2,a2,t,j):
                    x=min(.25*tw[j],min(tw[j],mw)-u[j]*C[t,j]/v)
                    if x>.001:act[j]=5;aw[j]=x;pick[nb_]=j;nb_+=1
        if not reb:continue
        n=0;s=0.;left=0
        for w in range(nw):                               # 이번 주 조건에 맞는 종목 표시
            x=np.uint64(0)
            for q in range(nc):                           # 한 조건 = 이어진 칸들(pp~ph) 가운데 하나
                y=np.uint64(0)
                for k in range(pp[q],pz[q]+1):y|=A[k,t,w]
                x=y if q==0 else x|y if orp else x&y
            if ma>=0:x&=A[ma,t,w]
            if bo>=0:x&=A[bo,t,w]
            bw[w]=x
            while x:x&=x-np.uint64(1);left+=1
        no=full(ba,stt,gs,ga,t) or full(ba,stt,g2,a2,t)        # 시장 전체가 '새로 사지 않기'인 주는 들고 있는 종목만 찾으면 된다
        if no:
            left=0
            for i in range(nh):
                j=ids[i];left+=int(bw[j>>6]>>np.uint64(j&63)&np.uint64(1))
        for a in range(KM):
            if left<=0:break
            j=od[t,a]
            if j<0:break
            if not (bw[j>>6]>>np.uint64(j&63))&np.uint64(1):continue
            if no and not u[j]>0:continue
            left-=1
            if u[j]>0:
                if act[j]==1:continue
            elif cl[j]>t or stopb(bl,stt,gs,ga,g2,a2,t,j):continue
            x=1. if wt==0 else M[t,j] if wt==1 else M[t,j]*G[t,j] if wt==2 else np.sqrt(M[t,j]) if wt==3 else (1/vol[t,j] if vol[t,j]>0 else 0.) if wt==4 else 1.
            seen[j]=t+1;I[7][n]=j;X[7][n]=x;n+=1
            if nmax and n>=nmax:break
        if wt==5:
            for a in range(n):X[7][a]=n-a
        for a in range(n):s+=X[7][a]
        for i in range(nh):
            j=ids[i]
            if seen[j]!=t+1:act[j]=1
        for a in range(n):
            j=I[7][a];x=min(X[7][a]/s*tgt,mw) if s>0 else 0.
            if u[j]>0:
                cur=u[j]*C[t,j]/v
                if cur>x:act[j]=2;aw[j]=x
                elif py==0 and act[j]!=5 and not stopb(bl,stt,gs,ga,g2,a2,t,j):act[j]=3;aw[j]=x-cur;pick[nb_]=j;nb_+=1
            elif x>0:act[j]=4;tw[j]=x;aw[j]=x*(.5 if py else 1.);pick[nb_]=j;nb_+=1
    seen[:]=0
    return float(sells),inv/W,hc/W,tn/2/W*52.18
@nb.njit
def score(eq,s0,ye,yo,do):                              # s0 부터의 연수익률·최대 낙폭, 해마다(ye = 그해 마지막 주) 값·그때까지 낙폭
    W=len(eq);a=eq[s0];y=(W-1-s0)/52.1775;b=eq[-1]/a;c=b**(1/y)-1 if b>0 else -1.;p=0.;d=0.;k=0
    for t in range(s0,W):
        p=max(p,eq[t]);d=min(d,eq[t]/p-1)
        while k<len(ye) and ye[k]<=t:
            yo[k]=eq[t]/a if ye[k]==t else np.nan;do[k]=d*100;k+=1
    return c*100,d*100
@nb.njit
def buf(N):return np.zeros((8,N),np.int64),np.zeros((8,N))
@nb.njit(parallel=True)
def avg(A,PP,PH,OR,MB,s0,st):                           # 조건에 맞는 종목 수 평균(st 주마다 한 번 센다)
    n=len(PP);o=np.zeros(n)
    for g in nb.prange(n):
        c=0;k=0
        for t in range(s0[g],A.shape[1],st):
            k+=1
            for w in range(A.shape[2]):
                x=np.uint64(0)
                for q in range(PP.shape[1]):
                    if PP[g,q]<0:break
                    y=np.uint64(0)
                    for i in range(PP[g,q],PH[g,q]+1):y|=A[i,t,w]
                    x=y if q==0 else x|y if OR[g] else x&y
                for b in range(2):
                    if MB[g,b]>=0:x&=A[MB[g,b],t,w]
                while x:x&=x-np.uint64(1);c+=1
        o[g]=c/k
    return o
@nb.njit(parallel=True)
def run(A,PP,PH,OR,MB,OD,RL,D,cost,resume,s0,ye,out,YO,DO,EQ):
    # PP·PH [n,6] 조건(이어진 칸), OR [n], MB [n,2] = 종목 이동평균·소속 시장 표시(-1 없음), RL [n,16] = 순서 + 규칙 13 + 둘째 상태·대응 → out [n,6] 연수익·낙폭·판 횟수·투자 비율·종목 수·회전율
    W,N=D[3].shape
    for g in nb.prange(len(PP)):
        I,X=buf(N);eq=np.empty(W);q=sim(A,PP[g],PH[g],OR[g],MB[g,0],MB[g,1],OD[RL[g,0]],RL[g,1:],D,cost,resume,eq,I,X);c,d=score(eq,s0[g],ye,YO[g],DO[g]);out[g,0]=c;out[g,1]=d
        for i in range(4):out[g,2+i]=q[i]
        if EQ.shape[0]>g:EQ[g]=eq
def pack(z):return (z['M'],z['G'].astype(float),z['O'],z['C'],z['L'],z['F'],z['dead'],z['rs'].astype(float),z['vol'].astype(float),z['st'],z['bl'],z['mo'].astype(np.int64),z['fs'],z['fe'],z['fd'],np.stack([z['bl'].all(2),~z['bl'].any(2)]))
