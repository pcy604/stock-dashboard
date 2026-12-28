# 구간에 드는 종목을 매주 전부 사서 h주 보유하는 동안의 최대 낙폭(고점 대비, 주 첫 거래일 시가로 잼)을 매주 재고 평균한다. python hold_mdd.py KR|US 범위 P폴더 X폴더 시총표 출력
# w=0 동일가중 · 1 시총 비중. ret 은 hold_ret.py 와 같아야 하는 검산용, dx = 같은 주에 지수를 샀을 때의 낙폭, mx = 가장 심했던 한 번
import sys;m,ui,p_,xd,mc,out=sys.argv[1:7];sys.argv=['',m,ui,'1',p_,xd]
from blank import *
H=np.array((1,2,4,8,13,26,52,104));LF=pd.DataFrame(np.where(LC>0,LC,np.nan)).ffill().to_numpy();PX=np.where(O>0,O,LF)[t0+1:t0+1+W].T.copy()
MW=np.nan_to_num(np.load(mc).astype(float))[t0:t0+W];OK=O[t0+1:t0+1+W]>0;ix=np.asarray(z['ix'],float)[t0:t0+W]
@nb.njit(parallel=True)
def go(C,nb_,PX,OK,MW,ix,W,H):
    R=np.full((2,nb_,W,8,2),np.nan);X=np.full((W,8),np.nan);S=PX.shape[0]
    for q in nb.prange(W):
        L=min(104,W-1-q);V=np.zeros((2,nb_,L+1));K=np.zeros((2,nb_))
        for s in range(S):
            c=C[q,s]
            if c<0 or c>=nb_ or not OK[q,s]:continue
            a=PX[s,q];g=MW[q,s]/a;K[0,c]+=1;K[1,c]+=MW[q,s]
            for k in range(L+1):
                r=PX[s,q+k];V[0,c,k]+=r/a;V[1,c,k]+=r*g
        for w in range(2):
            for c in range(nb_):
                if K[w,c]<=0:continue
                pk=V[w,c,0];d=0.;h=0
                for k in range(1,L+1):
                    v=V[w,c,k];pk=max(pk,v);d=min(d,v/pk-1)
                    if h<8 and k==H[h]:R[w,c,q,h,0]=v/V[w,c,0]-1;R[w,c,q,h,1]=d;h+=1
        pk=ix[q];d=0.;h=0
        for k in range(1,L+1):
            pk=max(pk,ix[q+k]);d=min(d,ix[q+k]/pk-1)
            if h<8 and k==H[h]:X[q,h]=d;h+=1
    return R,X
rows=[];IR=np.full((W,8),np.nan)
for a,h in enumerate(H):IR[:W-h,a]=ix[h:]/ix[:-h]-1
def add(f,C,n):
    R,X=go(C.astype(np.int64),n,PX,OK,MW,ix,W,H)
    for w in range(2):
        for j in range(n):
            for a,h in enumerate(H):
                v=np.isfinite(R[w,j,:,a,0])
                if v.sum()>=260:rows.append((f,j,h,w,R[w,j,v,a,0].mean()*100,R[w,j,v,a,1].mean()*100,X[v,a].mean()*100,R[w,j,v,a,1].min()*100,np.median(R[w,j,v,a,0])*100,np.median(R[w,j,v,a,1])*100,np.median(IR[v,a])*100,np.median(X[v,a])*100))
    return X
X=add('전체',np.where(x_['U'][:W],0,-1),1)
for a,h in enumerate(H):v=np.isfinite(X[:,a]);rows+=[('지수',0,h,w,(ix[h:]/ix[:-h]-1).mean()*100,X[v,a].mean()*100,X[v,a].mean()*100,X[v,a].min()*100,np.median(IR[v,a])*100,np.median(X[v,a])*100,np.median(IR[v,a])*100,np.median(X[v,a])*100) for w in(0,1)]
for i in range(22):add(I['F'][i],B[i][:W],NB[i])
pd.DataFrame(rows,columns=['f','j','R','w','ret','mdd','dx','mx','ret_m','mdd_m','ix_m','dx_m']).to_parquet(out)
# 손 검산: PBR 둘째 구간, 한 주를 파이썬으로 직접
i=I['F'].index('pbr');q=400;s=np.flatnonzero((B[i,q]==1)&OK[q]);p=PX[s,q:q+53]/PX[s,q:q+1];v=p.mean(0);x=(v/np.maximum.accumulate(v)-1).min();R,_=go(B[i][:W].astype(np.int64),NB[i],PX,OK,MW,ix,W,H);print(m,'검산',len(s),round(x*100,4),round(R[0,1,q,6,1]*100,4))
