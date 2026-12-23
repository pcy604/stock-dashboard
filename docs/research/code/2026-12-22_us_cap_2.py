import pandas as pd,numpy as np
SC='/tmp/claude-0/s/237278885218/scratchpad/'
d=pd.read_pickle(SC+'cap.pkl')
R=np.array([1.5,2,2.5,3,4,5,6,7,8,10,12,15,20,25,30,35,40,50,60,75,80,100]);R=np.r_[R,1e3,1e4,1e5,1e6,1e9]
q=d.q.astype(float); big=(q>1.8)|(q<1/1.8)
qq=np.where(q>1,q,1/q); near=(np.abs(qq[:,None]/R-1).min(1)<.02)|(qq>150)
to=(d.close.astype(float)*d.volume/(d.close.astype(float)*d.sec)).groupby(d.sym).transform(lambda x:x.rolling(26,min_periods=1).median())
sane=to.between(.001,1.0)
d['C']=big&~near&sane&~d.A&d.marcap.notna()
d['newcap']=d.close.astype(float)*d.sec
u=d[d.C]
print('증자 등으로 과거가 부푼 것으로 보이는 행',int((u.q>1).sum()),u[u.q>1].sym.nunique(),'종 · 반대로 줄어든',int((u.q<1).sum()),u[u.q<1].sym.nunique())
print('3억달러 문턱을 잘못 넘은 행',int(((u.marcap>=3e8)&(u.newcap<3e8)).sum()),'잘못 못 넘은',int(((u.marcap<3e8)&(u.newcap>=3e8)).sum()),'/ 전체',int((d.marcap>=3e8).sum()))
for s in ('PCG','TDOC','AMC','BYND','KDP','LAB','ONC','CZR','GOOGL','NVDA','AAPL'):
    g=d[d.sym==s];i=g[g.q>1.8]; 
    if len(i): x=i.iloc[len(i)//2];print(s,x.date.date(),'우리 %.1fB'%(x.marcap/1e9),'SEC %.1fB'%(x.newcap/1e9),'q %.2f'%x.q,'교정' if x.C else ('가림' if x.A else '유지'))
d.to_pickle(SC+'cap2.pkl')
