# 1월 후보 흔들기: 저장 성적 상위 조건을 사이트와 같은 계산기로 바꿔 가며 잰다. main 체크아웃에서 python jan.py US|KR 주가표|- 시작일 결과 조각 [후보번호들]
import sys,os,json,time,copy;H=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[H+'/../op_turn','research','.']
import numpy as np,pandas as pd,exhaustive_search as E,full_run as F
m,panel,st,out,sh=sys.argv[1:6];UQ=E._uq()[0]
if panel!='-':o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w))
P=UQ._lab(m);b=E.base_spec(m,start=st,end=F.END);pl={'KR':'p3','US':'p4'}[m]
CD={'US':['rev_yoy:9+macd_hist:3~5주선 위','rev_yoy:9+macd_hist:4~5주선 위','ma_gap:5:8+vol:26:8+vol_x:4:5','ma_gap:5:8+ret:13:9+vol:26:8+vol_x:4:5','macd_hist:8+opm:0+per:0+psr:4+roe:0','oi_g:8+per:0+rsi:14:5','ma_gap:5:7+oi_g:8+per:0'],
 'KR':['rsi:14:7+vol:26:0~20주선 위+13주 양수','dist_hi:52:9+ma_gap:20:9+ma_gap:5:9+roe:0+vol:26:6','dist_hi:52:9+ma_gap:5:9+roe:0+vol:26:6','debt:7+macd_hist:0+rsi:14:7','ma_gap:20:8+ma_x:10-40:9+roe:1+vol_x:4:7','per:5+roe:2','ma_gap:20:9+psr:1+roe:0+vol_x:4:6']}[m]
def spec(c,market=True,trail=17,n=5,w=.3,cost=1,start=None):
    f,_,d=c.partition('~');s=E.spec_of(f'{pl}|3|{m}|{c}' if d else f'{pl}|{ {1:"1b",2:"2a",3:"2b",4:"2d",5:"2e",6:"2f"}[f.count("+")+1]}|{m}|{f}',b);s['max_pos']=n;s['max_w']=w;s['exit']['trail']=[[0,trail]] if trail else []
    if market:s['pct_base']=[0]
    if cost!=1:s['_cost']=cost
    if start:s['start']=start
    return s
def near(c):
    f,_,d=c.partition('~');a=f.split('+');R=[]
    for i,x in enumerate(a):
        k,_,v=x.rpartition(':');nb=len(E.bins_of(k,pl))
        for z in(int(v)-1,int(v)+1):
            if 0<=z<nb:
                y=a[:];y[i]=f'{k}:{z}';R.append('+'.join(y)+('~'+d if d else ''))
    return R
from contextlib import contextmanager
def meas(tag,c,s,**kw):
    k=s.pop('_cost',1);old={a:getattr(UQ.Q,a) for a in dir(UQ.Q) if a.startswith('COST')}
    if k!=1:s['cost']=k
    r=UQ.run_raw(m,s,P);e=r['equity'];bm=r['bench'].dropna().reindex(e.index).ffill().bfill();t=r['trades'];y=(e.index[-1]-e.index[0]).days/365.25;f=lambda x:(float((x.iloc[-1]/x.iloc[0])**(1/y)-1)*100,float((x/x.cummax()-1).min())*100)
    a,d=f(e);ba,bd=f(bm);yr=e.groupby(e.index.year).last().pct_change().dropna()*100;by=bm.groupby(bm.index.year).last().pct_change().dropna()*100
    return dict(tag=tag,c=c,cagr=a,mdd=d,bm=ba,bmdd=bd,sell=int((t['구분']=='매도').sum()) if len(t) else 0,y0=str(e.index[0])[:10],yr={int(i):round(float(v),1) for i,v in yr.items()},by={int(i):round(float(v),1) for i,v in by.items()},expo=float(np.nanmean(np.asarray(r['exposure'],float))) if 'exposure' in r else None,**kw)
# 후보·순위 기준을 밖에서 정할 때: CD='[조건…]' MK=1(시장 전체 순위만)
if os.environ.get('CD'):CD=json.loads(os.environ['CD'])
MK=(True,) if os.environ.get('MK') else (False,True)
J=[]
for c in CD:
    for mk in MK:
        for tr in(12,17,20,25,0):
            for n,w in((5,.3),(5,.2),(7,.2),(10,.1),(10,.2),(15,.1),(20,.1)):J.append(('base',c,dict(market=mk,trail=tr,n=n,w=w)))
    for x in near(c):
        for mk in MK:J.append(('near:'+x,c,dict(market=mk,x=x)))
i,k=map(int,sh.split('/'));t=time.time();fo=open(out,'w')
for j,(tag,c,a) in enumerate(J[i::k]):
    a=dict(a);x=a.pop('x',c)
    try:r=meas(tag,c,spec(x,**a),**a)
    except Exception as ex:r=dict(tag=tag,c=c,err=repr(ex)[:150],**a)
    fo.write(json.dumps(r,ensure_ascii=False)+'\n');fo.flush()
print(m,len(J),'중',j+1,round(time.time()-t))
