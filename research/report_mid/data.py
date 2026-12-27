import sys,os,json;sys.path[:0]=['research','.']
import pandas as pd,numpy as np
S=os.environ['S'];O={}
R=json.load(open('/home/user/stock-dashboard/research/rule_grid/rules12.json'));N={",".join(f"{k}={v}" for k,v in r.items()):i for i,r in enumerate(R,1)}
FAM=dict(가치=('per','pbr','psr'),퀄리티=('roe','opm','debt'),성장=('rev_yoy','rev_qoq','op_yoy','oi_g','ni_yoy'),모멘텀=('rs','rs_chg','ret','dist_hi'),추세=('ma_gap','ma_x','macd_hist','rsi'),변동성=('vol','vol_x'));f2={f:k for k,v in FAM.items() for f in v};od=list(FAM)
for m in('KR','US'):
    P=pd.read_parquet(f'{S}/pick_{m}/pick_{m}.parquet');P['r']=P.r.astype(str);P['no']=P.r.map(N);C=P[P.ff].sort_values('rk',ascending=False).drop_duplicates('u').head(20)
    D=P[P.a_n>=30].copy();D['g']=(D.a_c>D.a_bc)&(D.a_d>D.a_bd);fs=D.u.astype(str).str.split('+').map(lambda x:[f2[a.rpartition(':')[0].split(':')[0]] for a in x]);D['fam']=fs.map(lambda x:' × '.join(sorted(set(x),key=od.index)))
    b=D[D.no!=1].groupby(['fam','no']).g.agg(['mean','size']).query('size>=100')['mean'].unstack();o=D[D.no==1].groupby('fam').g.mean()
    val=P[P.f_n>=30];F=P[P.ff]
    O[m]=dict(rule={int(k):[round(float(v)*100,2),int(n)] for (k,v),n in zip(D.groupby('no').g.mean().items(),D.groupby('no').g.sum())},fam={k:[round(float(o[k])*100,1),round(float(b.loc[k].max())*100,1),int(b.loc[k].idxmax())] for k in o.index},
      cand=[dict(u=str(r.u),no=int(r.no),fx=round(r.f_c-r.f_bc,1),fd=round(r.f_d,1),bx=round(r.b_c-r.b_bc,1),bd=round(r.b_d,1),bi=round(r.b_bc,1)) for r in C.itertuples()],
      base=[round(float((val.b_c>val.b_bc).mean()*100),1),round(float((F.b_c>F.b_bc).mean()*100),1)],cells=len(D),any=[int(D[D.g].u.nunique()),int(D.u.nunique())])
T=pd.read_parquet(S+'/grid/div_all.parquet');x=T[T['매도']>=30];n=x.uid.str.extract(r'max_pos=(\d+)')[0].fillna('10').astype(int);O['noise']={int(k):round(float(v),1) for k,v in (x.c-x.CAGR).groupby(n).std().items() if k in(3,5,7,10,15,20,30)}
json.dump(O,open(S+'/mid/d.json','w'),ensure_ascii=False);print(json.dumps(O,ensure_ascii=False)[:6000])
