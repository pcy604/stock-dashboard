# 소형주까지: 보통주 · 4주 평균 주간 거래대금 1억 이상. data.py 와 같은 식
# 재설계 1차: 주가표 → 팩터 순위. main 체크아웃에서 python data.py KR|US 주가표 결과폴더 [코스피TR]
import sys,os,json;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
m,panel,out=sys.argv[1:4];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w))
P=UQ._lab(m);END='2026-12-07';B=lambda k:P.base(k).loc[:END].to_numpy(float);G=lambda k:P.get(k).loc[:END].to_numpy(float)
O,C,V,M=(B(k) for k in('open','close','volume','marcap'));D=P.base('close').loc[:END].index;t0=int(D.searchsorted(pd.Timestamp({'KR':'2004-08-16','US':'2010-01-04'}[m])))
pos=lambda x:np.where(x>0,x,np.nan);lc=pd.DataFrame(C).ffill().to_numpy(copy=True);O=O.copy()
F=dict(pbr=-pos(G('pbr')),psr=-pos(G('psr')),per=-pos(G('per')),op_yoy=G('op_yoy'),rev_yoy=G('rev_yoy'),opm=G('opm'),roe=G('roe'),rs=G('rs'),dist_hi=G('dist_hi:52'),lowvol=-G('vol:26'),small=-M,rev4=-(lc/np.vstack([np.full((4,C.shape[1]),np.nan),lc[:-4]])-1))
for k,v in F.items():F[k]=np.where(np.isfinite(v),v,np.nan)
dec=np.arange(t0,len(D)-1,1);ok=np.isfinite(C)&(C>0)&(V>0);r=pd.DataFrame(np.where(ok,M,np.nan)).rank(axis=1,ascending=False).to_numpy()
com=np.array([x.endswith('0') for x in P.base('close').columns.astype(str)]);tv=pd.DataFrame(np.nan_to_num(C*V)).rolling(4,min_periods=1).mean().to_numpy();ok&=com&(tv>=1e8)
q=pd.DataFrame(np.where(np.isfinite(C)&com,M,np.nan)).rank(axis=1,pct=True).to_numpy();UN={'하위 20%':q<=.2,'하위 40%':q<=.4,'1,000억 미만':M<1e11,'전체':M>0}
Z=np.full((len(UN),len(F),len(dec),C.shape[1]),np.nan,'float32');U=np.zeros((len(UN),len(dec),C.shape[1]),bool)
for i,(n,u) in enumerate(UN.items()):
    U[i]=(u&ok)[dec]
    for j,v in enumerate(F.values()):Z[i,j]=pd.DataFrame(np.where(U[i],v[dec],np.nan)).rank(axis=1,pct=True).to_numpy('float32')
    print(m,n,'종목 수',int(U[i].sum(1).mean()),'팩터 채움%',{k:int(np.isfinite(Z[i,j]).sum()/U[i].sum()*100) for j,k in enumerate(F)},flush=True)
if m=='KR':  # 하루 상승 한도로 불가능한 주간 상승(감자 처리 오류·재상장)은 수익 0으로 막는다
    x=lc[1:]/lc[:-1];lim=np.where(D[1:]<pd.Timestamp('2015-06-15'),2.05,3.75)[:,None]
    for i,j in np.argwhere(x>lim):O[i+1:,j]/=x[i,j];lc[i+1:,j]/=x[i,j]
    print('막은 주',int((x>lim)[t0:].sum()))
os.makedirs(out,exist_ok=True);np.save(f'{out}/Z_{m}.npy',Z);np.save(f'{out}/U_{m}.npy',U)
ix=(pd.read_parquet(sys.argv[4])['KOSPITR'] if len(sys.argv)>4 else UQ._index('SPXTR')).reindex(D).ffill();px=(UQ._index('KOSPI') if m=='KR' else UQ._index('SPX')).reindex(D).ffill()
np.savez(f'{out}/P_{m}.npz',O=O,LC=lc,M=M,D=D.values,dec=dec,t0=t0,ix=ix.to_numpy(float),px=px.to_numpy(float),sym=P.base('close').columns.astype(str).to_numpy(str));json.dump(dict(U=list(UN),F=list(F)),open(f'{out}/meta_{m}.json','w'),ensure_ascii=False)
