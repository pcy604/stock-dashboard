import pandas as pd,numpy as np
SC='/tmp/claude-0/s/237278885218/scratchpad/'
d=pd.read_parquet(SC+'qp/quant_panel_US.parquet');d['sym']=d.sym.astype(str);d=d.sort_values(['sym','date']).reset_index(drop=True)
to=(d.close.astype(float)*d.volume/d.marcap)
med=to.groupby(d.sym).transform(lambda x:x.rolling(26,min_periods=1).median())
d['A']=(med<.001)&d.marcap.notna()
s=pd.read_csv('data/us_shares.csv',usecols=['sym','filed','end','shares_adj'],keep_default_na=False);s['filed']=pd.to_datetime(s.filed);s['shares_adj']=pd.to_numeric(s.shares_adj,errors='coerce')
s=s[s.shares_adj>0].sort_values(['filed','end']).drop_duplicates(['sym','filed'],keep='last')
x=pd.merge_asof(d[['sym','date']].assign(i=d.index).sort_values('date').astype({'date':'datetime64[ns]'}),s.rename(columns={'filed':'date'})[['sym','date','shares_adj']].sort_values('date').astype({'date':'datetime64[ns]'}),on='date',by='sym').set_index('i').shares_adj
d['sec']=x.reindex(d.index); d['q']=d.marcap/d.close/d.sec
d.to_pickle(SC+'cap.pkl')
u=d[(d.marcap>=3e8)]
print('SEC 비교 가능',round(u.q.notna().mean()*100,1),'%; 분위',u.q.quantile([.01,.05,.5,.95,.99]).round(2).tolist())
for k in(2,3,5,10): print(f'{k}배 초과 부풀림',int((u.q>k).sum()),u[u.q>k].sym.nunique(),'| 축소',int((u.q<1/k).sum()),u[u.q<1/k].sym.nunique())
print('A 가림',int((d.A&(d.marcap>=3e8)).sum()),d[d.A&(d.marcap>=3e8)].sym.nunique())
b=u[(u.q>3)&~u.A];print(b.groupby('sym').agg(n=('date','size'),lo=('date','min'),hi=('date','max'),cap=('marcap','max'),q=('q','median')).sort_values('cap',ascending=False).head(40).to_string())
print('연도별 q>3 비율%',(u.assign(b=u.q>3).groupby(u.date.dt.year).b.mean()*100).round(2).to_dict())
