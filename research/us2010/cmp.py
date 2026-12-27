import os,pandas as pd,numpy as np
S=os.environ['S'];n=pd.read_parquet(S+'/us10/ext_raw.parquet');o=pd.read_parquet(S+'/us10/dl/lab_panel_US.parquet')
for x in(n,o):x['date']=pd.to_datetime(x.date);x['sym']=x.sym.astype(str)
a,b=o[(o.date>='2018-01-01')&(o.date<'2018-12-20')],n[(n.date>='2018-01-01')&(n.date<'2018-12-20')]
m=a.merge(b,on=['sym','date'],how='left',suffixes=('_o','_n'),indicator=True)
print('기존 종목·주 중 새 표에도 있음',round((m._merge=='both').mean()*100,1),'%  종목',a.sym.nunique(),b.sym.nunique());m=m[m._merge=='both']
R=[]
for c in['close','open','high','low','volume','marcap','per','pbr','psr','rev_yoy','op_yoy','rev_qoq','opm','gpm','roe','debt','oi_g','ni_neg','eq_neg','op_turn','acc']:
    p,q=m[c+'_o'].astype(float),m[c+'_n'].astype(float);k=p.notna()&q.notna();e=(p[k]-q[k]).abs()<=np.maximum(.02*p[k].abs(),.02)
    R.append((c,round(p.notna().mean()*100,1),round(q.notna().mean()*100,1),round(e.mean()*100,1)))
print(pd.DataFrame(R,columns=['열','기존 채움%','새 채움%','2%안 일치%']).to_string(index=False))
y=n.date.dt.year;print(n.groupby(y).agg(종목=('sym','nunique'),**{c:(c,lambda s:round(s.notna().mean()*100)) for c in('marcap','per','pbr','psr','rev_yoy','op_yoy','rev_qoq','opm','roe','debt','oi_g','ni_neg')},큰종목=('marcap',lambda s:int((s>=3e8).sum()/s.index.size*100))).to_string())
