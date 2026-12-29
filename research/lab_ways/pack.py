# 방법별 결과를 사이트가 읽는 파일로 — python pack.py KR|KR_KOSPI… 폴더 저장폴더 [몇째 조각/조각 수]. main 체크아웃에서.
# 방법 하나 = 폴더 하나(담는 종목·비중·교체 주기). 안의 파일 꼴은 results/lab_real 과 같다. 방법마다 요약 한 줄은 S_{tag}_{조각}.json
import sys,os,json,zipfile;sys.path[:0]=['research','.',os.path.dirname(os.path.abspath(__file__))]
import numpy as np,pandas as pd,lab_real as R,exhaustive_years as EY,lab_start as L,fast as F
tag,src,out=sys.argv[1:4];a,b=map(int,(sys.argv[4] if len(sys.argv)>4 else '0/1').split('/'));m=tag[:2];TG={1:'1b',2:'2a',3:'2b',4:'2d',5:'2e',6:'2f'};z=np.load(f'{src}/D_{tag}.npz');D=pd.DatetimeIndex(z['D'])[int(z['t0']):];ix=z['ix'][int(z['t0']):]
rows=json.load(open(f'{src}/D_{tag}.json'));P=np.load(f'{src}/P_{tag}.npy');Y,X=(np.load(f'{src}/{k}_{tag}.npy',mmap_mode='r') for k in 'YX');assert int(np.load(f'{src}/N_{tag}.npy'))>=len(P)
def body(p):
    f=[f'{rows[i][0]}:{rows[i][1]}' for i in p if i>=0 and rows[i][0]!='신호'];s=[rows[i][1] for i in p if i>=0 and rows[i][0]=='신호'];return ('0|%s|base~' if not f+s else ('3' if s else TG[len(f)])+'|%s|'+'+'.join(f)+'~'+'+'.join(s))%m
B=[('p3|' if m=='KR' else 'p4|')+body(p)+'~' for p in P];y0=np.array([L.of_uid(u) for u in B]);bench=pd.Series(ix,D);ys=sorted(set(D.year));day=lambda x:str(x)[:10]
meta0=dict(years=ys,bench={str(y):v[:4] for y,v in EY.slices(bench).items()},base={str(y):day((D[D.year<y][-1:].append(D[:1]))[0]) for y in ys},last={str(y):day(D[D.year==y][-1]) for y in ys},market=m,made=pd.Timestamp.now('UTC').strftime('%Y-%m-%d %H:%M UTC'),end=day(D[-1]))
os.makedirs(out,exist_ok=True);res=[];nf=np.array([sum(1 for i in p if i>=0 and rows[i][0]!='신호') for p in P]);sg=np.array([any(i>=0 and rows[i][0]=='신호' for i in p) for p in P])
for k in range(a,105,b):
    way=f'hold={F.HN[k//15][0]},wt={F.WT[k%15//5]},every={F.EV[k%5]}';wd=f'{F.HN[k//15][0]}-{F.WT[k%15//5]}-{F.EV[k%5]}';y=np.asarray(Y[:,k]);x=np.asarray(X[:,k]);meta=json.loads(json.dumps(meta0))
    df=pd.DataFrame({'uid':[u+way for u in B],'has_y':True,'CAGR':0.,'MDD':0.,'Sharpe':x[:,0].astype(float).round(4),'승률':x[:,1].astype(float).round(4),'매도':0.,'점수':np.nan,**{f'장세_{c}':x[:,5+i].astype(float).round(2) for i,c in enumerate(('상승','횡보','하락'))},**{f'{c}{yy}':y[:,i,j] for j,c in enumerate(EY.COLS) for i,yy in enumerate(ys)}})
    df=R.fair(df,meta,m);v=(df['매도']>=30)&np.isfinite(df['CAGR']);d=df[v];up=d['CAGR']>d['BM_CAGR'];ok=up&(d['MDD']>d['BM_MDD']);b0=df.iloc[0];q=dict(tag=tag,hold=F.HN[k//15][0],wt=F.WT[k%15//5],every=F.EV[k%5],n=int(v.sum()),all=len(df),up=int(up.sum()),win=int(ok.sum()),med=round(float(d['CAGR'].median()),2),gap=round(float((d['CAGR']-d['BM_CAGR']).median()),2),mdd=round(float(d['MDD'].median()),1),base=[round(float(b0[c]),2) for c in('CAGR','MDD','BM_CAGR','BM_MDD')],by={})
    for i in range(1,7):
        g=((nf==i)&~sg)[v.to_numpy()]
        if g.any():q['by'][i]=[int(g.sum()),int(up[g].sum()),int(ok[g].sum()),round(float((d['CAGR']-d['BM_CAGR'])[g].median()),2)]
    res.append(q);R.OUT=f'{out}/{tag}/{wd}';R.write(df,meta,m)
    with zipfile.ZipFile(f'{out}/lab_way_{tag}_{wd}.zip','w',zipfile.ZIP_STORED) as h:
        for f in sorted(os.listdir(R.OUT)):h.write(f'{R.OUT}/{f}',f)
json.dump(res,open(f'{out}/S_{tag}_{a}.json','w'),ensure_ascii=False)
