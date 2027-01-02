# 얼린 과거 주가표에 새 주만 덧붙인다(지난 성적이 흔들리지 않게). python extend.py KR|US 얼린표 이번주표 나갈폴더 [얼린체결표 일봉폴더]   CUT=이 날까지만 얼린 표를 쓴다(시험용)
#  주가: 배당·액면분할로 눈금이 바뀐 만큼 과거를 맞춘다(겹치는 최근 8주의 종가 비율). 새 주의 손질은 얼린 표를 만들 때와 같다(펀드·리츠·스팩 제외, 한 주 −35% 이하는 시·고·저가를 일봉에서).
import os,sys,warnings,numpy as np,pandas as pd;warnings.filterwarnings('ignore')
m,fo,fn,out=sys.argv[1:5];PX=['open','high','low','close'];FUND=r"(?<!메)(?<!블)리츠|유전$|패러랠|베트남개발|니켈\d호|맥쿼리인프라|발해인프라|스팩\d|투융자"
o=pd.read_parquet(fo);n=pd.read_parquet(fn);TY=o.dtypes
for x in(o,n):x['sym']=x['sym'].astype(str);x['date']=pd.to_datetime(x.date)
if os.environ.get('CUT'):o=o[o.date<=os.environ['CUT']].reset_index(drop=True)
cut=o.date.max();last=pd.Timestamp(os.environ['LAST']) if os.environ.get('LAST') else pd.Timestamp.now(tz='UTC').tz_localize(None).normalize()
last=last-pd.Timedelta(days=5);last-=pd.Timedelta(days=last.weekday())                 # 금요일까지 끝난 마지막 주
if m=='KR':n=n[~n['name'].astype(str).str.contains(FUND,regex=True)]
n=n[n.date<=last];wk=sorted(n.date[n.date>cut].unique());print(m,'얼린 표 끝',cut.date(),'덧붙일 주',[str(pd.Timestamp(w).date()) for w in wk],flush=True)
q=n[(n.date>cut-pd.Timedelta(weeks=8))&(n.date<=cut)].merge(o[['sym','date','close']],on=['sym','date'],suffixes=('','_o'));q=q[(q.close>0)&(q.close_o>0)];q['r']=q.close/q.close_o;g=q.groupby('sym').r;r=g.median();sp=(g.max()/g.min()-1);r=r.where((r-1).abs()>1e-4,1.)
print('겹치는 종목',len(r),'눈금이 바뀐 종목',int((r!=1).sum()),'겹치는 주에서 비율이 흔들린 종목',int((sp>.01).sum()),flush=True)
old=set(o.sym[o.date==cut]);assert len(old&set(r.index))/max(len(old),1)>.97,'마지막 주 종목이 이번 표에 없다'
assert (sp>.01).mean()<.03,'겹치는 주의 주가가 다르다'
a=n[n.date.isin(wk)].copy()
if m=='US':                                                                             # 과거 기록 없이 한꺼번에 들어온 종목(01-02 은행주 등 174개)은 과거를 채워 다시 재기 전까지 넣지 않는다(차니)
    x=set(a.sym)-set(o.sym)
    if len(x)>.02*max(len(old),1):a=a[~a.sym.isin(x)];print('::warning title=미국 새 종목 보류::'+str(len(x))+'개 과거 기록 없음',sorted(x)[:20],flush=True)
if m=='KR' and len(a):                                                                  # 폭락 주: 우선 종가로 눌러 두고 아래에서 일봉으로 되돌린다
    b=pd.concat([n[n.date>cut-pd.Timedelta(weeks=8)]]).sort_values(['sym','date']);c=(b.close/b.groupby('sym').close.shift(1)-1<=-.35);bad=set(zip(b.sym[c],b.date[c]));z=np.array([k in bad for k in zip(a.sym,a.date)],bool)
    for k in PX[:3]:a[k]=a[k].where(~(z&(a[k]>0)),a.close)
k=o.sym.map(r).fillna(1.).to_numpy()
for c in PX:o[c]=(o[c]*k).astype(TY[c])
big=np.abs(np.log(k))>np.log(1.2);o['volume']=np.where(big,o.volume/k,o.volume).astype(TY['volume'])
d=pd.concat([o,a[list(TY.index)]],ignore_index=True).sort_values(['sym','date']).reset_index(drop=True)
for c in TY.index:
    if c not in('sym','date'):d[c]=d[c].astype(TY[c])
