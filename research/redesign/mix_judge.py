# 통합 무작위 시험 채점. S=폴더 python mix_judge.py KR|US [출력json]   판정은 rules_judge 와 같다(해마다 그 전 자료만 보고 상위 20)
import sys,os,json,glob,numpy as np,pandas as pd
S=os.environ['S'];m=sys.argv[1];FK=os.environ.get('FK','');z=np.load(f'{S}/rw/P_{m}.npz');t0=int(z['t0']);D=pd.DatetimeIndex(z['D']);b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;yr=np.asarray(D[t0+1:].year);ys=np.unique(yr);n=np.array([(yr==y).sum() for y in ys])
fs=[f for f in sorted(glob.glob(f'{S}/mx/R_{m}_{FK}*.parquet')) if (('f' in os.path.basename(f)[5:]) == bool(FK)) and not f.endswith('_0.parquet')];d=pd.concat([pd.read_parquet(f) for f in fs],ignore_index=True);Y=np.concatenate([np.load(f.replace('/R_','/Y_').replace('.parquet','.npy')) for f in fs])
k=b if m=='US' else pd.read_parquet(f'{S}/etf/k200w.parquet')['야후배당'].reindex(D[t0+1:]).ffill().pct_change().fillna(0).to_numpy();kl=np.array([np.log1p(k[yr==y]).sum() for y in ys]);cg=lambda l,w:(np.exp(l*52/w)-1)*100
P=pd.DataFrame([dict(json.loads(s)['P'],nmo=len(json.loads(s)['mo']),mk=len(json.loads(s)['mk'])) for s in d.spec]);d=pd.concat([d,P.add_prefix('p_')],axis=1);ok=(d.sell>=30)&(d.hold>=1);x=d[ok];e=np.cumprod(1+b);BD=(e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100;J=dict(total=len(d),n=len(x),med=x.CAGR.median(),bm=x.BM.median(),bmdd=BD,inv=x.inv.mean()*100,ret=int((x.CAGR>x.BM).sum()),both=int(((x.CAGR>x.BM)&(x.MDD>BD)).sum()),c20=int(((x.CAGR>=20)&(x.MDD>=-25)).sum()),c15=int(((x.CAGR>=15)&(x.MDD>=-25)).sum()))
J['retp']=J['ret']/len(x)*100;J['bothp']=J['both']/len(x)*100;print(m,FK,{a:round(float(v),2) for a,v in J.items()})
def wf(q,K=20):
    y1=int(ys[0])+(8 if m=='KR' else 5);idx=np.flatnonzero(q.to_numpy());o=[];pk={};dr=[]
    for y in range(y1,int(ys[-1])+1):
        h=ys<y;N=n[h].sum();mu=Y[idx,1][:,h].sum(1)/N;sd=np.sqrt(np.maximum(Y[idx,2][:,h].sum(1)/N-mu**2,1e-12));t=np.argsort(-mu/sd)[:K];pk[y]=idx[t];o.append(np.log(np.exp(Y[idx[t],0][:,ys==y]).mean()))
    o=np.array(o);s=ys>=y1;A=np.ones(len(o),bool);z5=ys[s]>=2022;R=lambda l,a:cg(l[a].sum(),n[s][a].sum());e_=o-kl[s];rng=np.random.default_rng(1);bt=(e_[rng.integers(0,len(e_),(5000,len(e_)))].mean(1)>0).mean()*100
    return dict(cagr=R(o,A),k=R(kl[s],A),r5=R(o,z5),k5=R(kl[s],z5),win=int((e_>0).sum()),ny=len(o),boot=bt,y={str(int(y)):[round(np.exp(v)*100-100,1),round(np.exp(w)*100-100,1)] for y,v,w in zip(ys[s],o,kl[s])}),pk
J['wf'],pk=wf(ok);print('과거만 보고',{a:v if a=='y' else round(v,1) for a,v in J['wf'].items()})
if not FK:
    big=ok&(d.spec.map(lambda s:json.loads(s)['fl'])>=1e11) if m=='KR' else None
    if m=='KR':J['wf_big'],pb=wf(big);print('시총 1,000억+ 만',int(big.sum()),{a:v if a=='y' else round(v,1) for a,v in J['wf_big'].items()})
    J['ax']={};bins=dict(p_n=[4,10,20,35,50],p_w0=[0,.03,.07,.12,.2],p_cap=[0,.1,.25,.5,1],p_new=[0,3,8,15,50],p_R=[0,4,12,26,52],p_adds=[-1,0,1,2,3],p_nmo=[0,4,8,11,12],p_mk=[-1,0,1,2],nf=[0,1,2,3,4,5,6],p_stop=[-1,0,.1,.2,.4],p_trail=[-1,0,.1,.2,.3,.5],p_target=[-1,0,.5,1,3],p_hold=[-1,0,13,26,52,104],p_dma=[-2,-1,0,1,2,3],p_wma=[-2,-1,0,1,2,3],p_rs=[-1,0,50,70,90],p_macd=[-1,0,1],p_rsi=[-1,0,80,90],p_hi=[-1,0,20,35,50],p_rank=[-1,0,2,5],p_cond=[-1,0,1],p_order=[-1,0,1,2,3,4,5])
    for a,v in bins.items():
        g=x.groupby(pd.cut(x[a],v));q=g.agg(n=('CAGR','size'),c=('CAGR','median'),d=('MDD','median'));w=g.apply(lambda t:(t.CAGR>t.BM).mean()*100);J['ax'][a]=[[str(i),int(q.n[i]),round(float(q.c[i]),1),round(float(q.d[i]),1),round(float(w[i]),1)] for i in q.index];print(f'  {a:9}',' | '.join(f'{i} {t[2]}/{t[3]:.0f}/{t[4]}%' for i,t in zip(q.index,J['ax'][a])))
    t=x.sort_values('CAGR',ascending=False);print('수익 상위');[print('  ',round(r.CAGR,1),round(r.MDD,1),int(r.sell),round(r.hold,1),r.spec[:420]) for r in t.head(4).itertuples()]
    Y1=sorted(pk)[-1];h=np.ones(len(ys),bool);print('올해 고른 상위(과거만)');J['now']=[]
    idx=np.flatnonzero(ok.to_numpy());mu=Y[idx,1].sum(1)/n.sum();sd=np.sqrt(np.maximum(Y[idx,2].sum(1)/n.sum()-mu**2,1e-12));t=idx[np.argsort(-mu/sd)[:20]]
    for i in t:r=d.iloc[i];J['now'].append(dict(cagr=r.CAGR,mdd=r.MDD,bm=r.BM,spec=r.spec));print('  ',round(r.CAGR,1),round(r.MDD,1),int(r.sell),round(r.hold,1),r.spec[:300]) if len(J['now'])<=6 else 0
if len(sys.argv)>2:json.dump(J,open(sys.argv[2],'w'),ensure_ascii=False,default=float)
