# BAA 용 ETF 일봉(야후, 배당 포함 수정주가) + 원/달러. python etf.py 결과폴더
import json,subprocess,sys,time,pandas as pd
o={}
for s in 'SPY QQQ IWM VGK EWJ VWO VNQ DBC GLD TLT HYG LQD VEA EFA BND AGG TIP IEF BIL KRW=X'.split():
    for k in range(8):
        r=subprocess.run(['curl','-sS','-A','Mozilla/5.0',f'https://query{1}.finance.yahoo.com/v8/finance/chart/{s}?period1=1000000000&period2=1798700000&interval=1d'],capture_output=True,text=True).stdout
        if r[:1]=='{':break
        time.sleep(3+3*k)
    j=json.loads(r)['chart']['result'][0];t=pd.DatetimeIndex(pd.to_datetime(j['timestamp'],unit='s')).tz_localize('UTC').tz_convert('Asia/Seoul' if s=='KRW=X' else 'America/New_York').normalize().tz_localize(None);q=j['indicators']['quote'][0];a=pd.Series(j['indicators'].get('adjclose',[{'adjclose':q['close']}])[0]['adjclose'],index=t);c=pd.Series(q['close'],index=t);p=pd.Series(q['open'],index=t)
    x=pd.DataFrame({'c':a,'o':p*a/c}).dropna();x=x[~x.index.duplicated()];o[s]=x;print(s,x.index[0].date(),x.index[-1].date(),len(x),end=' | ');time.sleep(1)
pd.concat(o,axis=1).to_parquet(sys.argv[1]+'/etf.parquet')
