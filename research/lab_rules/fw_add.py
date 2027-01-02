# 과거를 채운 미국 종목의 주간 재무 줄을 이 작업 안의 market.db 에만 더한다(이미 있는 주는 그대로). python fw_add.py DB폴더
import sys,sqlite3,pandas as pd
d=sys.argv[1];w=pd.read_parquet(d+'/lab_us_fw.parquet');c=sqlite3.connect(d+'/market.db');col=[r[1] for r in c.execute('pragma table_info(factor_weekly)')];w=w[[x for x in w.columns if x in col]]
q=','.join('?'*w.sym.nunique());S=list(w.sym.unique());h=set(c.execute(f'select sym,as_of from factor_weekly where sym in ({q})',S));k=[t not in h for t in zip(w.sym,w.as_of)];w=w[k];w.to_sql('factor_weekly',c,if_exists='append',index=False,chunksize=5000);c.commit()
n,u=c.execute(f'select count(*),count(distinct sym||as_of) from factor_weekly where sym in ({q})',S).fetchone();c.close();assert n==u,'같은 주가 두 번 들어갔다';print('주간 재무 더한 줄',len(w),'종목',len(S))
