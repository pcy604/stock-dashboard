# 섞기 효과의 출처(결과를 본 뒤 덧붙인 확인): 한국 20종목을 코스피로, BAA 를 미국채(IEF)로 바꿔 본다. python mixcheck.py 자료폴더
import sys,numpy as np,pandas as pd
S=sys.argv[1];k=pd.read_parquet(S+'/ours_KR.parquet');b=pd.read_parquet(S+'/eq_BAA.parquet');d=pd.read_parquet(S+'/etf.parquet');fx=d[('KRW=X','c')].ffill()
X=pd.DataFrame({'한국20':k['20종목 셋 다'],'한국100':k['100종목 셋 다'],'한국10':k['10종목 셋 다'],'코스피':k['지수'],'BAA':b['baa_원화|0.0015'],'SPY':b['index_원화'],'IEF':(d[('IEF','c')]*fx).reindex(b.index)}).sort_index().ffill().dropna();r=X.pct_change().fillna(0);q=X.index.quarter
def mix(*w):
    n=len(w);h=np.ones(n)/n;o=[]
    for i,x in enumerate(r[list(w)].to_numpy()):
        h=h*(1+x);v=h.sum()
        if i+1<len(q) and q[i+1]!=q[i]:h=v/n*np.ones(n)*(1-abs(v/n-h).sum()*.0025/v)
        o.append(h.sum())
    return pd.Series(o,index=X.index)
def s(e,a=None):e=e[a:];y=(e.index[-1]-e.index[0]).days/365.25;return round(((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100,1),round((e/e.cummax()-1).min()*100,1)
T={}
for w in(('한국20','SPY','BAA'),('한국100','SPY','BAA'),('한국10','SPY','BAA'),('코스피','SPY','BAA'),('한국20','SPY','IEF'),('코스피','SPY','IEF'),('SPY','BAA'),('코스피','SPY')):
    e=mix(*w);y=e.groupby(e.index.year).last();y=(y/y.shift(1).fillna(1)-1)*100;T['+'.join(w)]=[*s(e),*s(e,'2010-01-01'),*s(e,'2018-09-01'),*s(e,'2021-12-11'),round(y.min()),*y[[2022,2025,2026]].round(0)]
print(pd.DataFrame(T,index=['연','MDD','10~연','MDD','18.9~','MDD','5년','MDD','최악의 해','22','25','26']).T.to_string())
