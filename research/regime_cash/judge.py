# 조절 전후 비교. python judge.py KR|US A|B|C 폴더
import sys,json,numpy as np,pandas as pd,numba as nb
m,kind,d_=sys.argv[1:4];LAG=int(sys.argv[4]) if len(sys.argv)>4 else 0
Z=pd.read_parquet(f'{d_}/Z_{m}.parquet');b=np.load(f'{d_}/B_{m}.npz');wk=Z.index;T=len(wk);cost=.005 if m=='KR' else .003
if kind=='A':
    A=pd.concat([pd.read_parquet(f'{d_}/A_{m}_{a}.parquet') for a in range(4)],axis=1).reindex(wk);V=pd.concat([pd.read_parquet(f'{d_}/Ai_{m}_{a}.parquet') for a in range(4)],axis=1).reindex(wk)[A.columns]
    R=A.pct_change(fill_method=None).to_numpy().T;INV=np.nan_to_num(V.shift(1).to_numpy().T/100)
elif kind=='B':R=b['R'].astype(float);INV=np.ones_like(R)
else:R=b['b'][None].astype(float);INV=np.ones_like(R)
st=np.array([np.flatnonzero(np.isfinite(r)&(r!=0))[0] for r in R]);R=np.nan_to_num(R)
@nb.njit(fastmath=True)
def one(r,iv,e,s,c):
    v=1.;p=1.;dd=0.;pe=1.
    for q in range(s,len(r)):
        v*=1+e[q]*r[q]-abs(e[q]-pe)*iv[q]*c;pe=e[q]
        if v>p:p=v
        x=v/p-1
        if x<dd:dd=x
    return v**(52/(len(r)-s))-1 if v>0 else -1.,dd
@nb.njit(parallel=True,fastmath=True)
def many(R,INV,E,st,c):
    n=len(R);o=np.empty((n,2))
    for i in nb.prange(n):o[i]=one(R[i],INV[i],E,st[i],c)
    return o
@nb.njit(parallel=True,fastmath=True)
def const(R,E,st):                                    # 평균 비중이 같은 고정 비중(비용 없음 — 고정 쪽에 유리하게)
    n=len(R);o=np.empty((n,2));z=np.zeros(R.shape[1])
    for i in nb.prange(n):
        w=E[st[i]:].mean();v=1.;p=1.;dd=0.
        for q in range(st[i],R.shape[1]):
            v*=1+w*R[i,q];p=max(p,v);dd=min(dd,v/p-1)
        o[i,0]=v**(52/(R.shape[1]-st[i]))-1;o[i,1]=dd
    return o
base=many(R,INV,np.ones(T),st,cost);md=np.median;cal=lambda o:md(o[:,0]/np.maximum(-o[:,1],1e-6));g=np.random.default_rng(7);SH=g.integers(26,T-26,200);SUB=np.arange(len(R)) if len(R)<=300 else np.sort(g.choice(len(R),300,False))
def ex(z,lv):
    z=np.nan_to_num(z);z=np.r_[np.zeros(LAG),z[:T-LAG]] if LAG else z
    return 1-z*(1-lv)
rows=[];LG={}
for k in [q for q in Z if '|~' not in q]:
    if Z[k].notna().mean()<=.5 and '묶음' not in k:continue
    for lv in(0.,.5):
        E=ex(Z[k].to_numpy(),lv);o=many(R,INV,E,st,cost);c=const(R,E,st);pl=0
        bs=cal(o[SUB])
        for s in SH:pl+=cal(many(R[SUB],INV[SUB],np.roll(E,s),st[SUB],cost))>=bs
        nb_=[]
        for q in [q for q in Z if q.startswith(k.split('|')[0]+'|~')]:
            e=ex(Z[q].to_numpy(),lv);x,y=many(R,INV,e,st,cost),const(R,e,st);nb_.append(md(x[:,0]-y[:,0])>0 and md(x[:,1]-y[:,1])>0)
        rows.append(dict(signal=k,level=int(lv*100),base_c=md(base[:,0]),base_d=md(base[:,1]),c=md(o[:,0]),d=md(o[:,1]),fix_c=md(c[:,0]),fix_d=md(c[:,1]),dc=md(o[:,0]-c[:,0]),dd=md(o[:,1]-c[:,1]),both=((o[:,0]>c[:,0])&(o[:,1]>c[:,1])).mean(),higher=(o[:,0]>base[:,0]).mean(),expo=E.mean(),sw=(abs(np.diff(E))>.02).sum(),p=(1+pl)/201,nb=np.mean(nb_) if nb_ else np.nan))
        e0=np.r_[1.,E[:-1]];w=E.mean();q_=R[SUB];l_=(np.log1p(np.maximum(E*q_-abs(E-e0)*INV[SUB]*cost,-.99))-np.log1p(np.maximum(w*q_,-.99)))*(np.arange(T)>=st[SUB][:,None]);LG[(k,int(lv*100))]=l_.mean(0)
F=pd.DataFrame(rows);pc=['base_c','base_d','c','d','fix_c','fix_d','dc','dd','both','higher','expo'];F[pc]*=100
F['ok']=(F.dc>0)&(F.dd>0)&(F.p<=.05)&(F.nb.fillna(1)>=.5);F.to_parquet(f'{d_}/J_{m}_{kind}{LAG or ""}.parquet')
Y=pd.DataFrame({f'{a}|{l}':pd.Series(v,wk.year).groupby(level=0).sum() for (a,l),v in LG.items()});ys=Y.index.to_numpy();win=0;pk={}
for _ in range(500):
    h=g.permutation(len(ys));a,b_=h[:len(h)//2],h[len(h)//2:];q=Y.iloc[a].sum().idxmax();win+=Y.iloc[b_][q].sum()>0;pk[q]=pk.get(q,0)+1
ixv=np.cumprod(1+b['b']);print(f'== {m} {kind} 전략 {len(R)} 원본 중간 {md(base[:,0])*100:.1f}/{md(base[:,1])*100:.0f} 신호 {F.signal.nunique()} 합격 {F.ok.sum()} | 과거로 고른 신호가 나머지 해에서 고정비중을 이긴 비율 {win/5:.0f}% 자주 뽑힌 {sorted(pk.items(),key=lambda x:-x[1])[:3]}')
print(F.sort_values('dc',ascending=False)[['signal','level','c','d','fix_c','fix_d','dc','dd','both','higher','expo','sw','p','nb','ok']].round(2).head(16 if kind!='C' else 12).to_string(index=False))
