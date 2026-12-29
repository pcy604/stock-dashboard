# 신호를 주간 표로 만든다: 그 주 월요일 전날까지 아는 값. MT_CACHE=시세 python signals.py KR|US 곡선B.npz P자료 X자료 출력
import sys,os;m,cb,pz,xz,out=sys.argv[1:6];sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))+'/../macro_turning')
import numpy as np,pandas as pd,rules as R,data as D
a='KOSPI' if m=='KR' else 'SPXL';c,r,o=R.load(a);sp=R.specs(a,c,o,m=='US');wk=pd.DatetimeIndex(np.load(cb)['dt'].astype('datetime64[ns]'))
for n in(5,10,20):sp[f'ma{n}w']=({n:(lambda n=n:R.ma(c,n*5))},{q:(lambda q=q:R.ma(c,q)) for q in(int(n*4),int(n*6))})
z=np.load(pz);x=np.load(xz);LC=pd.DataFrame(np.where(z['LC']>0,z['LC'],np.nan)).ffill();U=x['U'];t0=int(z['t0'])
def br(w,lim):
    k=(LC>LC.rolling(w,min_periods=w).mean()).to_numpy()[t0:t0+len(wk)];ok=U[:len(wk)]&LC.rolling(w,min_periods=w).mean().notna().to_numpy()[t0:t0+len(wk)]
    return pd.Series(((k&ok).sum(1)/np.maximum(ok.sum(1),1)<lim).astype(float),pd.DatetimeIndex(z['D'])[t0:t0+len(wk)]+pd.Timedelta(days=4))
sp['breadth']=({'40w/40%':lambda:br(40,.4)},{'40w/30%':lambda:br(40,.3),'40w/50%':lambda:br(40,.5),'20w/40%':lambda:br(20,.4)})
Z={}
for k,(b,nb) in sp.items():
    for t,g in(('',b),('~',nb)):
        for p,f in g.items():
            s=f().dropna();
            if len(s):Z[f'{k}|{t}{p}']=D.on(wk-pd.Timedelta(days=1),s).to_numpy(float)
Z=pd.DataFrame(Z,index=wk);IX={'ma200','faber','cross','cross_kr','tsmom','voltarget','distday','vprofile','donch','ndx_lead','ma5w','ma10w','ma20w','breadth'}
B_=[q for q in Z if '|~' not in q and Z[q].notna().mean()>.5];p=lambda f:[q for q in B_ if f(q.split('|')[0])]
Z['묶음_지수|평균']=Z[p(lambda k:k in IX)].mean(axis=1);Z['묶음_매크로|평균']=Z[p(lambda k:k not in IX)].mean(axis=1);Z['묶음_전체|평균']=Z[B_].mean(axis=1);Z.to_parquet(out)
print(m,Z.shape,'기준 신호',len(B_)+3);print((Z[[q for q in Z if '|~' not in q]].agg(['mean','last' if False else 'count']).T.assign(now=Z.iloc[-1],start=[str(Z[q].first_valid_index())[:7] for q in Z if '|~' not in q])).round(2).to_string())
