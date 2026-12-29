# 판정: 요소별 짝 비교 · 매년 과거만 보고 고르기 · 제안 구조 대 지난 구조
import sys,numpy as np,pandas as pd
m,ui,out=sys.argv[1:4];d=np.load(f'{out}/{m}_{ui}.npz');R=d['R'].astype(float);G=d['G'];I=d['I'];b=d['b'];yr=d['dt'].astype('datetime64[Y]').astype(int)+1970;W=len(b)
SIG=['없음','흑자전환','이익가속','52주신고가','정배열','5주선 위','20주선 위','거래량 1.5배','13주 양수','흑자전환QoQ','이익가속QoQ'];ORD=['RS','시총','저변동','무작위'];NN=[10,20,30,50];WT=['같은 금액','변동성 역비례'];ADD=['없음','10·20%p','25·50%p'];CAP=['10%','25%','없음'];EX=['-20%','-30%','-40%','40주선','상대 40주선','52주 보유'];ID=['현금','지수']
AX=[('신호',SIG),('순서',ORD),('종목 수',NN),('비중',WT),('추가 매수',ADD),('상한',CAP),('매도',EX),('남는 돈',ID)]
e=np.cumprod(1+R,1);cg=(e[:,-1]**(52/W)-1)*100;dd=((e/np.maximum.accumulate(np.maximum(e,1),1)-1).min(1))*100;eb=np.cumprod(1+b);bc=(eb[-1]**(52/W)-1)*100;bd=(eb/np.maximum.accumulate(eb)-1).min()*100
Y=np.unique(yr);A=np.stack([np.prod(1+R[:,yr==y],1)-1 for y in Y],1);By=np.array([np.prod(1+b[yr==y])-1 for y in Y])
print(f'######## {m} {ui} 지수 {bc:.1f}/{bd:.0f} | 지수 이긴 조합 {(cg>bc).mean()*100:.0f}% · 수익도 낙폭도 나은 조합 {((cg>bc)&(dd>bd)).mean()*100:.0f}%')
sh=[len(v) for _,v in AX];cT=cg.reshape(sh);dT=dd.reshape(sh);yT=A.reshape(sh+[len(Y)]);iT=I[:,0].reshape(sh)
nr=[0,1,2];                                          # 무작위 제외
for k,(nm,vs) in enumerate(AX):
    c=cT if k==1 else cT.take(nr,1);x=dT if k==1 else dT.take(nr,1);yy=yT if k==1 else yT.take(nr,1);v=iT if k==1 else iT.take(nr,1);ref=3 if k==1 else 0
    for i,n in enumerate(vs):
        a=c.take(i,k);z=c.take(ref,k);dy=(yy.take(i,k)-yy.take(ref,k)).reshape(-1,len(Y));t=f'{nm:6s} {str(n):10s} 수익 {np.median(a):5.1f} 낙폭 {np.median(x.take(i,k)):4.0f} 투자 {np.median(v.take(i,k))*100:3.0f}%'
        if i!=ref:t+=f' | {vs[ref]} 대비 {np.median(a-z):+5.1f}, 나은 짝 {(a>z).mean()*100:3.0f}%, 나은 해 {(np.median(dy,0)>0).sum()}/{len(Y)}, 낙폭 {np.median(x.take(i,k)-x.take(ref,k)):+.0f}'
        print(t)
def grp(t,s):print(f'{t} {s.sum()}개: 수익 {np.median(cg[s]):.1f} 낙폭 {np.median(dd[s]):.0f} 지수 이김 {(cg[s]>bc).mean()*100:.0f}% 둘 다 {((cg[s]>bc)&(dd[s]>bd)).mean()*100:.0f}% · 2017~ 이김 {np.mean(np.prod(1+A[s][:,Y>=2017],1)>np.prod(1+By[Y>=2017]))*100:.0f}% · 최대 한 종목 {np.median(I[s,3])*100:.0f}%')
r=G[:,1]!=3;P=r&np.isin(G[:,2],[1,2])&(G[:,4]>0)&(G[:,5]==1)&np.isin(G[:,6],[1,2,3,4])&(G[:,7]==1);Z=r&(G[:,2]==0)&(G[:,3]==0)&(G[:,4]==0)&(G[:,5]==0)&(G[:,6]==0)&(G[:,7]==0)
grp('제안 구조',P);grp('제안·저변동 비중',P&(G[:,3]==1));grp('지난 구조',Z);grp('제안 구조인데 무작위로 고름',(G[:,1]==3)&np.isin(G[:,2],[1,2])&(G[:,4]>0)&(G[:,5]==1)&np.isin(G[:,6],[1,2,3,4])&(G[:,7]==1))
s0=np.flatnonzero(Y==Y[0]+5)[0];rg=np.random.default_rng(0)
def wf(pool,t):
    for how in('수익','수익÷낙폭'):
        for top in(1,20):
            o=[]
            for i in range(s0,len(Y)):
                k=yr<Y[i];E=np.cumprod(1+R[np.ix_(pool,k)],1);f=E[:,-1]**(52/k.sum())-1
                if how!='수익':f=f/np.maximum(-(E/np.maximum.accumulate(np.maximum(E,1),1)-1).min(1),.05)
                w=pool[np.argsort(-f)[:top]];o.append(R[np.ix_(w,yr==Y[i])].mean(0))
            v=np.concatenate(o);B=b[yr>=Y[s0]];q=52/len(v);E=np.cumprod(1+v);yo=np.array([np.prod(1+x)-1 for x in o]);l=np.log1p(yo)-np.log1p(By[s0:]);bs=(rg.choice(l,(1000,len(l))).sum(1)>0).mean()*100
            F=np.cumprod(1+B);rc=np.array([y>=2022 for y in Y[s0:]])
            print(f'{t} {how} {top}개: 수익 {(E[-1]**q-1)*100:.1f} 낙폭 {(E/np.maximum.accumulate(E)-1).min()*100:.0f} | 지수 {(F[-1]**q-1)*100:.1f}/{(F/np.maximum.accumulate(F)-1).min()*100:.0f} | 이긴 해 {(l>0).sum()}/{len(l)} · 재추출 {bs:.0f}% · 2022~ 누적 {(np.exp(np.log1p(yo)[rc].sum())-1)*100:.0f}% 대 {(np.exp(np.log1p(By[s0:])[rc].sum())-1)*100:.0f}%')
wf(np.flatnonzero(r),'전체');wf(np.flatnonzero(P),'제안');wf(np.flatnonzero(G[:,1]==3),'무작위 순서')
