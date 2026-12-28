# 백분율 구간의 모수: 장부(값 조건을 통과한 종목 안) vs 화면 설명(시장 전체). 장부 전략을 표본으로 다시 잰다. python pct_base.py KR|US 주가표 장부폴더 개수 출력 (main 체크아웃에서)
import sys,glob,json,time;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E,lab_start as LS
m,panel,led,n,out=sys.argv[1:6];n=int(n);UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w));P=UQ._lab(m);b=E.base_spec(m)
d=pd.concat([pd.read_parquet(f,columns=['uid','CAGR','MDD','매도','BM_CAGR','BM_MDD']) for f in glob.glob(f'{led}/{m}*.parquet') if 'pure' not in f]).drop_duplicates('uid');d['k']=d.uid.str.split('|').str[3];ab=set(E.GRID);fl=d.k.str.split('~').str[0].str.split('+').map(lambda x:[y.rpartition(':')[0] for y in x if y.rpartition(':')[2].isdigit()]);d['mix']=fl.map(lambda x:any(y in ab for y in x) and any(y not in ab for y in x));J=dict(n=len(d),mix=int(d.mix.sum()),mixp=d.mix.mean()*100)
q=d[(d['매도']>=30)&d.mix&~d.k.str.contains('~')&d.k.str.count(r'\+').ge(1)];hi=q[(q.CAGR>=20)&(q.MDD>=-25)];q=pd.concat([hi,q.drop(hi.index).sample(n,random_state=7)]);R=[];T=time.time()
def cg(r,y0):e=r['equity'];e=e[e.index.year>=y0] if y0>e.index[0].year else e;return ((e.iloc[-1]/e.iloc[0])**(365.25/(e.index[-1]-e.index[0]).days)-1)*100
for i,(_,x) in enumerate(q.iterrows()):
    y0=LS.of_uid(x.uid);sp=E.spec_of(x.uid,b);a=[]
    for pb in(None,[0]):
        s=dict(sp);s.update(pct_base=pb) if pb else None;a.append(cg(UQ.Q.run(P,s),y0))
    R.append((x.uid,i<len(hi),x.CAGR,*a,x.BM_CAGR))
    if time.time()-T>float(sys.argv[6]):break
r=pd.DataFrame(R,columns=['uid','hi','led','same','mkt','bm']);z=r[~r.hi];J.update(sample=len(z),led_med=z.led.median(),same_med=z.same.median(),mkt_med=z.mkt.median(),absdiff=(z.mkt-z.same).abs().median(),corr=z.same.corr(z.mkt,method='spearman'),beat_same=int((z.same>z.bm).sum()),beat_mkt=int((z.mkt>z.bm).sum()),hi_n=int(r.hi.sum()),hi_led=r[r.hi].led.median(),hi_same=r[r.hi].same.median(),hi_mkt=r[r.hi].mkt.median(),hi_beat=int((r[r.hi].mkt>r[r.hi].bm).sum()));json.dump(J,open(out,'w'),default=float);print({k:round(v,2) if isinstance(v,float) else v for k,v in J.items()});print(r[r.hi].round(1).to_string())
