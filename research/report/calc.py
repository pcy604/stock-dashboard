import sys,json;sys.path[:0]=['.','research']
import numpy as np,pandas as pd,lab_real as R,exhaustive_years as Y,lab_start as L,exhaustive_search as E,ui_exhaustive as U
OUT=sys.argv[1];N={'1b':1,'2a':2,'2b':3,'2d':4,'2e':5,'2f':6};G={'asof':'2026-12-07'}
NAME={f:U._fname(f) for _,f in E.FIELDS}
def lab(u):
    r=[]
    for x in u.split('|')[3].split('+'):
        h,_,b=x.rpartition(':');r.append([NAME[h],E.bin_range(h,int(b),'p3')])
    return r
key=lambda b:'+'.join(sorted(b.split('+')))
for m,mids,late in(('KR',list(range(2010,2023,2)),list(range(2019,2025))),('US',list(range(2018,2024)),None)):
    J=json.load(open(f'results/lab_real/{m}.json'));ys=J['years'];d=R.read(m);d['tag']=R.tags(d.uid);d['n']=d.tag.map(N);d=pd.concat([d[d.tag=='0'].tail(1),d[d.tag!='0']])
    g=dict(cells=J['cells'],thin=J['thin'],start=J['start'],end=J['end'],bm=[J['BM_CAGR'],J['BM_MDD']],years=ys)
    allv=d[(d['매도'].fillna(0)>=30)&(d.tag!='0')];win=(allv.CAGR>allv.BM_CAGR)&(allv.MDD>allv.BM_MDD);g['valid'],g['win']=int(len(allv)),int(win.sum())
    A=allv[allv.n.notna()].copy();A['c']=A.CAGR>A.BM_CAGR;A['b']=A.c&(A.MDD>A.BM_MDD);T=J['thin']
    g['by']=[dict(n=int(n),tested=int((d.n==n).sum()+sum(v for k,v in T.items() if N.get(k)==n)),valid=len(x),med=round(float(x.CAGR.median()),2),c=int(x.c.sum()),b=int(x.b.sum())) for n,x in A.groupby('n')]
    g['base']=d[d.tag=='0'].iloc[-1][['CAGR','MDD','매도']].astype(float).round(1).tolist()
    # 밀도
    xe,ye=np.linspace(-100,0,101),np.linspace(-40,30,71)
    H=lambda q:np.histogram2d(q.MDD.clip(-99.9,-.1),q.CAGR.clip(-39.9,29.9),[xe,ye])[0].astype(int).tolist()
    g['all']=H(A);g['pts']=A[A.b][['MDD','CAGR']].round(1).drop_duplicates().values.tolist()
    # 단일 팩터 격자
    one={u.split('|')[3]:(round(c-b,1),int(s or 0)) for u,c,b,s in d[d.tag=='1b'][['uid','CAGR','BM_CAGR','매도']].fillna(0).itertuples(index=False)}
    g['one']=one
    # 시점 검사
    A=A.reset_index(drop=True);S={c:A[[f'{c}{y}' for y in ys]].to_numpy() for c in L.COLS};split=[]
    def test(mids,mask):
        W=np.zeros(len(A));K=np.zeros(len(A));rows=[]
        for q in mids:
            a=L.cut(Y,S,J,A.y0,None,q);b=L.cut(Y,S,J,A.y0,q+1,None)
            ok=mask&(A.y0.to_numpy()<=q-3)&(a[2]>=15)&(b[2]>=15);e1=np.where(ok,a[0]-a[3],np.nan);e2=np.where(ok,b[0]-b[3],np.nan)
            W+=(e1>0)&(e2>0);K+=ok;i=np.flatnonzero(ok);t=i[np.argsort(-e1[i])[:len(i)//100]]
            rows.append(dict(mid=q,n=len(i),top=len(t),top_win=round(float((e2[t]>0).mean()*100),1),all_win=round(float((e2[i]>0).mean()*100),1),top_before=round(float(np.median(e1[t])),1),top_after=round(float(np.median(e2[t])),1)))
        return rows,W,K
    cut0=ys[0]+4 if m=='KR' else 9999
    r1,W,K=test(mids,(A.y0<=2007).to_numpy() if m=='KR' else np.ones(len(A),bool));g['split']=r1
    full=K==len(mids);p=full&(W==K);g['pass']=[int(p.sum()),int(full.sum())]
    A['pass']=W.astype(int);A['tests']=K.astype(int)
    if late:
        r2,W2,K2=test(late,(A.y0>2007).to_numpy());f2=K2==len(late);p2=f2&(W2==K2);g['split_late']=r2;g['pass_late']=[int(p2.sum()),int(f2.sum())]
        lm=(A.y0>2007).to_numpy();A.loc[lm,'pass']=W2[lm].astype(int);A.loc[lm,'tests']=K2[lm].astype(int);p=p|p2
    yc=[c for c in A if c[-4:].isdigit()];A['h']=pd.util.hash_pandas_object(A[yc],index=False)
    M={key(u.split('|')[3]):(c,b,s) for u,c,b,s in zip(A.uid,A.CAGR,A.BM_CAGR,A['매도'])}
    def nb(u):
        f=u.split('|')[3].split('+');v=[];w=0;miss=0
        for i,x in enumerate(f):
            h,_,b=x.rpartition(':')
            for q in(-1,1):
                b2=int(b)+q
                if not 0<=b2<len(E.bins_of(h,'p3')):continue
                k=key('+'.join(f[:i]+[f'{h}:{b2}']+f[i+1:]))
                if k in M:v.append(round(float(M[k][0]),1));w+=M[k][0]>M[k][1]
                else:miss+=1
        return v,int(w),miss
    def row(r):
        v,w,miss=nb(r.uid);y=[None if yy<r.y0 else round(float(np.expm1(getattr(r,f'r{yy}')/1e4)*100),1) for yy in ys]
        return dict(uid=r.uid,cond=lab(r.uid),n=int(r.n),CAGR=round(float(r.CAGR),1),MDD=round(float(r.MDD),1),Sharpe=round(float(r.Sharpe),2),win=round(float(r.승률),0),sells=int(r.매도),bC=round(float(r.BM_CAGR),1),bM=round(float(r.BM_MDD),1),y0=int(r.y0),p=int(r['pass'] if 0 else getattr(r,'ps')),t=int(r.tests),nb=v,nbw=w,nbmiss=miss,y=y)
    A=A.rename(columns={'pass':'ps'})
    q=A[A.b&(A['매도']>=100)].sort_values(['CAGR','n'],ascending=[False,True]).drop_duplicates('h')
    g['pool']=len(q);g['top']=[row(r) for r in q.head(10).itertuples()]
    Z=A[p].sort_values(['CAGR','n'],ascending=[False,True]);g['surv_all']=len(Z);Z=Z.drop_duplicates('h');g['surv_uni']=len(Z);g['surv_both']=int(Z.b.sum());g['surv']=[row(r) for r in Z.itertuples()]
    g['bench_y']=[round(float(np.expm1(J['bench'][str(y)][0]/1e4)*100),1) for y in ys]
    G[m]=g
json.dump(G,open(OUT,'w'),ensure_ascii=False)
for m in('KR','US'):
    g=G[m];print(m,{k:g[k] for k in('cells','valid','win','base','pass','pool','surv_all','surv_uni','surv_both')},g.get('pass_late'));print(*g['by'],sep='\n')
    print(*g['split'],*g.get('split_late',[]),sep='\n')
    for r in []:
        print(r and ([' '.join(x) for x in r['cond']],r['CAGR'],r['MDD'],r['sells'],r['y0'],f"시점{r['p']}/{r['t']}",r['nb'],r['nbw'],r['nbmiss']))
print(G['KR']['bench_y'],G['US']['bench_y'])
