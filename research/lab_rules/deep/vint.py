import subprocess as sp,io,pandas as pd,numpy as np
L=[l.split() for l in sp.run(['git','log','--format=%H %ad','--date=short','--','data/research/macro_long_fred.parquet'],capture_output=True,text=True).stdout.split('\n') if l][::-1]
V={}
for h,d in L[::max(1,len(L)//25)]+[L[-1]]:
    b=sp.run(['git','show',f'{h}:data/research/macro_long_fred.parquet'],capture_output=True).stdout
    try:F=pd.read_parquet(io.BytesIO(b))
    except Exception as e:continue
    F['date']=pd.to_datetime(F.date);V[d]={s:g.set_index('date').v.astype(float).sort_index() for s,g in F.groupby('sid')}
K=list(V);print(K)
yy=lambda s:(lambda q:(q/q.shift(12,freq='MS').reindex(q.index)-1)*100)(s.asfreq('MS'))
for s,f in(('CPILFESL',yy),('CPIAUCSL',yy),('M2SL',yy),('NFCI',lambda x:x),('CFNAI',lambda x:x),('FEDFUNDS',lambda x:x),('UNRATE',lambda x:x),('PAYEMS',yy)):
    k=[q for q in K if s in V[q]]
    if len(k)<2:print(s,'판 없음',k);continue
    a,b=f(V[k[0]][s]),f(V[k[-1]][s]);i=a.index.intersection(b.index);d=(b[i]-a[i]).dropna();n=12 if s in('NFCI',) else 3
    r=[f(V[q][s]) for q in k];sg=[(x>x.rolling(n).mean()) for x in r];fl=(sg[0].reindex(i)!=sg[-1].reindex(i))
    print(s,k[0],'→',k[-1],'값 바뀐 비율',round(float((d.abs()>1e-6).mean()),2),'바뀐 폭 중앙/최대',round(float(d.abs().median()),4),round(float(d.abs().max()),3),'최근 60개 폭',round(float(d.tail(60).abs().median()),4),'신호 뒤집힘',int(fl.sum()),'/',len(i))
