"""네 조각을 합쳐 quant_panel.us() 를 그대로 태우고(시총 보정만 뒤 구간 주가까지 이어서), 기존 표와 겹치는 2014~2015 를 대조한다."""
import os,sys,sqlite3
S=os.environ['S'];W=S+'/us10/w';os.chdir(W);sys.path[:0]=[W,W+'/research']
import pandas as pd,numpy as np
con=sqlite3.connect('data/market.db');con.execute('DROP TABLE IF EXISTS factor_weekly')
for j in range(4):
    con.execute(f"ATTACH 'sh{j}.db' AS s{j}")
    if j==0:con.execute('CREATE TABLE factor_weekly AS SELECT * FROM s0.factor_weekly WHERE 0')
    con.execute(f'INSERT INTO factor_weekly SELECT * FROM s{j}.factor_weekly');con.commit();con.execute(f'DETACH s{j}')
print('행',con.execute('select count(*),count(distinct sym),min(as_of),max(as_of) from factor_weekly').fetchone());con.close()
os.environ['FACTOR_VER']='x10'
import us_capfix,quant_panel as QP
old=pd.read_parquet(S+'/us10/dl/lab_panel_US.parquet');old['date']=pd.to_datetime(old.date);old['sym']=old.sym.astype(str)
f0=us_capfix.fix
def fix(d,**k):
    cut=d.date.max();x=old[old.date>cut][['sym','date','close','volume','marcap','per','pbr','psr']].copy()
    m=old[['sym','date','close']].merge(d[['sym','date','close']],on=['sym','date'],suffixes=('_o','_n'));r=(m.close_n/m.close_o).groupby(m.sym).median()   # 두 표의 수정주가 기준 맞춤
    x['close']*=x.sym.map(r).fillna(1)
    o=f0(pd.concat([d,x],ignore_index=True,sort=False),**k);return o[o.date<=cut].reset_index(drop=True)
us_capfix.fix=fix
d=QP.us();d=d.reindex(columns=QP.COLS);d.to_parquet(S+'/us10/ext_raw.parquet',index=False)
