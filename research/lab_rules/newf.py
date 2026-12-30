# 새 팩터 — 주(월요일) × 종목 표. 재무는 공시일이 지난 주부터만 쓴다. python newf.py KR|US 자료폴더 저장폴더
import sys,json,os,numpy as np,pandas as pd,warnings;warnings.filterwarnings('ignore')
sys.path[:0]=['research','.'];import exhaustive_search as E
m,db,out=sys.argv[1:4];UQ=E._uq()[0];P=UQ._lab(m);P.attach_flags(f'data/research/qoq_{m}.parquet')
C,V,M=(P.base(k) for k in('close','volume','marcap'));D=C.index;sy=C.columns.astype(str);N={};old={k:P.get(k) for k in('op_yoy','oi_g','op_turn','acc','opm','roe','rev_yoy')}
f=C.ffill(limit=4);r=f.pct_change(fill_method=None);b=pd.concat([UQ._index('KOSPITR' if getattr(P,'tr',0) else 'KOSPI') if m=='KR' else UQ._index(UQ._BM[m])],axis=1).iloc[:,0].reindex(D,method='ffill').pct_change()
fr=lambda x:pd.DataFrame(np.asarray(x,'float64'),D,sy)
N['size']=M;N['mom12_1']=(f.shift(4)/f.shift(52)-1)*100;N['ret4']=(f/f.shift(4)-1)*100
bm=pd.DataFrame(np.repeat(b.values[:,None],r.shape[1],1),D,C.columns).where(r.notna());N['beta52']=((r*bm).rolling(52,min_periods=40).mean()-r.rolling(52,min_periods=40).mean()*bm.rolling(52,min_periods=40).mean())/bm.rolling(52,min_periods=40).var(ddof=0)
N['maxw13']=r.rolling(13,min_periods=10).max()*100
def asof(q,cols,days=400):                                      # q: sym, known, cols → 주 × 종목. 같은 날이면 최근 분기
    q=q[q.known.notna()].sort_values(['known','pi'],kind='stable');o={}
    w=pd.MultiIndex.from_product([D,sy],names=['date','sym']).to_frame(index=False);w=pd.merge_asof(w,q[['sym','known']+cols],left_on='date',right_on='known',by='sym',tolerance=pd.Timedelta(days=days))
    for c in cols:o[c]=pd.DataFrame(w[c].to_numpy('float64').reshape(len(D),len(sy)),D,C.columns)
    return o
def quarters(q,minrev,mx):                                      # sym,pi 로 빈칸 없이 펼친 분기표
    q=q.sort_values(['sym','pi']);g=q.groupby('sym');sh=lambda c,n:g[c].shift(n)
    r1,r4,o1,o4=sh('revenue',1),sh('revenue',4),sh('op',1),sh('op',4);rev=q.revenue.where(q.revenue.abs()>=minrev)
    q['op_yoy']=np.where(o4>0,(q.op/o4-1)*100,np.nan);q['op_qoq']=np.where(o1>0,(q.op/o1-1)*100,np.nan);q['oi_g']=(q.op-o4)/rev.abs()*100;q['op_turn']=np.where(q.op.notna()&o4.notna(),(q.op>0)&(o4<=0),np.nan)
    q['rev_yoy']=np.where(r4>0,(q.revenue/r4-1)*100,np.nan);oi=q.oi_g/100;g2=lambda s:s-s.groupby(q.sym).shift(1);a,z=g2(q.rev_yoy),g2(oi);q['acc']=np.where(a.notna()&z.notna(),(a>0)&(z>0)&(z.abs()<=mx),np.nan)
    om=(q.op/rev*100).where(q.revenue>0);q['opm_q']=om;q['opm_chg']=om-om.groupby(q.sym).shift(4)
    t=lambda c:g[c].transform(lambda s:s.rolling(4,min_periods=4).sum());q['T_rev'],q['T_ni'],q['T_op']=t('revenue'),t('ni'),t('op')
    q['npm']=(q.T_ni/q.T_rev*100).where(q.T_rev>0);q['roa']=(q.T_ni/q.assets*100).where(q.assets>0);q['ato']=(q.T_rev/q.assets).where((q.assets>0)&(q.T_rev>0));a4=sh('assets',4);q['ag']=(q.assets/a4-1).where(a4>0)*100
    pos=(q.op>0).astype(int);bad=q.op.isna()|(q.op<=0);q['streak']=pos.groupby([q.sym,bad.groupby(q.sym).cumsum()]).cumsum().where(q.op.notna())
    q['opsd']=om.groupby(q.sym).transform(lambda s:s.rolling(8,min_periods=8).std())
    if 'gross' in q:tg=t('gross');q['gpm']=(tg/q.T_rev*100).where(q.T_rev>0);q['gpa']=(tg/q.assets*100).where(q.assets>0)
    if 'ca' in q:q['cr']=(q.ca/q.cl*100).where(q.cl>0)
    return q
