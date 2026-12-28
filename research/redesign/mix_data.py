# 통합 무작위 시험 자료: 신호·주간 매도 신호·일봉 이평 돌파. main 체크아웃에서 python mix_data.py KR|US 주가표 P자료 일봉폴더 결과폴더
import sys,os;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
m,panel,pz,dd,out=sys.argv[1:6];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w));P=UQ._lab(m);END='2026-12-07'
z=np.load(pz);D=pd.DatetimeIndex(z['D']);sym=z['sym'];T,N=len(D),len(sym);G=lambda k:P.get(k).loc[:END].to_numpy('float32')
assert (P.base('close').columns.astype(str).to_numpy(str)==sym).all() and T==len(P.base('close').loc[:END])
C,V,M=(P.base(k).loc[:END].to_numpy(float) for k in('close','volume','marcap'));tv=pd.DataFrame(np.nan_to_num(C*V)).rolling(4,min_periods=1).mean().to_numpy();ok=np.isfinite(C)&(C>0)&(V>0)&(M>0)
U=ok&(tv>=1e8)&np.array([s.endswith('0') for s in sym]) if m=='KR' else ok&(M>=3e9)
SG=np.zeros((8,T,N),bool)
for i,(n,k,op,v) in enumerate(E.DIGITAL):
    x=G(k);SG[i]={'==':x==v,'>':x>v,'>=':x>=v}[op]
wm=np.stack([G(f'ma_gap:{w}')<0 for w in(5,10,20,40)]) # 5·10·20·40주선 아래
WK=dict(rs=G('rs'),rsi=G('rsi:14'),macd=G('macd_hist')<0,hi=G('dist_hi:52'),wm=wm);br=G('ma_gap:20');br=np.where(U&np.isfinite(br),br,np.nan);br=np.nanmean(np.where(np.isfinite(br),br>0,np.nan),1)*100
# 일봉: 그 주에 n일선을 위에서 아래로 뚫은 첫날의 다음 날 시가 ÷ 그 주 첫 시가. 마지막 날이면 -1(다음 주 시가에 판다)
NM=(5,10,20,60);X=np.full((4,T,N),np.nan,'float32');ix={s:i for i,s in enumerate(sym)};cnt=0
def put(j,dt,op,cl):
    global cnt
    if len(dt)<8:return
    w=D.searchsorted(dt,side='right')-1;good=(w>=0)&(dt<D[-1]+pd.Timedelta(days=7));w,op,cl=w[good],op[good],cl[good]
    if len(w)<8:return
    first=np.r_[True,w[1:]!=w[:-1]];last=np.r_[w[1:]!=w[:-1],True];fo=np.maximum.accumulate(np.where(first,np.arange(len(w)),0));c=pd.Series(cl);cnt+=1
    for a,n in enumerate(NM):
        ma=c.rolling(n).mean().to_numpy();bk=np.r_[False,(cl[1:]<ma[1:])&(cl[:-1]>=ma[:-1])]&np.isfinite(ma)
        for d in np.flatnonzero(bk)[::-1]:X[a,w[d],j]=-1. if last[d] else op[d+1]/op[fo[d]]  # 뒤에서부터 덮어 첫날이 남는다
if m=='KR':
    d=pd.concat([pd.read_parquet(f'{dd}/px-{y}.parquet',columns=['Code','Open','Close','Volume','ChangesRatio','Date']) for y in range(2003,2027)]);d=d[d.Code.isin(ix)&(d.Volume>0)&(d.Open>0)&(d.Close>0)];d['Date']=pd.to_datetime(d.Date);d=d.sort_values(['Code','Date'])
    for s,g in d.groupby('Code',sort=False):
        a=np.cumprod(1+np.clip(g.ChangesRatio.to_numpy(float),-99,None)/100);put(ix[s],pd.DatetimeIndex(g.Date),a*g.Open.to_numpy(float)/g.Close.to_numpy(float),a)
else:
    for s,j in ix.items():
        p=f'{dd}/{s}.npz'
        if os.path.exists(p):
            q=np.load(p);dt=pd.DatetimeIndex(pd.to_datetime(q['t'],unit='s')-pd.Timedelta(hours=5)).normalize();k=np.isfinite(q['open'])&np.isfinite(q['close'])&(q['open']>0)&(q['close']>0);f=q['adj'][k]/q['close'][k];put(j,dt[k],q['open'][k]*f,q['adj'][k])
np.savez(f'{out}/W_{m}.npz',U=U,M=M.astype('float32'),SG=SG,X=X,br=br.astype('float32'),**WK);u=U[int(z['t0']):]
print(m,'일봉 종목',cnt,'/',N,'주 평균 대상',int(u.sum(1).mean()),'이탈 주 비율',[round(float((np.isfinite(X[a])&U).sum()/U.sum()),3) for a in range(4)],'범위 밖',[int(((X[a]>1.5)|((X[a]>=0)&(X[a]<.5))).sum()) for a in range(4)],flush=True)
