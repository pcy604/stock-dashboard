# 지도 필터 예시: 코스피 PBR 구간별 매수, 52주 고점 돌파 종목의 PER 구간별 매수(2026-12-29). main 체크아웃에서 S=자료폴더 python map_filter.py KR|US 주가표 범위
import sys,os;sys.path[:0]=['research','.'];S=os.environ['S']
import numpy as np,pandas as pd,exhaustive_search as E
m,panel,ui=sys.argv[1:4];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w));P=UQ._lab(m)
z=np.load(f'{S}/rw/P_{m}.npz');O,LC,t0,ix=z['O'],z['LC'],int(z['t0']),z['ix'];D=pd.DatetimeIndex(z['D']);W=LC.shape[0]-t0-1;U=np.load(f'{S}/rr/X_{m}_{ui}.npz')['U'][:W]
G=lambda k:P.get(k).loc[:'2026-12-07'].to_numpy(float)[t0:t0+W];M=P.base('marcap').loc[:'2026-12-07'].to_numpy(float)[t0:t0+W];pb,pe,hi=G('pbr'),G('per'),G('dist_hi:52')
print(m,'hi 분포',np.nanpercentile(hi[U],[0,50,90,95,99,100]).round(3),'per<=0',np.nanmean(pe[U]<=0).round(3))
LF=pd.DataFrame(np.where(LC>0,LC,np.nan)).ffill().to_numpy();PX=np.where(O>0,O,LF);H=(4,13,26,52)
def run(mask,wk=None,need=10):
    out=[]
    for h in H:
        n=W-h;a=PX[t0+1:t0+1+n];e=PX[t0+1+h:t0+1+h+n];ok=mask[:n]&(O[t0+1:t0+1+n]>0)&np.isfinite(e);k=ok.sum(1);r=(np.where(ok,e/np.where(a>0,a,1)-1,0)).sum(1)/np.maximum(k,1);v=k>=1
        if wk is not None:v&=wk[:n]
        b=ix[t0+h:t0+h+n]/ix[t0:t0+n]-1;out.append((h,int(v.sum()),round(k[v].mean(),1),*(round(x*100,1) for x in(r[v].mean(),np.median(r[v]),b[v].mean(),np.median(b[v]),(r[v]>b[v]).mean()))))
    return out
def show(t,mask,wk=None):
    print(t);[print('   %2d주 매수주 %4d 종목 %6.1f | 평균 %5.1f 중앙 %5.1f | 지수 %5.1f %5.1f | 지수 이긴 비율 %.0f%%'%x) for x in run(mask,wk)]
sym=z['sym'];B=np.load(f'{S}/rr/X_{m}_{ui}.npz')['B'][0][:W];lab=[str(v) for v in __import__('ui_exhaustive')._band_labels('per',plan={'KR':'p3','US':'p4'}[m]).values()]
C_,H_=(P.base(k).loc[:'2026-12-07'] for k in('close','high'));bo=(C_>H_.shift(1).rolling(52,min_periods=52).max()).to_numpy()[t0:t0+W];print('고가<종가 비율',float((H_<C_*.999).to_numpy()[np.isfinite(C_.to_numpy())].mean()))
if m=='KR':
    kp=np.zeros((W,len(sym)),bool);ds=D[t0:t0+W];ix_={c:i for i,c in enumerate(sym)}
    for y in range(2004,2027):
        d=pd.read_parquet(f'{S}/p6/main/data/kr_bulk/px/px-{y}.parquet',columns=['Code','MarketId','Date']);d=d[(d.MarketId=='STK')&d.Code.isin(ix_)&d.Code.str.endswith('0')];w=ds.searchsorted(pd.to_datetime(d.Date).to_numpy(),side='right')-1;c=d.Code.map(ix_).to_numpy();k=w>=0;kp[w[k],c[k]]=True
    g=kp&np.isfinite(pb)&(pb>0)&(M>0);A=pd.Series(np.where(g,M,0).sum(1)/np.where(g,M/np.where(g,pb,1),0).sum(1),index=ds);w=A.to_numpy();print('코스피 PBR 종목',g.sum(1)[[0,300,-1]],'최근',A.iloc[-1].round(2),A.groupby(A.index.year).agg(['min','mean','max']).round(2).T.to_string())
    for nm,mm in(('코스피 전 종목',U&kp),):
        show(nm,mm)
        for lo,hi_ in((0,.9),(.9,1.),(1.,1.1),(1.1,1.2),(1.2,1.3),(1.3,1.5),(1.5,9)):
            k=(w>=lo)&(w<hi_)
            if k.sum()>5:show(f'코스피 PBR {lo}~{hi_} · 해 '+' '.join(f'{y}:{n}' for y,n in pd.Series(ds.year[k]).value_counts().sort_index().items()),mm,k)
hh=U&bo;show('신고가 돌파 전체',hh)
for j,l in enumerate(lab):
    if (hh&(B==j)).sum()>100:show('신고가 PER '+l,hh&(B==j))