Q=['op_yoy','op_qoq','oi_g','op_turn','acc','rev_yoy','opm_q','opm_chg','npm','roa','ato','ag','streak','opsd']
def grid(q):
    g=q.groupby('sym').pi.agg(['min','max']);n=(g['max']-g['min']+1);full=pd.DataFrame({'sym':np.repeat(g.index.values,n),'pi':np.concatenate([np.arange(a,z+1) for a,z in zip(g['min'],g['max'])])});return full.merge(q.drop_duplicates(['sym','pi']),on=['sym','pi'],how='left')
if m=='KR':
    N['turn4']=((C*V).rolling(4,min_periods=3).mean()/M*100);amt=(C*V)
    N['iss']=((M/M.shift(52))/(f/f.shift(52))-1)*100 if not getattr(P,'tr',0) else None
    if N['iss'] is None:
        x=pd.read_parquet(f'{db}/lab_panel_KR.parquet',columns=['sym','date','close']);x=x.assign(sym=x.sym.astype(str),date=pd.to_datetime(x.date)).pivot_table(index='date',columns='sym',values='close').reindex(index=D,columns=sy);x=x.ffill(limit=4);N['iss']=((M.values/M.shift(52).values)/(x/x.shift(52)).values-1)*100;N['iss']=pd.DataFrame(N['iss'],D,C.columns)
    from research.quant_panel import kr_quarterize
    q=pd.read_parquet(sys.argv[4]);q['sym']=q.sym.astype(str).str.zfill(6);q=q[q.sym.isin(sy)]
    from tools.kr_filing_dates import known as kn
    k0=pd.to_datetime(q['known']);k1,r1=kn(q.sym,q.year,q.q);k1=pd.Series(pd.to_datetime(k1),index=q.index);r1=pd.Series(np.asarray(r1,bool),index=q.index);q['known']=k1.where(r1,k0.where(k0.notna(),k1));q=kr_quarterize(q).rename(columns={'op_income':'op','net_income':'ni'})
    a=pd.read_parquet(f'{db}/multi_acnt.parquet',columns=['stock_code','bsns_year','reprt_code','fs_div','account_nm','thstrm_amount','currency']);a=a[a.account_nm.isin(['유동자산','유동부채'])&(a.currency=='KRW')];a['v']=pd.to_numeric(a.thstrm_amount.str.replace(',',''),errors='coerce');a['pi']=a.bsns_year.astype(int)*4+a.reprt_code.map({'11013':0,'11012':1,'11014':2,'11011':3});a=a.sort_values('fs_div').drop_duplicates(['stock_code','pi','account_nm']).pivot_table(index=['stock_code','pi'],columns='account_nm',values='v').reset_index().rename(columns={'stock_code':'sym','유동자산':'ca','유동부채':'cl'});q=q.merge(a,on=['sym','pi'],how='left')
    for c in('assets',):q[c]=pd.to_numeric(q[c],errors='coerce')
    q=quarters(q,1e10,10);q=q[q._orig];X=asof(q,Q+['cr'],270);wk=lambda f,cs:pd.read_parquet(f'{db}/{f}').assign(date=lambda z:pd.to_datetime(z.date))
    def pv(z,c):
        z=z.assign(date=z.date-pd.to_timedelta(z.date.dt.dayofweek,'D'));return z[z.sym.isin(sy)].drop_duplicates(['date','sym'],keep='last').pivot(index='date',columns='sym',values=c).reindex(index=D,columns=sy)   # 그 주 금요일 값 = 그 주 월요일 줄(종가와 같은 시점)
    z=wk('krx_flows.parquet',0);fl={}
    for c,nm in(('frgn','frg'),('inst','ins')):
        y=pv(z,c).fillna(0)
        for n in(4,13):N[f'{nm}{n}']=pd.DataFrame((y.rolling(n).sum().values/M.values*100),D,C.columns)
    z=wk('krx_short.parquet',0);y=pv(z,'short_pct').ffill(limit=2);y=y.shift(1);N['short']=pd.DataFrame(y.values,D,C.columns);N['short_chg']=pd.DataFrame((y-y.shift(13)).values,D,C.columns)      # 잔고는 며칠 늦게 공시 → 한 주 미룬다
    z=wk('krx_fund.parquet',0);y=pv(z,'div').ffill(limit=6);N['dy']=pd.DataFrame(y.values,D,C.columns);d=pv(z,'dps').ffill(limit=6);p=d.shift(52);N['dps_g']=pd.DataFrame(((d/p-1)*100).where(p>0).values,D,C.columns)
    z=pd.read_parquet('data/kr_dilution.parquet');z=z[z.sym.isin(sy)&z.ratio.notna()];y=np.zeros((len(D),len(sy)));ci={s:i for i,s in enumerate(sy)};dd=D.values
    for s,a,e,rr in zip(z.sym,pd.to_datetime(z.decided),pd.to_datetime(z.end),z.ratio):
        i=np.searchsorted(dd,np.datetime64(a+pd.Timedelta(days=1)));j=np.searchsorted(dd,np.datetime64(e)) if pd.notna(e) else len(dd);y[i:j,ci[s]]+=rr
    N['cb']=pd.DataFrame(np.where(D.values[:,None]>=np.datetime64('2024-01-01'),y,np.nan),D,C.columns)
    k=q[['sym','known','pi']].dropna()
