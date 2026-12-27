# 해마다 과거만 보고 고르기. python judge.py KR 폴더
import sys,json,itertools,glob,numpy as np,pandas as pd
m,out=sys.argv[1:3];z=np.load(f'{out}/P_{m}.npz');t0=int(z['t0']);D=pd.DatetimeIndex(z['D'])[t0+1:];ix=z['ix'];b=(ix[t0+1:]/ix[t0:-1]-1);px=pd.Series(z['px']);above=(px>px.rolling(40).mean()).to_numpy()[t0:-1]
meta=json.load(open(f'{out}/meta_{m}.json'));SUB=[s for r in range(1,6) for s in itertools.combinations(range(len(meta['F'])),r)]
R=np.concatenate([np.load(f'{out}/R_{m}_{k}.npy') for k in range(4)]);I=np.concatenate([np.load(f'{out}/I_{m}_{k}.npy') for k in range(4)]);n,W=R.shape;st=I[:,5]
assert np.isfinite(R).all() and len({tuple(x) for x in I[:,:5]})==n;Y0={'KR':2012,'US':2015}[m]
def S(r):
    e=np.cumprod(1+r);c=e[-1]**(52/len(r))-1;d=(e/np.maximum.accumulate(np.maximum(e,1))-1).min();return c*100,d*100
def nm(i):a,bb,nn,sq,H,_=I[i];return ' + '.join(meta['F'][f] for f in SUB[bb])+f" | {meta['U'][a]} {nn}종목 {'시총제곱근' if sq else '같은금액'} {H}주"
E=(R-b.astype('float32'));CE=np.cumsum(E,1,dtype='float64');CQ=np.cumsum(E.astype('float64')**2,1);CL=np.cumsum(np.log1p(R.astype('float64')),1)
MD=np.zeros((n,0));cut={y:int((D<pd.Timestamp(f'{y}-01-01')).sum()) for y in range(Y0,2027)}|{2027:W}
def past(y):
    c=cut[y];ok=(c-st)>=260;f=lambda A:A[:,c-1]-np.where(st>0,A[np.arange(n),st-1],0);L=(c-st).clip(1);mu=f(CE)/L;v=f(CQ)/L-mu**2;t=np.where(ok,mu/np.sqrt(v),-9);g=np.where(ok,f(CL)/L*52,-9)
    dd=np.zeros(n)
    for k in range(0,n,20000):
        x=CL[k:k+20000,:c].astype('float32');dd[k:k+20000]=1-np.exp((x-np.maximum.accumulate(x,1)).min(1))
    return t,g,np.where(ok,(np.exp(g)-1)/dd.clip(.05),-9),ok
rec={k:[] for k in('초과÷흔들림','수익률','수익÷낙폭','고르지 않음')};why=[]
for y in range(Y0,2027):
    a,c=cut[y],cut[y+1];t,g,q,ok=past(y);seg=R[:,a:c]
    for k,s in zip(rec,(t,g,q)):
        o=np.argsort(-s)[:20];rec[k].append(seg[o].mean(0))
        if k=='초과÷흔들림':why.append((y,o))
    rec['고르지 않음'].append(seg[ok].mean(0))
a=cut[Y0];bb=b[a:];d=D[a:];e24=int((d<pd.Timestamp('2025-01-01')).sum());ab=above[a:];out_={}
def line(k,r):
    c,dd=S(r);yr=pd.Series(r,d).groupby(d.year).apply(lambda x:np.prod(1+x)-1);by=pd.Series(bb,d).groupby(d.year).apply(lambda x:np.prod(1+x)-1);r3=pd.Series(np.cumsum(np.log1p(r)-np.log1p(bb)));w3=(r3-r3.shift(156)).dropna()
    ex=r-bb;print(f"{k:14} 연 {c:5.1f} 낙폭 {dd:6.1f} | ~2024 연 {S(r[:e24])[0]:5.1f} | 이긴 해 {(yr>by).sum()}/{len(yr)} | 3년 구간 이김 {(w3>0).mean()*100:3.0f}% | t {ex.mean()/ex.std()*len(ex)**.5:4.1f}");out_[k]=dict(cagr=c,mdd=dd,c24=S(r[:e24])[0],win=int((yr>by).sum()),ny=len(yr),y=dict(zip(map(int,yr.index),(yr*100).round(1))),bm=(by*100).round(1).tolist())
print(m,n,'가지',str(d[0])[:10],'~',str(d[-1])[:10]);line('지수',bb);W_={k:np.concatenate(v) for k,v in rec.items()}
for k,v in W_.items():line(k,v)
print('전 구간 모든 전략 분포: 지수보다 많이 번 비율 %.1f%%, 낙폭도 작은 비율 %.1f%%'%tuple(np.array([(x:=np.exp((CL[:,-1]-CL[:,a-1])/(W-a)*52)-1)>S(bb)[0]/100,(x>S(bb)[0]/100)&(np.array([S(r)[1] for r in R[:,a:]])>S(bb)[1])]).mean(1)*100))
def vt(r,ref):
    s=pd.Series(ref).rolling(26).std().shift(1).to_numpy()*52**.5;return np.clip(.12/s,0,1)[-len(r):]
print('\n주식 비중별 (연수익 / 최대낙폭 / 투자 비중 평균)')
full=np.concatenate([b])
for k in('지수','초과÷흔들림'):
    r=bb if k=='지수' else W_[k]
    for nme,w in [('100%',1),('70%',.7),('50%',.5),('30%',.3),('40주선 아래면 현금',ab.astype(float)),('흔들림 12% 맞추기',vt(r,full))]:
        w=np.broadcast_to(w,r.shape).astype(float);x=w*r-.003*np.abs(np.diff(w,prepend=w[0]));c,dd=S(x);print(f'  {k:8} {nme:14} {c:5.1f} / {dd:6.1f} / {w.mean()*100:3.0f}%');out_[k+'|'+nme]=(c,dd,w.mean())
from collections import Counter
C=Counter();D2=Counter()
for y,o in why:
    for i in o:
        C.update(meta['F'][f] for f in SUB[I[i,1]]);D2.update([meta['U'][I[i,0]],f'{I[i,2]}종목','시총제곱근' if I[i,3] else '같은금액',f'{I[i,4]}주'])
print('고른 20개 × 해마다: 팩터',{k:round(v/len(why)/20*100) for k,v in C.most_common()});print('설정 %',{k:round(v/len(why)/20*100) for k,v in D2.most_common()})
for y,o in (why[0],why[-1]):print(y,'고른 것:',*[nm(i) for i in o[:4]],sep='\n   ')
t,g,q,ok=past(2027);o=np.argsort(-t)[:20];print('2027년에 고르게 될 것:',*[nm(i) for i in o[:8]],sep='\n   ')
yy=[y for y,_ in why];cs=[]
for y in yy:
    t=past(y)[0];ok=t>-9;r=np.log1p(R[ok][:,cut[y]:cut[y+1]]).sum(1);cs.append(pd.Series(t[ok]).rank().corr(pd.Series(r).rank()))
print('과거 순위와 다음 해 순위의 상관',dict(zip(yy,np.round(cs,2))),'평균',round(np.mean(cs),2))
json.dump(out_,open(f'{out}/judge_{m}.json','w'),ensure_ascii=False,default=float);np.savez(f'{out}/wf_{m}.npz',d=d.values,b=bb,**{f'r{i}':v for i,v in enumerate(W_.values())})
