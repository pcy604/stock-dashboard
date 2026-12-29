# 독립 검산: 분기 종가→분기 종가 수익률을 단순 평균(비용 없음)해 일봉 장부(비용 0.15%)와 비교
import numpy as np,pandas as pd
S='/tmp/claude-0/s/669558434916/scratchpad/ma/'
for m in('KR','US'):
    z=np.load(S+m+'.npz');D=pd.DatetimeIndex(z['D']);g=lambda k:pd.DataFrame(z[k],index=D);C=g('C');M=g('M').where(C.notna());P=g('P');V=g('V');Q=C.ffill().resample('ME').last();QM=M.resample('ME').last();N=(M/P).resample('ME').last();DY=g('DY').resample('ME').last();VL=V.resample('ME').last();R=Q.pct_change(fill_method=None);sd=R.rolling(36).std();mo=Q.shift(1)/Q.shift(12)-1;pay=DY/100-(N/N.rolling(24).mean()-1);e=[]
    ds=[d for d in Q.index if d.month%3==0 and d>=pd.Timestamp('2004-06-30' if m=='KR' else '2012-03-31')]
    for a,b in zip(ds,ds[1:]+[Q.index[-1]]):
        u=QM.loc[a][VL.loc[a]>0].dropna().nlargest(1000).index;s=sd.loc[a,u].dropna();s=s.nsmallest(500 if len(s)>=1000 else len(s)//2).index;k=pd.DataFrame({'p':pay.loc[a,s],'m':mo.loc[a,s]}).dropna().rank(ascending=False).sum(axis=1).nsmallest(100).index;e.append((Q.loc[b,k]/Q.loc[a,k]-1).mean())
    y=(Q.index[-1]-ds[0]).days/365.25;print(m,'검산 100종목 연',round((np.prod(1+np.array(e))**(1/y)-1)*100,1),'분기',len(e))
b=pd.read_parquet(S+'eq_BAA.parquet')['baa|0.0'];x=b['2012-06-30':'2022-06-30'];print('BAA 2012-06~2022-06 비용 없음 연',round(((x.iloc[-1]/x.iloc[0])**.1-1)*100,1),'(CXO 최근 10년 7.8)')
