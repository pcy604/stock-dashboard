import sys,json,time,warnings,logging;warnings.filterwarnings('ignore');logging.disable(50)
sys.path.insert(0,'.');import pandas as pd,numpy as np,ui_quant as U,quant_engine as Q
SC='/tmp/claude-0/s/237278885218/scratchpad/';v=sys.argv[1]
d=pd.read_pickle(SC+'cap2.pkl')
if v in 'AC':
    d.loc[d.A,['marcap','per','pbr','psr']]=np.nan
if v=='C':
    k=(d.newcap/d.marcap).where(d.C)
    for c in('per','pbr','psr'): d[c]=np.where(k.notna(),d[c]*k,d[c])
    d['marcap']=np.where(k.notna(),d.newcap,d.marcap)
P=Q.Panel(d.drop(columns=['A','C','sec','q','newcap']));P.univ_floor=2e8;del d
for n in [k for k in U.PRESETS if k.startswith(('🟢','후보 ⓒ','RS 상위','저PER','할로윈'))]:
    s=Q.merged(U._fill(dict(U.PRESETS[n],market='US'),'US'));s['start']='2015-01-01'
    t=time.time();r=U.run_raw('US',s,P=P);st=r.get('stats') or {}
    if n==next(iter(U.PRESETS)): pass
    print(v,n[:22],{k:(round(float(x),2) if isinstance(x,(int,float)) else x) for k,x in st.items() if k in('CAGR','MDD','Calmar','sharpe','Sharpe','BM_CAGR','bm_cagr')} or (list(r)[:12],list(st)[:20]),round(time.time()-t),'s',flush=True)
    r_t=r.get('trades');
    if r_t is not None:
        pd.DataFrame(r_t).to_pickle(f'{SC}tr_{v}_{n[2:6]}.pkl')
