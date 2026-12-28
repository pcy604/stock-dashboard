# 매매 규칙 전면 시험용 자료: 22개 팩터의 구간 번호와 순위. main 체크아웃에서 python rules_data.py KR|US 주가표 P자료 결과폴더 범위번호
import sys,os,json;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
m,panel,pz,out,ui=sys.argv[1:6];ui=int(ui);UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w))
P=UQ._lab(m);END='2026-12-07';z=np.load(pz);D=pd.DatetimeIndex(z['D']);t0=int(z['t0']);sym=z['sym'];cols=P.base('close').columns
assert len(P.base('close').loc[:END])==len(D) and (cols.astype(str).to_numpy(str)==sym).all()
C,V,M=(P.base(k).loc[:END].to_numpy(float) for k in('close','volume','marcap'));T=len(D);S_=slice(t0,T-1)
tv=pd.DataFrame(np.nan_to_num(C*V)).rolling(4,min_periods=1).mean().to_numpy();ok=np.isfinite(C)&(C>0)&(V>0)
com=np.array([s.endswith('0') for s in sym]) if m=='KR' else np.ones(len(sym),bool)
UN=[('1,000억 이상',(M>=1e11)),('1,000억 미만',(M<1e11)&(tv>=1e8)&com),('전체',M>0)] if m=='KR' else [('30억$ 이상',(M>=3e9)),('3억~30억$',(M>=3e8)&(M<3e9)&(tv>=1e6)),('3억$ 미만',(M<3e8)&(tv>=1e6)),('3억$ 이상',(M>=3e8)),('전체',M>0)]
n,u=UN[ui];u=(u&ok)[S_]
F=[f for _,f in E.FIELDS]
B=np.full((22,)+u.shape,-1,'int8');K=np.full((23,)+u.shape,np.nan,'float32')
for i,f in enumerate(F):
    v=P.get(f).loc[:END].to_numpy(float)[S_];v=np.where(u&np.isfinite(v),v,np.nan);r=pd.DataFrame(v).rank(axis=1,pct=True).to_numpy();K[i]=r
    for j,b in enumerate(E.bins_of(f,'p3')):
        if b[0]=='flag':q=u&(P.get(b[1]).loc[:END].to_numpy(float)[S_]==1);v=np.where(q,np.nan,v)
        elif b[0]=='abs':q=(np.isfinite(v))&(v>=(-np.inf if b[1] is None else b[1]))&(v<(np.inf if b[2] is None else b[2]))
        else:q=(r>b[1])&(r<=b[2])
        B[i][q]=j
K[22]=pd.DataFrame(np.where(u,M[S_],np.nan)).rank(axis=1,pct=True).to_numpy();rs=P.get('rs').loc[:END].to_numpy('float32')
os.makedirs(out,exist_ok=True);np.savez(f'{out}/X_{m}_{ui}.npz',B=B,U=u,rs=rs);np.save(f'{out}/K_{m}_{ui}.npy',K)
json.dump(dict(name=n,F=F,NB=[len(E.bins_of(f,'p3')) for f in F]),open(f'{out}/X_{m}_{ui}.json','w'),ensure_ascii=False)
print(m,n,'평균 종목',int(u.sum(1).mean()),'첫해',int(u[:50].sum(1).mean()),'구간',sum(len(E.bins_of(f,'p3')) for f in F),F,'채움%',[int((B[i]>=0).sum()/u.sum()*100) for i in range(22)],flush=True)
