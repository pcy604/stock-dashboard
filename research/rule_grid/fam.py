import pandas as pd,numpy as np,os,re,json
S=os.environ['S'];pd.set_option('display.width',250)
FAM=dict(가치=('per','pbr','psr'),퀄리티=('roe','opm','debt'),성장=('rev_yoy','rev_qoq','op_yoy','oi_g','ni_yoy'),모멘텀=('rs','rs_chg','ret','dist_hi'),추세=('ma_gap','ma_x','macd_hist','rsi'),변동성거래량=('vol','vol_x'))
f2={f:k for k,v in FAM.items() for f in v}
for m in('KR','US'):
    D=pd.read_parquet(f'{S}/pick_{m}/pick_{m}.parquet');D=D[D.a_n>=30].copy();D['r']=D.r.astype(str)
    R=json.load(open('/home/user/stock-dashboard/research/rule_grid/rules12.json'));N={",".join(f"{k}={v}" for k,v in r.items()):i for i,r in enumerate(R,1)};D['no']=D.r.map(N)
    fs=D.u.astype(str).str.split('+').map(lambda x:[a.rpartition(':')[0].split(':')[0] for a in x]);D['fam']=fs.map(lambda x:'×'.join(sorted({f2[a] for a in x})))
    neg=D.u.astype(str).str.contains(r'(?:^|\+)(?:roe:0|per:0|opm:0|pbr:0)(?:\+|$)')
    D['w']=D.a_c>D.a_bc;D['g']=D.w&(D.a_d>D.a_bd)
    print(m,'규칙별 우수율%',(D.groupby('no').g.mean()*100).round(2).to_dict(),'개수',D.groupby('no').g.sum().astype(int).to_dict(),'합',int(D.g.sum()),'/',len(D),'서로 다른 조합',D[D.g].u.nunique(),'/',D.u.nunique());print(' 규칙1에서 0이던 조합 중 다른 규칙에서 우수',len(set(D[D.g&(D.no!=1)].u)-set(D[D.g&(D.no==1)].u)))
    o=D[D.no==1].groupby('fam').agg(칸=('g','size'),규칙1이김=('w','mean'),규칙1우수=('g','mean'));x=D[D.no!=1].groupby('fam').agg(새이김=('w','mean'),새우수=('g','mean'),새중앙=('a_c','median'));b=D[D.no!=1].groupby(['fam','no']).g.agg(['mean','size']).query('size>=100')['mean'].unstack();o=o.join(x);o['최고규칙']=b.idxmax(axis=1);o['최고우수']=b.max(axis=1)
    for c in('규칙1이김','규칙1우수','새이김','새우수','최고우수'):o[c]=(o[c]*100).round(2)
    print(o.sort_values('새우수',ascending=False).round(2).to_string());h=D[D.no!=1]
    print(' 전후반 모두 이김%',{int(k):round(float(v)*100,2) for k,v in ((D.f_c>D.f_bc)&(D.b_c>D.b_bc)).groupby(D.no).mean().items()},'적자 제외 우수',int((D.g&~neg).sum()),'적자 포함',int((D.g&neg).sum()))
    G=D[D.g].sort_values('a_c',ascending=False).head(6);print(G[['u','no','y0','a_c','a_bc','a_d','a_bd','a_n','f_c','f_bc','b_c','b_bc']].round(1).to_string(index=False))
