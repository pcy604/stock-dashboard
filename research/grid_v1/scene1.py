# 장면 1: 최대 보유 종목 수. main 체크아웃에서 python scene1.py KR|US 자료폴더 결과폴더 dev|val
import sys,os,json,hashlib,numpy as np,pandas as pd,numba as nb
sys.path[:0]=['.','research'];m,S,out,per=sys.argv[1:5];ui={'KR':0,'US':3}[m];CO={'KR':.00175,'US':.0009}[m];NN=(3,5,7,10,15,20,30,40);RR=(4,13,26,52);K=20;CUT=pd.Timestamp('2022-01-01')
z=np.load(f'{S}/ma/{m}.npz');D=pd.DatetimeIndex(z['D']);k=D<CUT;D=D[k];sd=list(z['sym']);p=np.load(f'{S}/rw/P_{m}.npz');W=pd.DatetimeIndex(p['D']);t0=int(p['t0']);sw=list(p['sym']);X=np.load(f'{S}/rr/X_{m}_{ui}.npz');I=json.load(open(f'{S}/rr/X_{m}_{ui}.json'))
ix={s:i for i,s in enumerate(sd)};cw=[i for i,s in enumerate(sw) if s in ix];cd=[ix[sw[i]] for i in cw]
Q=int((W[t0+1:]<CUT-pd.Timedelta(days=3)).sum());B=X['B'][:,:Q][:,:,cw];U=X['U'][:Q][:,cw]                    # 결정 주 q → 매수 주 W[t0+1+q]
C=z['C'][k][:,cd];O=z['O'][k][:,cd];V=z['V'][k][:,cd]&(O>0);IX=z['IX'][k];C=pd.DataFrame(C).ffill().to_numpy()
buy=D.searchsorted(W[t0+1:t0+1+Q]).astype(np.int64);a,b=('2004-08-16','2018-01-01') if per=='dev' else ('2018-01-01','2022-01-01')
q0=int(np.searchsorted(W[t0+1:t0+1+Q],pd.Timestamp(a)));q1=int(np.searchsorted(W[t0+1:t0+1+Q],pd.Timestamp(b)));tend=int(D.searchsorted(pd.Timestamp(b)))
@nb.njit
def rnd(d,q,s):
    x=np.uint64(d*1000003+q*7919+s*104729+12345);x=(x^(x>>np.uint64(30)))*np.uint64(0xbf58476d1ce4e5b9);x=(x^(x>>np.uint64(27)))*np.uint64(0x94d049bb133111eb);return x^(x>>np.uint64(31))
@nb.njit
def sim(ok,q0,q1,buy,tend,O,C,V,N,R,d,c,full,eq,off):
    S=O.shape[1];sh=np.zeros(S);bp=np.zeros(S);bt=np.zeros(S,np.int64);hold=np.empty(S,np.int64);nh=0;cash=1.;nt=0;win=0;hd=0.;turn=0.;fill=0.;nr=0;pv=1.;t=buy[q0];key=np.empty(S);tg=np.zeros(S,np.bool_);T0=t
    for q in range(q0,q1):
        u=buy[q];e=buy[q+1] if q+1<q1 else tend
        if q==q0 or (q-q0)%R==off:
            val=cash;lock=0.;keep=0
            for i in range(nh):
                s=hold[i];x=O[u,s] if V[u,s] else C[u-1,s];val+=sh[s]*x
            tg[:]=False;cnt=0
            for i in range(nh):                                     # 거래정지 종목은 팔 수 없다. 조건에 남은 종목은 유지
                s=hold[i]
                if not V[u,s]:lock+=sh[s]*C[u-1,s];cnt+=1
                elif ok[q,s]:tg[s]=True;cnt+=1
            nc=0
            for s in range(S):
                key[s]=2.**65
                if ok[q,s] and V[u,s] and not tg[s] and sh[s]==0.:key[s]=float(rnd(d,q,s));nc+=1
            need=min(max(N-cnt,0),nc)
            if need>0:
                th=np.partition(key,need-1)[need-1]
                for s in range(S):
                    if key[s]<=th and key[s]<2.**64+1:tg[s]=True
            m_=0
            for s in range(S):m_+=tg[s]
            w=(val-lock)/m_ if full and m_ else min(val/N,(val-lock)/max(m_,1));w*=(1-c);n2=0;tr=0.
            for s in range(S):
                if sh[s]>0. and not V[u,s]:hold[n2]=s;n2+=1;continue
                if sh[s]==0. and not tg[s]:continue
                x=O[u,s];n=w/x if tg[s] else 0.;dv=(n-sh[s])*x;cash-=dv+abs(dv)*c;tr+=abs(dv)
                if sh[s]==0.:bp[s]=x;bt[s]=u
                if n==0.:nt+=1;win+=x/bp[s]*(1-c)/(1+c)>1;hd+=u-bt[s]
                else:hold[n2]=s;n2+=1
                sh[s]=n
            nh=n2;turn+=tr/2/val;fill+=nh;nr+=1
        for t in range(u,e):
            v=cash
            for i in range(nh):v+=sh[hold[i]]*C[t,hold[i]]
            eq[t-T0]=v
    for i in range(nh):s=hold[i];nt+=1;win+=C[tend-1,s]/bp[s]*(1-c)/(1+c)>1;hd+=tend-bt[s]
    return nt,win,hd/5,turn,fill/nr
