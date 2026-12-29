# 검산: 계좌를 주식 수로 들고 가는 별도 구현(비중 갱신 방식 아님)으로 무작위 조합을 다시 계산
import sys;from sim import *
d=np.load(f'{out}/{m}_{ui}.npz');R=d['R'];e=np.cumprod(1+R.astype(float),1);cg=(e[:,-1]**(52/W)-1)*100;I=d['I']
def slow(a):
    pk=PK[a[0],a[1]];n=NN[a[2]];wt,add,cap,ex,idx=a[3],a[4],CAP[a[5]],a[6],a[7];c=.005 if m=='KR' else .003;ic=.001 if idx else 0;H={};sold={};cash=1.;xs=0.;V=[1.]
    P=lambda u,j:O[u,j] if O[u,j]>0 else LC[u-1,j]
    for q in range(W):
        t=t0+q;u=t+1
        for j in list(H):
            if u>last[j]:cash+=H[j]['sh']*LC[t,j]*(1-c);del H[j]
        tot=cash+xs*ix[t]+sum(h['sh']*P(u,j) for j,h in H.items())
        for j in list(H):
            h=H[j];dd=LC[t,j]/h['pk']-1;s=[dd<=-.2,dd<=-.3,dd<=-.4,A40[t,j],R40[t,j],h['age']>=52][ex]
            if not O[u,j]>0:continue
            if s:cash+=h['sh']*O[u,j]*(1-c);sold[j]=q;del H[j]
            elif h['sh']*O[u,j]>cap*1.2*tot:y=h['sh']*O[u,j]-cap*tot;h['sh']-=y/O[u,j];cash+=y*(1-c)
        def pay(g):
            nonlocal cash,xs
            if g>cash:xs-=(g-cash)/(1-ic)/ix[t];cash=0.
            else:cash-=g
        if add:
            for j,h in H.items():
                if h['g']>=2 or not O[u,j]>0:continue
                x=LC[t,j]/h['p']-ix[t]/h['i'];need=[[.1,.2],[.25,.5]][add-1][h['g']]
                if x<need:continue
                y=h['b']*(1. if add==2 and h['g']==1 else .5)*tot;h['g']+=1;y=min(y,max(cap*tot-h['sh']*O[u,j],0),(cash+xs*ix[t]*(1-ic))/(1+c))
                if y>1e-6*tot:pay(y*(1+c));h['sh']+=y/O[u,j]
        for j in pk[q]:
            if j<0 or len(H)>=n:break
            if j in H or not O[u,j]>0 or q-sold.get(j,-99)<4 or (ex==3 and A40[t,j]) or (ex==4 and R40[t,j]):continue
            b=min((SC[q,j] if wt else 1)/n,.1);y=b*(.5 if add else 1)*tot;av=(cash+xs*ix[t]*(1-ic))/(1+c)
            if av<.2*y:break
            y=min(y,av);pay(y*(1+c));H[j]=dict(sh=y/O[u,j],p=O[u,j],i=ix[t],pk=O[u,j],age=0,g=0,b=b)
        sv=0
        for j,h in H.items():sv+=h['sh']*LC[u,j];h['age']+=1;h['pk']=max(h['pk'],LC[u,j])
        v=cash+xs*ix[u]+sv
        if idx and cash>.005*v:xs+=cash*(1-ic)/ix[u];cash=0.
        V.append(cash+xs*ix[u]+sv)
    return np.array(V)
rg=np.random.default_rng(5);bad=0
for g in list(rg.integers(0,len(G),25))+[int(cg.argmin()),int(cg.argmax())]:
    v=slow(G[g]);k=(v[-1]**(52/W)-1)*100;x=np.abs(v[1:]/e[g]-1).max();bad+=x>1e-3
    if x>1e-3:print(G[g],cg[g].round(2),k.round(2),x)
print(m,ui,'검산 27개 중 어긋남',bad)
f=lambda g:(SIG[G[g,0]],ORD[G[g,1]],NN[G[g,2]],WT[G[g,3]],ADD[G[g,4]],CAP[G[g,5]],EX[G[g,6]],ID[G[g,7]])
for g in(cg.argmin(),cg.argmax()):print(cg[g].round(1),f(g),'투자',I[g].round(2))
