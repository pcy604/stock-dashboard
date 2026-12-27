# 책의 소형 가치주 전략 재현(PCR 자료가 없어 셋만). python book.py 주가표 코스피TR
import sys;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;p=sys.argv[1];UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(p,*a,**w));P=UQ._lab('KR')
C,V,M,O=(P.base(k).loc['2004-01-01':'2026-12-07'] for k in('close','volume','marcap','open'));D=C.index;lc=C.ffill();r=lc.pct_change(fill_method=None);lim=np.where(D<pd.Timestamp('2015-06-15'),1.05,2.75);r=r.where(r.le(pd.Series(lim,D),axis=0),0).fillna(0);liq=C.notna()&(V>0)&np.array([s.endswith('0') for s in C.columns])
g=lambda k:P.get(k).reindex(index=D,columns=C.columns).where(lambda x:x>0)
F={k:g(k) for k in('pbr','per','psr')};MC=M.where(liq);q=MC.rank(axis=1,pct=True);val=(C*V).rolling(4).mean()/5
R=r.to_numpy();b=pd.read_parquet(sys.argv[2]).KOSPITR.reindex(D).ffill().pct_change().fillna(0)
def run(U,fs,n,h,cost,off,direction=None):
    s=sum(F[f].where(U).rank(axis=1,pct=True).fillna(1.) for f in fs);s=s.where(U&(sum(F[f].notna() for f in fs)>=max(1,len(fs)-1)));A=s.rank(axis=1,method='first')<=n;A=A.to_numpy();w=None;out=np.zeros(len(D));cnt=[]
    for i in range(1,len(D)):
        if w is not None:x=w*(1+R[i]);out[i]=x.sum()-1;w=x/x.sum()
        if (i-off)%h==0 and i>=off and A[i].sum():t=A[i]/A[i].sum();cnt.append(A[i].sum());out[i]-=cost*np.abs(t-(0 if w is None else w)).sum();w=t
    return pd.Series(out,D)
def st(x,a,b_):y=x[a:b_];e=(1+y).cumprod();return f"{(e.iloc[-1]**(52/len(y))-1)*100:5.1f}/{((e/e.cummax()).min()-1)*100:4.0f}"
print('하위20% 상한(억)',{y:round(MC[q<=.2].loc[str(y)].max(axis=1).median()/1e8) for y in(2005,2010,2016,2026)},'채움% PER/PBR/PSR',{y:[round(float(F[k].where(q<=.2).loc[str(y)].notna().sum().sum()/(q<=.2).loc[str(y)].sum().sum()*100)) for k in('per','pbr','psr')] for y in(2004,2006,2010,2016,2026)})
print(f"{'':42} 2005~16    2017~26    2012~26   (연수익/낙폭)");print(f"{'코스피(배당)':42}",*[st(b,*x) for x in(('2005','2016'),('2017','2026'),('2012','2026'))])
Us={'하위 20%':q<=.2,'하위 20%+주 거래대금 5억↑':(q<=.2)&(C*V>=5e8),'1,000억 미만 전체':MC<1e11,'1,000억~5,000억':(MC>=1e11)&(MC<5e11),'1,000억 이상':MC>=1e11}
for nU,U in Us.items():
    for fs in(('pbr','per','psr'),('pbr',)):
        for c in(0,.003,.01):
            if c and len(fs)==1:continue
            x=sum(run(U,fs,50,52,c,o_) for o_ in(13,26,39,52))/4;print(f"{nU+' '+'+'.join(fs)+f' 50종목 1년 비용{c*100:.1f}%':42}",*[st(x,*y) for y in(('2005','2016'),('2017','2026'),('2012','2026'))],flush=True)
