# 공개 전략을 발표된 규칙 그대로 우리 자료로 돌린다. python rules.py KR|US 작업폴더 패널
import sys,numpy as np,pandas as pd,warnings;warnings.filterwarnings('ignore')
m,S,pf=sys.argv[1:4];z=np.load(f'{S}/rw/P_{m}.npz');O,L,ix,t0=z['O'].astype(float),z['LC'].astype(float),z['ix'].astype(float),int(z['t0']);D=pd.DatetimeIndex(z['D']);sy=pd.Index(z['sym'].astype(str));T,N=L.shape;KR=m=='KR';cost=.005 if KR else .003
MC=np.nan_to_num(np.load(f'{S}/rr/MC_{m}.npy').astype(float));u=np.load(f'{S}/rr/X_{m}_{"2" if KR else "0"}.npz');W=len(u['U']);U=np.zeros((T,N),bool);U[t0:t0+W]=u['U'];RS=np.full((T,N),np.nan);RS[t0:t0+W]=u['rs'][t0:t0+W] if len(u['rs'])==T else u['rs'][:W]
c=['per','pbr','psr','roe','debt','acc','rev_yoy','marcap'];p=pd.read_parquet(pf,columns=['sym','date']+c);p['date']=pd.to_datetime(p['date']);F={}
p['j']=sy.get_indexer(p['sym'].astype(str));p['w']=D.searchsorted(p['date']);p=p[(p.j>=0)&(p.w<T)].sort_values('date').drop_duplicates(['j','w'],keep='last')
for k in c:a=np.full((T,N),np.nan);a[p.w.to_numpy(),p.j.to_numpy()]=pd.to_numeric(p[k],errors='coerce').to_numpy(float);F[k]=a
C=pd.DataFrame(np.where(L>0,L,np.nan)).ffill();cv=C.to_numpy();r1=C.pct_change(fill_method=None);vol=r1.rolling(52,min_periods=45).std().to_numpy()
sh=lambda n:np.r_[np.full((n,N),np.nan),cv[:-n]]
mom=sh(4)/sh(52)-1;m26=cv/sh(26)-1;hi=C.rolling(52,min_periods=52).max().to_numpy();lo=C.rolling(52,min_periods=52).min().to_numpy();ma=lambda n:C.rolling(n,min_periods=n).mean().to_numpy();M10,M30,M40=ma(10),ma(30),ma(40);M40p=np.r_[np.full((4,N),np.nan),M40[:-4]];pos=(r1>0).rolling(52).mean().to_numpy()-(r1<0).rolling(52).mean().to_numpy()
rk=lambda x:pd.Series(x).rank(pct=True).to_numpy()
def eq(k):return k,np.ones(len(k))/max(len(k),1)
def capw(k,s,t,lim=.09,mult=3):
    w=MC[t,k]*s;w/=w.sum();ref=MC[t,k]/MC[t][top(t)].sum()*mult;mx=np.minimum(lim,np.maximum(ref,.0005))
    for _ in range(50):
        o=w>mx+1e-9
        if not o.any() or o.all():break
        ex=(w[o]-mx[o]).sum();w[o]=mx[o];f=w<mx-1e-9
        if not f.any():break
        w[f]+=ex*w[f]/w[f].sum()
    return k,w/w.sum()
BIG=200 if KR else 500
def top(t):
    k=np.flatnonzero((L[t]>0)&(U[t]|(MC[t]>0)&U[t]));return k[np.argsort(-MC[t,k])[:BIG]]
def al(t,*f):
    k=np.flatnonzero(U[t]&(L[t]>0))
    for a in f:k=k[np.isfinite(a[t,k])]
    return k
