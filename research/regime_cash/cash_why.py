# 현금 원인 분해: 규칙을 하나씩 끈다. 표본 = 우수(sup) 또는 매도 30건 이상 전체(all)에서 무작위
import sys,json,time;sys.path[:0]=['research','.'];import numpy as np,pandas as pd,warnings,logging;warnings.filterwarnings('ignore');logging.disable(50)
import ui_exhaustive as U,ui_steps as X
m,kind=sys.argv[1:3];S='/tmp/claude-0/s/669558434916/scratchpad/ov/';EX=U._ex_mod();end=str(EX._manifest_end())
if kind=='sup':uu=pd.concat([pd.read_parquet(S+f'Am_{m}_{i}.parquet') for i in range(4)]).sort_values('uid').uid.sample(frac=1,random_state=2)
else:
    D=U._shared();v=U._valid(D['tried'],30);uu=v[v.market==m].sort_values('uid').uid.sample(400,random_state=2)
def f1(s):s['exposure'].update(index='',ma=0)
def f2(s):s['entry'].update(init=1.0,pyramid=[])
def f3(s):s['exit']['signals']=[]
def f4(s):s['max_w']=1.0/s['max_pos'] if 0 else 1.0;s['weight']=s.get('weight')
V={'그대로':[],'지수 5주선 조건 끔':[f1],'처음부터 전액 매수':[f2],'RS 70 매도 끔':[f3],'셋 다 끔':[f1,f2,f3]}
T=time.time();R=[]
for u in uu:
    if time.time()-T>75:break
    s=EX.spec_of(u,EX.base_spec(m,'v19',start=X.START[m],end=end))
    if not s:continue
    for nm,fs in V.items():
        t=json.loads(json.dumps(s))
        for f in fs:
            if f is f1 and not t.get('exposure'):continue
            f(t)
        if 0:print(t)
        try:_,eq,b,H=X._log(m,json.dumps(t,ensure_ascii=False,sort_keys=True),end+X.DATA)
        except Exception as e:print(nm,type(e).__name__,str(e)[:100]);continue
        g=H.groupby('주')['비중'].sum().reindex(eq.index).fillna(0);c=H.groupby('주')['코드'].nunique().reindex(eq.index).fillna(0);r=eq.pct_change().fillna(0);w=g.shift(1).fillna(0)/100;ir=b.reindex(eq.index).pct_change().fillna(0) if b is not None else 0
        k=(1+r+(1-w).clip(lower=0)*ir).cumprod();a=lambda q:(q.iloc[-1]/q.iloc[0])**(52/(len(q)-1))*100-100;d=lambda q:(q/q.cummax()-1).min()*100
        R.append((u,nm,a(eq),d(eq),g.mean(),c.mean(),s['max_pos'],a(k),d(k),(g<1).mean()*100))
d=pd.DataFrame(R,columns=['u','v','c','d','inv','n','max','c_ix','d_ix','zero']);d.to_parquet(S+f'cash_{m}_{kind}.parquet');q=d.groupby('u').v.nunique();d=d[d.u.isin(q[q==5].index)];print('##',m,kind,d.u.nunique());print(d.groupby('v',sort=False)[['c','d','inv','n','max','c_ix','d_ix','zero']].median().round(1).to_string())
