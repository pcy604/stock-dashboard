import sys;sys.path[:0]=['research','.']
import numpy as np,exhaustive_search as E
m,p,out=sys.argv[1:4];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(p,*a,**w));P=UQ._lab(m);z=np.load(f'{out}/P_{m}.npz');n=len(z['D'])
L,C=(P.base(k).loc[:'2026-12-07'].to_numpy(float) for k in('low','close'));q=np.where(L>0,L/C,np.nan);print(m,'저가>종가',int((q>1.0001).sum()),'저가>시가',int((q*z['LC']>z['O']*1.0001).sum()));np.save(f'{out}/L_{m}.npy',np.minimum(q,1)*z['LC'])
