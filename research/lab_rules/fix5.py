# 거래정지 중 감자 보정이 빠진 5종목: 재개 뒤 주가 전체에 (재개 때 주식 수 ÷ 정지 전 주식 수)를 곱한다. python fix5.py 원본폴더 결과폴더
import sys,numpy as np,pandas as pd
a,b=sys.argv[1:3];d=pd.read_parquet(f'{a}/lab_panel_KR_TR.parquet');f=pd.read_parquet(f'{a}/lab_fills_KR_TR.parquet')
# 종목, 재개한 주, 직접 구한 값(008080 은 정지 전 표의 주가가 1원으로 바뀌어 있어 원자료의 시총 비율로 구함)
for c,w,r in(('008080','2013-09-09',.0883/43850),('065810','2008-04-07',None),('010780','2005-06-13',None),('031800','2009-06-22',None),('038920','2009-05-18',None)):
    w=pd.Timestamp(w);x=d[(d['sym']==c)&(d.volume>0)].sort_values('date');n=x[x.date>=w].iloc[0];p=x[x.date<w].iloc[-1];k=r or (n.marcap/p.marcap)/(n.close/p.close);assert 1e-7<k<.6,(c,k)
    q=(d['sym']==c)&(d.date>=w);d.loc[q,['open','high','low','close']]*=np.float32(k);g=(f['sym']==c)&(f.date>=w);f.loc[g,['Open','High','Low','Close']]*=k;print(c,w.date(),'정지 전',p.date.date(),round(float(p.close),3),'재개',float(n.close),'곱한 값',k,'줄',int(q.sum()),int(g.sum()))
d.to_parquet(f'{b}/lab_panel_KR_TR.parquet');f.to_parquet(f'{b}/lab_fills_KR_TR.parquet')
