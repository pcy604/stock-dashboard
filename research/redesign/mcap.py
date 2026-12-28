# 주별 시총표 저장(시총 비중용). main 체크아웃에서 python mcap.py KR|US 주가표 P자료 출력
import sys;sys.path[:0]=['research','.']
import numpy as np,exhaustive_search as E
m,panel,pz,out=sys.argv[1:5];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w));M=UQ._lab(m).base('marcap').loc[:'2026-12-07'];z=np.load(pz);assert M.shape[0]==len(z['D']);np.save(out,M.to_numpy('float32'))
