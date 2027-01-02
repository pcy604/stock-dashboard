# 얼린 미국 주가표 + 이번 주까지의 새 주(기존 종목) + 과거를 채운 종목 = 새 얼린 표(lab_panel_US2). 옛 표는 그대로 둔다.
import os,sys,json,subprocess,shutil,numpy as np,pandas as pd
fr,new='raw/lab_panel_US.parquet','raw/quant_panel_US.parquet';subprocess.run([sys.executable,'-W','ignore','research/lab_rules/extend.py','US',fr,new,'ext'],check=True)
o=pd.read_parquet('ext/lab_panel_US.parquet');f=pd.read_parquet('o/us174.parquet');n=pd.read_parquet(new);TY=pd.read_parquet(fr).dtypes
for x in(o,f,n):x['sym']=x.sym.astype(str);x['date']=pd.to_datetime(x.date)
end=o.date.max();f=f[f.date<=end];old=set(o.sym);S=sorted(set(f.sym)-old);B=sorted(set(f.sym)&old);print('새로 더하는 종목',len(S),'이미 있던 종목',len(B),B)
q=f.merge(o[['sym','date','close']],on=['sym','date'],suffixes=('','_o'));r=(q.close/q.close_o-1).abs();print('겹친 줄',len(q),'종가가 1% 넘게 다른 줄',int((r>.01).sum()))
ok=sorted(set(B)-set(q.sym[r>.01]));g=f[f.sym.isin(S+ok)];k=pd.MultiIndex.from_frame(o[['sym','date']]);g=g[~pd.MultiIndex.from_frame(g[['sym','date']]).isin(k)]
z=n[n.sym.isin(S)].merge(f[['sym','date','close','marcap']],on=['sym','date'],suffixes=('','_f'));print('이번 표와 겹친 줄',len(z),'종가 차이 최대 %',float(((z.close/z.close_f-1).abs()*100).max()),'시총 차이 최대 %',float(((z.marcap/z.marcap_f-1).abs()*100).max()))
d=pd.concat([o,g[list(TY.index)]],ignore_index=True).sort_values(['sym','date']).reset_index(drop=True)
for c in TY.index:
    if c not in('sym','date'):d[c]=d[c].astype(TY[c])
assert not d.duplicated(['sym','date']).any();os.makedirs('out',exist_ok=True);d.to_parquet('out/lab_panel_US2.parquet',index=False,compression='zstd')
b=o.groupby('date').sym.nunique();a=d.groupby('date').sym.nunique();y=pd.DataFrame({'옛':b,'새':a});y=y[y.index.month==12].groupby(y.index[y.index.month==12].year).last();print('12월 마지막 주 종목 수\n',y.to_string());u=d.marcap>=3e8;print('3억 달러 이상, 더해진 종목의 시총 비중 %',round(float(d.marcap[u&d.sym.isin(S)].sum()/d.marcap[u].sum()*100),1))
v=d[d.sym.isin(S)].sort_values(['sym','date']);c=v.groupby('sym').close.pct_change();print('주간 등락 +100% 초과',int((c>1).sum()),'−60% 미만',int((c<-.6).sum()));gp=v.groupby('sym').date.diff().dt.days;print('빈 주가 있는 종목',int((gp>7).groupby(v.sym).any().sum()))
shutil.copy('o/lab_us_fw.parquet','out/lab_us_fw.parquet')
# 전 분기 대비 신호의 과거: 같은 규칙으로 이 종목들만
L=d[d.sym.isin(set(S)|set(g.sym))];L.to_parquet('ext/p.parquet',index=False);Q='data/research/qoq_US.parquet';Z=pd.read_parquet(Q).astype({'sym':str,'k':str});cut=Z.b.max();z0=Z.iloc[:1].copy();z0['sym']='_';z0['a']=z0['b']=pd.Timestamp('2014-02-17');z0.to_parquet('ext/q.parquet',index=False)
subprocess.run([sys.executable,'-W','ignore','research/lab_rules/qoq_new.py','US','db','ext/p.parquet','ext/q.parquet'],check=True);y=pd.read_parquet('ext/q.parquet');y=y[(y.sym!='_')&(y.b<=cut)].astype({'sym':str,'k':str});y=y[~y.sym.isin(set(Z.sym))].sort_values(['sym','k','a'])
i=((y.sym!=y.sym.shift())|(y.k!=y.k.shift())|(y.a-y.a.shift()!=pd.Timedelta(days=7))).cumsum();y=y.groupby(i).agg(sym=('sym','first'),k=('k','first'),a=('a','min'),b=('b','max'));print('신호 더한 줄',len(y),y.sym.nunique(),'옛',len(Z),Z.sym.nunique());pd.concat([Z,y],ignore_index=True).astype({'sym':'category','k':'category'}).to_parquet('out/qoq_US.parquet',index=False)
