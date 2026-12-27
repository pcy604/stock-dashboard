# 2차 채점. python judge2.py KR 폴더 [KODEX200 주간표]
import sys,json,glob;m,out=sys.argv[1:3];K2=sys.argv[3] if len(sys.argv)>3 else None;sys.argv=['',m,'0','1',out]
import os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from sim2 import *
from collections import Counter
F=json.load(open(f'{out}/meta_{m}.json'));Fn=F['F'];ks=[k for k in range(4) if os.path.exists(f'{out}/J2_{m}_{k}.npz')]
A=np.concatenate([np.memmap(f'{out}/S2_{m}_{k}.npy','float32','r',offset=os.path.getsize(f'{out}/S2_{m}_{k}.npy')-n_*len(RL)*NY*16,shape=(n_,len(RL),NY,4)) for k in ks for n_ in[len(np.load(f'{out}/J2_{m}_{k}.npz')['J'])]]);J=np.concatenate([np.load(f'{out}/J2_{m}_{k}.npz')['J'] for k in ks]);Q=np.concatenate([np.load(f'{out}/J2_{m}_{k}.npz')['Q'] for k in ks]);nj,nr=A.shape[:2]
assert np.isfinite(A).all();Dw=D[t0+1:];y0_=Dw[0].year;Y0={'KR':2012,'US':2015}[m];w0=int((Dw.year<Y0).sum());idx=b[w0:]
wk=np.array([[max(0,((yr<=y)&(np.arange(W)>=q)).sum()) for y in range(NY)] for q in np.unique(Q)]);WK=wk[np.searchsorted(np.unique(Q),Q)]
C=np.cumsum(A[...,:3],2,dtype='float64')
def st_(r):
    e=np.cumprod(1+r);return (e[-1]**(52/len(r))-1)*100,(e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
memo={}
def sim(i,cost=.003):
    if (i,cost) not in memo:
        j,c=divmod(int(i),nr);a,s=J[j];pk=np.zeros((len(dec),60),'int64');cnt=np.zeros(len(dec),'int64');res=np.zeros(W);top(np.ascontiguousarray(Z[a]),U[a],np.array(SUB[s]),pk,cnt);run(pk,RL[c],O,LC,L,up,t0,W,cost,res);memo[i,cost]=res
    return memo[i,cost]
SN={(0,0.):'손절 없음',(1,.1):'매수가−10',(1,.2):'매수가−20',(2,.15):'최고점−15',(2,.2):'최고점−20',(2,.3):'최고점−30',(2,.4):'최고점−40'};PN={1.:'한번에',.25:'50+25+25',1/3:'1/3씩',.5:'절반→2배'}
opt=lambda r:(SN[(int(r[0]),round(r[1],2))],PN[1. if r[5]==1 else r[3]],f'{int(r[6])}주심사',f'{int(r[7])}n밖탈락',('40주선 거르기' if r[8] else '거르기 없음'),f'{int(r[9])}종목');OP=[opt(r) for r in RL]
nm=lambda i:' + '.join(Fn[f] for f in SUB[J[i//nr][1]])+' | '+F['U'][J[i//nr][0]]+' '+' '.join(OP[i%nr])
rec={k:[] for k in('초과÷흔들림','수익률','수익÷낙폭','전체평균')};why=[];mon=[];monw=Counter();mth=np.asarray(Dw.month)
masks=np.array([[(k>>(q-1))&1 for q in range(1,13)] for k in range(1,4096)],float)
def mser(r,msk):
    e=msk[:,mth-1];return e*r-.003*np.abs(np.diff(e,axis=1,prepend=e[:,:1]))
picks={}
for y in range(Y0,2027):
    c=y-y0_-1;n=WK[:,c][:,None];ok=(n>=260)&np.ones((1,nr),bool);n=n.clip(1);mu=C[:,:,c,0]/n;t=np.where(ok,mu/np.sqrt((C[:,:,c,1]/n-mu**2).clip(1e-12)),-9).ravel();g=np.where(ok,C[:,:,c,2]/n*52,-9).ravel();q=np.where(g>-9,(np.exp(g)-1)/(1-np.exp(A[:,:,c,3].ravel())).clip(.05),-9)
    s=yr==y-y0_
    for k,v in zip(rec,(t,g,q)):
        o=np.argpartition(-v,20)[:20];o=o[np.argsort(-v[o])];rec[k].append(np.mean([sim(i) for i in o],0)[s]);picks[k,y]=o
    a_=A[:,:,y-y0_,2].ravel()[ok.ravel()];rec['전체평균'].append(None);p=np.mean([sim(i) for i in picks['초과÷흔들림',y]],0);h=np.arange(W)<np.argmax(s);h&=np.arange(W)>=Q[[i//nr for i in picks['초과÷흔들림',y]]].max()
    X=mser(p,masks);e=X[:,h]-b[h];z_=e.mean(1)/e.std(1);o=np.argsort(-z_)[:20];mon.append(X[o].mean(0)[s])
    for i in o:monw.update((np.flatnonzero(masks[i]==0)+1).tolist())
bm={'지수':idx}
if K2:
    k=pd.read_parquet(K2);kk=k['야후배당'].copy();kk=kk.reindex(Dw).ffill().pct_change().fillna(0).to_numpy()[w0:];bm['KODEX 200']=kk
yrs=yr[w0:]+y0_;out_={}
def line(k,r,ref=list(bm.values())):
    c,d=st_(r);e=int((yrs<2025).sum());f=lambda x:pd.Series(np.log1p(x)).groupby(yrs).sum()
    s=f'{k:16} 연 {c:5.1f} 낙폭 {d:4.0f} ~2024 {st_(r[:e])[0]:5.1f}';o_=dict(c=c,d=d,c24=st_(r[:e])[0],y=((np.exp(f(r))-1)*100).round(1).to_dict())
    for n_,x in zip(bm,ref):
        l=pd.Series(np.cumsum(np.log1p(r)-np.log1p(x)));w3=(l-l.shift(156)).dropna();g=np.random.default_rng(1);dl=np.log1p(r)-np.log1p(x);T_=len(dl);ix=((g.integers(0,T_,(3000,T_//26+1))[:,:,None]+np.arange(26))%T_).reshape(3000,-1)[:,:T_];pw=(dl[ix].mean(1)>0).mean()*100
        s+=f' | {n_} 대비 이긴 해 {(f(r)>f(x)).sum()}/{len(f(x))} 3년 {(w3>0).mean()*100:3.0f}% 재추출 {pw:3.0f}%';o_[n_]=[int((f(r)>f(x)).sum()),float((w3>0).mean()*100),float(pw)]
    print(s);out_[k]=o_
print(m,nj*nr,'가지',str(Dw[w0])[:10],'~',str(Dw[-1])[:10])
for k,v in bm.items():line(k,v)
for k in('초과÷흔들림','수익률','수익÷낙폭'):line(k,np.concatenate(rec[k]))
line('+고른 운용월',np.concatenate(mon));P0=np.concatenate(rec['초과÷흔들림']);mo=mth[w0:]
for k,ms in(('11~4월만',{11,12,1,2,3,4}),('9월 제외',set(range(1,13))-{9})):
    for a_,r in(('고른것',P0),('지수',idx)):
        e=np.isin(mo,list(ms)).astype(float);line(k+' '+a_,e*r-.003*np.abs(np.diff(e,prepend=e[0])))
r=np.concatenate([np.mean([sim(i,.006) for i in picks['초과÷흔들림',y]],0)[yr==y-y0_] for y in range(Y0,2027)]);line('비용 0.6%',r)
c0=Y0-y0_-1;n=(W-w0)*np.ones(nj);n=np.where(Q>w0,W-Q,n);G=(np.exp((C[:,:,-1,2]-C[:,:,c0,2])/n[:,None]*52)-1)*100;ib=st_(idx)[0];full=Q<=w0
print('전체 중간 연 %.1f, 지수 이김 %.1f%%'%(np.median(G[full]),(G[full]>ib).mean()*100),'KODEX200 이김 %.1f%%'%((G[full]>st_(bm['KODEX 200'])[0]).mean()*100) if K2 else '')
G=G[full];DD=(1-np.exp(A[full][:,:,-1,3]))*-100
for d_ in range(6):
    for v in dict.fromkeys(x[d_] for x in OP):
        c=[i for i,x in enumerate(OP) if x[d_]==v];print(f'   {v:10} 연 {np.median(G[:,c]):5.1f} 전구간낙폭 {np.median(DD[:,c]):4.0f} 지수이김 {(G[:,c]>ib).mean()*100:4.1f}%')
print('한번에·손절없음 대비 짝비교(연%p 중간)',{f'{s}/{p}':round(float(np.median(G[:,[i for i,x in enumerate(OP) if x[0]==s and x[1]==p]]-G[:,[i for i,x in enumerate(OP) if x[0]=='손절 없음' and x[1]=='한번에']])),1) for s in SN.values() for p in PN.values()})
cn=Counter();cf=Counter()
for y in range(Y0,2027):
    for i in picks['초과÷흔들림',y]:cn.update(OP[i%nr]+(F['U'][J[i//nr][0]],));cf.update(Fn[f] for f in SUB[J[i//nr][1]])
N_=20*(2027-Y0);print('고른 설정%',{k:round(v/N_*100) for k,v in cn.most_common()});print('고른 팩터%',{k:round(v/N_*100) for k,v in cf.most_common()});print('쉰 달%',{k:round(v/N_*100) for k,v in monw.most_common()})
for y in(Y0,2026):print(y,*[nm(int(i)) for i in picks['초과÷흔들림',y][:3]],sep='\n   ')
o=np.argsort(-G.ravel())[:5];ii=np.flatnonzero(full);print('사후 최고(참고)',*[(nm(int(ii[i//nr]*nr+i%nr)),round(float(G.ravel()[i]),1),round(float(DD.ravel()[i]))) for i in o],sep='\n   ')
json.dump(out_,open(f'{out}/judge2_{m}.json','w'),ensure_ascii=False,default=float)
np.savez(f'{out}/wf2_{m}.npz',d=Dw[w0:].values,b=idx,k=bm.get('KODEX 200',idx),**{f'r{i}':np.concatenate(rec[x]) for i,x in enumerate(('초과÷흔들림','수익률','수익÷낙폭'))})
