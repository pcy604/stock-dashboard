import sys;sys.path.insert(0,'/home/user/stock-dashboard/research/kr_dividend');sys.path[:0]=['research','.']
import os,glob,numpy as np,pandas as pd,read as Rd,lab_real as L,json,exhaustive_years as Y,exhaustive_search as E,gzip
G=os.environ['S']+'/grid/';P=[G+'div_KR_stored.jsonl.gz']+sorted(glob.glob(G+'d6_*.jsonl'));D,er=Rd.load(P);t=L.read('KR');v=t[t['매도'].fillna(0)>=30]
near=t[(t['매도'].fillna(0)>=15)&(t.CAGR>t.BM_CAGR-5)];print('줄',len(D),'대상',len(near),'빠짐',len(set(near.uid)-set(D.uid)),'중복',int(D.uid.duplicated().sum()),'오류',er)
D['w0']=(D['매도']>=30)&(D.CAGR>D.BM_CAGR);D['g0']=D.w0&(D.MDD>D.BM_MDD);D['w1']=(D.n>=30)&(D.c>D.bc);D['g1']=D.w1&(D.d>D.bd);D['tag']=D.uid.str.split('|').str[1]
b0=(v.CAGR>v.BM_CAGR)&(v.MDD>v.BM_MDD);print('저장 우수',int(b0.sum()),'표에서',int(D.g0.sum()));k=int(D.g1.sum());print('우수',int(D.g0.sum()),'→',k,'유지',int((D.g0&D.g1).sum()),'새로',int((~D.g0&D.g1).sum()),'%.2f%%'%(k/len(v)*100),'수익만',int(D.w0.sum()),int(D.w1.sum()))
u=L.read('US');u=u[u['매도'].fillna(0)>=30];ug=int(((u.CAGR>u.BM_CAGR)&(u.MDD>u.BM_MDD)).sum());print('표지',ug,len(u),'합',k+ug,len(v)+len(u),'%.2f%%'%((k+ug)/(len(v)+len(u))*100))
v=v.assign(tag=v.uid.str.split('|').str[1]);N=v.tag.value_counts();o=v[v.y0==2004].tag.value_counts();q=D[D.y0==2004]
for g in('1b','2a','2b','2d','2e','2f'):print(g,int(D.g0[D.tag==g].sum()),'→',int(D.g1[D.tag==g].sum()),'/',N[g],'수익률%% %.2f→%.2f'%(D.w0[D.tag==g].sum()/N[g]*100,D.w1[D.tag==g].sum()/N[g]*100),'| 2004~ %.2f→%.2f'%(q.w0[q.tag==g].sum()/o[g]*100,q.w1[q.tag==g].sum()/o[g]*100))
print('2004~ 우수',int(q.g0.sum()),int(q.g1.sum()),int((v.y0==2004).sum()))
# 2024년 말까지
J=json.load(open('results/lab_real/KR.json'));ys=J['years'];R={};B=None
for p in P:
    for l in (gzip.open if p.endswith('gz') else open)(p,'rt',encoding='utf-8'):
        r=json.loads(l);B=r.get('b') or B;R[r['u']]=r['y']
def cut(X,end):
    X=X.copy();y0=X.y0.to_numpy(int);A={c:np.zeros((len(X),len(ys))) for c in Y.COLS}
    for i,uu in enumerate(X.uid):
        for a,x in R[uu].items():
            for kk,c in enumerate(Y.COLS):A[c][i,ys.index(int(a))]=x[kk]
    BA={c:np.array([[B[str(a)][kk] for a in ys]]) for kk,c in enumerate(Y.COLS[:4])};BA['n']=np.zeros((1,len(ys)))
    for s in np.unique(y0):
        i=np.flatnonzero(y0==s);dy=Y.span_days(J,int(s),end);c,d,n=Y.period({a:z[i] for a,z in A.items()},ys,int(s),end,dy);e,g,_=Y.period(BA,ys,int(s),end,dy)
        for a,z in dict(c24=c,d24=d,n24=n,bc24=np.full(len(i),e[0])).items():X.loc[X.index[i],a]=z
    return X
def lab(uu):
    z=uu.split('|')[3];return z
W=cut(D[D.g1&(D.n>=100)],2024);W['h']=[json.dumps(R[x]) for x in W.uid];W['nf']=W.uid.str.split('|').str[3].str.count(r'\+');W=W.sort_values(['c','nf'],ascending=[False,True]).drop_duplicates('h')
neg=W.uid.str.contains(r'(?:\||\+)(?:roe:0|per:0|opm:0|pbr:0)(?:\+|~|$)');W['적자']=neg;c=['uid','y0','c','d','n','bc','CAGR','c24','bc24']
print('TOP 전체');print(W.head(10)[c+['적자']].round(1).to_string(index=False));print('TOP 적자 제외');print(W[~neg].head(10)[c].round(1).to_string(index=False));print('적자 제외+규칙 기본 2004~');print(W[~neg&(W.y0==2004)&~W.uid.str.contains('=')].head(8)[c].round(1).to_string(index=False))
old=json.load(open(os.environ['S']+'/rep/data.json'))['KR']['top'];m=W.uid.tolist();S0=D.set_index('uid')
for r in old:x=S0.loc[r['uid']];print('2판',r['uid'].split('|')[3],r['CAGR'],r['MDD'],'→ %.1f / %.1f 지수 %.1f'%(x.c,x.d,x.bc),'순위',m.index(r['uid'])+1 if r['uid'] in m else '-')
D.to_parquet(G+'div_all.parquet')
