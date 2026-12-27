"""재무 지표를 분기표에서 다시 계산한다. 규칙: 1년치 = 연속한 4개 분기가 모두 있을 때만 · 증가율 = 1년 전(±35일) 분기가 있을 때만 · 없으면 빈칸.
앞 구간(2008~2017) = 새로 만든 표, 뒤(2018~) = 지금 쓰는 표. 두 구간의 분기 이력을 이어서 계산하므로 경계에서 끊기지 않는다."""
import os,sqlite3
S=os.environ['S']+'/us10';CUT='2018-01-01'
import pandas as pd,numpy as np
def rd(p,ver,w):
    c=sqlite3.connect(f'file:{p}?mode=ro',uri=True);d=pd.read_sql(f"select sym,as_of date,period_end,revenue,op_income,net_income,gross_profit,equity,liabilities from factor_weekly where factor_ver='{ver}' and as_of{w}'{CUT}'",c);c.close();return d
f=pd.concat([rd(S+'/w/data/market.db','x10','<'),rd(S+'/dl/market.db','v1','>=')],ignore_index=True)
f['date']=pd.to_datetime(f.date);f['pe']=pd.to_datetime(f.period_end)
q=f.dropna(subset=['pe']).sort_values(['sym','pe','date']).drop_duplicates(['sym','pe'])[['sym','pe','date','revenue','op_income','net_income','gross_profit']].reset_index(drop=True)
# 같은 공시에 실린 전년 분기까지 쓴다: SEC 일괄표의 분기를 합치고, 빈칸은 그 주에 이미 공시돼 있던 값으로만 채운다
import json
cm={k.upper():str(v).zfill(10) for k,v in json.load(open(S+'/w/data/edgar_cik.json')).items()}
z=pd.read_parquet(S+'/dl/fsds_q.parquet',columns=['cik','ddate','known','revenue','opinc','netinc']);z['cik']=z.cik.astype(str).str.zfill(10)
ss=pd.DataFrame({'sym':q.sym.unique()});ss['cik']=[cm.get(x.upper(),'') for x in ss.sym]
z=ss.merge(z,on='cik').rename(columns={'ddate':'pe','opinc':'op_income','netinc':'net_income'}).dropna(subset=['known']);z['pe']=z.pe.astype('datetime64[ns]');z['known']=z.known.astype('datetime64[ns]')
q['pe']=q.pe.astype('datetime64[ns]');q['date']=q.date.astype('datetime64[ns]');T15=pd.Timedelta(days=15);W=['revenue','op_income','net_income']
x=pd.merge_asof(q[['sym','pe','date']].reset_index().sort_values('pe'),z[['sym','pe','known']+W].assign(p2=z.pe).sort_values('pe'),on='pe',by='sym',direction='nearest',tolerance=T15).set_index('index').sort_index()
ok=x.known<=x.date+pd.Timedelta(days=6)
for c in W:q[c]=q[c].fillna(x[c].where(ok))
near=pd.merge_asof(z[['sym','pe']].reset_index().sort_values('pe'),q[['sym','pe']].assign(p2=q.pe).sort_values('pe'),on='pe',by='sym',direction='nearest',tolerance=T15).set_index('index').p2
add=z[near.reindex(z.index).isna()];q=pd.concat([q,add.rename(columns={'known':'date'})[['sym','pe','date']+W]],ignore_index=True).sort_values(['sym','pe']).reset_index(drop=True)
print('분기',len(q),'그중 새로 쓴 분기',len(add))
def ago(days,tol,cols):
    """각 분기에서 days 일 전(±tol) 분기의 값 — 그 분기가 이미 공시돼 있었을 때만"""
    a=q[['sym','pe','date']].assign(k=q.pe-pd.Timedelta(days=days)).reset_index().sort_values('k');R={}
    for c in cols:
        b=q[['sym','pe','date',c]].dropna(subset=[c]).rename(columns={'pe':'p2','date':'d2'}).sort_values('p2')
        m=pd.merge_asof(a[['index','sym','k','date']],b,left_on='k',right_on='p2',by='sym',direction='nearest',tolerance=pd.Timedelta(days=tol)).set_index('index').sort_index();R[c]=m[c].where(m.d2<=m.date+pd.Timedelta(days=6))
    return pd.DataFrame(R)
