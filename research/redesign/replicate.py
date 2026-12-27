# 규칙이 공개된 ETF를 우리 주가표로 따라 해 실제 ETF와 비교. python replicate.py KR|US 주가표 ETF폴더
import sys;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
m,panel,etf=sys.argv[1:4];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w));P=UQ._lab(m)
C,V,M,O=(P.base(k) for k in('close','volume','marcap','open'));D=C.index;S=C.columns;lc=C.ffill();r=lc.pct_change(fill_method=None);lr=np.log1p(r)
liq=C.notna()&(V>0)
if m=='KR':
    k=pd.read_parquet(panel,columns=['sym','date','market']);k=k[k.market=='KOSPI'].assign(v=True).pivot_table(index='date',columns='sym',values='v',aggfunc='first').reindex(index=D,columns=S).notna()
    liq&=k&np.array([s.endswith('0') for s in S])
MC=M.where(liq);N={'KR':200,'US':500}[m];rk=MC.rank(axis=1,ascending=False);U=rk<=N;vol=lr.rolling(52,min_periods=40).std();vol=vol.where(U)
def sim(W,h,cost=0.,off=0):
    W=W.fillna(0).to_numpy();R=r.fillna(0).to_numpy();w=None;out=np.zeros(len(D))
    for i in range(1,len(D)):
        if w is not None:
            g=w*(1+R[i]);out[i]=g.sum()-1;w=g/g.sum()
        if i%h==off and W[i].sum()>0:
            t=W[i]/W[i].sum();out[i]-=0 if w is None else cost*np.abs(t-w).sum();w=t
    return pd.Series(out,D)
z=lambda x:(x.sub(x.mean(axis=1),axis=0)).div(x.std(axis=1),axis=0).clip(-3,3)
b=lambda k:P.get(k).reindex(index=D,columns=S).where(lambda x:x>0)
top=lambda s,n:s.rank(axis=1,ascending=False)<=n
mom=lambda:z(((lc.shift(4)/lc.shift(26)-1)/lr.rolling(156,min_periods=52).std()).where(U))+z(((lc.shift(4)/lc.shift(52)-1)/lr.rolling(156,min_periods=52).std()).where(U))
score=lambda s:(1+s).where(s>=0,1/(1-s))
val=lambda:(z((1/b('pbr')).where(U)).fillna(0)+z((1/b('psr')).where(U)).fillna(0)+z((1/b('per')).where(U)).fillna(0)).where(U)
one=lambda x:x.astype(float)
if m=='KR':
    J=[('069500','코스피 상위 200 시총비례',MC.where(U),13),('252650','상위 200 같은금액',one(U),13),('252000','상위 200 같은금액',one(U),13),('226980','101~200위 시총비례',MC.where(U&(rk>100)),26),
     ('174350','변동성 낮은 40개, 1/변동성',(1/vol).where(top(-vol,40)),26),('223190','가치 상위 + 변동성 낮은',(1/vol).where(top(val().rank(axis=1,pct=True)+(-vol).rank(axis=1,pct=True),50)),26),
     ('147970','모멘텀 상위 50, 시총×점수',(MC*score(mom())).where(top(mom(),50)),13),('244620','모멘텀 상위 50',(MC*score(mom())).where(top(mom(),50)),13),('275280','모멘텀 상위 30',(MC*score(mom())).where(top(mom(),30)),26),
     ('244670','가치 상위 50, 시총×점수',(MC*score(val())).where(top(val(),50)),26),('275290','가치 상위 30, 시총×점수',(MC*score(val())).where(top(val(),30)),26)]
else:
    U6=rk<=600;bm=r.where(U);mk=(r*MC.where(U).shift(1)).sum(axis=1)/MC.where(U).shift(1).sum(axis=1);beta=r.rolling(52,min_periods=40).cov(mk).div(mk.rolling(52).var(),axis=0).where(U)
    J=[('SPY','상위 500 시총비례',MC.where(U),13),('RSP','상위 500 같은금액',one(U),13),('EQAL','상위 1000 같은금액',one(rk<=1000),13),('MDY','501~900위 시총비례',MC.where((rk>500)&(rk<=900)),13),('IWM','1001~3000위 시총비례',MC.where((rk>1000)&(rk<=3000)),52),
     ('SPLV','변동성 낮은 100개, 1/변동성',(1/vol).where(top(-vol,100)),13),('SPHB','베타 높은 100개, 베타비례',beta.where(top(beta,100)),13),('MTUM','모멘텀 상위 125, 시총×점수',(MC*score(mom())).where(top(mom(),125)),26),('RPV','가치 상위 100, 점수비례',score(val()).where(top(val(),100)),52),('VLUE','가치 상위 150, 시총×점수',(MC*score(val())).where(top(val(),150)),26)]
print(m,panel.split('/')[-1]);print(f"{'ETF':7}{'기간':>10} 실제  따라함  차이 | 주간 상관 | 낙폭 실제/따라함 | 해마다 차이")
for c,n,W,h in J:
    e=pd.read_parquet(f'{etf}/{m}_{c}.parquet').c;e=e.groupby(e.index.to_period('W-SUN').start_time).last();x=pd.concat([e.pct_change(),sim(W,h)],axis=1,keys=['e','s']).dropna();x=x[(x.index>e.index[1])&(x.index<='2026-12-07')&(x.index>=pd.Timestamp({'KR':'2005','US':'2010'}[m]))]
    if m=='KR':x=x[x.index>='2014-10-20']
    q=(1+x).cumprod();cg=(q.iloc[-1]**(52/len(x))-1)*100;dd=((q/q.cummax()).min()-1)*100;yr=((1+x).groupby(x.index.year).prod()-1)*100;dy=(yr.s-yr.e).round(1)
    print(f"{c:7}{str(x.index[0])[:7]:>8}~ {cg.e:5.1f} {cg.s:6.1f} {cg.s-cg.e:+5.1f} | {x.corr().iloc[0,1]:.3f} | {dd.e:4.0f}/{dd.s:4.0f} | {n} | {' '.join(f'{a%100:02d}:{v:+.0f}' for a,v in dy.items())}",flush=True)
if m=='KR':
    d=P.base('marcap').index[-1];p=P.get('pbr').loc[d]
    for a,b_ in(('005930','005935'),('005380','005385'),('051910','051915'),('066570','066575')):print(a,'PBR',p.get(a),'우선주',b_,p.get(b_))
