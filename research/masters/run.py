# 대가 전략 재현(사전등록 docs/research/2026-12-29_대가전략_사전등록.md). python run.py KR|US|BAA 자료폴더 결과폴더
import sys,json,numpy as np,pandas as pd,numba as nb
m,S,out=sys.argv[1:4]
class Book:                                    # 일봉 장부: 신호 다음 날 시가에 매매, 거래 없는 종목은 미룸
    def __init__(s,O,C,V,cost):s.O,s.C,s.V,s.c=O,C,V,cost;s.CF=pd.DataFrame(C).ffill().to_numpy();s.last=len(C)-1-np.argmax(np.isfinite(C[::-1]),0);s.h={};s.cash=1.;s.turn=0.;s.fees=0.
    def val(s,t):return s.cash+sum(n*s.CF[t,j] for j,n in s.h.items())
    def opx(s,t,j):return s.O[t,j] if s.V[t,j] and np.isfinite(s.O[t,j]) else s.CF[t-1,j]
    def ok(s,t,j):return s.V[t,j] and s.O[t,j]>0
    def trade(s,t,j,n):                          # n = 목표 주식 수
        d=n-s.h.get(j,0.);x=d*s.O[t,j];s.cash-=x+abs(x)*s.c;s.turn+=abs(x)/2;s.fees+=abs(x)*s.c
        if n>0:s.h[j]=n
        else:s.h.pop(j,None)
    def dead(s,t):
        for j in [j for j in s.h if s.last[j]<t]:x=s.h.pop(j)*s.CF[t,j];s.cash+=x*(1-s.c)
