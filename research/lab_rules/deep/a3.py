exec(open('/tmp/claude-0/s/669558434916/scratchpad/gr/dp/core.py').read())
# 신호 점검: 발표가 4·8주 더 늦음 / 물가·통화량 값에 수정 폭만큼 흔들림. 신호 = 그 달 전년비 > k개월 평균
import pandas as pd
F=pd.read_parquet('/home/user/sd-main/data/research/macro_long_fred.parquet');F['date']=pd.to_datetime(F.date);fr=lambda s:F[F.sid==s].set_index('date').v.astype(float).sort_index().dropna()
Dd=pd.DatetimeIndex(z['D']);fri=Dd+pd.Timedelta(days=4)
def sig(x,k,lag,noise=None):
    y=(x/x.shift(12)-1)*100
    if noise is not None:y=y+noise
    y=y.dropna();s=(y>y.rolling(k,min_periods=k).mean()).astype(float);s.index=s.index+pd.Timedelta(days=lag);return s.reindex(fri,method='ffill').fillna(0).astype(bool).to_numpy()
CF=dict(KR=('CPILFESL','미국 근원물가 12개월 평균',12,45),US=('M2SL','미국 통화량 3개월 평균',3,58))[m];x=fr(CF[0]);row=SN.index(CF[1]+' 위')
y=(x/x.shift(12)-1)*100;print(CF[0],'마지막',str(x.index[-1])[:7],'신호 재현 일치',(sig(x,CF[2],CF[3])==z['st'][row].astype(bool)).mean(),'전년비 최근',y.tail(6).round(2).tolist(),'평균과 거리 중앙',round(float((y-y.rolling(CF[2]).mean()).abs().median()),2),'신호 바뀐 횟수',int((np.diff(z['st'][row].astype(int))!=0).sum()),'빠진 달',int(len(pd.date_range(x.index[0],x.index[-1],freq='MS'))-len(x)))
L=[(i,w) for n,i,w in K if any(t[0]=='S' and (t[1]%nS)==row for t in i)];NMS=[n for n,i,w in K if any(t[0]=='S' and (t[1]%nS)==row for t in i)]
def go(s):
    z2=dict(z);z2['st']=z['st'].copy();z2['st'][row]=s;return run(L,D=Z.pack(z2))
b=go(z['st'][row].astype(bool));T={}
for d in(28,56):T[f'+{d//7}주']=go(sig(x,CF[2],CF[3]+d))
for d in(-20,):T['발표 바로']=go(sig(x,CF[2],CF[3]+d))
rg=np.random.default_rng(3)
for sd in((.05,.1,.2) if m=='KR' else (.1,.3,.6)):
    q=np.array([go(sig(x,CF[2],CF[3],pd.Series(rg.normal(0,sd,len(x)),x.index))) for _ in range(15)]);T[f'흔들림±{sd}%p']=q
for i,n in enumerate(NMS):
    print(n,'원래',f1(b[i]),'지수',f'{b[i][15]:.1f}/{b[i][16]:.0f}',' '.join(f'{k} {f1(v[i])}' if v.ndim==2 else f'{k} 중앙 {np.median(v[:,i,0]):.1f}/{np.median(v[:,i,1]):.0f} 나쁜쪽 {np.quantile(v[:,i,0],.1):.1f}/{np.quantile(v[:,i,1],.1):.0f}' for k,v in T.items()))
