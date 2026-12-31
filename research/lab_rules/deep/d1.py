# 미국 종합1: 금융여건지수 1·2주 늦게 / 수정 폭만큼 흔들림
exec(open('core.py').read());import pandas as pd
F=pd.read_parquet('/home/user/sd-main/data/research/macro_long_fred.parquet');F['date']=pd.to_datetime(F.date);x=F[F.sid=='NFCI'].set_index('date').v.astype(float).sort_index()
Dd=pd.DatetimeIndex(z['D']);wk=pd.date_range(Dd[0]-pd.Timedelta(days=840),Dd[-1],freq='7D');IDX=wk.get_indexer(Dd);fri=wk+pd.Timedelta(days=4);row=SN.index('금융여건지수 5주 평균 위')
def sg(x,lag=5):
    s=pd.Series(x.values,x.index+pd.Timedelta(days=lag)).reindex(fri,method='ffill');return (s>s.rolling(5).mean()).to_numpy()[IDX]
print('재현',(sg(x)==z['st'][row].astype(bool)).mean())
def go(s):z2=dict(z);z2['st']=z['st'].copy();z2['st'][row]=s;return run([(i,w) for _,i,w in KN],D=Z.pack(z2))[0]
print('원래',f1(go(sg(x))),'+1주',f1(go(sg(x,12))),'+2주',f1(go(sg(x,19))));rg=np.random.default_rng(1)
for sd in(.003,.01):q=np.array([go(sg(x+rg.normal(0,sd,len(x)))) for _ in range(15)]);print('±',sd,'중앙',np.median(q[:,0]).round(1),np.median(q[:,1]).round(0),'나쁜쪽',np.quantile(q[:,0],.1).round(1),np.quantile(q[:,1],.1).round(0))
