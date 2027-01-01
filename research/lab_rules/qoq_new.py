# 흑자 전환·이익 가속(직전 분기와 비교) 신호를 새 주에만 덧붙인다. python qoq_new.py KR|US 재무 주가표 신호파일(제자리에서 고침) [CHK=앞선 주로 맞춰 볼 첫날]
#  KR 재무 = kr_fund_unified.parquet, US 재무 = market.db·fsds_q.parquet 이 든 폴더. 규칙은 얼린 신호를 만든 op_turn/qoq.py·us2010/fin.py 와 같다.
import os,sys,json,sqlite3,numpy as np,pandas as pd,warnings;warnings.filterwarnings('ignore')
m,fin,panel,ff=sys.argv[1:5];sys.path[:0]=['research','.'];Z=pd.read_parquet(ff);cut=Z.b.max();CHK=os.environ.get('CHK');c0=pd.Timestamp(CHK)-pd.Timedelta(days=1) if CHK else cut
L=pd.read_parquet(panel,columns=['sym','date']);L['sym']=L.sym.astype(str);L['date']=pd.to_datetime(L.date).astype('datetime64[ns]');L=L[L.date>c0].reset_index(drop=True)
def sig(r,o,r1,o1,g1,e1,lo,cap):
    g=(r/r1.where(r1>0)-1)*100;big=r.abs().where(r.abs()>=lo);e=(o-o1)/big
    return g,e,((o>0)&(o1<=0)).astype('int8'),((g-g1>0)&(e-e1>0)&((e-e1).abs()<=cap)).astype('int8')
if not len(L):print(m,'새 주 없음');sys.exit()
if m=='KR':
    import quant_panel as Q
    from tools.kr_filing_dates import known
    q=pd.read_parquet(fin);q['sym']=q.sym.astype(str).str.zfill(6);k0=pd.to_datetime(q.known);k1,r1=known(q.sym,q.year,q.q);k1=pd.Series(pd.to_datetime(k1),index=q.index);r1=pd.Series(np.asarray(r1,bool),index=q.index);q['known']=k1.where(r1,k0.where(k0.notna(),k1));q=Q.kr_quarterize(q);g=q.groupby('sym');R1,O1=g.revenue.shift(1),g.op_income.shift(1)
    q['gr'],q['e'],_,_=sig(q.revenue,q.op_income,R1,O1,R1*0,O1*0,Q.KR_MIN_QREV,Q.MAX_OIA);g=q.groupby('sym');_,_,q['op_turn_q'],q['acc_q']=sig(q.revenue,q.op_income,R1,O1,g.gr.shift(1),g.e.shift(1),Q.KR_MIN_QREV,Q.MAX_OIA)
    q=q[q._orig&q.known.notna()].sort_values(['known','pi'],kind='stable')[['sym','known','op_turn_q','acc_q']];q['known']=q.known.astype('datetime64[ns]');w=pd.merge_asof(L.sort_values('date'),q,left_on='date',right_on='known',by='sym',direction='backward',tolerance=pd.Timedelta(days=Q.STALE_DAYS))
