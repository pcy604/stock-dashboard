# 구간에 드는 종목을 그 주 첫 거래일 시가에 사서 h주 뒤 시가에 팔 때의 평균 수익률(비용 전). 매주 사 본 결과의 평균. python hold_ret.py KR|US 범위 P폴더 X폴더 출력
import sys;m,ui,p_,xd,out=sys.argv[1:6];sys.argv=['',m,ui,'1',p_,xd]
from blank import *
H=(1,2,4,8,13,26,52,104);LF=pd.DataFrame(np.where(LC>0,LC,np.nan)).ffill().to_numpy();PX=np.where(O>0,O,LF);U=x_['U'];rows=[];ixo=z['ix'];import os;MW=np.nan_to_num(np.load(os.environ['MCAP']).astype(float))[t0:t0+W] if os.environ.get('MCAP') else None     # MCAP=시총표 이면 사는 주에 알 수 있는 시총대로 나눠 산다
def add(f,j,msk):
    c=0
    for h in H:
        n=W-h;a=PX[t0+1:t0+1+n];e=PX[t0+1+h:t0+1+h+n];ok=msk[:n]&(O[t0+1:t0+1+n]>0)&np.isfinite(e);wt=ok*1. if MW is None else ok*MW[:n];k=wt.sum(1);r=(wt*np.where(ok,e/np.where(a>0,a,1)-1,0)).sum(1);v=k>0;kc=ok.sum(1)
        if v.sum()<260:continue
        y=r[v]/k[v];w=yr[:n][v];g=lambda s:y[s].mean()*100 if s.sum()>=100 else np.nan;ib=(ixo[t0+h:t0+h+n]/ixo[t0:t0+n]-1)[v];rows.append((f,j,h,y.mean()*100,(y>0).mean()*100,kc[v].mean(),g(w<2016),g(w>=2016),ib.mean()*100,*((lambda q:ib[q].mean()*100 if q.sum()>=100 else np.nan)(q) for q in (w<2016,w>=2016)),(wt.max(1)[v]/k[v]).mean()*100))
add('전체',0,U[:W])
for h in H:n=W-h;r=ixo[t0+h:t0+h+n]/ixo[t0:t0+n]-1;rows.append(('지수',0,h,r.mean()*100,(r>0).mean()*100,0,0,0,r.mean()*100,0,0,0))
for i in range(len(I['F'])):
    for j in range(NB[i]):add(I['F'][i],j,(B[i]==j)[:W])
pd.DataFrame(rows,columns=['f','j','R','ret','win','hold','a','b','ix','ia','ib','top']).to_parquet(out)
# 손 검산: 첫 팩터의 구간 하나(PER 100 이상, 신호는 흑자 전환), 무작위 한 주를 종목별로 직접
g=np.random.default_rng(3);J=21 if NB[0]>21 else 0;q=int(g.integers(300,W-60));s=[k for k in np.flatnonzero(B[0,q]==J) if O[t0+1+q,k]>0];v=[(O[t0+5+q,k] if O[t0+5+q,k]>0 else LF[t0+5+q,k])/O[t0+1+q,k]-1 for k in s];a=np.where((B[0,q]==J)&(O[t0+1+q]>0),PX[t0+5+q]/np.where(O[t0+1+q]>0,O[t0+1+q],1)-1,np.nan);print(m,ui,'검산',D[t0+1+q].date(),len(s),round(np.nanmean(v)*100,4),round(np.nanmean(a)*100,4))