V=['revenue','op_income','net_income']
# 연간 값이 한 분기로 들어온 칸(LHX 2024Q4) — 직전 분기의 2.5배가 넘고, 앞 세 분기로 어림한 1년치와 15% 안이면 모르는 값으로 둔다(그때까지의 정보만 쓴다)
_x=[ago(91,25,V),ago(182,25,V),ago(273,28,V)]
for c in V:
    t=(_x[0][c]+_x[1][c]+_x[2][c])*4/3;h=(_x[0][c]>0)&(q[c]>2.5*_x[0][c])&((q[c]/t-1).abs()<.15);print('연간 값 의심',c,int(h.sum()));q.loc[h,c]=np.nan
a1,a2,a3,a4=ago(91,25,V),ago(182,25,V),ago(273,28,V),ago(365,35,V)
q['ttm_r'],q['ttm_n']=[q[c]+a1[c]+a2[c]+a3[c] for c in('revenue','net_income')]
pos=lambda s:s.where(s>0)
q['rev_yoy']=(q.revenue/pos(a4.revenue)-1)*100;q['rev_qoq']=(q.revenue/pos(a1.revenue)-1)*100;q['op_yoy']=(q.op_income/pos(a4.op_income)-1)*100
big=q.revenue.abs().where(q.revenue.abs()>=1e7);q['oi_g']=(q.op_income-a4.op_income)/big*100
q['ni_neg']=np.where(q.ttm_n.notna(),q.ttm_n<=0,np.nan)
q['ry1']=ago(91,25,['rev_yoy']).rev_yoy;q['oi1']=ago(91,25,['oi_g']).oi_g
q.to_parquet(S+'/q.parquet')
D=pd.concat([pd.read_parquet(S+'/ext_raw.parquet').pipe(lambda d:d.assign(date=pd.to_datetime(d.date))).query('date<@CUT'),pd.read_parquet(S+'/dl/lab_panel_US.parquet').pipe(lambda d:d.assign(date=pd.to_datetime(d.date))).query('date>=@CUT')],ignore_index=True);D['sym']=D.sym.astype(str)
n0=len(D);C=['rev_yoy','rev_qoq','op_yoy','oi_g','ni_neg'];old=D[C+['per','psr','roe','acc']].copy()
D=D.drop(columns=C).merge(f[['sym','date','pe','equity']].drop_duplicates(['sym','date']),on=['sym','date'],how='left').merge(q[['sym','pe','ttm_r','ttm_n','ry1','oi1']+C],on=['sym','pe'],how='left');assert len(D)==n0
mc=D.marcap.astype(float)
D['per']=mc/pos(D.ttm_n);D['psr']=mc/pos(D.ttm_r);D['roe']=D.ttm_n/pos(D.equity)*100
D['acc']=((D.rev_yoy-D.ry1>0)&(D.oi_g-D.oi1>0)&((D.oi_g-D.oi1).abs()<=1000)).astype('int8')
D.to_parquet(S+'/fin.parquet',index=False);old.to_parquet(S+'/fin_old.parquet')
print(n0,D.sym.nunique(),D.date.min(),D.date.max())

