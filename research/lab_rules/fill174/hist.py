# 12-24 매출 규칙 수정 뒤 미국 표에 들어왔지만 과거가 빈 종목의 과거를 따로 만든다. 운영 market.db 에는 되돌려 쓰지 않는다.
import os,sys,sqlite3,glob;sys.path.insert(0,'.');sys.path.insert(0,'research')
import pandas as pd,leaders_build as L
V=L.VER;con=sqlite3.connect('data/market.db');last=con.execute('select max(as_of) from factor_weekly where factor_ver=?',(V,)).fetchone()[0]
n=pd.read_sql('select sym,count(*) n,min(as_of) a,max(as_of) b from factor_weekly where factor_ver=? group by sym',con,params=(V,));print('판',V,'마지막',last,'종목',len(n),'가장 이른',n.a.min())
S=sorted(n.sym[(n.n<=3)&(n.b==last)]);print('대상',len(S),S[:12])
t=[r[0] for r in con.execute("select name from sqlite_master where type='table'")];print('표',t)
q=','.join('?'*len(S))
try:
    p=pd.read_sql(f"select sym,min(date) a,count(*) n from prices where market='US' and sym in ({q}) group by sym",con,params=S);print('주봉 시작\n',p.a.str[:4].value_counts().sort_index().to_string())
except Exception as e:print('주봉',e)
u=pd.read_csv(L.CACHE+'/_universe.csv');print('유니버스',len(u));miss=[s for s in u.sym if not os.path.exists(f'{L.CACHE}/fq_{s}.csv')];dom=pd.read_csv('data/us_domicile.csv').drop_duplicates('sym').set_index('sym').sic_desc;print('아직 재무파일 없음',len(miss),'\n',dom.reindex(miss).value_counts().head(12).to_string())
f=[pd.read_csv(f'{L.CACHE}/fq_{s}.csv') for s in S if os.path.exists(f'{L.CACHE}/fq_{s}.csv')];print('분기 재무 시작\n',pd.Series([str(x.period_end.min())[:4] for x in f]).value_counts().sort_index().to_string())
con.executemany('delete from factor_weekly where factor_ver=? and sym=?',[(V,s) for s in S]);con.commit();con.close()
u[u.sym.isin(S)].to_csv(L.CACHE+'/_universe.csv',index=False);L.build(start='2014-02-24',newsyms=True)
import quant_panel as Q
d=Q.us();d=d[d.sym.isin(S)].copy();os.makedirs('o',exist_ok=True);d.to_parquet('o/us174.parquet',index=False,compression='zstd')
g=d.groupby('sym').date.agg(['min','max','count']);print('결과 종목',len(g),'줄',len(d));print('시작 해\n',pd.to_datetime(g['min']).dt.year.value_counts().sort_index().to_string());print('채움 %\n',(d.notna().mean()*100).round(1).to_string());print('겹침',d.duplicated(['sym','date']).sum(),'시총',d.marcap.describe().round(0).to_dict())
# 실적 반응·전 분기 대비 신호를 만들 때 쓰는 주간 재무 줄(이 종목들만)
c=sqlite3.connect('data/market.db');w=pd.read_sql(f"select * from factor_weekly where factor_ver=? and sym in ({','.join('?'*len(S))})",c,params=[V]+S);c.close();w=w[w.sym.isin(set(d.sym))];w.to_parquet('o/lab_us_fw.parquet',index=False,compression='zstd');print('주간 재무 줄',len(w),w.sym.nunique(),w.as_of.max())
