# mix.py 를 따로 짠 느린 계산기와 맞춰 본다. python mix_check.py KR|US 씨앗 개수   (numba 함수·마스크를 쓰지 않는다)
import sys,os,json,numpy as np,pandas as pd
m,seed,cnt=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);sys.argv=['x',m,'0','0'];import mix as X
X.orders();g=np.random.default_rng([99,seed]);O,LC,L,T,N,W,t0=X.O,X.LC,X.L,X.T,X.N,X.W,X.t0;cost=X.COST;px=X.px.to_numpy();K=np.load(f"{X.S}/rr/K_{m}_{X.ui}.npy",mmap_mode='r');rnd=np.random.default_rng(0).random((K.shape[1],N))
def slow(c):
    P=c['P'];n=int(P['n']);ok=X.U[t0:T-1]&(X.M[t0:T-1]>=np.float32(c['fl']))&(X.M[t0:T-1]<np.float32(min(c['cl'],3e38)))
    for f,a,b in zip(c['f'],c['lo'],c['hi']):x=X.B[f][:W];ok=ok&(x>=a)&(x<=b)
    for s in c['sg']:ok=ok&X.SG[s][t0:T-1]
    def allow(d): # d = 결정하는 금요일의 주
        h=px[:d+1]
        for k,v in c['mk'].items():
            if k=='ma' and h[-1]<h[-int(v):].mean():return False
            if k=='mom' and d>=v and h[-1]<h[d-int(v)]:return False
            if k=='dd' and h[-1]<h[-52:].max()*(1-v/100):return False
            if k=='br' and np.isfinite(X.br[d]) and X.br[d]<v:return False
            if k=='vol':
                r=h[1:]/h[:-1]-1;r=r[-26:]
                if len(r)>=13 and r.std(ddof=1)*52**.5*100>=v:return False
        return True
    AL=[allow(d) for d in range(t0,T-1)];mon=pd.DatetimeIndex(X.D).month;R=int(P['R']);TT=min(R,4);out=np.zeros(W);od=int(P['order']);f=c['f'][int(P['ofk'])%len(c['f'])]
    def ranked(q):
        js=np.flatnonzero(ok[q])
        if od==5:v=rnd[q,js]
        else:v=np.array(K[{0:10,1:22,2:22,3:f,4:f}[od]][q,js],float);v=np.where(np.isfinite(v),v,np.inf);v=np.where((od in(0,2,3))&np.isfinite(v),-v,v)
        i=sorted(range(len(js)),key=lambda i:(v[i],-js[i] if od in(0,2,3) and np.isfinite(v[i]) else js[i]));return [int(js[a]) for a in i]
    for s in range(TT):
        H={};slot=[None]*n;cash=1.;pv=1.;off=s*(R//TT);lst=[]
        for q in range(W):
            u=t0+1+q;d=u-1;rv=q%R==off or q==0
            for j,h in H.items():
                p=O[u,j] if O[u,j]>0 else LC[u,j];r=p/LC[d,j];h['w']*=r if np.isfinite(r) else 1.
            tot=cash+sum(h['w'] for h in H.values())
            if rv:lst=ranked(q)
            inm=mon[u] in c['mo'];can=AL[q] and inm
            for i in range(n):
                j=slot[i]
                if j is None:continue
                h=H[j];h['age']+=1;why=u>X.last[j]
                if not why and O[u,j]>0:
                    pc=LC[d,j];why=(not inm) or (P['act']==1 and not AL[q]) or h['due'] or (P['target']>0 and pc>=h['e']*(1+P['target'])) or (P['hold']>0 and h['age']>=P['hold']) or (P['wma']>=0 and X.WM[int(P['wma']),d,j]) or (P['rs']>0 and X.RS[d,j]<P['rs']) or (P['macd']>0 and X.MC[d,j]) or (P['rsi']>0 and X.RI[d,j]>P['rsi']) or (P['hi']>0 and X.HI[d,j]<-P['hi']) or (P['cond']>0 and rv and not ok[q,j]) or (P['rank']>0 and rv and j not in lst[:min(int(n*P['rank']),250)])
                if why:cash+=h['w']*(1-cost);del H[j];slot[i]=None
            if rv and P['cap']<1:
                for j,h in H.items():
                    if h['w']>P['cap']*tot and O[u,j]>0:x=h['w']-P['cap']*tot;h['w']-=x;cash+=x*(1-cost)
            if can and P['adds']>0:
                for i in range(n):
                    j=slot[i]
                    if j is None:continue
                    h=H[j]
                    if h['k']<=P['adds'] and O[u,j]>0 and LC[d,j]>=h['e']*(1+P['astep']*h['k']) and h['w']<P['cap']*tot:
                        a=min(P['asize']*P['w0']*tot,cash/(1+cost),P['cap']*tot-h['w'])
                        if a>1e-6*tot:cash-=a*(1+cost);h['w']+=a;h['k']+=1
            if can and (rv or P['fill']==1):
                cand=[j for j in lst[:n] if O[u,j]>0 and ok[q,j] and j not in H];free=[i for i in range(n) if slot[i] is None][:int(P['new'])]
                for i,j in zip(free,cand):
                    y=min(P['w0']*tot,cash/(1+cost))
                    if y>.002*tot:cash-=y*(1+cost);slot[i]=j;H[j]=dict(w=y,e=O[u,j],p=O[u,j],k=1,age=0,due=False)
            for i in range(n):
                j=slot[i]
                if j is None:continue
                h=H[j];o=O[u,j]>0;p=O[u,j] if o else LC[u,j];fills=[]
                if o and L[u,j]>0:
                    lv=[h['e']*(1-P['stop'])]*(P['stop']>0)+[h['p']*(1-P['trail'])]*(P['trail']>0)
                    if lv and L[u,j]<=max(lv):fills.append(min(p,max(lv)))
                if P['dma']>=0:
                    x=X.XD[int(P['dma']),u,j]
                    if x>0 and o:fills.append(p*min(x,1.5))
                    elif x<0:h['due']=True
                if fills:cash+=h['w']*min(fills)/p*(1-cost);del H[j];slot[i]=None;continue
                r=LC[u,j]/p;h['w']*=r if np.isfinite(r) else 1.;h['p']=max(h['p'],LC[u,j])
            v=cash+sum(h['w'] for h in H.values());out[q]+=(v/pv-1)/TT;pv=v
    return out
bad=0;mx=0;act=0;n=0
while n<cnt:
    c=X.draw(g);cn=X.conds(c)
    if np.median(cn)<3:continue
    n+=1;r=X.go(c).copy();s=slow(c);e=np.abs(r-s).max();mx=max(mx,e);act+=(r!=0).mean()>.2;bad+=e>1e-9
    if e>1e-9:q=int(np.flatnonzero(np.abs(r-s)>1e-9)[0]);print('다름',n,e,'첫 주',q,r[q],s[q],c['P'],c['mk'],flush=True)
print(m,seed,'시험',cnt,'다름',bad,'최대 차이',mx,'실제로 거래한 조합',act,flush=True)
