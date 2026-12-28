# 팩터 순위와 이후 수익률 순위의 상관(IC). 매주 전 종목 단면에서 재고 평균한다. python factor_ic.py KR|US 범위 P폴더 X폴더 출력
# ic = 그대로 · mid = 가운데 구간일수록 높은가 · b = 22개를 함께 넣은 회귀의 몫(다른 팩터와 겹치는 부분을 뺀 것) · t 는 보유 기간이 겹치는 만큼 표본을 h 로 나눈다
import sys;m,ui,p_,xd,out=sys.argv[1:6];sys.argv=['',m,ui,'1',p_,xd]
from blank import *
from scipy.stats import rankdata
H=(1,2,4,8,13,26,52,104);LF=pd.DataFrame(np.where(LC>0,LC,np.nan)).ffill().to_numpy();PX=np.where(O>0,O,LF);U=x_['U'][:W];F=I['F'];NF=len(F)
def z_(v):
    r=rankdata(v);r=r-r.mean();s=np.sqrt((r**2).mean());return r/s if s>0 else r*0
IC=np.full((len(H),W,NF,3),np.nan)
for q in range(W):
    s=np.flatnonzero(U[q]&(O[t0+1+q]>0))
    if len(s)<100:continue
    X=np.zeros((len(s),NF));ok=np.zeros((NF,len(s)),bool);Z=[None]*NF;M=[None]*NF
    for i in range(NF):
        c=B[i,q,s].astype(int);k=(c>=0)&(c<NB[i])&~((c==0)&(F[i] in('per','pbr')))       # 적자·자본잠식은 크기 순서가 뜻이 없어 뺀다
        if k.sum()<50:continue
        ok[i]=k;Z[i]=z_(c[k]);M[i]=z_(-np.abs(Z[i]));X[k,i]=Z[i]
    u=[i for i in range(NF) if Z[i] is not None];G=X[:,u]
    for a,h in enumerate(H):
        if q+h>=W:break
        y=PX[t0+1+q+h,s]/O[t0+1+q,s]-1;g=np.isfinite(y)
        for i in u:
            k=ok[i]&g;kk=g[ok[i]]
            if k.sum()<50:continue
            r=z_(y[k]);IC[a,q,i,0]=np.corrcoef(Z[i][kk],r)[0,1];IC[a,q,i,1]=np.corrcoef(M[i][kk],r)[0,1]
        A=G[g];IC[a,q,u,2]=np.linalg.solve(A.T@A+len(A)*1e-3*np.eye(len(u)),A.T@z_(y[g]))
R=[];yy=yr[:W]
for a,h in enumerate(H):
    for i in range(NF):
        v=IC[a,:,i,:];n=np.isfinite(v[:,0]).sum()
        if n<260:continue
        mu,sd=np.nanmean(v,0),np.nanstd(v,0);e=np.sqrt(n/h);Y=[np.nanmean(v[yy==c,0]) for c in np.unique(yy) if np.isfinite(v[yy==c,0]).sum()>=20]
        R.append((F[i],h,n,*mu,*(mu/sd*e),int((np.array(Y)*np.sign(mu[0])>0).sum()),len(Y)))
d=pd.DataFrame(R,columns=['f','R','n','ic','mid','b','t','tmid','tb','ok','ny']);d.to_parquet(out);print(m,'끝',W,len(d))