assert not d.duplicated(['sym','date']).any();w=d[d.date>cut-pd.Timedelta(weeks=4)].groupby('date').size();print('주별 종목 수',{str(x.date()):int(v) for x,v in w.items()});assert w.min()>.95*w.max(),'종목 수가 갑자기 달라졌다'
v=d[d.date>=cut].pivot(index='date',columns='sym',values='close').pct_change(fill_method=None).iloc[1:];print('새 주 등락 중앙값 %',(v.median(axis=1)*100).round(2).tolist(),'절반 넘게 움직인 종목 수',(v.abs()>.5).sum(axis=1).tolist());assert len(v)==0 or (v.median(axis=1).abs()<.2).all()
os.makedirs(out,exist_ok=True)
if m=='KR':
    ff,px=sys.argv[5:7];F=pd.read_parquet(ff);F=F[F.date<=cut].copy();kf=F.sym.astype(str).map(r).fillna(1.).to_numpy();F[['Open','High','Low','Close']]=F[['Open','High','Low','Close']].mul(kf,axis=0)
    if len(wk):
        R=[];w=d.loc[d.date>=cut-pd.Timedelta(weeks=2),['sym','date','close']].copy();w['r']=w.close/w.groupby('sym').close.shift(1)-1;w=w[w.date>cut];yrs=sorted({pd.Timestamp(x).year for x in wk}|{pd.Timestamp(wk[-1]).year+(pd.Timestamp(wk[-1])+pd.Timedelta(days=4)).year-pd.Timestamp(wk[-1]).year})
        for y in yrs:
            if y>pd.Timestamp(wk[-1]).year and not os.path.exists(f'{px}/px-{y}.parquet'):print('해가 바뀌는 주: 다음 해 일봉이 아직 없어 앞부분만 쓴다',y);continue   # 1/1 이 금요일이면 거래일이 없다
            e=pd.read_parquet(f'{px}/px-{y}.parquet',columns=['Code','Date','Open','High','Low','Close','ChangesRatio','Volume']);e['sym']=e.Code.astype(str).str.zfill(6);e['d']=pd.to_datetime(e.Date.astype(str));e['date']=e.d-pd.to_timedelta(e.d.dt.weekday,unit='D');e=e[e.date.isin(wk)];e['dn']=(e.ChangesRatio<=-29.)&(e.Close<=e.Low*1.0001)&(e.Volume>0);R.append(e)
        e=pd.concat(R);assert set(pd.DatetimeIndex(wk))<=set(e.date.unique()),'일봉에 새 주가 없다'
        key=pd.concat([e.loc[e.dn,['sym','date']],w.loc[w.r<=-.35,['sym','date']]]).drop_duplicates();e=e.merge(key,on=['sym','date']).merge(w[['sym','date','close']],on=['sym','date']).sort_values(['sym','d']);kk=e.close/e.groupby(['sym','date']).Close.transform('last')
        for c in('Open','High','Low','Close'):e[c]=e[c]*kk
        e=e[['sym','date','d','Open','High','Low','Close','dn']];u=e[(e.Open>0)&(e.High>0)&(e.Low>0)];g=u.groupby(['sym','date']);h=pd.DataFrame(dict(o_=g.Open.first(),h_=g.High.max(),l_=g.Low.min(),lv=(u.High!=u.Low).groupby([u.sym,u.date]).any())).reset_index()
        M=d[['sym','date']+PX].merge(h,on=['sym','date'],how='left');z=((M.lv==True)&(M.date>cut)&(M.open==M.close)&(M.high==M.close)&(M.low==M.close)).to_numpy()
        for a_,b_ in(('open','o_'),('high','h_'),('low','l_')):x=d[a_].to_numpy(copy=True);x[z]=M[b_].to_numpy()[z];d[a_]=x
        F=pd.concat([F,e.astype({c:F[c].dtype for c in F.columns if c not in('date','d')})],ignore_index=True);print('새 체결표 줄',len(e),'일봉으로 되돌린 주',int(z.sum()))
    F.to_parquet(f'{out}/lab_fills_KR.parquet',index=False,compression='zstd')
d.to_parquet(f'{out}/lab_panel_{m}.parquet',index=False,compression='zstd');print('끝',len(d),d.date.max().date())
