import os,sys;_T=os.path.dirname(os.path.abspath(__file__))+'/';exec(open(_T+'t3k.py').read().split("if __name__=='__main__'")[0])
O,C_,L_,F_,dead=[z[k] for k in('O','C','L','F','dead')];fs,fe,fd=z['fs'],z['fe'],z['fd'];st_=z['st'];mo=z['mo'];TR={1:10,2:15,3:20,4:25,5:30};HO={1:4,3:13,4:26,5:52};bl=z['bl']
on=lambda g,t:bool(st_[g,t]) if g<nS else not st_[g-nS,t]
def slow(p,w,s0,cs=cost,ban=()):                        # 느리지만 읽기 쉬운 계산기: 금요일 종가로 정하고 다음 주 시가에 산다
    its=[IT[t] for t in p[:2] if t>=0];cc=[i for i in its if i[0]=='C'];XX=[IT[t] for t in p[3:] if t>=0];M=F(U) if not cc else F(cc[0][1])
    if len(cc)>1:M=M|F(cc[1][1]) if p[2] else M&F(cc[1][1])
    its+=XX
    for x3_ in XX:
        if x3_[0]=='C':M=M&F(x3_[1])
    M=M.copy();mwx=1.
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
                cash-=a*(1+cs);H[j]=[a/O[t,j],O[t,j],O[t,j]*(1-tr/100) if tr else 0.,t];pnl[j]=pnl.get(j,0)-a*(1+cs)/ep
        for j in list(H):
            u_,pk_,sp_,t0=H[j]
            if sp_>0 and float(L_[t,j])<=sp_:
                px=Z.lock(fd[fs[t,j]:fe[t,j]],sp_) if fe[t,j]>fs[t,j] else min(O[t,j],sp_) if O[t,j]>0 else sp_;v=u_*px*(1-cs);cash+=v;pnl[j]=pnl.get(j,0)+v/ep;del H[j];sell.discard(j);continue
            if C_[t,j]>0:
                H[j][1]=float(max(pk_,C_[t,j]))
                if tr:H[j][2]=max(sp_,H[j][1]*(1-tr/100))
            elif dead[t,j]:v=u_*F_[t,j]*(1-cs);cash+=v;pnl[j]=pnl.get(j,0)+v/ep;del H[j];sell.discard(j)
        v=cash+sum(h[0]*F_[t,j] for j,h in H.items());ep=eq[t]=v
        tg=1.;stop=False;SB=np.zeros(M.shape[1],bool)
        for g,a in ss:
            b_=g if g<nS else g-nS
            if a==1 and b_<4:SB=SB|(bl[b_,t] if g<nS else ~bl[b_,t])   # 코스피·코스닥을 따로 보는 신호
            elif on(g,t):
                if a==1:stop=True
                else:tg=min(tg,.5 if a==2 else 0.)
        if off>>(int(mo[t])-1)&1:tg=0.
        if tg>0:sell.clear()                       # 거래정지로 못 판 종목은 신호가 풀리면 다시 판단
        for j in H:
            if (ho and t-H[j][3]>=ho-1) or tg<=0:sell.add(j)
        buy=[]
        if tg>0 and not stop and t>=s0:
            room=n-sum(j not in sell for j in H)
            for j in od[w[0],t]:
                if room<=0 or j<0:break
                if M[t,j] and j not in H and not SB[j]:buy.append((j,tg/n));room-=1
    return eq,pnl
wn=lambda e,s:[float(x) for x in win(np.asarray(e,float),s)]

CLEAN=True;K_=int(sys.argv[1]);TT=json.load(open(f't3k_{m}{TG}.json'));AL=[];
for l in TT:
    for p,w in TT[l]:
        if (p,w) not in AL:AL.append((p,w))
RES_={}
def four(p):                                            # 네 개에서 하나씩 뺀 세 개(남은 것이 늘 모두 만족이 되는 것만)
    L=[((p[0],p[1],p[2],p[4]),nm(p[3])),((p[0],p[1],p[2],p[3]),nm(p[4]))]
    return L if p[2] else L+[((p[1],p[3],0,p[4]),nm(p[0])),((p[0],p[3],0,p[4]),nm(p[1]))]
g=lambda y:f'{y[0]:.1f}/{y[1]:.0f}'
for p,w in AL[K_::3]:
    rl_=[t for t in(p[0],p[1],*p[3:]) if t>=0 and IT[t][0]=='R'];sp=spec3(p);s0=sp[2];wy1=np.array([w]);v,o,s,I,CA,E=measure([sp],wy1);base=wn(E[0],s0);Ks=list(range(0,W-s0-262,13));LL=len(Ks);CB=np.repeat(CA,LL,0)
    for a,k in enumerate(Ks):CB[a,:,:s0+k]=-1
    r=sp[1].copy();r[0],r[1]=w[0],w[1];r[2:4]=0;r[w[2]]=w[3]
    def go(X,ss_,c_):
        E=np.zeros((len(X),W));Z.run(X,1,np.repeat(r[None],len(X),0),D,c_,ss_,ye,np.zeros((len(X),6)),np.full((len(X),NY),np.nan),np.zeros((len(X),NY)),E);return E
    sv=np.array([s0+k for k in Ks]);E_=go(CB,sv,cost);a=np.array([wn(E_[i],sv[i]) for i in range(LL)]);I_=np.array([wn(ix,q) for q in sv]);E2=go(CA,np.array([s0]),2*cost);E4=go(CA,np.array([s0]),4*cost)
    se,pn=slow(p,w,s0) if not rl_ else (E[0],{0:1,1:1,2:1});top3=sorted(pn,key=lambda j:-pn[j])[:3];x3=wn(slow(p,w,s0,ban=top3)[0],s0) if not rl_ else (np.nan,np.nan)
    sub=[]                                             # 조건을 하나씩 뺐을 때(같은 담는 방법, 같은 시작 주)
    for q,lb in((((p[0],-1,0,-1),nm(p[1])),((p[1],-1,0,-1),nm(p[0]))) if p[1]>=0 else ()) if p[3]<0 else four(p) if len(p)>4 else ((((p[0],p[1],p[2],-1),nm(p[3])),)+((((p[0],p[3],0,-1),nm(p[1])),((p[1],p[3],0,-1),nm(p[0]))) if not p[2] else ())):
        q=list(q);q[:2]=sorted(q[:2]) if q[1]>=0 else q[:2];x=measure([spec3(q)],wy1)[5];sub.append((lb,g(wn(x[0],s0))))
    RES_[str((p,w))]=dict(n=nam(p),c=base,slow=wn(se,s0),cost2=wn(E2[0],s0),cost4=wn(E4[0],s0),x3=x3,beat=float((a[:,0]>I_[:,0]).mean()),worst=float(a[:,1].min()),sub=sub);x=RES_[str((p,w))]
    print(nam(p),w,'|',g(base),'검산',g(x['slow']),'(규칙 있어 생략)' if rl_ else '','| 비용2배',g(x['cost2']),'4배',g(x['cost4']),'| 3종목 뺌',g(x3),f"| 새 시작 {LL}번 이김 {x['beat']:.0%} 최악 {x['worst']:.0f} | 빼면",'; '.join(f'{a_}: {b_}' for a_,b_ in sub),flush=True)
json.dump(RES_,open(f'k6_{m}{TG}_{K_}.json','w'),ensure_ascii=False,default=float)
