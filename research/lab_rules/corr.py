# 구간별 이후 수익률(담는 순서·종목 수·매도 없음). python corr.py KR|US 입력폴더 → corr_<시장>.json + corr_<시장>.npz
import sys,json,numpy as np
from math import erfc,sqrt
m,Q=sys.argv[1:3];z=dict(np.load(f'{Q}/L_{m}.npz'));R=json.load(open(f'{Q}/L_{m}.json'))['rows'];O=z['O'].astype(float);F=z['F'].astype(float);W,N=O.shape;D=z['D'].astype('datetime64[D]');Y=D.astype('M8[Y]').astype(int)+1970;ix=z['ix'].astype(float)
B=lambda x:np.unpackbits(x.view('uint8'),axis=-1,bitorder='little')[...,:N].astype(bool)
U=B(z['U']);n=len(R);H=(4,13,26,52);RS=[r[0] in('rs','rs_chg:13') for r in R];MIN=5
FR={}
for h in H:                                              # t 주말에 고르고 t+1 주 시가에 사서 h 주 뒤 시가에 판다(그 주 시가가 없으면 마지막 값)
    r=np.full((W,N),np.nan);e=np.arange(W-1-h);a=O[e+1];b=np.where(O[e+1+h]>0,O[e+1+h],F[e+h]);r[e]=np.where((a>0)&U[e],b/np.where(a>0,a,1)-1,np.nan);FR[h]=r
# 반복성·재현성: 시가총액 구간과 시장(코스피·코스닥)별로 같은 구간을 다시 잰다. 대상 20종목 이상인 주가 104주 이상인 집단만
GB={'KR':('1000 3000','3000 6000','6000 10000','10000 100000','100000 1e12'),'US':('3 10','10 30','30 100','100 1e12')}[m];G={k:(z['M']>float(k.split()[0]))&(z['M']<=float(k.split()[1]))&U for k in GB}
G.update({str(r[2]):B(z['A'][i])&U for i,r in enumerate(R) if r[0]=='board'});GE=np.full((n,len(G),4,W),np.nan,'float32');GOK=[bool((g.sum(1)>=20).sum()>=104) for g in G.values()]
X=np.full((n,4,W),np.nan,'float32');cnt=np.zeros((n,W),'int32');mk={h:np.nanmean(FR[h],1) for h in H};RC=np.zeros((n,W,4))     # RC: 13주 수익률의 [개수, 순위 합, 순위 제곱 합]
for t in range(W):
    uu=np.flatnonzero(U[t]);g=B(z['A'][:,t])[:,uu].astype('float64');cnt[:,t]=g.sum(1);V=[]
    for h in H:v=FR[h][t][uu];q=np.isfinite(v);V+=[np.where(q,v,0),q.astype(float)]
    v=FR[13][t][uu];q=np.isfinite(v);r=np.zeros(len(uu))
    if q.any():r[q]=(np.argsort(np.argsort(v[q]))+.5)/q.sum()
    V+=[r,r*r]
    for w in G.values():
        for h in H:q=w[t][uu]&np.isfinite(FR[h][t][uu]);V+=[np.where(q,FR[h][t][uu],0),q.astype(float)]
    V=np.stack(V,1);S_=g@V
    with np.errstate(all='ignore'):a=V[:,10:].sum(0);GE[:,:,:,t]=np.where(S_[:,11::2]>=MIN,S_[:,10::2]/S_[:,11::2]-a[::2]/a[1::2],np.nan).reshape(n,len(G),4)
    for k,h in enumerate(H):c=S_[:,2*k+1];X[:,k,t]=np.where(c>=MIN,S_[:,2*k]/np.maximum(c,1)-mk[h][t],np.nan)
    RC[:,t,0]=S_[:,3];RC[:,t,1]=S_[:,8];RC[:,t,2]=S_[:,9]
def nw(x,h):
    x=x[np.isfinite(x)];T=len(x)
    if T<5*h or T<104:return np.nan,np.nan
    a=x.mean();u=x-a;v=u@u/T
    for l in range(1,h+1):v+=2*(1-l/(h+1))*(u[l:]@u[:-l])/T
    return a,a/sqrt(max(v,1e-18)/T)
P=np.full((n,4),np.nan);T=P.copy();M=P.copy()
for i in range(n):
    for k,h in enumerate(H):M[i,k],T[i,k]=nw(X[i,k].astype(float),h);P[i,k]=erfc(abs(T[i,k])/sqrt(2)) if np.isfinite(T[i,k]) else np.nan
