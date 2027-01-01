# 배당을 넣은 한국 주가표·코스피. python dividend.py krx_fund 주가표 체결표 나갈폴더 [지수를 이어 적을 kr_tr.parquet]
# 그 주의 배당수익률(KRX)을 1년에 고르게 나눠 매주 다시 넣은 것으로 본다. 배당률은 20%에서 자르고, 기록이 비면 직전 값을 26주까지 쓴다. 얼린 표를 만든 kr_dividend/build.py 와 같은 계산.
import sys,numpy as np,pandas as pd
fund,panel,fills,out,tr=sys.argv[1:6];P=pd.read_parquet(panel);P['sym']=P['sym'].astype(str);f=pd.read_parquet(fund,columns=['date','sym','div']);f['date']=pd.to_datetime(f.date);f['wk']=f.date-pd.to_timedelta(f.date.dt.weekday,'D')
f=f.sort_values('date').drop_duplicates(['sym','wk'],keep='last');wk=pd.DatetimeIndex(sorted(P.date.unique()));assert (wk.weekday==0).all();syms=sorted(P.sym.unique())
Y=f.pivot(index='wk',columns='sym',values='div').reindex(wk).ffill(limit=26).reindex(columns=syms).clip(0,20).astype('float64');G=(1+Y.fillna(0)/100*7/365.25).cumprod();G=G/G.iloc[-1];fac=lambda d:G.to_numpy()[wk.get_indexer(d['date']),pd.Index(syms).get_indexer(d['sym'].astype(str))]
M=P.pivot_table(index='date',columns='sym',values='marcap',aggfunc='last').reindex(index=wk,columns=syms);K=P.market.astype(str).str.contains('KOSPI');K=P[K].assign(o=1).pivot_table(index='date',columns='sym',values='o',aggfunc='last').reindex(index=wk,columns=syms).notna()
w=M.where(K&Y.notna());y=(w*Y.fillna(0)).sum(axis=1)/w.sum(axis=1);g=(1+y/100*7/365.25).cumprod();ix=pd.read_parquet('data/research/macro_long_px.parquet')['KOSPI'].dropna();ix.index=pd.to_datetime(ix.index);ix=ix.resample('W-MON',label='left',closed='left').last();T=(ix.reindex(wk)*g).dropna()
a=fac(P);assert not np.isnan(a).any()
for c in('open','high','low','close'):P[c]=(P[c]*a).astype('float32')
P.to_parquet(f'{out}/lab_panel_KR_TR.parquet',compression='zstd',index=False);F=pd.read_parquet(fills);a=fac(F);F[['Open','High','Low','Close']]=F[['Open','High','Low','Close']].mul(a,axis=0);F.to_parquet(f'{out}/lab_fills_KR_TR.parquet',index=False)
o=pd.read_parquet(tr);z=T.index.intersection(o.index);r=(T[z]/o.KOSPITR[z]).dropna();print('겹치는 주',len(r),'앞선 배당 포함 코스피와 비율(최소~최대)',round(r.min(),5),round(r.max(),5));assert r.max()/r.min()-1<2e-3
N=T[T.index>o.index[-1]]/r.iloc[-1];o=pd.concat([o,N.rename('KOSPITR').to_frame().reindex(columns=o.columns)]) if len(N) else o;o.index.name='date';o.to_parquet(tr);print('배당 포함 코스피',o.KOSPITR.tail(4).round(1).to_dict())