hd=lambda k,s,n:k[np.argsort(-s,kind='stable')[:int(n)]]
def spm(t):
    k=top(t);k=k[np.isfinite(mom[t,k])&(vol[t,k]>0)];x=mom[t,k]/vol[t,k];q=np.clip((x-x.mean())/x.std(),-3,3);s=np.where(q>0,1+q,1/(1-q));i=np.argsort(-s)[:BIG//5];return capw(k[i],s[i],t)
def jt(t):k=al(t,mom);return eq(hd(k,mom[t,k],len(k)*.1))
def gray(t):k=al(t,mom,pos);k=hd(k,mom[t,k],len(k)*.1);return eq(hd(k,pos[t,k],len(k)/2))
def gh(t):k=al(t,hi);return eq(hd(k,cv[t,k]/hi[t,k],len(k)*.3))
def vme(t):
    k=top(t);k=k[np.isfinite(mom[t,k])&(F['pbr'][t,k]>0)];return eq(hd(k,rk(-F['pbr'][t,k])+rk(mom[t,k]),len(k)/3))
def magic(t):k=al(t,F['per'],F['roe']);k=k[F['per'][t,k]>0];return eq(hd(k,rk(-F['per'][t,k])+rk(F['roe'][t,k]),30))
def vc(t,k):return sum(rk(np.where(F[x][t,k]>0,-F[x][t,k],-1e9)) for x in('per','pbr','psr'))
def tv(t):k=al(t,F['pbr'],F['psr'],m26);k=hd(k,vc(t,k),len(k)*.1);return eq(hd(k,m26[t,k],25))
def qual(t):
    k=top(t);k=k[np.isfinite(F['roe'][t,k])&np.isfinite(F['debt'][t,k])];s=rk(F['roe'][t,k])+rk(-F['debt'][t,k]);i=np.argsort(-s)[:BIG//5];return capw(k[i],s[i],t,.05,1e9)
def lowv(t):k=top(t);k=k[vol[t,k]>0];k=hd(k,-vol[t,k],BIG//5);w=1/vol[t,k];return k,w/w.sum()
def tmpl(t):
    a=cv[t];return U[t]&(L[t]>0)&(a>M10[t])&(M10[t]>M30[t])&(M30[t]>M40[t])&(M40[t]>M40p[t])&(a>=1.3*lo[t])&(a>=.75*hi[t])&(RS[t]>=70)
def mina(t):return eq(np.flatnonzero(tmpl(t)))
def cans(t):
    g=ix[t]>=ix[max(0,t-40):t+1].mean();k=np.flatnonzero(U[t]&(L[t]>0)&(RS[t]>=80)&(cv[t]>=.85*hi[t])&(F['rev_yoy'][t]>=25)&(F['acc'][t]==1));return eq(k) if g else eq(k[:0])
def small(t):
    k=al(t,F['pbr'],F['psr']);k=k[(F['per'][t,k]>0)]
    if len(k)<100:return eq(k[:0])
    k=k[MC[t,k]<=np.quantile(MC[t,k],.2)];return eq(hd(k,vc(t,k),20))
ALL=[('S&P식 대형 모멘텀(시총×점수)',spm,26),('제가디시·티트먼 12-1 모멘텀',jt,4),('웨스 그레이 퀀트 모멘텀',gray,13),('조지·황 52주 고점 근접',gh,26),('애즈니스 가치+모멘텀(대형)',vme,4),('그린블랫 마법공식(근사)',magic,52),('오쇼너시 추세가치',tv,52),('대형 퀄리티(시총)',qual,26),('S&P식 저변동 대형',lowv,13),('미너비니 추세 템플릿',mina,4),('오닐 CANSLIM(근사)',cans,4),('소형 저평가 20종목',small,13),('대조: 대상 전부 같은 금액',lambda t:eq(np.flatnonzero(U[t]&(L[t]>0))),13),('대조: 대형 시총 비중',lambda t:(top(t),MC[t][top(t)]/MC[t][top(t)].sum()),13)]
def run(fn,R):
    n=min(4,R//1);res=np.zeros(W);turn=0;hold=[]
    for s in range(n):
        w=np.zeros(N);cash=1.;v0=1.
        for q in range(W):
            t=t0+q;x=t+1;o=O[x]>0;g=np.where(o,O[x],L[x])/np.where(L[t]>0,L[t],1);w*=np.where((w>0)&np.isfinite(g)&(g>0),g,1);tot=cash+w.sum()
            if q%R==s*(R//n) or q==0:
                k,a=fn(t);tg=np.zeros(N);k0=o[k];k,a=k[k0],a[k0];lock=w[~o].sum()
                if len(k):tg[k]=a/a.sum()*(tot-lock)
                tr=np.abs(np.where(o,tg-w,0)).sum();turn+=tr/2/tot/n;f=1-tr*cost/tot;w=np.where(o,tg*f,w);cash=(tot-w.sum()-tr*cost) if not len(k) else 0.;cash=max(cash,0.);hold.append(len(k))
            h=L[x]/np.where(o,O[x],L[x]);w*=np.where((w>0)&np.isfinite(h)&(h>0),h,1);v=cash+w.sum();res[q]+=(v/v0-1)/n;v0=v
    return res,turn/W*52,np.median(hold)
b=ix[t0+1:t0+1+W]/ix[t0:t0+W]-1;dt=D[t0+1:t0+1+W];yr=dt.year.to_numpy();rg=np.random.default_rng(0);out=[];X={}
i40=np.array([ix[t]>=ix[max(0,t-39):t+1].mean() for t in range(t0,t0+W)]);
NEED={'애즈니스':'pbr','그린블랫':'roe','오쇼너시':'psr','대형 퀄':'roe','오닐':'acc','소형 저':'per'}
cnt={k:np.array([(np.isfinite(F[k][t])&U[t]).sum() for t in range(t0,t0+W)]) for k in set(NEED.values())}
def st(nm,r,tu,h):
    s=next((int(np.argmax(cnt[v]>=100)) for k,v in NEED.items() if nm.startswith(k)),0);r,B,y=r[s:],b[s:],yr[s:];f=lambda v:(np.prod(1+v)**(52/len(v))-1)*100;d=lambda v:(np.cumprod(1+v)/np.maximum.accumulate(np.cumprod(1+v))-1).min()*100;ys=np.unique(y);l=np.array([np.log1p(r[y==k]).sum()-np.log1p(B[y==k]).sum() for k in ys]);c=lambda v,k:(np.prod(1+v[y>=k])-1)*100
    out.append((nm,dt[s].year,f(r),f(B),d(r),d(B),f'{(l>0).sum()}/{len(l)}',(rg.choice(l,(2000,len(l))).sum(1)>0).mean()*100,c(r,2017),c(B,2017),c(r,2022),c(B,2022),tu,h));X[nm]=r
for nm,fn,R in ALL:st(nm,*run(fn,R))
sw=np.abs(np.diff(i40.astype(int),prepend=1));st('메브 파버 40주선(지수↔현금)',np.where(i40,b,0)-sw*.001,sw.sum()/W*52/2,1)
d=pd.DataFrame(out,columns='전략 시작 수익 지수 낙폭 지수낙폭 이긴해 재추출 2017~ 지수17~ 2022~ 지수22~ 회전/년 종목'.split());d.to_csv(f'{S}/pub/rules_{m}.csv',index=False);print(m);print(d.round(1).to_string(index=False))
