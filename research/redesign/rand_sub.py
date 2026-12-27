# 13.8%와 왜 다른가: 내 방향만/씨앗별/한국 1천억+/불타기·거르기 없음. python rand_sub.py KR 폴더 [KODEX200]
import sys,pickle;m,out=sys.argv[1:3];K2=sys.argv[3] if len(sys.argv)>3 else None;sys.argv=['',m,'0',out,'0']
from rand import *
Dw=D[t0+1:];Y=np.asarray(Dw.year);Y0={'KR':2012,'US':2015}[m];w0=int((Y<Y0).sum());rf=pd.read_parquet(K2)['야후배당'].reindex(Dw).ffill().pct_change().fillna(0).to_numpy() if K2 else b
R=[];X=[]
for s in(1,2):a,r=pickle.load(open(f'{out}/rand_{m}_{s}.pkl','rb'));R+=[dict(x,seed=s) for x in a];X.append(r)
X=np.concatenate(X).astype('float64');T=pd.DataFrame(R);my=T.s.map(lambda x:sum(x)==0).to_numpy();op=T.s.map(lambda x:sum(x)==len(x)).to_numpy()
def wf(M,k=20):
    I=np.flatnonzero(M);Z=X[I];o=[]
    for y in range(Y0,2027):
        A=Z[:,Y<y]-b[Y<y];n=np.isfinite(A).sum(1);A=np.nan_to_num(A);mu=A.sum(1)/np.maximum(n,1);sd=np.sqrt((A**2).sum(1)/np.maximum(n,1)-mu**2);t=np.where(n>=260,mu/np.maximum(sd,1e-9),-9);o.append(Z[np.argsort(-t)[:k]][:,Y==y].mean(0))
    r=np.concatenate(o);return f'{len(I):6} 연 {cagr(r):5.1f} 낙폭 {mdd(r):4.0f}'
ok=np.isfinite(X[:,w0:]).all(1);c=np.full(len(X),np.nan);c[ok]=(np.exp(np.log1p(X[ok][:,w0:]).sum(1)*52/(len(Y)-w0))-1)*100;B=cagr(rf[w0:])
print(m,'비교 지수 %.1f'%B)
for n,M in{'전부':my|True,'내 방향만':my,'반대 방향만':op,'섞임':~my&~op,'씨앗1':T.seed==1,'씨앗2':T.seed==2,'내 방향·한번에·이평 없음':my&(T.py==0)&(T.ma==0),'  그중 1주·2주 교체':my&(T.py==0)&(T.ma==0)&(T.R<4),'  그중 4~12주':my&(T.py==0)&(T.ma==0)&T.R.between(4,12),'  그중 26·52주':my&(T.py==0)&(T.ma==0)&(T.R>12)}.items():
    M=np.asarray(M);print(f'{n:16}',wf(M),'| 전 기간 중간 %.1f 이긴 비율 %.0f%%'%(np.nanmedian(c[M]),(c[M&ok]>B).mean()*100),flush=True)
