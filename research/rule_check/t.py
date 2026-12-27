"""같은 팩터, 다른 운용 규칙. 결과를 보고 고르지 않게 조합은 난수(씨앗 1227)로 뽑는다. python t.py US 0/4 out"""
import sys,copy,json,time,random
sys.path[:0]=['research','.']
import pandas as pd,numpy as np,exhaustive_search as E,lab_start as LS,lab_real as L
m,sh,out=sys.argv[1:4];i,k=map(int,sh.split('/'))
d=L.read(m)[['uid','매도']];d=d[d.매도>=30];t=d.uid.str.split('|').str[1];rnd=random.Random(1227)
N={'US':(150,100),'KR':(75,50)}[m];U=[]
for g,n in zip(('2a','2b'),N):U+=rnd.sample(sorted(d.uid[t==g]),n)
b=E.base_spec(m,start={'KR':'2004-08-16','US':'2014-03-01'}[m],end='2026-12-07');UQ=E._uq()[0];P=UQ._lab(m)
def v(**c):
    def f(s):
        s=copy.deepcopy(s)
        for a,x in c.items():
            if a in('entry','exit','exposure','rank'):s[a]=dict(s.get(a) or {},**x)
            else:s[a]=x
        return s
    return f
one=dict(init=1.0,pyramid=[]);ro=lambda n:[dict(type='rank_out',m=n)];off=dict(index='',base=1.0,below=1.0)
V={'지금 규칙':v(),
 'RS70 매도 뺌':v(exit=dict(signals=[])),
 '고점-20% 매도 뺌':v(exit=dict(trail=[])),
 '지수 5주선 뺌':v(exposure=off),
 '처음부터 100% 매수':v(entry=one),
 '20종목·상한10%':v(max_pos=20,max_w=.1),
 'RS매도+5주선 뺌':v(exit=dict(signals=[]),exposure=off),
 '분기 교체 20종목 RS순':v(max_pos=20,max_w=.1,rebalance=13,entry=one,exposure=off,exit=dict(trail=[],cooldown=0,signals=ro(20))),
 '분기 교체 20종목 시총순':v(max_pos=20,max_w=.1,rebalance=13,entry=one,exposure=off,rank=dict(field='marcap',desc=True),exit=dict(trail=[],cooldown=0,signals=ro(20)))}
def seg(e,y):
    e=e.dropna();p=e[e.index<f'{y}-01-01'];e=e[e.index>=(p.index[-1] if len(p) else e.index[0])];Y=(e.index[-1]-e.index[0]).days/365.25
    return round(((e.iloc[-1]/e.iloc[0])**(1/Y)-1)*100,3),round((e/e.cummax()-1).min()*100,2)
T=time.time()
with open(out,'w') as f:
    for j,u in enumerate(U[i::k]):
        s=E.spec_of(u,b);y=LS.of_uid(u)
        for n,g in V.items():
            try:
                r=UQ.run_raw(m,g(s),P);c,md=seg(r['equity'],y);bc,bd=seg(r['bench'],y);q=r['trades'];q=q[q['구분']=='매도']
                h=next((x for x in q.columns if '보유' in x),None)
                o=dict(uid=u,rule=n,c=c,d=md,bc=bc,bd=bd,n=len(q),hold=float(pd.to_numeric(q[h],errors='coerce').median()) if h and len(q) else None)
            except Exception as x:o=dict(uid=u,rule=n,err=repr(x)[:150])
            f.write(json.dumps(o,ensure_ascii=False)+'\n')
        f.flush()
        if j%10==0:print(j,round(time.time()-T),flush=True)
