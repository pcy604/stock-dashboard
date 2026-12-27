import sys,os,time
S=os.environ['S'];sys.path[:0]=['research','.']
import numpy as np,exhaustive_search as E
UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**k:o(S+'/us10/lab_panel_US.parquet',*a,**k));P=UQ._lab('US')
b=E.base_spec('US',start='2010-01-04',end='2026-12-07');t=time.time();s=E.spec_of('p4|2a|US|ma_gap:5:2+ma_x:10-40:9',b);r=UQ.run_raw('US',s,P);e,bm,q=r['equity'],r['bench'],r['trades'];print(e.index[0],e.index[-1],'지수 시작',bm.dropna().index[0],'배',round(bm.dropna().iloc[-1]/bm.dropna().iloc[0],2),'매매 첫날',q['날짜'].min(),len(q),round(time.time()-t,1),'초',r['stats'])
import pandas as pd
fs=['rs','per','pbr','psr','roe','debt','opm','rev_yoy','rev_qoq','op_yoy','oi_g','ni_yoy','ret:13','dist_hi:52','vol:26','rs_chg:13','ma_x:10-40','macd_hist','ni_neg','eq_neg']
liq=P.get('marcap')if hasattr(P,'get') else None
print([m for m in dir(P) if not m.startswith('_')])
