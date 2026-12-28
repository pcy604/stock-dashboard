# 백지 시험 채점. python blank_judge.py KR|US 범위 P폴더 X폴더 지수(KODEX200 파일|-) 출력json [자료꼬리표 0=같은 금액, m0=시총 비중, 0,m0=둘 다, 1~3·m1~m3=가짜]
import sys,glob,json,numpy as np,pandas as pd
m,ui,pd_,xd,kx,out=sys.argv[1:7];FK=sys.argv[7] if len(sys.argv)>7 else '0';z=np.load(f'{pd_}/P_{m}.npz');t0=int(z['t0']);D=pd.DatetimeIndex(z['D']);W=len(D)-t0-1;Dw=D[t0+1:];ix=z['ix'];b=ix[t0+1:]/ix[t0:-1]-1;yr=np.asarray(Dw.year);ys=np.unique(yr)
k2=b if kx=='-' else pd.read_parquet(kx)['야후배당'].reindex(Dw).ffill().pct_change().to_numpy();k2=np.where(np.isfinite(k2),k2,b);kl=np.array([np.log1p(k2[yr==y]).sum() for y in ys]);n=np.array([(yr==y).sum() for y in ys]);I=json.load(open(f'{xd}/X_{m}_{ui}.json'))
fs=[f for k in FK.split(',') for f in sorted(glob.glob(f'{xd}/R_{m}_{ui}_blank_{k}_*.parquet'))];d=pd.concat([pd.read_parquet(f) for f in fs],ignore_index=True);Y=np.concatenate([np.load(f.replace('/R_','/Y_').replace('.parquet','.npy')) for f in fs])
SEL=['다 산다']+[f'{a} {k}' for a in('시총 큰 순','시총 작은 순') for k in(10,20,50)];RR=['매주','4주','12주','26주','52주'];cg=lambda l,w:(np.exp(l*52/w)-1)*100
d['x']=d.CAGR>d.BM;print(f'■ {m} {I["name"]} · 계산 {len(d):,} · 조건 {d.q.nunique():,} · 투자 비중 {d.inv.mean()*100:.0f}%');J=dict(n=len(d),cond=int(d.q.nunique()),name=I['name'])
def desc(t):return dict(n=len(t),med=t.CAGR.median(),bm=t.BM.median(),mdd=t.MDD.median(),ret=t.x.mean()*100,c20=int(((t.CAGR>=20)&(t.MDD>=-25)).sum()))
for nm,t in(('전체',d),('평균 10종목 이상',d[d.hold>=10])):J[nm]=desc(t);print('  ',nm,{k:round(float(v),1) for k,v in J[nm].items()})
w_=d[d.hold>=10];J['sel']={s:desc(w_[w_.sel==i]) for i,s in enumerate(SEL)};J['R']={s:desc(w_[(w_.ri==i)&(w_.sel==0)]) for i,s in enumerate(RR)}
print('   정렬순(10종목+)',' · '.join(f"{k} {v['med']:.1f}/{v['ret']:.0f}%" for k,v in J['sel'].items() if v['n']));print('   교체(다 산다)',' · '.join(f"{k} {v['med']:.1f}/{v['ret']:.0f}%" for k,v in J['R'].items() if v['n']))
def wf(q,K=20):
    idx=np.flatnonzero(q);y1=int(ys[0])+(8 if m=='KR' else 5);o=[];pk={}
    for y in range(y1,int(ys[-1])+1):
        h=ys<y;N=Y[idx,3][:,h].sum(1);mu=Y[idx,1][:,h].sum(1)/np.maximum(N,1);sd=np.sqrt(np.maximum(Y[idx,2][:,h].sum(1)/np.maximum(N,1)-mu**2,1e-12));t=np.where(N>=260,mu/sd,-9);p=idx[np.argsort(-t,kind='stable')[:K]];pk[y]=p;o.append(np.log(np.exp(Y[p,0][:,ys==y]).mean()))
    return np.array(o),pk,y1
J['wf']={}
for nm,q in(('전체',d.hold>0),('10종목 이상',d.hold>=10),('10종목·다 산다',(d.hold>=10)&(d.sel==0)),('10종목·큰 순',(d.hold>=10)&d.sel.isin([1,2,3])),('10종목·작은 순',(d.hold>=10)&d.sel.isin([4,5,6]))):
    if q.sum()<50:continue
    o,pk,y1=wf(q.to_numpy());s=ys>=y1;w=n[s];z5=ys[s]>=2022;e=o-kl[s];g=np.random.default_rng(1);bt=(e[g.integers(0,len(e),(5000,len(e)))].mean(1)>0).mean()*100;r=dict(cagr=cg(o.sum(),w.sum()),k=cg(kl[s].sum(),w.sum()),r5=cg(o[z5].sum(),w[z5].sum()),k5=cg(kl[s][z5].sum(),w[z5].sum()),win=int((e>0).sum()),ny=len(o),boot=bt,y={int(a):round(float(np.exp(v)*100-100)) for a,v in zip(ys[s],o)});J['wf'][nm]=r
    print(f"   과거만 보고 20개 [{nm}] {y1}~ {r['cagr']:.1f} vs {r['k']:.1f} | 2022~ {r['r5']:.1f} vs {r['k5']:.1f} | 이긴 해 {r['win']}/{r['ny']} 재추출 {bt:.0f}%")
F=I['F'];one=d[(d.nf==1)&(d.sel==0)];g=one.groupby('cond').agg(c=('CAGR','mean'),b=('BM','mean'),h=('hold','mean'));g['e']=g.c-g.b;g=g[g.h>=10].sort_values('e');nn=lambda c:(lambda s:f'{F[int(s[0].strip("(,"))]}:{s[1].strip("),")}')(c.split(')('));J['one']={nn(k):[round(v.c,1),round(v.b,1)] for k,v in g.iterrows()}
print('   팩터 하나·다 산다 상위',[(nn(k),round(v.c,1),round(v.e,1)) for k,v in g.tail(6)[::-1].iterrows()]);json.dump(J,open(out,'w'),ensure_ascii=False,default=float)
