# 우연 비교·설정별 중간값·비용 2배·손꼽은 자산 (탐색, 채점 기준 아님)
import sys,json,itertools,numpy as np,pandas as pd
m,out=sys.argv[1:3];z=np.load(f'{out}/P_{m}.npz');t0=int(z['t0']);D=pd.DatetimeIndex(z['D'])[t0+1:];b=z['ix'][t0+1:]/z['ix'][t0:-1]-1
meta=json.load(open(f'{out}/meta_{m}.json'));SUB=[s for r in range(1,6) for s in itertools.combinations(range(len(meta['F'])),r)]
R=np.concatenate([np.load(f'{out}/R_{m}_{k}.npy') for k in range(4)]);I=np.concatenate([np.load(f'{out}/I_{m}_{k}.npy') for k in range(4)])
a=int((D<{'KR':'2012-01-01','US':'2015-01-01'}[m]).sum());X=R[:,a:];cg=np.exp(np.log1p(X.astype('float64')).mean(1)*52)*100-100;ib=np.exp(np.log1p(b[a:]).mean()*52)*100-100
e=np.zeros(len(X))
for k in range(0,len(X),20000):
    l=np.cumsum(np.log1p(X[k:k+20000]),1);e[k:k+20000]=np.exp((l-np.maximum.accumulate(np.maximum(l,0),1)).min(1))*100-100
df=pd.DataFrame(dict(u=[meta['U'][i] for i in I[:,0]],n=I[:,2],w=np.where(I[:,3],'제곱근','같은'),h=I[:,4],c=cg,d=e));print(m,'지수 %.1f'%ib)
for c in('u','n','w','h'):print(df.groupby(c)[['c','d']].median().round(1).assign(이김=df.groupby(c).c.apply(lambda x:round((x>ib).mean()*100))).T.to_dict())
F=np.zeros((len(X),len(meta['F'])),bool)
for i,s in enumerate(SUB):F[np.ix_(I[:,1]==i,s)]=True
print('팩터가 들어갔을 때/빠졌을 때 연수익 중간값',{k:(round(np.median(cg[F[:,j]]),1),round(np.median(cg[~F[:,j]]),1)) for j,k in enumerate(meta['F'])})
o=np.argsort(-cg)[:5];print('사후 1등(참고)',[(' + '.join(meta['F'][f] for f in SUB[I[i,1]]),meta['U'][I[i,0]],*map(int,I[i,2:5]),round(cg[i],1),round(e[i],1)) for i in o])
# 해마다 아무 20개나 뽑는 1,000번
rng=np.random.default_rng(1);Y=D[a:].year;LR=[]
for _ in range(1000):
    r=np.concatenate([X[rng.choice(len(X),20,replace=False)][:,Y==y].mean(0) for y in np.unique(Y)]);LR.append(np.exp(np.log1p(r).mean()*52)*100-100)
w=np.load(f'{out}/wf_{m}.npz');print('아무거나 20개: 중간 %.1f, 상위5%% %.1f'%(np.median(LR),np.percentile(LR,95)),{k:round(float((np.array(LR)<np.exp(np.log1p(w[k]).mean()*52)*100-100).mean()*100),1) for k in('r0','r1','r2')})
# 블록(26주) 재추출로 지수보다 나을 확률
ex=[np.log1p(w[k])-np.log1p(w['b']) for k in('r0','r1','r2')];T=len(ex[0]);s=rng.integers(0,T,(5000,T//26+1));ix=((s[:,:,None]+np.arange(26))%T).reshape(5000,-1)[:,:T];print('재추출에서 지수를 이긴 비율',[round(float((x[ix].mean(1)>0).mean()*100)) for x in ex],'초과 연%p 90%구간',[np.percentile(x[ix].mean(1)*5200,[5,95]).round(1).tolist() for x in ex])
