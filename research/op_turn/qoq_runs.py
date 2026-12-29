# qoq.py 의 칸별 표 → 1 인 기간만 적은 작은 표(quant_engine.Panel.attach_flags 가 읽는다). python qoq_runs.py 칸별.parquet 출력
import sys,numpy as np,pandas as pd
w=pd.read_parquet(sys.argv[1]).sort_values(['sym','date']).reset_index(drop=True);o=[];s=(w.sym==w.sym.shift()).to_numpy()
for c in('op_turn_q','acc_q'):
    v=w[c].to_numpy()==1;g=np.cumsum(v&~(np.r_[False,v[:-1]]&s));x=w[v].assign(g=g[v]).groupby('g').agg(sym=('sym','first'),a=('date','first'),b=('date','last'));o.append(x.assign(k=c))
pd.concat(o)[['sym','k','a','b']].astype({'k':'category','sym':'category'}).to_parquet(sys.argv[2],index=False,compression='zstd')