@nb.njit
def meas(eq,n,ys):
    pk=1.;dd=0.
    for i in range(n):pk=max(pk,eq[i]);dd=min(dd,eq[i]/pk-1)
    return max(eq[n-1],1e-9)**(1/ys)-1,dd
@nb.njit(parallel=True)
def run(oks,st,q1,buy,tend,O,C,V,NN,RR,K,c,full,yrs):
    nc=len(st);out=np.full((nc,len(RR),len(NN),K,11),np.nan)
    for x in nb.prange(nc*len(RR)):
        i=x//len(RR);r=x%len(RR);eq=np.empty(tend);
        if st[i]<0:continue
        n=tend-buy[st[i]]
        for g in range(len(NN)):
            for d in range(K):
                off=(d*RR[r])//K;o=out[i,r,g,d];nt,wn,hd,tu,fi=sim(oks[i],st[i],q1,buy,tend,O,C,V,NN[g],RR[r],d,c,full,eq,off);o[0],o[1]=meas(eq,n,yrs[i]);o[2]=nt;o[3]=wn/max(nt,1);o[4]=hd/max(nt,1);o[5]=tu/yrs[i];o[6]=fi
                nw=(n-756)//21+1
                if n>756:
                    w=np.empty(nw)
                    for a in range(nw):w[a]=(max(eq[a*21+755],1e-9)/eq[a*21])**(1/3)-1
                    w.sort();z=max(1,int(np.ceil(nw*.05)));o[7]=w[nw//2] if nw%2 else (w[nw//2]+w[nw//2-1])/2;o[8]=w[-z:].mean();o[9]=w[:z].mean()
    return out
import ui_exhaustive as UX
conds=[];oks=[];st=[];cov=[((B[i]>=0).sum(1)/np.maximum(U.sum(1),1)) for i in range(22)]
for i,f in enumerate(I['F']):
    if os.environ.get('ONLY') and f not in os.environ['ONLY'].split(','):continue          # 검산용
    g=np.flatnonzero(cov[i][q0:q1]>=.3);s0=q0+int(g[0]) if len(g) else -1
    if s0>=0 and (D[tend-1]-D[buy[s0]]).days/365.25<3:s0=-1
    lb=UX._band_labels(f,plan='p3')
    for j in range(I['NB'][i]):conds.append((f,j,str(lb.get(j,j))));oks.append(B[i]==j);st.append(s0)
st=np.array(st);yrs=np.array([(D[tend-1]-D[buy[s]]).days/365.25 if s>=0 else 1. for s in st]);oks=np.stack(oks);J=np.array(NN),np.array(RR)
print(m,per,D[buy[q0]].date(),D[tend-1].date(),'조건',len(conds),'기간 부족',int((st<0).sum()),flush=True)
A=run(oks,st,q1,buy,tend,O,C,V,*J,K,CO,False,yrs);A0=run(oks,st,q1,buy,tend,O,C,V,*J,K,0.,False,yrs);EW=run(U[None],np.array([q0]),q1,buy,tend,O,C,V,np.array([U.shape[1]]),J[1],K,CO,True,np.array([(D[tend-1]-D[buy[q0]]).days/365.25]))
def ixs(s):
    e=IX[buy[s]:tend]/IX[buy[s]-1 if buy[s] else 0];y=(D[tend-1]-D[buy[s]]).days/365.25;w=np.sort([(e[a*21+755]/e[a*21])**(1/3)-1 for a in range((len(e)-756)//21+1)]);z_=max(1,int(np.ceil(len(w)*.05)));return e[-1]**(1/y)-1,(e/np.maximum.accumulate(e)-1).min(),np.median(w),w[-z_:].mean(),w[:z_].mean()
IC={s:ixs(s) for s in set(st[st>=0])|{q0}};rows=[];r1=lambda x:None if x is None or not np.isfinite(x) else round(float(x),4)
for i,(f,j,l) in enumerate(conds):
    for r,R in enumerate(RR):
        for g,N in enumerate(NN):
            a=np.nanmedian(A[i,r,g],0) if st[i]>=0 else np.full(11,np.nan);h=dict(factor=f,bin=j,rebalance=R,max_pos=N,init=f'1/{N}',max_w=None,weight='equal',pyramid='없음',max_new=0,stop=0,trail=0,rs_exit=0,rank_out=0,order='무작위20',market=m,period=per,cost=CO)
            ic=IC[st[i]][0] if st[i]>=0 else np.nan;rows.append(dict(scene=1,axis_value=N,market=m,period=per,params_hash=hashlib.sha1(json.dumps(h,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12],factor=f,bin=l,rebalance=R,n_trades=None if st[i]<0 else int(a[2]),cagr=r1(a[0]),cagr_gross=r1(np.nanmedian(A0[i,r,g,:,0])) if st[i]>=0 else None,cagr_ex=r1(a[0]-ic),mdd=r1(a[1]),calmar=r1(np.nanmedian(A[i,r,g,:,0]/np.minimum(A[i,r,g,:,1],-1e-6)*-1)) if st[i]>=0 else None,median=r1(a[7]),top5=r1(a[8]),worst5=r1(a[9]),win=r1(a[3]),hold_wk=r1(a[4]),turnover=r1(a[5]),avg_pos=r1(a[6]),start=str(D[buy[st[i]]].date()) if st[i]>=0 else None,status='기간 부족' if st[i]<0 else '거래 부족' if a[2]<30 else '실행'))
pd.DataFrame(rows).to_json(f'{out}/s1_{m}_{per}.jsonl',orient='records',lines=True,force_ascii=False)
ctl={'index':[r1(x) for x in IC[q0]],'ew':{R:[r1(x) for x in np.nanmedian(EW[0,r,0],0)] for r,R in enumerate(RR)}};json.dump(ctl,open(f'{out}/s1c_{m}_{per}.json','w'));print(m,per,ctl)
if __name__=='__main__' and per=='dev':       # 손 검산: 한 조건·한 추첨을 판다스로 다시
    i=[x for x,(f,j,l) in enumerate(conds) if f=='pbr'][1];R,N,d=13,10,0;h={};cash=1.;e=[];ok=oks[i]
    for q in range(int(st[i]),q1):
        u=buy[q]
        if (q-int(st[i]))%R==0:
            px={s:(O[u,s] if V[u,s] else C[u-1,s]) for s in h};val=cash+sum(h[s]*px[s] for s in h);L=[s for s in h if not V[u,s]];Kp=[s for s in h if V[u,s] and ok[q,s]];cand=sorted([s for s in range(ok.shape[1]) if ok[q,s] and V[u,s] and s not in h],key=lambda s:int(rnd(d,q,s)))[:max(N-len(L)-len(Kp),0)];lk=sum(h[s]*px[s] for s in L);T_=Kp+cand;w=min(val/N,(val-lk)/max(len(T_),1))*(1-CO);new={s:h[s] for s in L};fee=0
            for s in T_:new[s]=w/O[u,s]
            fee=sum(abs(new.get(s,0)-h.get(s,0))*(px[s] if s in px else O[u,s]) for s in set(new)|set(h))*CO;cash=val-fee-sum(new[s]*(px[s] if s in px else O[u,s]) for s in new);h=new
    v=cash+sum(h[s]*C[tend-1,s] for s in h);print('검산',conds[i],'시작',D[buy[st[i]]].date(),round((v**(1/yrs[i])-1)*100,4),round(A[i,1,3,0,0]*100,4))
