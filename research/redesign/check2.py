# sim2 를 주식 수 기준의 느린 독립 구현과 대조
import sys;m,out=sys.argv[1:3];sys.argv=['',m,'0','1',out]
import os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from sim2 import *
rng=np.random.default_rng(3);cl=[]
for t in range(10):
    a=UU[rng.integers(2)];fs=SUB[rng.integers(len(SUB))];rl=RL[rng.integers(len(RL))] if t else RL[-1];pk=np.zeros((len(dec),60),'int64');cnt=np.zeros(len(dec),'int64');res=np.zeros(W);top(np.ascontiguousarray(Z[a]),U[a],np.array(fs),pk,cnt);run(pk,rl,O,LC,L,up,t0,W,.003,res)
    st,x,p0,pa,ps,pn,H,bf,mf,n=rl;n=int(n);HH=int(H)//4;T=min(HH,4);al=[]
    for s in range(T):
        cash=1.;pos={};eq=[1.];slot=[None]*n
        for q in range(W):
            u=t0+1+q;g=q//4;P=lambda j:O[u,j] if O[u,j]>0 else LC[u,j];tot=cash+sum(h['s']*P(j) for j,h in pos.items());dec_=q%4==0 and g<len(dec);can=(not mf) or up[u-1]
            if dec_ and g%HH==s*(HH//T):
                keep=set(pk[g,:int(n*bf)])
                for i,j in enumerate(slot):
                    if j is not None and j not in keep:cash+=pos.pop(j)['s']*P(j)*.997;slot[i]=None
            if pn>1 and can:
                for j in [j for j in slot if j is not None]:
                    h=pos[j]
                    if h['k']<pn and O[u,j]>0 and LC[u-1,j]>=h['e']*(1+ps*h['k']):
                        y=min(pa*tot/n,cash/1.003)
                        if y>1e-6*tot:cash-=y*1.003;h['s']+=y/O[u,j];h['k']+=1;h['l']=O[u,j]
            if dec_ and can:
                c=[j for j in pk[g,:n] if j>=0 and O[u,j]>0 and j not in pos]
                for i in range(n):
                    if slot[i] is None and c:
                        j=c.pop(0);y=min(p0*tot/n,cash/1.003)
                        if y>1e-6*tot:cash-=y*1.003;pos[j]=dict(s=y/O[u,j],k=1,e=O[u,j],l=O[u,j],p=O[u,j]);slot[i]=j
            for i,j in enumerate(slot):
                if j is None:continue
                h=pos[j]
                if st:
                    v=(h['l'] if st==1 else h['p'])*(1-x)
                    if L[u,j]<=v:cash+=h['s']*min(v,P(j))*.997;del pos[j];slot[i]=None;continue
                h['p']=max(h['p'],LC[u,j])
            eq.append(cash+sum(h['s']*LC[u,j] for j,h in pos.items()))
        al.append(np.diff(eq)/np.array(eq[:-1]))
    v=np.mean(al,0);print(m,a,fs,[round(float(y),2) for y in rl],'최대차 %.1e'%abs(v-res).max(),'누적 %.2f/%.2f'%(np.prod(1+v),np.prod(1+res)),flush=True)