def stat(eq,D,a=None,b=None):
    e=pd.Series(eq,index=D).dropna();e=e[(e.index>=(a or e.index[0]))&(e.index<=(b or e.index[-1]))];y=(e.index[-1]-e.index[0]).days/365.25;r=e.pct_change().dropna();return dict(cagr=round(((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100,1),mdd=round((e/e.cummax()-1).min()*100,1),sh=round(r.mean()/r.std()*252**.5,2))
def weights(D,O,C,V,cost,plan,t0,dl=0):               # plan[t] = {종목: 비중} — t 종가 신호, t+1 시가 매매
    B=Book(O,C,V,cost);eq=np.full(len(D),np.nan);tg=None;eq[t0]=1.;late=set()
    for t in range(t0+1,len(D)):
        if t-1 in plan:tg=plan[t-1];late=set(tg)|set(B.h);E=B.cash+sum(n*B.opx(t,j) for j,n in B.h.items());lock=sum(n*B.opx(t,j) for j,n in B.h.items() if not B.ok(t,j));E=E*(1-2*cost*.5)
        if late:
            can=[j for j in late if B.ok(t,j)]
            for j in sorted(can,key=lambda j:tg.get(j,0)*E/B.O[t,j]-B.h.get(j,0)>0):             # 파는 것부터
                n=tg.get(j,0)*E/B.O[t,j];d=(n-B.h.get(j,0))*B.O[t,j]
                if d>0 and d*(1+cost)>B.cash:n=B.h.get(j,0)+max(B.cash,0)/(1+cost)/B.O[t,j]
                B.trade(t,j,n);late.discard(j)
            if t-1 not in plan and len(late) and min(plan,key=lambda k:abs(k-t+21))<t-20:late=set()   # 한 달 넘게 못 산 것은 포기
        B.dead(t);eq[t]=B.val(t)
    yrs=(D[-1]-D[t0]).days/365.25;return eq,B.turn/yrs/np.nanmean(eq)
if m!='BAA':
    z=np.load(f'{S}/{m}.npz');D=pd.DatetimeIndex(z['D']);O,H,L,C,V,M,DY,P=(z[k] for k in('O','H','L','C','V','M','DY','P'));IX,IP=z['IX'],z['IP'];M=np.where(np.isfinite(C),M,np.nan);sym=z['sym'];T,N=C.shape;CF=pd.DataFrame(C).ffill().to_numpy()
    t0=int(np.searchsorted(D,pd.Timestamp('2004-06-30' if m=='KR' else '2012-03-30')));t0=int(np.flatnonzero((D.month[:-1]!=D.month[1:])&(np.arange(T-1)>=t0-3))[0])
    ST={};TURN={};HOLD={};costs=(.005,.0015) if m=='KR' else (.003,.0015)
    # ── 컨서버티브 포뮬러
    me=np.flatnonzero(np.r_[D.month[:-1]!=D.month[1:],False]);mc=CF[me].copy();mc[~np.isfinite(CF[me])]=np.nan;mr=mc[1:]/mc[:-1]-1;sh=M/P;sa=pd.DataFrame(sh[me]).rolling(24,min_periods=24).mean().to_numpy();npy=DY[me]/100-(sh[me]/sa-1)
    plan={k:{} for k in('c100','c20','all','lowvol','c100_dy')};pick={}
    rk=lambda x:pd.Series(x).rank(ascending=False).to_numpy()
    for a,t in enumerate(me):
        if t<t0 or D[t].month%3:continue
        ok=np.flatnonzero(np.isfinite(M[t])&V[t]&(M[t]>0));u=ok[np.argsort(-M[t,ok])[:1000]];plan['all'][t]={j:1/len(u) for j in u}
        full=np.isfinite(mr[a-36:a][:,u]).all(0);v=np.where(full,mr[a-36:a][:,u].std(0,ddof=1),np.nan);uu=u[np.isfinite(v)];v=v[np.isfinite(v)];lo=uu[np.argsort(v)[:500 if len(uu)>=1000 else len(uu)//2]];plan['lowvol'][t]={j:1/len(lo) for j in lo}
        mom=mc[a-1,lo]/mc[a-12,lo]-1
        for nm,y in(('',npy[a,lo]),('_dy',DY[t,lo])):
            g=np.isfinite(mom)&np.isfinite(y);s=rk(np.where(g,mom,np.nan))+rk(np.where(g,y,np.nan));o=lo[g][np.argsort(s[g],kind='stable')]
            plan['c100'+nm][t]={j:.01 for j in o[:100]}
            if not nm:plan['c20'][t]={j:.05 for j in o[:20]};pick[t]=len(uu)
    for k in plan:
        for c in costs[:1] if k in('c100_dy',) else costs:
            e,tn=weights(D,O,C,V,c,plan[k],t0);ST[f'{k}|{c}']=e;TURN[f'{k}|{c}']=round(tn*100)
    print('36개월 자료 있는 종목 수',list(pick.values())[::12],flush=True)
    # ── 클레노
    lc=np.log(np.where(V|np.isfinite(C),CF,np.nan));n=90;x=np.arange(n)-(n-1)/2;sx=(x*x).sum();ma=pd.DataFrame(CF).rolling(100).mean().to_numpy();im=pd.Series(IP).rolling(200).mean().to_numpy()
    cp=np.vstack([np.full(N,np.nan),CF[:-1]]);TR=np.maximum(np.maximum(np.where(V,H,cp),cp)-np.minimum(np.where(V,L,cp),cp),0);AT=pd.DataFrame(TR).rolling(20).mean().to_numpy();G=pd.DataFrame(abs(CF/cp-1)>.15).rolling(90).max().to_numpy()
    def clenow(cost,use_ix=True,top=500):
        B=Book(O,C,V,cost);eq=np.full(T,np.nan);eq[t0]=1.;wk=0;inv=[];nh=[];order=None
        for t in range(t0+1,T):
            if order:                                                           # 어제 신호 → 오늘 시가
                sell,buy,resize,E0=order;order=None
                for j in list(sell):
                    if j in B.h and B.ok(t,j):B.trade(t,j,0)
                for j,n_ in resize.items():
                    if j in B.h and B.ok(t,j) and n_<B.h[j]:B.trade(t,j,n_)
                for j,n_ in list(resize.items())+buy:
                    if B.ok(t,j) and n_>B.h.get(j,0) and (j in B.h)==(j in resize):
                        if (n_-B.h.get(j,0))*B.O[t,j]*(1+cost)<=B.cash:B.trade(t,j,n_)
                        elif j not in resize:break                                 # 순위대로 사다 현금이 모자라면 멈춘다
            B.dead(t);eq[t]=B.val(t);nh.append(len(B.h));inv.append(1-B.cash/eq[t])
            if D[t].weekday()==2 or (D[t].weekday()>2 and D[t-1].weekday()<2) or (D[t].weekday()<2 and D[t-1].weekday()<2 and (D[t]-D[t-1]).days>=6):
                wk+=1;ok=np.flatnonzero(np.isfinite(M[t])&V[t]&(M[t]>0));u=ok[np.argsort(-M[t,ok])[:top]];y=lc[t-n+1:t+1][:,u];y=y-y.mean(0);b=(x[:,None]*y).sum(0)/sx;r2=(b*b*sx)/np.maximum((y*y).sum(0),1e-12);s=np.where(np.isfinite(b),(np.exp(b*250)-1)*r2,-9);o=u[np.argsort(-s,kind='stable')];q=[int(j) for j in o[:top//5] if CF[t,j]>ma[t,j] and G[t,j]==0];Q=set(q);E=eq[t]
                f=lambda j:E*.001/AT[t,j];sell=[j for j in B.h if j not in Q];rs={j:f(j) for j in B.h if j in Q} if wk%2==0 else {};buy=[(j,f(j)) for j in q if j not in B.h and AT[t,j]>0] if (not use_ix or IP[t]>im[t]) else []
                order=(sell,buy,rs,E)
        yrs=(D[-1]-D[t0]).days/365.25;return eq,B.turn/yrs/np.nanmean(eq),np.mean(inv),np.mean(nh)
    for c in costs:
        e,tn,iv,nh=clenow(c);ST[f'clenow|{c}']=e;TURN[f'clenow|{c}']=round(tn*100);HOLD[f'clenow|{c}']=(round(iv*100),round(nh,1))
    ix=IX/IX[t0];ix[:t0]=np.nan;ST['index']=ix;pub={'c':'2018-09-01','k':'2015-09-01'}
else:
    d=pd.read_parquet(f'{S}/etf.parquet').loc[:'2026-12-11'];d=d[d[('SPY','c')].notna()];D=d.index;fx=d[('KRW=X','c')].ffill();nm=[s for s in d.columns.levels[0] if s!='KRW=X'];C=np.column_stack([d[(s,'c')] for s in nm]);O=np.column_stack([d[(s,'o')] for s in nm]);V=np.isfinite(C)&np.isfinite(O);J={s:i for i,s in enumerate(nm)}
    OFF='SPY QQQ IWM VGK EWJ VWO VNQ DBC GLD TLT HYG LQD'.split();DEF='TIP DBC BIL IEF TLT LQD BND'.split();CAN='SPY VWO VEA BND'.split();me=np.flatnonzero(np.r_[D.month[:-1]!=D.month[1:],False]);mc=C[me];plan={'baa':{},'baa4':{},'6040':{}};dfn=[]
    for a,t in enumerate(me):
        if a<12 or not np.isfinite(mc[a-12:a+1][:,[J[s] for s in set(OFF+DEF+CAN)]]).all():continue
        r=lambda j,k:mc[a,j]/mc[a-k,j]-1;w=lambda j:12*r(j,1)+4*r(j,3)+2*r(j,6)+r(j,12);sm=lambda j:mc[a,j]/mc[a-12:a+1,j].mean();bad=any(w(J[s])<0 for s in CAN);dfn.append(bad);W={}
        dd={}
        for s in sorted(DEF,key=lambda s:-sm(J[s]))[:3]:s=s if sm(J[s])>=sm(J['BIL']) else 'BIL';dd[J[s]]=dd.get(J[s],0)+1/3
        plan['baa'][t]=dd if bad else {J[s]:1/6 for s in sorted(OFF,key=lambda s:-sm(J[s]))[:6]};plan['baa4'][t]=dd if bad else {J[max('QQQ VWO VEA BND'.split(),key=lambda s:sm(J[s]))]:1.};plan['6040'][t]={J['SPY']:.6,J['IEF']:.4}
    t0=min(plan['baa']);costs=(.0015,0.);ST={};TURN={};HOLD={'방어 비율':round(np.mean(dfn)*100)}
    for k in plan:
        for c in costs:e,tn=weights(D,O,C,V,c,plan[k],t0);ST[f'{k}|{c}']=e;TURN[f'{k}|{c}']=round(tn*100)
    x=C[:,J['SPY']]/C[t0,J['SPY']];x[:t0]=np.nan;ST['index']=x;f=(fx/fx.iloc[t0]).to_numpy();ST['baa_원화|0.0015']=ST['baa|0.0015']*f;ST['index_원화']=x*f;pub={}
E_=pd.DataFrame(ST,index=D).iloc[t0:];E_.to_parquet(f'{out}/eq_{m}.parquet');rows=[]
for k in E_:
    p='2022-08-01' if m=='BAA' else '2015-09-01' if k.startswith('clenow') else '2018-09-01';r=dict(전략=k,**stat(E_[k],E_.index));r.update({'공개뒤_'+a:b for a,b in stat(E_[k],E_.index,p).items()});r.update({'5년_'+a:b for a,b in stat(E_[k],E_.index,'2021-12-11').items()});r['회전%']=TURN.get(k);r['투자·종목']=HOLD.get(k);rows.append(r)
r=pd.DataFrame(rows);r.to_csv(f'{out}/res_{m}.csv',index=False);print(m,E_.index[[0,-1]].date);print(r.to_string());print(HOLD);print('지수 2015-09~',stat(E_['index'],E_.index,'2015-09-01'))
Y=E_.groupby(E_.index.year).last();Y=(Y/Y.shift(1).fillna(1)-1)*100;print(Y[[k for k in Y if k.endswith(('|0.005','|0.003','index')) or m=='BAA']].round(0).astype(int).T.to_string())
