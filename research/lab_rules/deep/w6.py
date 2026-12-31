# TOP 5 마다: 따로 짠 느린 계산기로 재계산(검산) + 13주마다 새로 시작 + 비용 두 배 + 많이 번 3종목 제외
import sys,json,numpy as np
m=sys.argv[1];s=open('t1.py').read().split('OUT={}')[0];exec(s);TT=json.load(open(f't1_{m}.json'));O,C_,L_,F_,dead=[z[k] for k in('O','C','L','F','dead')];fs,fe,fd=z['fs'],z['fe'],z['fd'];st_=z['st'];mo=z['mo'];TR={1:10,2:15,3:20,4:25,5:30};HO={1:4,3:13,4:26,5:52};bl=z['bl']
on=lambda g,t:bool(st_[g,t]) if g<nS else not st_[g-nS,t]
def slow(p,w,s0,cs=cost,ban=()):                        # 느리지만 읽기 쉬운 계산기: 금요일 종가로 정하고 다음 주 시가에 산다
    its=[IT[t] for t in p[:2] if t>=0];cc=[i for i in its if i[0]=='C'];M=f(U) if not cc else f(cc[0][1])
    if len(cc)>1:M=M|f(cc[1][1]) if p[2] else M&f(cc[1][1])
    M=M.copy()
    for j in ban:M[:,j]=False
    ss=[(i[1],i[2]) for i in its if i[0]=='S'];off=sum(i[1] for i in its if i[0]=='M');n=(0,5,10,20,30,50)[w[1]];tr=TR[w[3]] if w[2]==7 else 0;ho=HO[w[3]] if w[2]==9 else 0
    cash=1.;H={};sell=set();buy=[];eq=np.ones(W);ep=1.;pnl={};sh=1.
    for t in range(W):
        keep_=set()
        for j in list(sell):
            if j in H:
                if O[t,j]>0:v=H[j][0]*O[t,j]*(1-cs);cash+=v;pnl[j]=pnl.get(j,0)+v/ep;del H[j]
                else:keep_.add(j)
        sell=keep_;need=sum(x for j,x in buy if O[t,j]>0)*ep*(1+cs);sc=min(1,cash/need) if need>0 else 1
        for j,x in buy:
            if O[t,j]>0:
                a=min(x*ep*sc,cash/(1+cs))
                if a<=ep*1e-4:continue
                cash-=a*(1+cs);H[j]=[a/O[t,j],O[t,j],0.,t];pnl[j]=pnl.get(j,0)-a*(1+cs)/ep
        for j in list(H):
            u_,pk_,sp_,t0=H[j]
            if sp_>0 and L_[t,j]<=sp_:
                px=Z.lock(fd[fs[t,j]:fe[t,j]],sp_) if fe[t,j]>fs[t,j] else min(O[t,j],sp_) if O[t,j]>0 else sp_;v=u_*px*(1-cs);cash+=v;pnl[j]=pnl.get(j,0)+v/ep;del H[j];sell.discard(j);continue
            if C_[t,j]>0:
                H[j][1]=max(pk_,C_[t,j])
                if tr:H[j][2]=max(sp_,H[j][1]*(1-tr/100))
            elif dead[t,j]:v=u_*F_[t,j]*(1-cs);cash+=v;pnl[j]=pnl.get(j,0)+v/ep;del H[j];sell.discard(j)
        v=cash+sum(h[0]*F_[t,j] for j,h in H.items());ep=eq[t]=v
        tg=1.;stop=False
        for g,a in ss:
            if on(g,t):
                if a==1:stop=True
                else:tg=min(tg,.5 if a==2 else 0.)
        if off>>(int(mo[t])-1)&1:tg=0.
        for j in H:
            if (ho and t-H[j][3]>=ho-1) or tg<=0:sell.add(j)
        buy=[]
        if tg>0 and not stop and t>=s0:
            room=n-sum(j not in sell for j in H)
            for j in od[w[0],t]:
                if room<=0 or j<0:break
                if M[t,j] and j not in H:buy.append((j,tg/n));room-=1
    return eq,pnl
wn=lambda e,s:[float(x) for x in win(np.asarray(e,float),s)]
ST5={}
for lst in(('수익 가장 나쁜 시작','낙폭','종합')+(('수익22년','종합22년') if m=='KR' else ())):
    print('##',lst)
    for e in TT[lst][:5]:
        p,w=e['p'],e['w'];key=str((p,w))
        if key not in ST5:
            sp=spec(p);PP=sp[0][None];r=sp[2].copy();r[0],r[1]=w[0],w[1];r[2:4]=0;r[w[2]]=w[3];s0=int(np.where(PP>=0,S0[PP],0).max());K_=list(range(0,W-s0-262,13));LL=len(K_);CA=np.full((1,2,W,od.shape[2]),-1,od.dtype);Z.cand(A,PP,np.array([sp[1]]),od[:2].copy(),CA);CB=np.repeat(CA,LL,0)
            for a,k in enumerate(K_):CB[a,:,:s0+k]=-1
            go=lambda X,ss_,c_:(lambda E,o:(Z.run(X,1,np.repeat(r[None],len(X),0),D,c_,ss_,ye,o,np.full((len(X),NY),np.nan),np.zeros((len(X),NY)),E),E)[1])(np.zeros((len(X),W)),np.zeros((len(X),6)))
            sv=np.array([s0+k for k in K_]);E=go(CB,sv,cost);E2=go(CA,np.array([s0]),2*cost);a=np.array([wn(E[i],sv[i]) for i in range(LL)]);I_=np.array([wn(ix,q) for q in sv]);b0=np.array([wn(E[0],q) for q in sv]);df=a[:,0]-b0[:,0]
            se,pn=slow(p,w,0);q=wn(se,s0);tot=sum(pn.values());top3=sorted(pn,key=lambda j:-pn[j])[:3];x3=wn(slow(p,w,0,ban=top3)[0],s0);
            ST5[key]=dict(c=wn(E[0],s0),slow=q,cost2=wn(E2[0],s0),x3=x3,share3=sum(pn[j] for j in top3)/tot,dlo=float(np.percentile(df,5)),dhi=float(np.percentile(df,95)),beat=float((a[:,0]>I_[:,0]).mean()),worst=float(a[:,1].min()),n=LL)
        x=ST5[key];g=lambda y:f'{y[0]:.1f}/{y[1]:.0f}';print(e['n'],'|',g(x['c']),'검산',g(x['slow']),'| 비용2배',g(x['cost2']),'| 상위3종목 뺌',g(x['x3']),f"몫 {x['share3']:.0%} | 새 시작 {x['n']}번: 차이 {x['dlo']:+.1f}~{x['dhi']:+.1f} 지수이김 {x['beat']:.0%} 최악낙폭 {x['worst']:.0f}",flush=True)
json.dump(ST5,open(f'w6_{m}.json','w'),ensure_ascii=False,default=float)
