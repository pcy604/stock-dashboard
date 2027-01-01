# 측정기 입력 하나로 묶기 — python pack3.py KR|US
import os,sys,json;sys.path[:0]=['research','.',os.environ['RW']+'/nf']
import numpy as np,pandas as pd,exhaustive_search as E
B=os.environ['RW']+'/nf/';m=sys.argv[1];z=dict(np.load(f'{B}D2_{m}.npz'));f=np.load(f'{B}F2_{m}.npz');j=json.load(open(f'{B}D2_{m}.json'));z.update({k:f[k] for k in f})
z['F'][~np.isfinite(z['F'])]=0
if m=='KR':
    P=E._uq()[0]._lab(m);D=pd.DatetimeIndex(z['D']);x=P.sym_market;x=x[x.date.isin(D)];t,k=D.get_indexer(x.date),pd.Index(z['sym'].astype(str)).get_indexer(x.sym.astype(str));q=k>=0
    for b in('KOSPI','KOSDAQ'):
        X=np.zeros((len(D),z['A'].shape[2]*64),bool);h=q&(x.market==b).to_numpy();X[t[h],k[h]]=True;z['A']=np.concatenate([z['A'],(np.packbits(X,axis=1,bitorder='little').view('uint64')&z['U'])[None]]);j['rows'].append(('board',0,b))
for k in('G','F','dead','M','O','C','L','rs','vol'):print(k,z[k].dtype,z[k].shape,end=' ')
for k in('O','C','L','F'):z[k]=np.ascontiguousarray(z[k],dtype='float32')
z['M']=(z['M']/1e8).astype('float32');z['fd']=z['fd'].astype('float32')
D=pd.DatetimeIndex(z['D']);z['ye']=np.array([np.flatnonzero(D.year==y)[-1] for y in range(D[0].year,D[-1].year+1) if y<D[-1].year or (D.year==y).sum()>=13]);nr=int(z['nr'])
z['s0']=np.minimum([D.searchsorted(pd.Timestamp(f"{j['start'].get(r[0],D[0].year)}-01-01")) if r[0] in j['start'] else 0 for r in j['rows']],len(D)-60)
np.savez_compressed(f'{B}pk/L_{m}.npz',**z);json.dump(j,open(f'{B}pk/L_{m}.json','w'),ensure_ascii=False);print(m,z['A'].shape,nr,len(j['rows']),j['rows'][-1])
