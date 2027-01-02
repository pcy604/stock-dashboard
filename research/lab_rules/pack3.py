# 측정기 입력 하나로 묶기 — python pack3.py KR|US
import os,sys,json;sys.path[:0]=['research','.',os.environ['RW']+'/nf']
import numpy as np,pandas as pd,exhaustive_search as E
B=os.environ['RW']+'/nf/';m=sys.argv[1];z=dict(np.load(f'{B}D2_{m}.npz'));f=np.load(f'{B}F2_{m}.npz');j=json.load(open(f'{B}D2_{m}.json'));z.update({k:f[k] for k in f})
z['F'][~np.isfinite(z['F'])]=0
if m=='KR':
    P=E._uq()[0]._lab(m);D=pd.DatetimeIndex(z['D']);x=P.sym_market;x=x[x.date.isin(D)];t,k=D.get_indexer(x.date),pd.Index(z['sym'].astype(str)).get_indexer(x.sym.astype(str));q=k>=0
    for b in('KOSPI','KOSDAQ'):
        X=np.zeros((len(D),z['A'].shape[2]*64),bool);h=q&(x.market==b).to_numpy();X[t[h],k[h]]=True;z['A']=np.concatenate([z['A'],(np.packbits(X,axis=1,bitorder='little').view('uint64')&z['U'])[None]]);j['rows'].append(('board',0,b))
# 시장 구분(2027-01-02 차니 "한국은 코스피, 코스닥, 미국은 S&P, 나스닥 이렇게 분리"). S&P 500 은 그 주에 실제로 들어 있던 종목, 나스닥은 지금 상장된 거래소(과거 이전 상장은 모른다)
BN=('KOSPI','KOSDAQ') if m=='KR' else ('SP500','NASDAQ');sy_=z['sym'].astype(str);bd=np.zeros((2,len(z['D']),z['A'].shape[2]*64),bool)
if m=='KR':
    for i in(0,1):bd[i]=np.unpackbits(z['A'][-2+i].view('uint8'),axis=1,bitorder='little')
else:
    at={s:i for i,s in enumerate(sy_)};dd=pd.DatetimeIndex(z['D'])
    for s,a,b in pd.read_csv('data/research/sp500_members.csv',keep_default_na=False).itertuples(index=False):
        if s in at:bd[0,(dd>=a)&((dd<=b) if b else True),at[s]]=True
    for s,e in pd.read_csv('data/us_exchange.csv',keep_default_na=False).itertuples(index=False):
        if e=='NASDAQ' and s in at:bd[1,:,at[s]]=True
z['bd']=np.packbits(bd,axis=2,bitorder='little').view('uint64')&z['U'];j['bd']=list(BN);print('시장 구분',BN,'주별 종목 수 처음·끝',[(int(x[0].sum()),int(x[-1].sum())) for x in np.unpackbits(z['bd'].view('uint8'),axis=2,bitorder='little')])
for k in('G','F','dead','M','O','C','L','rs','vol'):print(k,z[k].dtype,z[k].shape,end=' ')
for k in('O','C','L','F'):z[k]=np.ascontiguousarray(z[k],dtype='float32')
z['M']=(z['M']/1e8).astype('float32');z['fd']=z['fd'].astype('float32')
D=pd.DatetimeIndex(z['D']);z['ye']=np.array([np.flatnonzero(D.year==y)[-1] for y in range(D[0].year,D[-1].year+1) if y<D[-1].year or (D.year==y).sum()>=13]);nr=int(z['nr'])
z['s0']=np.minimum([D.searchsorted(pd.Timestamp(f"{j['start'].get(r[0],D[0].year)}-01-01")) if r[0] in j['start'] else 0 for r in j['rows']],len(D)-60)
np.savez_compressed(f'{B}pk/L_{m}.npz',**z);json.dump(j,open(f'{B}pk/L_{m}.json','w'),ensure_ascii=False);print(m,z['A'].shape,nr,len(j['rows']),j['rows'][-1])