else:
    ck=json.load(open('data/edgar_cik.json'));c2=pd.DataFrame({'sym':list(sy)});c2['cik']=c2.sym.map(ck).str.lstrip('0');q=pd.read_parquet(f'{db}/fsds_q.parquet');q['cik']=q.cik.astype(str).str.lstrip('0');q=q[q.cik.isin(set(c2.cik.dropna()))].reset_index(drop=True)
    L=pd.read_parquet(f'{db}/fsds_long.parquet',filters=[('qtrs','==',4)],columns=['tag','ddate','value','cik','filed']);L['cik']=L.cik.str.lstrip('0');L=L[L.cik.isin(set(q.cik))].sort_values('filed').drop_duplicates(['cik','tag','ddate']);L['ddate']=pd.to_datetime(L.ddate);L=L.set_index(['cik','tag','ddate']).value
    qp=lambda d:(lambda x:x.dt.year*4+x.dt.quarter-1)(d-pd.Timedelta(days=20));q['pp']=qp(pd.to_datetime(q.ddate));q=q.sort_values(['cik','pp','known']).drop_duplicates(['cik','pp'],keep='first').reset_index(drop=True)
    for c in('revenue','opinc','netinc','gross'):                 # 4분기 = 연간 − 앞 세 분기(같은 항목). 원본 표에 빠진 곳만(2021년 4분기 1,300여 사)
        v=q.set_index(['cik','pp']);x=v[c];sr=v[f'{c}_src'];i=np.flatnonzero(q[c].isna().values);k=[(q.cik[j],q.pp[j]) for j in i];pr=[x.reindex([(a,b-n) for a,b in k]).values for n in(1,2,3)];tg=[sr.reindex([(a,b-n) for a,b in k]).values for n in(1,2,3)]
        an=L.reindex(pd.MultiIndex.from_arrays([q.cik.values[i],[str(z).split('(')[0] for z in tg[0]],pd.to_datetime(q.ddate).values[i]])).values;ok=(tg[0]==tg[1])&(tg[1]==tg[2]);z=np.where(ok,an-sum(pr),np.nan);q.loc[i,c]=z;print('4분기 채움',c,int(np.isfinite(z).sum()))
    q=q.merge(c2.dropna(),on='cik').rename(columns={'opinc':'op','netinc':'ni'});dt=pd.to_datetime(q.ddate)+pd.Timedelta(days=-20);q['pi']=dt.dt.year*4+dt.dt.quarter-1
    print('SEC 연결',q.sym.nunique(),'/',len(sy));q=grid(q[['sym','pi','known','revenue','op','ni','gross','assets','equity','liab']]);q=quarters(q,1e7,10);q=q[q.known.notna()];q['known']=pd.to_datetime(q.known)+pd.Timedelta(days=1);X=asof(q,Q+['gpm','gpa'],270)
    s=pd.read_csv('data/us_shares.csv',usecols=['sym','filed','end','shares_adj']);s=s[s.sym.isin(sy)&(s.shares_adj>0)];s['known']=pd.to_datetime(s.filed)+pd.Timedelta(days=1);s=s.sort_values(['known','end']).assign(pi=0);h=asof(s.rename(columns={'shares_adj':'sh'}),['sh'],400)['sh'];N['iss']=((h/h.shift(52)-1)*100);sh=M/f                      # f = 배당 조정가라 회전율엔 못 쓴다
    a=pd.read_parquet(f'{db}/us_actions.parquet');a=a[(a.kind=='div')&a.sym.isin(sy)];a['date']=a.date.dt.normalize();a['w']=a.date-pd.to_timedelta(a.date.dt.dayofweek,'D');y=a.pivot_table(index='w',columns='sym',values='a',aggfunc='sum').reindex(pd.date_range('2008-01-07',D[-1],freq='7D')).fillna(0);t=y.rolling(52).sum();t1=t.shift(52);chk=set(pd.read_parquet(f'{db}/us_actions.parquet').sym)
    T=t.reindex(index=D,columns=sy).fillna(0);T.columns=C.columns;T1=t1.reindex(index=D,columns=sy).fillna(0);T1.columns=C.columns;N['dy']=(T*h/M*100).where([[z in chk for z in sy]]*len(D));N['dy']=N['dy'].where(N['dy']<50);N['dps_g']=((T/T1-1)*100).where(T1>0)
    px=(M/h);N['turn4']=(V.rolling(4,min_periods=3).mean()/h*100)
    amt=V*px;i=pd.read_parquet(f'{db}/sec_insider_ps.parquet',columns=['trans_code','trans_shares','trans_pricepershare','filing_date','issuertradingsymbol','trans_date']);i=i[(i.trans_pricepershare>0)&(i.trans_pricepershare<1e5)];i['sym']=i.issuertradingsymbol.str.upper().str.strip();i=i[i.sym.isin(sy)];i['v']=i.trans_shares*i.trans_pricepershare*np.where(i.trans_code=='P',1,-1);i['w']=i.filing_date-pd.to_timedelta(i.filing_date.dt.dayofweek,'D')
    z=lambda j:j.pivot_table(index='w',columns='sym',values='v',aggfunc='sum').reindex(index=pd.date_range('2006-01-02',D[-1],freq='7D'),columns=sy).fillna(0).rolling(26).sum().reindex(D)
    y=z(i);y.columns=C.columns;y=(y/M*100).clip(-20,20);N['insd']=y.where(np.repeat(D.values[:,None]<=np.datetime64('2026-03-30'),y.shape[1],1))
    import sqlite3;w=pd.read_sql('select sym,as_of,earn_react_w0 v,weeks_since_earn k from factor_weekly',sqlite3.connect(f'{db}/market.db'));w['as_of']=pd.to_datetime(w.as_of);w=w[(w.k>=1)&(w.k<=26)&w.sym.isin(sy)];N['er']=w.pivot(index='as_of',columns='sym',values='v').reindex(index=D,columns=sy);N['er'].columns=C.columns