import pyarrow.parquet as pq
COL=list(pq.ParquetFile(S+'/dl/lab_panel_US.parquet').schema_arrow.names);L=D.copy()
L['market']='US';nm=L.dropna(subset=['name']).drop_duplicates('sym',keep='last').set_index('sym');L['name']=L.sym.map(nm.name);L['sector']=L.sym.map(nm.sector)
ref=pd.read_parquet(S+'/dl/lab_panel_US.parquet').dtypes
# 앞뒤 구간의 수정주가 기준(배당·분할)을 겹치는 2018년에서 맞춘다
x=pd.read_parquet(S+'/ext_raw.parquet',columns=['sym','date','close']);x['date']=pd.to_datetime(x.date);x=x[x.date>=CUT].merge(D.loc[D.date>=CUT,['sym','date','close']],on=['sym','date'],suffixes=('_n','_o'))
r=(x.close_o/x.close_n).groupby(x.sym).median();k=L.sym.map(r).fillna(1.0).where(L.date<CUT,1.0)
print('이음매 0.5% 넘게 맞춘 종목',int(((r-1).abs()>.005).sum()),'1.2배 넘게',int((np.log(r).abs()>np.log(1.2)).sum()),r[(np.log(r).abs()>np.log(1.2))].round(3).to_dict())
for c in('open','high','low','close'):L[c]=L[c]*k
big=(np.log(k).abs()>np.log(1.2));L['volume']=np.where(big,L.volume/k,L.volume)
j=L.sort_values(['sym','date']);j=j[(j.date>='2017-12-01')&(j.date<'2018-02-01')];g=j.groupby('sym').close.pct_change();print('경계 주간 변동 최대',round(float(g.abs().max()),2),'50% 넘는 칸',int((g.abs()>.5).sum()))
L=L[COL].sort_values(['sym','date']).reset_index(drop=True)
for c in COL:
    if c!='date':L[c]=L[c].astype(ref[c])
L['date']=L.date.astype(ref['date']);assert not L.duplicated(['sym','date']).any();L.to_parquet(S+'/lab_panel_US.parquet',index=False,compression='zstd');print('완성',L.shape)
C=['rev_yoy','rev_qoq','op_yoy','oi_g','ni_neg','per','psr','roe','acc'];y=D.date.dt.year;R={}
for c in C:
    a,b=old[c].astype(float),D[c].astype(float);k=a.notna()&b.notna();e=((a-b).abs()<=np.maximum(.02*a.abs(),.02))
    for n,t in(('앞(2014~17)',(y<2018)&(y>=2014)),('뒤(2018~)',y>=2018)):R[c,n]=(round(a[t].notna().mean()*100,1),round(b[t].notna().mean()*100,1),round(e[k&t].mean()*100,1))
print(pd.DataFrame(R,index=['전 채움%','후 채움%','일치%']).T.to_string())
print(D.groupby(y)[C+['pbr','debt','opm','gpm']].agg(lambda s:round(s.notna().mean()*100)).to_string())
print('ROE 정확히 0',int((D.roe==0).sum()),'inf',int(np.isinf(D[C].astype(float)).sum().sum()))
for s,d,c,lo,hi in(('IBM','2015-06-01','roe',85,110),('UNH','2015-06-01','per',17,21),('MRK','2015-06-01','per',13,16),('JNJ','2015-06-01','rev_yoy',-5,-3.5),('KMI','2015-06-01','rev_yoy',-12,-10),('AAPL','2012-09-03','per',13,18),('AAPL','2012-09-03','marcap',5.8e11,6.7e11),('XOM','2010-06-07','marcap',2.6e11,3.1e11),('MSFT','2011-06-06','marcap',1.9e11,2.2e11),('JPM','2009-03-02','marcap',5e10,9e10)):
    v=D.loc[(D.sym==s)&(D.date==d),c];print(s,d,c,v.round(2).tolist(),'OK' if len(v) and lo<=v.iloc[0]<=hi else '★ 기대 '+str((lo,hi)))
# 알려진 값과 맞지 않으면 올리지 않는다(UNH 는 원천에 한 분기가 없어 빈칸인 것이 맞다)
for s,d,c,lo,hi in(('IBM','2015-06-01','roe',85,110),('MRK','2015-06-01','per',13,16),('JNJ','2015-06-01','rev_yoy',-5,-3.5),('KMI','2015-06-01','rev_yoy',-12,-10),('AAPL','2012-09-03','per',13,18),('AAPL','2012-09-03','marcap',5.8e11,6.7e11),('XOM','2010-06-07','marcap',2.6e11,3.1e11),('MSFT','2011-06-06','marcap',1.9e11,2.2e11),('JPM','2009-03-02','marcap',5e10,9e10),('CSX','2021-12-27','rev_yoy',23,26)):
    v=L.loc[(L.sym==s)&(L.date==d),c];assert len(v)==1 and lo<=float(v.iloc[0])<=hi,(s,d,c,v.tolist())
assert L.date.min()<pd.Timestamp('2008-03-10') and L.sym.nunique()>2400 and len(L)>1.6e6;print('정답 점검 통과')