ok=np.isfinite(P)&~np.array(RS)[:,None];p=np.sort(P[ok]);L=len(p);c=np.flatnonzero(p<=.05*np.arange(1,L+1)/L);cut=p[c[-1]] if len(c) else 0.
last=int(np.flatnonzero(np.isfinite(mk[13]))[-1]);out=[]
for i in range(n):
    if RS[i]:continue
    x=X[i,1].astype(float);f=np.isfinite(x);sg=np.sign(M[i,1]);ys=[(int(y),float(np.nanmean(x[Y==y]))) for y in np.unique(Y) if (f&(Y==y)).sum()>=26];r5,r3=(float(np.nanmean(x[last-w+1:last+1])) if f[last-w+1:last+1].sum()>w/2 else np.nan for w in(261,157));yr=int(sum(np.sign(v)==sg for _,v in ys))
    s=[bool(np.isfinite(M[i]).all() and (np.sign(M[i])==sg).all())];s+=[s[0] and bool((P[i]<=cut).all())];s+=[s[1] and np.sign(r5)==sg and np.sign(r3)==sg];s+=[bool(s[2] and len(ys)>=8 and yr>len(ys)/2)]
    out.append(dict(i=i,f=R[i][0],b=str(R[i][2]),k=R[i][1],초과=[round(float(v)*100,2) for v in M[i]],t=[round(float(v),1) for v in T[i]],최근5=round(r5*100,2),최근3=round(r3*100,2),해=[yr,len(ys)],종목=round(float(cnt[i][cnt[i]>0].mean()),0) if cnt[i].any() else 0,시작=str(D[np.flatnonzero(f)[0]]) if f.any() else '',단계=[bool(v) for v in s]))
# 화면용: 보유 기간마다 평균 수익률(a)·같은 주들의 전체 평균(s)·연도별(w)·집단별(g) 평균 대비
YR=[int(y) for y in np.unique(Y)];mean=lambda x:round(float(np.nanmean(x))*100,2) if np.isfinite(x).any() else None
for o in out:
    x=X[o['i']].astype(float);f=np.isfinite(x);o['a']=[mean(x[k]+mk[h]) for k,h in enumerate(H)];o['s']=[mean(np.where(f[k],mk[h],np.nan)) for k,h in enumerate(H)]
    o['w']=[[mean(x[k][Y==y]) if f[k][Y==y].sum()>=26 else None for y in YR] for k in range(4)];o['g']=[[mean(GE[o['i'],j,k]) if GOK[j] and np.isfinite(GE[o['i'],j,k]).sum()>=104 else None for j in range(len(G))] for k in range(4)]
# 팩터 전체: 구간 번호와 이후 13주 수익률의 주별 순위상관
IC={}
for fn in dict.fromkeys(r[0] for r,s in zip(R,RS) if not s and r[0] not in('sector','신호','ma','board')):
    c,sr,s2=(RC[[i for i in range(n) if R[i][0]==fn],:,q] for q in(0,1,2));T_=c.sum(0);mid=np.cumsum(c,0)-c/2                # 같은 구간은 같은 순위(가운데 값)
    with np.errstate(all='ignore'):
        mx=(c*mid).sum(0)/T_;my=sr.sum(0)/T_;v=((mid*sr).sum(0)/T_-mx*my)/np.sqrt(((c*mid*mid).sum(0)/T_-mx*mx)*(s2.sum(0)/T_-my*my))
    v[(T_<50)|((c>0).sum(0)<2)]=np.nan;a,tt=nw(v,13);IC[fn]=[round(float(a),4),round(float(tt),1),round(float((v[np.isfinite(v)]>0).mean()),2) if np.isfinite(v).any() else None]
n4=[sum(o['단계'][q] for o in out) for q in range(4)]
json.dump(dict(시장=m,기간=[str(D[0]),str(D[-1])],시험한구간=len(out),단계=n4,p기준=cut,IC=IC,years=YR,groups=list(G),구간=out,시장평균={h:round(float(np.nanmean(mk[h]))*100,2) for h in H},종목수=round(float(U.sum(1).mean()))),open(f'corr_{m}.json','w'),ensure_ascii=False);np.savez_compressed(f'corr_{m}.npz',X=X,cnt=cnt);print(m,len(out),n4,'p',cut,[o['해'] for o in out[:2]])
