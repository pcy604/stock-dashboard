# 2부: 부품 나누기 · 종목 수 · 시장 신호 · 섞기. python ours.py KR|US 자료폴더 결과폴더 (섞기는 KR 에서)
import sys,os;sys.argv=['x',sys.argv[1],sys.argv[2],sys.argv[3]]
src=open(os.path.join(os.path.dirname(__file__),'run.py'),encoding='utf-8').read();exec(src[:src.index('    # ── 컨서버티브')])
me=np.flatnonzero(np.r_[D.month[:-1]!=D.month[1:],False]);mc=CF[me].copy();mr=mc[1:]/mc[:-1]-1;sh=M/P;sa=pd.DataFrame(sh[me]).rolling(24,min_periods=24).mean().to_numpy();npy=DY[me]/100-(sh[me]/sa-1);cost=costs[0];rk=lambda x:pd.Series(x).rank(ascending=False).to_numpy()
def picks(vol=1,pay=1,mom=1,n=100,cap=0):
    q={}
    for a,t in enumerate(me):
        if t<t0 or D[t].month%3:continue
        ok=np.flatnonzero(np.isfinite(M[t])&V[t]&(M[t]>cap));u=ok[np.argsort(-M[t,ok])[:1000]];x=mr[a-36:a][:,u];v=np.where(np.isfinite(x).all(0),x.std(0,ddof=1),np.nan);u=u[np.isfinite(v)];v=v[np.isfinite(v)]
        if vol:lo=np.argsort(v)[:500 if len(u)>=1000 else len(u)//2];u,v=u[lo],v[lo]
        s=np.zeros(len(u))
        if pay:s=s+rk(npy[a,u])
        if mom:s=s+rk(mc[a-1,u]/mc[a-12,u]-1)
        if not pay and not mom:s=v
        g=np.isfinite(s);w=u[g][np.argsort(s[g],kind='stable')][:n];q[t]={int(j):1/n for j in w}
    return q
def timed(q):
    ma=pd.Series(IP).rolling(200).mean().to_numpy();we=[t for t in range(t0,len(D)-1) if D[t+1].isocalendar()[1]!=D[t].isocalendar()[1]];o={};on=None;cur=None
    for t in sorted(set(q)|set(we)):
        if t in q:cur=q[t]
        up=IP[t]>ma[t] if t in we or on is None else on
        if up!=on or (t in q and up):o[t]=cur if up else {}
        on=up
    return o
R={}
def go(k,q):e,tn=weights(D,O,C,V,cost,q,t0);R[k]=e;TURN[k]=round(tn*100)
for nm,a in(('변동성만',(1,0,0)),('주주환원만',(0,1,0)),('모멘텀만',(0,0,1)),('변동성+주주환원',(1,1,0)),('변동성+모멘텀',(1,0,1)),('셋 다',(1,1,1))):go('100종목 '+nm,picks(*a))
for n in(50,30,20,10):go(f'{n}종목 셋 다',picks(n=n))
for n in(100,20):go(f'{n}종목 + 200일선',timed(picks(n=n)))
if m=='KR':
    for n in(100,20):go(f'{n}종목 시총 1,000억 이상',picks(n=n,cap=1e11))
R['지수']=IX/IX[t0];E_=pd.DataFrame(R,index=D).iloc[t0:];E_.to_parquet(f'{out}/ours_{m}.parquet')
f=lambda e,a=None:tuple(stat(e,e.index,a).values());tb=pd.DataFrame({k:[*f(E_[k]),*f(E_[k],'2006-01-01' if m=='KR' else None)[:2],*f(E_[k],'2018-09-01')[:2],*f(E_[k],'2021-12-11')[:2],TURN.get(k)] for k in E_},index=['연','MDD','샤프','06~연','06~MDD','18.9~연','MDD ','5년 연','5년 MDD','회전%']).T;print(m,tb.to_string());tb.to_csv(f'{out}/ours_{m}.csv')
if m=='KR':
    b=pd.read_parquet(f'{out}/eq_BAA.parquet');X=pd.DataFrame({'한국20':E_['20종목 셋 다'],'코스피':E_['지수'],'BAA':b['baa_원화|0.0015'],'SPY':b['index_원화'],'한국20선':E_['20종목 + 200일선']}).sort_index().ffill().dropna();r=X.pct_change().fillna(0)
    def mix(w):
        v=1.;h=np.array(list(w.values()));h=h/h.sum();tgt=h.copy();o=[];qq=X.index.quarter
        for i,x in enumerate(r[list(w)].to_numpy()):
            h=h*(1+x);v=h.sum()
            if i+1<len(qq) and qq[i+1]!=qq[i]:h2=v*tgt;h=h2*(1-abs(h2-h).sum()*.0025/v)
            o.append(h.sum())
        return pd.Series(o,index=X.index)
    MX={k:mix(w) for k,w in {'한국20 단독':{'한국20':1},'한국20+SPY':{'한국20':1,'SPY':1},'한국20+BAA':{'한국20':1,'BAA':1},'한국20+SPY+BAA':{'한국20':1,'SPY':1,'BAA':1},'코스피':{'코스피':1},'SPY 원화':{'SPY':1},'코스피+SPY':{'코스피':1,'SPY':1},'BAA 원화':{'BAA':1}}.items()}
    print(X.index[[0,-1]].date);print(pd.DataFrame({k:[*f(e),*f(e,'2018-09-01')[:2],*f(e,'2021-12-11')[:2]] for k,e in MX.items()},index=['연','MDD','샤프','18.9~연','MDD ','5년 연','5년 MDD']).T.to_string());print('월수익률 상관',r.add(1).groupby([X.index.year,X.index.month]).prod().corr().round(2).to_string());pd.DataFrame(MX).to_parquet(f'{out}/mix.parquet')