else:
    c=sqlite3.connect(f'file:{fin}/market.db?mode=ro',uri=True);f=pd.read_sql("select sym,as_of date,period_end,revenue,op_income,net_income from factor_weekly where factor_ver='v1'",c);c.close();f['date']=pd.to_datetime(f.date).astype('datetime64[ns]');f['pe']=pd.to_datetime(f.period_end).astype('datetime64[ns]')
    q=f.dropna(subset=['pe']).sort_values(['sym','pe','date']).drop_duplicates(['sym','pe'])[['sym','pe','date','revenue','op_income','net_income']].reset_index(drop=True);cm={k.upper():str(v).zfill(10) for k,v in json.load(open('data/edgar_cik.json')).items()}
    z=pd.read_parquet(fin+'/fsds_q.parquet',columns=['cik','ddate','known','revenue','opinc','netinc']);z['cik']=z.cik.astype(str).str.zfill(10);ss=pd.DataFrame({'sym':q.sym.unique()});ss['cik']=[cm.get(x.upper(),'') for x in ss.sym];z=ss.merge(z,on='cik').rename(columns={'ddate':'pe','opinc':'op_income','netinc':'net_income'}).dropna(subset=['known'])
    for k in('pe','known'):z[k]=z[k].astype('datetime64[ns]')
    z=z[z.pe>=pd.Timestamp('2017-06-01')];T15=pd.Timedelta(days=15);V=['revenue','op_income','net_income'];x=pd.merge_asof(q[['sym','pe','date']].reset_index().sort_values('pe'),z[['sym','pe','known']+V].sort_values('pe'),on='pe',by='sym',direction='nearest',tolerance=T15).set_index('index').sort_index();ok=x.known<=x.date+pd.Timedelta(days=6)
    for c in V:q[c]=q[c].fillna(x[c].where(ok))
    near=pd.merge_asof(z[['sym','pe']].reset_index().sort_values('pe'),q[['sym','pe']].assign(p2=q.pe).sort_values('pe'),on='pe',by='sym',direction='nearest',tolerance=T15).set_index('index').p2;q=pd.concat([q,z[near.reindex(z.index).isna()].rename(columns={'known':'date'})[['sym','pe','date']+V]],ignore_index=True).sort_values(['sym','pe']).reset_index(drop=True)
    def ago(d,t,cs):
        a=q[['sym','pe','date']].assign(k=q.pe-pd.Timedelta(days=d)).reset_index().sort_values('k');o={}
        for c in cs:b=q[['sym','pe','date',c]].dropna(subset=[c]).rename(columns={'pe':'p2','date':'d2'}).sort_values('p2');x=pd.merge_asof(a[['index','sym','k','date']],b,left_on='k',right_on='p2',by='sym',direction='nearest',tolerance=pd.Timedelta(days=t)).set_index('index').sort_index();o[c]=x[c].where(x.d2<=x.date+pd.Timedelta(days=6))
        return pd.DataFrame(o)
    X=[ago(91,25,V),ago(182,25,V),ago(273,28,V)]
    for c in V:t=(X[0][c]+X[1][c]+X[2][c])*4/3;h=(X[0][c]>0)&(q[c]>2.5*X[0][c])&((q[c]/t-1).abs()<.15);q.loc[h,c]=np.nan
    a1=ago(91,25,V);q['gr'],q['e'],_,_=sig(q.revenue,q.op_income,a1.revenue,a1.op_income,a1.revenue*0,a1.op_income*0,1e7,10);p=ago(91,25,['gr','e']);_,_,q['op_turn_q'],q['acc_q']=sig(q.revenue,q.op_income,a1.revenue,a1.op_income,p.gr,p.e,1e7,10)
    w=L.merge(f[['sym','date','pe']].drop_duplicates(['sym','date']),on=['sym','date'],how='left').merge(q[['sym','pe','op_turn_q','acc_q']].drop_duplicates(['sym','pe']),on=['sym','pe'],how='left')
w[['op_turn_q','acc_q']]=w[['op_turn_q','acc_q']].fillna(0).astype(int);print(m,'새 주 해당 비율 %',(w.groupby('date')[['op_turn_q','acc_q']].mean()*100).round(1).tail(4).to_dict('index'))
if CHK:
    for k in('op_turn_q','acc_q'):
        y=Z[Z.k==k];s=set()
        for a,b,c in zip(y.sym.astype(str),y.a,y.b):
            for t in pd.date_range(b,c,freq='7D'):s.add((a,t))
        v=w[w.date<=cut];n=np.array([t in s for t in zip(v.sym,v.date)]);print('앞선 신호와 일치',k,round(float((n==(v[k]==1)).mean()),5),'앞선 것',int(n.sum()),'새로 만든 것',int(v[k].sum()))
    sys.exit()
N=pd.concat([w.loc[w[k]==1,['sym','date']].assign(k=k) for k in('op_turn_q','acc_q')]);N=pd.DataFrame(dict(sym=N.sym,k=N.k,a=N.date,b=N.date));Z=pd.concat([Z.astype({'sym':str,'k':str}),N],ignore_index=True);Z.to_parquet(ff,index=False);print('덧붙인 줄',len(N))
