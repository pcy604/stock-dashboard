# 소형주(하위 20%) 숨은 기본값·팩터 방향·가짜 팩터 시험. python small_hidden.py 폴더 X폴더 KODEX200 변형 → 폴더/hid_변형.json
import sys,json;out,xd,K2,var=sys.argv[1:5];sys.argv=['',out,'0','real']
from small import *
Y=np.asarray(D[t0+1:].year);s=Y>=2012;k2=pd.read_parquet(K2)['야후배당'].reindex(D[t0+1:]).ffill().pct_change().fillna(0).to_numpy();Z=np.array(np.load(f'{out}/Z_KR.npy',mmap_mode='r')[0]);U=np.load(f'{out}/U_KR.npy')[0].copy();g=np.random.default_rng(int(var[-1]) if var[-1].isdigit() else 0);cost=.005;sg=lambda k:(0,)*k
def rer():
    global Z
    Z=np.array([pd.DataFrame(np.where(U,v,np.nan)).rank(axis=1,pct=True).to_numpy('float32') for v in Z])
if var.startswith('거래대금'):
    P_=np.load(f'{out}/tv.npy',mmap_mode='r');U&=P_[t0:t0+len(U)]>=float(var[4:])*1e8;rer()
if var in('자본잠식제외','적자제외'):B=np.load(f'{xd}/X_KR_1.npz')['B'];i=2 if var[0]=='자' else 0;n=min(len(U),B.shape[1]);U[:n]&=B[i,:n]!=0;rer()
if var=='방향반대':sg=lambda k:(1,)*k
if var.startswith('방향무작위'):sg=lambda k:tuple(int(v) for v in g.integers(0,2,k))
if var.startswith('가짜'):  # 종목마다 천천히 변하는 난수로 바꾼다. 매주 값의 분포와 빈칸 수, 주간 자기상관은 진짜와 같다
    for f in range(12):
        v=Z[f];a=np.nanmean([pd.Series(v[q]).corr(pd.Series(v[q+1])) for q in range(100,900,40)]);N=v.shape[1];x=g.normal(size=N);h=g.normal(size=N)
        for q in range(len(v)):
            x=a*x+np.sqrt(max(1-a*a,0))*g.normal(size=N);m_=np.flatnonzero(U[q]);t=np.sort(v[q,m_][np.isfinite(v[q,m_])]);v[q]=np.nan;c=m_[np.argsort(-h[m_])[:len(t)]];v[q,c[np.argsort(x[c])]]=t
Z=np.ascontiguousarray(Z.astype('float32'));A=np.empty((len(SUB),len(RL),W),'float32')
for i,sb in enumerate(SUB):
    pk,cnt=picks(Z,U,sb,sg(len(sb)));bad=np.flatnonzero(cnt<60);q=int(bad.max()+1) if len(bad) else 0
    for c,rl in enumerate(RL):r=go(pk,rl,cost);r[:q]=np.nan;A[i,c]=r
cg=lambda r:(np.prod(1+r)**(52/len(r))-1)*100
def md(r):e=np.cumprod(1+r);return (e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
E_=A-b.astype('float32');F_=np.isfinite(E_);E_=np.nan_to_num(E_);R=[];pf=[]
for y in range(2012,2027):
    h=Y<y;n=F_[:,:,h].sum(2);mu=E_[:,:,h].sum(2)/np.maximum(n,1);sd=np.sqrt((E_[:,:,h]**2).sum(2)/np.maximum(n,1)-mu**2);t=np.where(n>=260,mu/np.maximum(sd,1e-9),-9).ravel();o=np.argsort(-t)[:20]
    if t[o[0]]<=-9:R.append(b[Y==y]);continue
    R.append(np.nanmean([np.nan_to_num(A[divmod(int(j),len(RL))][Y==y]) for j in o],0));pf=[int(j)//len(RL) for j in o]
r=np.concatenate(R);e=Y[s];f=lambda x:pd.Series(np.log1p(x)).groupby(e).sum();FN=json.load(open(f'{out}/meta_KR.json'))['F'];med=np.nanmedian([cg(np.nan_to_num(A[i,c][s])) for i in range(len(SUB)) for c in range(len(RL))])
J=dict(v=var,cagr=cg(r),mdd=md(r),a=cg(r[e<2017]),b=cg(r[e>=2017]),c=cg(r[e>=2022]),win=int((f(r)>f(k2[s])).sum()),med=med,n=int(U.sum(1)[-200:].mean()),last=['+'.join(FN[x] for x in SUB[i]) for i in pf[:3]]);json.dump(J,open(f'{out}/hid_{var}.json','w'),ensure_ascii=False,default=float);print({k:round(v,1) if isinstance(v,float) else v for k,v in J.items()},flush=True)
