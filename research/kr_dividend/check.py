import pandas as pd,numpy as np,json,urllib.request
import sys;C=sys.argv[1]+'/'
def yh(s):
    r=urllib.request.Request(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1072000000&period2=1798000000&interval=1wk',headers={'User-Agent':'Mozilla/5.0'});j=json.load(urllib.request.urlopen(r,timeout=20))['chart']['result'][0];q=j['indicators'];return pd.DataFrame(dict(c=q['quote'][0]['close'],a=q['adjclose'][0]['adjclose']),index=pd.to_datetime(j['timestamp'],unit='s')).dropna()
def cg(s,a,b):s=s[(s.index>=a)&(s.index<=b)];return ((s.iloc[-1]/s.iloc[0])**(365.25/(s.index[-1]-s.index[0]).days)-1)*100
A,B='2008-01-01','2026-11-30'
o=pd.read_parquet(C+'lab_panel_KR.parquet',columns=['sym','date','close']);t=pd.read_parquet(C+'lab_panel_KR_TR.parquet',columns=['sym','date','close'])
for s in('005930','017670','015760','005380','033780','105560','000660','055550'):
    A1='2009-01-01' if s=='105560' else A
    y=yh(s+'.KS');p=o[o.sym==s].set_index('date').close;q=t[t.sym==s].set_index('date').close
    print(s,'우리 배당효과 %.2f%%p'%(cg(q,A1,B)-cg(p,A1,B)),'야후 %.2f%%p'%(cg(y.a,A1,B)-cg(y.c,A1,B)),'| 가격 %.2f / %.2f'%(cg(p,A1,B),cg(y.c,A1,B)))
x=pd.read_parquet(C+'kospi_tr.parquet').KOSPITR;import pandas as pd
i=pd.read_parquet('data/research/macro_long_px.parquet').KOSPI.dropna();i.index=pd.to_datetime(i.index);k=yh('069500.KS')
print('지수 배당효과 %.2f%%p'%(cg(x,A,B)-cg(i,A,B)),'KODEX200 %.2f%%p'%(cg(k.a,A,B)-cg(k.c,A,B)),'| 2004-08~ 코스피 %.2f → 배당 포함 %.2f'%(cg(i,'2004-08-16','2026-12-12'),cg(x,'2004-08-16','2026-12-12')))
k2=yh('278530.KS');z=yh('069500.KS');print('KODEX200TR−KODEX200 가격(2018~) %.2f%%p'%(cg(k2.c,'2018-01-01',B)-cg(z.c,'2018-01-01',B)),'우리 지수 %.2f%%p'%(cg(x,'2018-01-01',B)-cg(i,'2018-01-01',B)))
