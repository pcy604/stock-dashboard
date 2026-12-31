# 고친 근원물가 신호: 늦은 발표·값 흔들림, 그리고 지금 신호가 언제 바뀌는지
src=open('a4.py').read().split("print(pd.DataFrame")[0];exec(src)
def sign(yy=yn,k=12,lag=45):
    y=yy.dropna();r=yy.rolling(k,min_periods=k-1).mean().reindex(y.index);s=(y>r).astype(float);s.index=s.index+pd.Timedelta(days=lag);return s.reindex(fri,method='ffill').fillna(0).astype(bool).to_numpy()
b_=sign();assert (b_==old).all(),(b_!=old).sum()            # core 가 이미 고친 신호를 읽는다
print('켜진 비율',b_.mean().round(2),'바뀐 횟수',int((np.diff(b_.astype(int))!=0).sum()));LL=[(n,i,w) for n,i,w in K if any(t==('S',row,3) for t in i)];Q=[q[1:] for q in LL]
T={'원래':go(Q,b_),'+4주':go(Q,sign(lag=73))};rg=np.random.default_rng(3)
for sd in(.05,.1):T[f'±{sd}']=np.median([go(Q,sign(yn+pd.Series(rg.normal(0,sd,len(yn)),yn.index)))for _ in range(15)],0)
T['소수1자리']=go(Q,sign(yn.round(1)))
for i,q in enumerate(LL):print(q[0],' '.join(f'{k} {f1(v[i])}' for k,v in T.items()))
print('다음 발표(12월치, 1월 중순) 전까지 신호: 11월 전년비',yn.iloc[-1].round(2),'평균',yn.rolling(12,min_periods=11).mean().iloc[-1].round(2))