N['illiq']=(r.abs()/(amt/{'KR':1e8,'US':1e6}[m])).replace([np.inf],np.nan).rolling(13,min_periods=8).mean()*100
u=(M>={'KR':1e11,'US':3e8}[m])&C.notna()
if m=='US':
    for y0,y1 in((2015,2017),(2018,2018),(2019,2026)):
        g=u&((D.year>=y0)&(D.year<=y1))[:,None]
        for k in('op_yoy','oi_g','rev_yoy'):
            a,z=old[k].values[g.values],X[k].values[g.values];b_=np.isfinite(a)&np.isfinite(z);print(y0,k,'옛 채움%.0f 새 채움%.0f'%(np.isfinite(a).mean()*100,np.isfinite(z).mean()*100),'차이 1%%p 이내 %.0f%%'%((np.abs(a-z)[b_]<1).mean()*100 if b_.any() else -1))
        for k in('op_turn','acc'):
            a,z=old[k].values[g.values],X[k].values[g.values];b_=np.isfinite(z);print(y0,k,'옛 1비율%.1f 새 %.1f'%(np.nanmean(a)*100,np.nanmean(z)*100),'새 채움%.0f'%(b_.mean()*100),'일치%.1f'%((a[b_]==z[b_]).mean()*100))
for k in('op_qoq','opm_chg','npm','roa','ato','ag','streak','opsd','gpm','gpa','cr'):
    if k in X:N[k]=X[k]
np.savez(f'{out}/N_{m}.npz',D=D.values,sym=np.array(sy,str),**{k:np.asarray(v,'float32') for k,v in N.items()},**({f'fix_{k}':np.asarray(X[k],'float32') for k in('op_yoy','oi_g','op_turn','acc')} if m=='US' else {}))
Y=D.year
for k,v in N.items():
    a=np.asarray(v,float);g=u.values;print(k,'분위',np.round(np.nanpercentile(np.where(g,a,np.nan),[1,10,50,90,99]),2),'채움',{int(y):int(round(np.isfinite(a[Y==y])[g[Y==y]].mean()*100)) for y in range(2004 if m=='KR' else 2014,2027,3 if m=='KR' else 2)})