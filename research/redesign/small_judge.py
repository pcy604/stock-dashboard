# python small_judge.py 폴더 KODEX200
import sys,json;out,K2=sys.argv[1:3];sys.argv=['',out,'0','real']
from small import *
Dw=D[t0+1:];Y=np.asarray(Dw.year);UN=json.load(open(f'{out}/meta_KR.json'));FN=UN['F'];UN=UN['U'];k2=pd.read_parquet(K2)['야후배당'].reindex(Dw).ffill().pct_change().fillna(0).to_numpy()
cg=lambda r:(np.prod(1+r)**(52/len(r))-1)*100
def md(r):e=np.cumprod(1+r);return (e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
PER={'2005~2016':(Y>=2005)&(Y<=2016),'2012~2026':Y>=2012,'2017~2026':Y>=2017,'2022~2026':Y>=2022};A={m:[np.load(f'{out}/{m}_{u}.npy',mmap_mode='r') for u in range(4)] for m in('site','real')}
nm=lambda u,i,c:'+'.join(FN[f] for f in SUB[i])+f' {UN[u]} {RL[c][0]}주 {RL[c][1]}종목 {RL[c][2]}n'
print('① 시험 방식별 — 전략 전부의 연수익(중간 / 최고 / 30% 넘는 비율 / KODEX200·코스피 넘는 비율)')
G={}
for p,s in PER.items():
    B=max(cg(b[s]),cg(k2[s]) if p!='2005~2016' else -99);print(p,'기준 지수 %.1f'%B)
    for m in A:
        for u in range(4):
            x=np.log1p(np.asarray(A[m][u][:,:,s],float)).sum(2)*52/s.sum();x=(np.exp(x)-1)*100;G[m,p,u]=x;v=x[np.isfinite(x)];i=np.unravel_index(np.nanargmax(x),x.shape);print(f'   {m:5}{UN[u]:10} {np.median(v):5.1f} / {v.max():5.1f} / {(v>=30).mean()*100:4.1f}% / {(v>B).mean()*100:4.0f}%   최고: {nm(u,*i)}')
print('② 실제 매매식, 해마다 그 전 자료만으로 상위 20 (2012~)');X={};PKD={}
def pick(us,y,k=20,how='t'):
    c=[]
    for u in us:
        h=Y<y;S_=np.asarray(A['real'][u][:,:,h],float);e=S_-b[h];n=np.isfinite(e).sum(2);e=np.nan_to_num(e);mu=e.sum(2)/np.maximum(n,1);sd=np.sqrt((e**2).sum(2)/np.maximum(n,1)-mu**2);t=np.where(n>=260,mu/np.maximum(sd,1e-9),-9)
        o=np.argsort(-t.ravel())[:k];c+=[(t.ravel()[j],u,*divmod(int(j),len(RL))) for j in o]
    return sorted(c,reverse=True)[:k]
s=Y>=2012
def show(n,r,ref=k2):
    f=lambda x:pd.Series(np.log1p(x)).groupby(Y[s]).sum();g=np.random.default_rng(1);d=np.log1p(r)-np.log1p(ref[s]);T=len(d);ix=((g.integers(0,T,(3000,T//26+1))[:,:,None]+np.arange(26))%T).reshape(3000,-1)[:,:T];e=Y[s]
    print(f'   {n:26} 연 {cg(r):5.1f} 낙폭 {md(r):4.0f} | ~2016 {cg(r[e<2017]):5.1f} 2017~ {cg(r[e>=2017]):5.1f} 2022~ {cg(r[e>=2022]):5.1f} | KODEX200 이긴 해 {(f(r)>f(ref[s])).sum()}/15 재추출 {(d[ix].mean(1)>0).mean()*100:3.0f}%',flush=True);return ((np.exp(f(r))-1)*100).round(0).to_dict()
print('    ',show('KODEX 200',k2[s]));show('코스피',b[s])
for n,us in {**{UN[u]:[u] for u in range(4)},'네 범위 통합':[0,1,2,3]}.items():
    P={y:pick(us,y) for y in range(2012,2027)};r=np.concatenate([np.mean([A['real'][u][i,c][Y==y] for _,u,i,c in P[y]],0) for y in P]);yr=show(n,r);print('      ',yr);PKD[n]=P
    if n in(UN[0],UN[2],'네 범위 통합'):
        for cost in(0.,.01,.015):
            C={};Zs=np.load(f'{out}/Z_KR.npy',mmap_mode='r');Us=np.load(f'{out}/U_KR.npy')
            for u,i,c in {x[1:] for v in P.values() for x in v}:pk,_=picks(np.ascontiguousarray(Zs[u]),Us[u],SUB[i]);C[u,i,c]=go(pk,RL[c],cost)
            show(f'  비용 {cost*100:.1f}%',np.concatenate([np.mean([C[x[1:]][Y==y] for x in P[y]],0) for y in P]))
from collections import Counter
P=PKD['네 범위 통합'];q=[x for v in P.values() for x in v];print('③ 고른 것',Counter(UN[x[1]] for x in q),Counter(RL[x[3]] for x in q).most_common(6),Counter(FN[f] for x in q for f in SUB[x[2]]).most_common(8));print('   2026년 상위 5',[nm(*x[1:]) for x in P[2026][:5]])
