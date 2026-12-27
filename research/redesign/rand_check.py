# 계산기 점검: ① 미래를 아는 전략 ② 아무거나 고른 전략 ③ 느린 독립 구현과 대조. python rand_check.py KR 폴더
import sys;m,out=sys.argv[1:3];sys.argv=['',m,'0',out,'0']
from rand import *
g=np.random.default_rng(5);a=UU[0];u=U[a];uw=np.array([LC[t0+1+q]/LC[t0+q]-1 for q in range(W)]);A_=u[:W]
ew=np.array([np.nanmean(np.where(A_[q]&np.isfinite(uw[q]),uw[q],np.nan)) for q in range(W)]);big=np.load(f'{out}/P_{m}.npz')['M'][t0:t0+W];cw=np.array([np.nansum(np.where(A_[q]&np.isfinite(uw[q]),uw[q]*big[q],0))/np.nansum(np.where(A_[q]&np.isfinite(uw[q]),big[q],0)) for q in range(W)])
print(m,'지수 %.1f/%.0f | 전 종목 똑같이(비용 없음) %.1f/%.0f | 시총 비중 %.1f/%.0f'%(cagr(b),mdd(b),cagr(ew),mdd(ew),cagr(cw),mdd(cw)))
def mk(score):
    pk=np.full((ND,PK),-1,'int64')
    for d in range(ND):
        s=np.where(u[d],score(d),np.nan);j=np.flatnonzero(np.isfinite(s));j=j[np.argsort(-s[j])][:PK];pk[d,:len(j)]=j
    return pk
base=dict(n=20,bf=1,st=0,py=0,ma=0,fill=0,eq=1)
for R in(4,12,52):
    f=lambda d:LC[min(t0+d+R,len(LC)-1)]/np.where(O[min(t0+d+1,len(O)-1)]>0,O[min(t0+d+1,len(O)-1)],np.nan)
    o=go(dict(base,R=R),mk(f));w=go(dict(base,R=R),mk(lambda d:-f(d)));x=[go(dict(base,R=R),mk(lambda d:g.random(u.shape[1])),0.) for _ in range(6)]
    print(f'{R}주 교체 | 미래를 알면 연 {cagr(o):.0f}% | 거꾸로 알면 {cagr(w):.0f}% | 아무거나(비용 없음) {np.mean([cagr(r) for r in x]):.1f}%',flush=True)
def slow(c,pk):
    R,n,bf=c['R'],c['n'],c['bf'];st,x=ST[c['st']];p0,pa,ps,pn=PY[c['py']];M=MA[c['ma']];T=min(R,4);al=[]
    for s in range(T):
        cash=1.;sl=[None]*n;E=[1.];lg=0
        for q in range(W):
            t=t0+1+q;P=lambda j:O[t,j] if O[t,j]>0 else LC[t,j];tot=cash+sum(h['s']*P(h['j']) for h in sl if h);rv=q==0 or q%R==s*(R//T);can=M[t-1]
            if rv:
                lg=q;keep=set(pk[q,:n*bf].tolist())-{-1}
                for i,h in enumerate(sl):
                    if h and h['j'] not in keep:cash+=h['s']*P(h['j'])*.997;sl[i]=None
                if c['eq'] and pn==1:
                    for h in sl:
                        if h and h['s']*P(h['j'])>tot/n and O[t,h['j']]>0:y=h['s']*P(h['j'])-tot/n;cash+=y*.997;h['s']-=y/P(h['j'])
                    for h in sl:
                        if h and can and h['s']*P(h['j'])<tot/n and O[t,h['j']]>0:y=min(tot/n-h['s']*P(h['j']),cash/1.003);cash-=y*1.003;h['s']+=y/P(h['j'])
            if pn>1 and can:
                for h in sl:
                    if h and h['k']<pn and O[t,h['j']]>0 and LC[t-1,h['j']]>=h['e']*(1+ps*h['k']):
                        y=min(pa*tot/n,cash/1.003)
                        if y>1e-6*tot:cash-=y*1.003;h['s']+=y/O[t,h['j']];h['k']+=1;h['l']=O[t,h['j']]
            if can and (rv or c['fill']):
                have={h['j'] for h in sl if h};q_=[j for j in pk[lg,:n].tolist() if j>=0 and O[t,j]>0 and j not in have]
                for i in range(n):
                    if sl[i] is None and q_:
                        j=q_.pop(0);y=min(p0*tot/n,cash/1.003)
                        if y>1e-6*tot:cash-=y*1.003;sl[i]=dict(j=j,s=y/O[t,j],k=1,e=O[t,j],l=O[t,j],p=O[t,j])
            for i,h in enumerate(sl):
                if not h:continue
                if st:
                    v=(h['l'] if st==1 else h['p'])*(1-x)
                    if L[t,h['j']]>0 and L[t,h['j']]<=v:cash+=h['s']*min(v,P(h['j']))*.997;sl[i]=None;continue
                h['p']=max(h['p'],LC[t,h['j']])
            E.append(cash+sum(h['s']*LC[t,h['j']] for h in sl if h))
        al.append(np.diff(E)/np.array(E[:-1]))
    return np.mean(al,0)
for _ in range(12):
    c=draw(g);pk,_c=picks(c);r=go(c,pk);v=slow(c,pk);print({k:c[k] for k in('R','n','bf','st','py','ma','fill','eq')},'최대차 %.1e'%abs(v-r).max(),'누적 %.3f/%.3f'%(np.prod(1+v),np.prod(1+r)),flush=True)
