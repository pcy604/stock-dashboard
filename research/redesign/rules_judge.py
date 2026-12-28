# 매매 규칙 전면 시험 채점. python rules_judge.py KR 0 P폴더 X폴더 KODEX200|- [출력json]
import sys,json,glob,numpy as np,pandas as pd,ast
m,ui,pd_,xd,k2p=sys.argv[1:6];J={}
fs=[f for f in sorted(glob.glob(f'{xd}/R_{m}_{ui}_*.parquet')) if '_pure_' not in f and '_full_' not in f];d=pd.concat([pd.read_parquet(f).assign(src=f.split('_')[-3]) for f in fs],ignore_index=True);Y=np.concatenate([np.load(f.replace('/R_','/Y_').replace('.parquet','.npy')) for f in fs]);meta=json.load(open(f'{xd}/X_{m}_{ui}.json'))
z=np.load(f'{pd_}/P_{m}.npz');t0=int(z['t0']);D=pd.DatetimeIndex(z['D']);b=z['ix'][t0+1:]/z['ix'][t0:-1]-1;yr=np.asarray(D[t0+1:].year);ys=np.unique(yr);n=np.array([(yr==y).sum() for y in ys]);bl=np.array([np.log1p(b[yr==y]).sum() for y in ys]);k=b if k2p=='-' else pd.read_parquet(k2p)['야후배당'].reindex(D[t0+1:]).ffill().pct_change().fillna(0).to_numpy();kl=np.array([np.log1p(k[yr==y]).sum() for y in ys])
cg=lambda l,w:(np.exp(l*52/w)-1)*100
def md(r):e=np.cumprod(1+r);return (e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
B,BD=cg(bl.sum(),n.sum()),md(b);print(f'■ {m} {meta["name"]} · 계산 {len(d):,}개 · 매수 조건 {d.cond.nunique():,}개 · 지수 {B:.1f}/{BD:.0f}')
d['al']=d.CAGR-d.inv*B;ok=(d.sell>=30)&(d.hold>=1);de=d.h==0;J.update(name=meta['name'],n=len(d),cond=int(d.cond.nunique()),ix=[B,BD],asof='2026-12-11')
for nm,q in(('기본 규칙',ok&de),('무작위 규칙',ok&~de)):
    x=d[q];J[nm]=dict(n=len(x),med=x.CAGR.median(),beat=((x.CAGR>B)&(x.MDD>BD)).mean()*100,ret=(x.CAGR>B).mean()*100,c20=((x.CAGR>=20)&(x.MDD>=-25)).sum().item(),inv=x.inv.mean()*100,alpha=(x.al>0).mean()*100);print('  ',nm,{a:round(float(v),2) for a,v in J[nm].items()})
g=d[d.src=='cell'];a=g[(g.h==0)].set_index('q').CAGR;c=g[g.h>0].groupby('q').CAGR.mean();hh=[g[g.h==i].set_index('q').CAGR for i in(1,2,3)];same=np.mean([hh[0].corr(hh[1],method='spearman'),hh[0].corr(hh[2],method='spearman'),hh[1].corr(hh[2],method='spearman')]);rc=a.corr(c,method='spearman');rel=3*same/(1+2*same);J['corr']=[rc,same,rel];print(f'   순위 상관: 기본 규칙 vs 무작위 규칙 평균 {rc:.2f} (무작위 규칙끼리 {same:.2f}, 평균의 신뢰도 {rel:.2f})')
# 규칙별 효과: 무작위 규칙끼리, 다른 축은 섞인 채
LV=dict(R=['1주','2주','4주','8주','12주','26주','52주'],n=['3','5','10','20','30','50'],order=['RS 높은 순','시총 작은 순','시총 큰 순','조건 팩터 높은 순','조건 팩터 낮은 순','무작위'],bf=['없음','n위 밖','3n위 밖','조건 이탈'],stop=['없음','매수가-10','매수가-20','고점-10','고점-15','고점-20','고점-30','고점-40'],rx=['없음','RS<50','RS<70'],pyr=['한 번에','50·25·25','3분의 1씩','50씩 4회'],ma=['없음','5주선','20주선','40주선'],mon=['전체','11~4월','9월 제외'],fill=['교체 때만','매주'],eq=['그대로','똑같이'],cap=['없음','30%','15%'],dv=['빈자리는 현금','있는 종목에 나눔'])
r=d[ok&~de];rec=np.exp((Y[:,0][:,ys>=2017].sum(1))*52/n[ys>=2017].sum())*100-100;J['axis']={}
print('   규칙별 중간 연수익(낙폭 중간)');dfv=(0,2,0,0,5,2,1,1,0,1,0,1,0)
for i,ax in enumerate(LV):
    v=r.groupby(ax).agg(c=('CAGR','median'),d=('MDD','median'));J['axis'][ax]={LV[ax][j]:[float(v.c[j]),float(v.d[j])] for j in v.index};print(f'     {ax:6}',' · '.join(f'{"★" if j==dfv[i] else ""}{LV[ax][j]} {v.c[j]:.1f}/{v.d[j]:.0f}' for j in v.index))
# 팩터별: 기본 규칙과 무작위 규칙에서 우열이 뒤집히나
e=g[(g.nf==1)|(g.nf==2)].copy();c1=e.cond.str.extract(r'^\((\d+),(?: (\d+))?\)\((\d+),(?: (\d+))?\)');f1,f2,j1,j2=(pd.to_numeric(c1[i]) for i in range(4));e['f1'],e['f2'],e['j1'],e['j2']=f1,f2,j1,j2;T=[]
for f,(nm,nb) in enumerate(zip(meta['F'],pd.Series([0]*22))):
    q=pd.concat([e[e.f1==f].assign(j=lambda x:x.j1),e[e.f2==f].assign(j=lambda x:x.j2)]);u=q[q.h==0].groupby('j').CAGR.median();w=q[q.h>0].groupby('j').CAGR.median();T.append((nm,u.corr(w,method='spearman'),int(u.idxmax()),int(w.idxmax()),w.max(),len(u)))
J['factor']=T;print('   팩터 구간 우열 상관(기본 vs 무작위)',' '.join(f'{a}:{b_:.2f}' for a,b_,*_ in T))
# 해마다 과거만 보고 고르기
def wf(q,K=20,y1=None):
    y1=y1 or int(ys[0])+(8 if m=='KR' else 5);idx=np.flatnonzero(q.to_numpy());o=[];pk={}
    for y in range(y1,int(ys[-1])+1):
        h=ys<y;N=n[h].sum();mu=Y[idx,1][:,h].sum(1)/N;sd=np.sqrt(np.maximum(Y[idx,2][:,h].sum(1)/N-mu**2,1e-12));t=np.argsort(-mu/sd)[:K];pk[y]=idx[t];o.append(np.log(np.exp(Y[idx[t],0][:,ys==y]).mean()))
    return np.array(o),pk,y1
from math import exp
J['wf']={}
for nm,q in(('기본 규칙만',ok&de),('무작위 규칙 전체',ok&~de),('전체',ok),('10종목 이상',ok&(d.n>=2))):
    o,pk,y1=wf(q);s=ys>=y1;w=n[s].sum();R=lambda l,a:cg(l[a].sum(),n[s][a].sum());A=np.ones(len(o),bool);z5=ys[s]>=2022;e_=o-kl[s];rng=np.random.default_rng(1);bt=(e_[rng.integers(0,len(e_),(5000,len(e_)))].mean(1)>0).mean()*100
    J['wf'][nm]=dict(cagr=R(o,A),k=R(kl[s],A),r5=R(o,z5),k5=R(kl[s],z5),win=int((e_>0).sum()),ny=len(o),boot=bt,y={int(y):round(exp(v)*100-100) for y,v in zip(ys[s],o)});print(f'   과거만 보고 상위 20 [{nm}] {y1}~ 연 {R(o,A):.1f} vs 지수 {R(kl[s],A):.1f} | 2022~ {R(o,z5):.1f} vs {R(kl[s],z5):.1f} | 이긴 해 {(e_>0).sum()}/{len(o)} 재추출 {bt:.0f}%');J['wf'][nm]['pick']=[[*map(int,d.loc[i,list(LV)]),d.cond[i]] for i in pk[int(ys[-1])][:20]]
i=d[ok].CAGR.idxmax();print('   (참고) 지나고 나서 1등',round(d.CAGR[i],1),round(d.MDD[i],1),d.cond[i],dict(d.loc[i,list(LV)]))
ff=sorted(glob.glob(f'{xd}/R_{m}_{ui}_full_*.parquet'));dR,YR=d,Y
if ff:
    d=pd.concat([pd.read_parquet(f) for f in ff],ignore_index=True);Y=np.concatenate([np.load(f.replace('/R_','/Y_').replace('.parquet','.npy')) for f in ff]);q=(d.sell>=30)&(d.hold>=1);x=d[q];J['full']=dict(n=len(x),med=x.CAGR.median(),mdd=x.MDD.median(),inv=x.inv.mean()*100,ret=(x.CAGR>B).mean()*100,beat=((x.CAGR>B)&(x.MDD>BD)).mean()*100)
    for nm,qq in(('전체',q),('10종목 이상',q&(d.n>=2))):
        o,pk,y1=wf(qq);s=ys>=y1;w=n[s].sum();z5=ys[s]>=2022;A=np.ones(len(o),bool);R=lambda l,a:cg(l[a].sum(),n[s][a].sum());e_=o-kl[s];rng=np.random.default_rng(1);J['full'][nm]=dict(cagr=R(o,A),r5=R(o,z5),win=int((e_>0).sum()),boot=(e_[rng.integers(0,len(e_),(5000,len(e_)))].mean(1)>0).mean()*100)
    print('   전액 투자(현금 만드는 규칙 끔)',{k:v if isinstance(v,dict) else round(float(v),2) for k,v in J['full'].items()})
# 규칙 없이: 조건에 맞는 종목을 같은 금액으로 전부 담기
fp=sorted(glob.glob(f'{xd}/R_{m}_{ui}_pure_*.parquet'))
if fp:
    p=pd.concat([pd.read_parquet(f) for f in fp],ignore_index=True);d,Y=p,np.concatenate([np.load(f.replace('/R_','/Y_').replace('.parquet','.npy')) for f in fp]);q=(p.sell>=30)&(p.hold>=5);x=p[q];o,pk,y1=wf(q);s=ys>=y1;w=n[s].sum();z5=ys[s]>=2022;A=np.ones(len(o),bool);R=lambda l,a:cg(l[a].sum(),n[s][a].sum());e_=o-kl[s]
    J['pure']=dict(n=len(x),cond=int(x.cond.nunique()),med=x.CAGR.median(),inv=x.inv.mean()*100,ret=(x.CAGR>B).mean()*100,beat=((x.CAGR>B)&(x.MDD>BD)).mean()*100,byR={['4주','12주','26주','52주'][i]:float(x[x.h==i].CAGR.median()) for i in range(4)},wf=R(o,A),r5=R(o,z5),win=int((e_>0).sum()));print('   규칙 없이 조건만(평균 5종목 이상)',{k:v if isinstance(v,dict) else round(float(v),2) for k,v in J['pure'].items()})
    one=x[x.nf==1].groupby('cond').CAGR.mean().sort_values();N_=lambda c:(lambda t:f"{meta['F'][t[0][0]]}:{t[1][0]}")(ast.literal_eval(c.replace(')(','),(')));print('     팩터 하나 최고',[(N_(c),round(v,1)) for c,v in one.tail(6).items()],'최저',[(N_(c),round(v,1)) for c,v in one.head(4).items()])
if len(sys.argv)>6:json.dump(J,open(sys.argv[6],'w'),ensure_ascii=False,default=float)
