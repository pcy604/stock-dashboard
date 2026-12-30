# 전략을 골라 묶기 — 고르는 시점까지의 자료만 본다. python combo.py KR|US|BOTH
import sys,json,numpy as np
import functools
S='/tmp/claude-0/s/669558434916/scratchpad/free';tag=sys.argv[1];how_=sys.argv[2] if len(sys.argv)>2 else '';NS=20000;HF=int(sys.argv[3]) if len(sys.argv)>3 else 0
def rd(t,sel=None):
    z=np.load(f'{S}/E_{t}.npz');E=z['E'][np.random.default_rng(7).permutation(40000)[HF*20000:HF*20000+NS]];E=E if sel is None else E[:,sel];R=np.zeros_like(E);R[:,1:]=E[:,1:]/np.maximum(E[:,:-1],1e-9)-1;ix=z['ix'] if sel is None else z['ix'][sel];b=np.r_[0,ix[1:]/ix[:-1]-1];D=z['D'].astype('datetime64[D]');D=D if sel is None else D[sel];f=np.argmax(np.abs(R)>1e-9,1);f[~(np.abs(R)>1e-9).any(1)]=10**6;return R,b,D,f,np.full(len(R),float(z['cost']))
if tag=='BOTH':
    dt=lambda t:(np.load(f'{S}/E_{t}.npz')['D'].astype('datetime64[D]').astype(int)+3)//7
    w,i,j=np.intersect1d(dt('KR'),dt('US'),return_indices=True);NS=10000;a,c=rd('KR',i),rd('US',j);R=np.vstack([a[0],c[0]]);b=(a[1]+c[1])/2;D=a[2];f=np.r_[a[3],c[3]];co=np.r_[a[4],c[4]]
else:R,b,D,f,co=rd(tag)
R=R.astype('float32');n,W=R.shape;LR=np.log1p(np.maximum(R,-.999)).cumsum(1,dtype='float64').astype('float32');AC=(np.abs(R)>1e-7).cumsum(1,dtype='int32');T0=260;KS=(1,3,5,10);yr=lambda r:(np.prod(1+r)**(52.1775/len(r))-1)*100
def st(r,b):
    q=np.r_[1,np.cumprod(1+r)];y=D[T0+1:T0+1+len(r)].astype('datetime64[Y]').astype(int);w=[np.prod(1+r[y==k])>np.prod(1+b[y==k]) for k in np.unique(y)];return [round(yr(r),1),round((q/np.maximum.accumulate(q)-1).min()*100,1),int(sum(w)),len(w)]
def hold(P,H):return np.arange(T0,W-1,H)
@functools.lru_cache(None)
def pick(how,t,L):
    a=max(0,t-L+1) if L else 0;ok=f<=t-max(L or 52,52)
    if L==0:a=int(np.min(f))
    tr=LR[:,t]-(LR[:,a-1] if a>0 else 0);s=np.where(ok,tr,-1e9)
    ac=AC[:,t]-(AC[:,a-1] if a>0 else 0);ok&=ac>=.9*(t+1-max(a,1))                     # 거래정지로 값이 멈춘 전략은 뺀다
    s=np.where(ok,tr,-1e9)
    if how=='추세':return np.argsort(-s,kind='stable')[:10]
    X=R[:,a:t+1];m=X.mean(1);v=X.var(1);ok&=v>1e-10
    if how=='추세+역상관':ok&=tr>np.log(np.prod(1+b[a:t+1]))                          # 지수보다 많이 오른 전략 가운데 서로 다르게 움직이는 것
    if ok.sum()<10:return None
    v=np.where(ok,v,1e9);out=[];p=None
    for j in range(10):
        if j==0:mm,vv=m,v
        else:
            c=X@((p-p.mean())/X.shape[1]).astype('float32');mm=(j*p.mean()+m)/(j+1);vv=(j*j*p.var()+2*j*c+v)/(j+1)**2
        z=(mm/np.sqrt(np.maximum(vv,1e-12)) if how=='위험 대비 수익 최대' else -vv).copy();z[~ok]=-1e9;z[out]=-1e9;i=int(np.argmax(z));out.append(i);p=X[i].astype(float) if j==0 else (p*j+X[i])/(j+1)
    return np.array(out)
