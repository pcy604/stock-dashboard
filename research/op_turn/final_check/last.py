from base import *
from dep import sim,table
pr=lambda *a:print(*a,flush=True);R={}
for w in ('0.15','0.1'):
    u=f'p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10,max_w={w},rebalance=1,trail=20'
    for md in ('touch','bot'):
        s=copy.deepcopy(E.spec_of(u,base));s['lot_capital']=1e7;r=go(s,md);e=r['equity'];R[w+md]=e;T=r['trades'];pr(w,md,'1천만 1주단위',tuple(map(float,st(e))),'2026',tuple(map(float,st(e,'2025-12-31'))))
    if w=='0.1':
        for v in ('rsi:14:6+vol:26:0','rsi:14:8+vol:26:0','rsi:14:7+vol:26:1'):pr(' 이웃',v,tuple(map(float,st(go(u.replace('rsi:14:7+vol:26:0',v),'touch')['equity']))))
    if w=='0.15':
        b=r['bench'].dropna()
        for c in (0,5,10,15):   # 손절이 손절선보다 더 낮게 팔릴 때
            import dayexit
            o=dayexit.walk
            def wk(*a,_o=o,_c=c):
                q=_o(*a);return (True,q[1]*(1-_c/100)) if q and q[0] else q
            dayexit.walk=wk
            pr('손절 체결이',c,'% 더 나쁠 때',tuple(map(float,st(go(u,'touch')['equity']))));dayexit.walk=o
u=f'p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10,max_w=0.15,rebalance=1,trail=20'
c=R['0.15touch'];sp=pd.read_json if 0 else None
def mix(a,x,w):
    a,x=a.align(x.reindex(a.index,method='ffill'),join='inner');ra,rx=a.pct_change().fillna(0),x.pct_change().fillna(0);v=1;A,X=w,1-w;o=[]
    for i,(p,q) in enumerate(zip(ra,rx)):
        if i%52==0:t=A+X;A,X=t*w,t*(1-w)
        A*=1+p;X*=1+q;o.append(A+X)
    return pd.Series(o,a.index)
pr('상관(주간) 코스피',round(c.pct_change().corr(b.pct_change()),2));
for w in (1,.7,.5,.3,0):m=mix(c,b,w);pr('전략',w,'+코스피',tuple(map(float,st(m))),'금융위기',tuple(map(float,st(m,'2007-06-01','2009-06-01'))))
table('반반 코스피',mix(c,b,.5))
