# 일봉 표 만들기: python data.py KR|US 자료폴더 결과폴더. O·C = 배당 포함 수정주가, P = 배당 제외, V = 거래된 날, M = 시총(그날까지 알 수 있는 값), DY = 배당수익률, IX = 배당 포함 지수
import sys,os,numpy as np,pandas as pd
m,S,out=sys.argv[1:4]
if m=='KR':
    d=pd.concat([pd.read_parquet(f'{S}/p6/main/data/kr_bulk/px/px-{y}.parquet',columns=['Code','Open','High','Low','Close','Volume','ChangesRatio','Marcap','MarketId','Date']) for y in range(2000,2027)])
    d=d[d.MarketId.isin(['STK','KSQ'])&d.Code.str.endswith('0')&(d.Close>0)];d['Date']=pd.to_datetime(d.Date);d=d[d.Date<='2026-12-11'];d=d.sort_values(['Code','Date'])
    r=np.log1p(d.ChangesRatio.clip(-99,None).fillna(0)/100);d['P']=np.exp(r.groupby(d.Code).cumsum())
    pv=lambda c:d.pivot(index='Date',columns='Code',values=c).astype('float64')
    P=pv('P');dt,sy=P.index,P.columns;A=P/pv('Close');V=(pv('Volume')>0)&(pv('Open')>0);O,H,L=(pv(c)*A for c in('Open','High','Low'));M=pv('Marcap')
    f=pd.read_parquet(f'{S}/chk3/krx_fund.parquet',columns=['date','sym','div']);f['date']=pd.to_datetime(f.date);Y=f.drop_duplicates(['date','sym']).pivot(index='date',columns='sym',values='div');Y=Y.reindex(Y.index.union(dt)).ffill(limit=130).reindex(index=dt,columns=sy).clip(0,20)
    G=(1+Y.fillna(0)/100*np.r_[0,np.diff(dt.values)/np.timedelta64(1,'D')][:,None]/365.25).cumprod()
    k=pd.read_parquet(f'{S}/data/px/KOSPI.parquet').close;k.index=k.index.astype('datetime64[ns]');k=k.reindex(dt).ffill();w=pd.read_parquet(f'{S}/chk3/kospi_tr.parquet').KOSPITR
    e=w.index+pd.Timedelta(days=6);q=(w.to_numpy()/k.reindex(k.index.union(e)).ffill().reindex(e).to_numpy());IX=k*np.interp(dt.asi8,e.astype('datetime64[ns]').asi8,q);IP=k
else:
    z=np.load(f'{S}/rw/P_US.npz');sy=pd.Index(z['sym']);b=pd.read_parquet(f'{S}/data/px/SPY.parquet');b.index=b.index.astype('datetime64[ns]');b=b[np.isfinite(b.close)];dt=b.index[(b.index>='2009-01-01')&(b.index<='2026-12-11')];R={c:{} for c in 'OHLPA'}
    for s in sy:
        p=f'{S}/usd/p/{s}.npz'
        if not os.path.exists(p):continue
        q=np.load(p);t=pd.DatetimeIndex(pd.to_datetime(q['t'],unit='s')-pd.Timedelta(hours=5)).normalize().astype('datetime64[ns]');g=np.isfinite(q['close'])&(q['close']>0)&np.isfinite(q['open'])&(q['open']>0)&~t.duplicated()
        for c,n in zip('OHLPA',('open','high','low','close','adj')):R[c][s]=pd.Series(q[n][g],index=t[g])
    F={c:pd.DataFrame(R[c]).reindex(index=dt,columns=sy) for c in 'OHLPA'};P=F['P'];a=F['A']/P;V=P.notna();G=a;O,H,L=F['O'],F['H'],F['L']
    W=pd.DatetimeIndex(z['D']);m0=pd.DataFrame(z['M'],index=W,columns=sy);c=P.ffill();best=None
    for o in range(-4,8):        # 시총이 어느 날 종가로 계산됐나: 주식 수(시총÷주가)가 가장 매끈한 날
        x=c.reindex(c.index.union(W+pd.Timedelta(days=o))).ffill().reindex(W+pd.Timedelta(days=o));n=np.log(m0.to_numpy()/x.to_numpy());e=np.nanmedian(abs(np.diff(n,axis=0)));print(o,round(float(e),6),end=' ')
        if best is None or e<best[0]-1e-9:best=(e,o,m0/x.to_numpy())
    N=best[2];N.index=W+pd.Timedelta(days=max(best[1],0));N=N.reindex(N.index.union(dt)).ffill(limit=10).reindex(dt);M=N*c;print('\n시총 기준일',best[1])
    Y=((c.shift(252)/c)*((c*G.ffill())/(c*G.ffill()).shift(252))-1);Y=((G.ffill()/G.ffill().shift(252)-1)*100).clip(0,20);IX=b.adj.reindex(dt);IP=b.close.reindex(dt)
np.savez(f'{out}/{m}.npz',D=dt.values,sym=np.array(sy,dtype=str),V=V.to_numpy(bool),M=M.to_numpy('float32'),DY=Y.to_numpy('float32'),IX=IX.to_numpy(float),IP=IP.to_numpy(float),P=P.to_numpy('float64'),**{n:(x*G).to_numpy('float64') for n,x in zip('OHLC',(O,H,L,P))})
last=P.notna()[::-1].idxmax();print(m,P.shape,dt[[0,-1]],'중간에 사라진 종목',int((last<dt[-1]-pd.Timedelta(days=10)).sum()),'하루 ±50% 넘음',int((abs(P.pct_change(fill_method=None))>.5).sum().sum()),'지수 연',round((IX.iloc[-1]/IX.iloc[0])**(365.25/(dt[-1]-dt[0]).days)*100-100,2))