B=b[T0+1:];print(tag,how_,str(D[T0+1]),'~',str(D[-1]),'지수',st(B,B)[:2]);out=dict(tag=tag,span=[str(D[T0+1]),str(D[-1])],idx=st(B,B)[:2],rows=[])
for how in ([how_] if how_ else ('추세','추세+역상관','위험 대비 수익 최대','흔들림 최소')):
    for L in (13,26,52,156,0):
        for H in (4,13,26,52):
            if H==4 and L in(156,0):continue
            G={k:[] for k in KS};pv={k:set() for k in KS}
            for t in range(T0,W-1,H):
                q=pick(how,t,L);e=min(t+H,W-1)
                for k in KS:
                    if q is None:x=np.zeros(e-t);s=set()
                    else:
                        s=q[:k];V=np.cumprod(1+R[s,t+1:e+1].astype(float),1).mean(0);x=V/np.r_[1,V[:-1]]-1;nw=[i for i in s if i not in pv[k]];x[0]=(1+x[0])*(1-2*co[nw].sum()/k if t>T0 else 1)-1;s=set(s.tolist())
                    G[k].append(x);pv[k]=s
            for k in KS:out['rows'].append([how,L,H,k]+st(np.concatenate(G[k]),B))
r=out['rows']
for how in dict.fromkeys(x[0] for x in r):
    q=[x for x in r if x[0]==how];i0,d0=out['idx'];print(f'{how:12s} 설정 {len(q)} · 지수보다 수익 높음 {sum(x[4]>i0 for x in q)} · 낙폭도 얕음 {sum(x[4]>i0 and x[5]>d0 for x in q)} · 연수익 중간 {np.median([x[4] for x in q]):.1f} 최고 {max(q,key=lambda x:x[4])} · 낙폭 중간 {np.median([x[5] for x in q]):.1f}');print('   개수별 중간',{k:(round(float(np.median([x[4] for x in q if x[3]==k])),1),round(float(np.median([x[5] for x in q if x[3]==k])),1)) for k in KS},'기간별',{L or '전체':round(float(np.median([x[4] for x in q if x[1]==L])),1) for L in (13,26,52,156,0)})
ZB=b;b=B
X=R[:,T0+1:];ok=(f<T0-52)&((AC[:,-1]-AC[:,T0])>=.9*(W-1-T0));m=X.mean(1);v=X.var(1);o=[];p=None                         # 지난 뒤에 고르면(참고)
for j in range(10):
    if j==0:mm,vv=m,v
    else:c=X@((p-p.mean())/X.shape[1]).astype('float32');mm=(j*p.mean()+m)/(j+1);vv=(j*j*p.var()+2*j*c+v)/(j+1)**2
    z=np.where(ok,mm/np.sqrt(np.maximum(vv,1e-12)),-1e9);z[o]=-1e9;i=int(np.argmax(z));o.append(i);p=X[i].astype(float) if j==0 else (p*j+X[i])/(j+1)
out['hind']={k:st(X[o[:k]].astype(float).mean(0),B)[:2] for k in KS};print('지난 뒤에 고르면',{k:[float(x) for x in v] for k,v in out['hind'].items()})
rg=np.random.default_rng(1);g=rg.choice(np.flatnonzero(f<T0-52),3000,replace=False);X=R[g][:,T0+1:];C=np.corrcoef(X);u=C[np.triu_indices(3000,1)];X2=X-B.astype('float32');u2=np.corrcoef(X2)[np.triu_indices(3000,1)]
out['corr']=dict(raw=[round(float(x),2) for x in np.percentile(u,[1,50,99])],neg=round(float((u<0).mean()*100),2),ex=[round(float(x),2) for x in np.percentile(u2,[1,50,99])],exneg=round(float((u2<0).mean()*100),1));print('상관',out['corr'])
al=np.flatnonzero(f<=T0);print('무작위 하나의 중간 연수익',round(float(np.median((np.exp((LR[al,-1]-LR[al,T0])/((W-1-T0)/52.1775))-1)*100)),1))
json.dump(out,open(f'{S}/CB_{tag}_{how_}_{HF}.json','w'),ensure_ascii=False,default=float)
