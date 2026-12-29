import numpy as np,pandas as pd,sys,warnings;warnings.filterwarnings('ignore')
S='/tmp/claude-0/s/669558434916/scratchpad/';m,u=sys.argv[1:3];z=np.load(S+f'rw/P_{m}.npz');U=np.load(S+f'rr/X_{m}_{u}.npz')['U'];LC=z['LC'];O=z['O'];t0=int(z['t0']);n=len(U);MC=np.nan_to_num(np.load(S+f'rr/MC_{m}.npy').astype(float));ix=z['ix']
C=pd.DataFrame(np.where(LC>0,LC,np.nan));F=C.ffill().to_numpy();OF=np.where(O>0,O,F);H=52
rw=pd.DataFrame(F).pct_change(fill_method=None);vol=rw.rolling(26,min_periods=20).std().to_numpy();mom=F/np.r_[np.full((26,F.shape[1]),np.nan),F[:-26]]-1
hi=pd.DataFrame(F).rolling(52,min_periods=52).max().to_numpy();A=[];B=[];W=[];P=[]
for q in range(0,n-H-1,4):
    t=t0+q;k=np.flatnonzero(U[q]&(O[t+1]>0)&np.isfinite(mom[t])&np.isfinite(vol[t])&(vol[t]>0));
    if len(k)<100:continue
    path=np.vstack([OF[t+1,k],F[t+1:t+1+H,k]])/OF[t+1,k];path[-1]=OF[t+1+H,k]/OF[t+1,k]
    r=path[-1]-1;bi=ix[t+H]/ix[t]-1;top=r>=np.quantile(r,.9);g=np.sort(r)[::-1];c=int(len(k)*.1)
    dd=(path/np.maximum.accumulate(path,0)-1).min(0);big=r>=1
    dec=(pd.Series(mom[t,k]).rank(pct=True).to_numpy()*10).clip(0,9.999).astype(int);nh=np.isfinite(C.to_numpy()[t,k])&(F[t,k]>=hi[t,k])
    A.append((( r>bi).mean(),r.mean(),np.median(r),np.mean(g[c:]),bi,big.mean()))
    if big.any():B.append([big.sum()]+[(dd[big]<=-x).sum() for x in(.2,.3,.4,.5)])
    for d in range(10):P.append((d,top[dec==d].mean(),r[dec==d].mean(),np.median(r[dec==d])))
    for nm,s in(('전 종목',np.ones(len(k),bool)),('26주 수익률 상위 10%',dec==9),('52주 신고가',nh)):
        if s.sum()<10:continue
        p=path[:,s];rr=p[1:]/p[:-1]-1;R=lambda w:float((w*p[-1]).sum()/w.sum()-1);one=np.ones(s.sum());v=1/vol[t,k][s];mc=MC[t,k][s]
        def trail(x):                                  # 고점 대비 x 떨어지면 다음 주부터 현금
            h=(p/np.maximum.accumulate(p,0)-1<=-x);h[-1]=True;i=h.argmax(0);return p[i,np.arange(p.shape[1])].mean()-1
        W.append((nm,R(one),float(np.prod(1+rr.mean(1))-1),R(v),R(mc) if mc.sum()>0 else np.nan,trail(.2),trail(.3),trail(.4),bi))
a=np.array(A);print('##',m,'매수 시점',len(a));print('1년 뒤 지수 이긴 종목 %.0f%% | 평균 %.1f 중앙값 %.1f | 상위 10%% 종목 빼면 평균 %.1f | 지수 %.1f | 1년 2배 이상 %.1f%%'%tuple(a.mean(0)*100))
b=np.array(B).sum(0);print('1년에 2배 된 종목이 도중 고점 대비 떨어진 적: -20%% %.0f%%, -30%% %.0f%%, -40%% %.0f%%, -50%% %.0f%%'%tuple(b[1:]/b[0]*100))
print((pd.DataFrame(P,columns=['26주수익률10분위','상위10%될확률','평균','중앙값']).groupby('26주수익률10분위').mean()*100).round(1).T.to_string())
print((pd.DataFrame(W,columns=['무엇','같은금액 사서 그대로','매주 다시 같은금액','변동성 역비례','시총비중','-20% 손절','-30%','-40%','지수']).groupby('무엇',sort=False).mean()*100).round(1).to_string())
