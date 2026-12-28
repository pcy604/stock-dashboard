# MCAP=파일 이면 같은 금액 대신 시총 비중으로 산다.
# 팩터 구간 하나 × 투자 기간: 구간 안 종목을 같은 금액으로 전부 사서 1~104주마다 교체. python horizon.py KR|US 범위 P폴더 X폴더 출력parquet
import sys;m,ui,p_,xd,out=sys.argv[1:6];sys.argv=['',m,ui,'1',p_,xd]
from blank import *
H=(1,2,4,8,12,26,52,104);K=np.load(f'{xd}/K_{m}_{ui}.npy',mmap_mode='r');k22=np.where(np.isfinite(K[22]),K[22],9.);A22=np.argsort(k22,axis=1,kind='stable').astype('int32');C22=(k22<9).sum(1);del K
pk=np.empty((W,A22.shape[1]),'int32');cn=np.zeros(W,'int64');r=np.zeros(W);f3=np.zeros(3);rows=[];T=time.time()
# 비교: 같은 범위 전부를 같은 금액으로(팩터 없음)
EW={};EF={}
for R in H:
    for q in range(W):c=C22[q];pk[q,:c]=A22[q,:c];cn[q]=c
    sim(pk,cn,0,0,R,O,LC,last,t0,W,COST,r,f3);EW[R]=r.copy();EF[R]=f3.copy()
cg=lambda x:(np.prod(1+x)**(52/len(x))-1)*100
def add(i,j,R,r):
    s0=int(np.flatnonzero(cn>0)[0]);s=np.arange(W)>=s0;d=dict(f=I['F'][i] if i>=0 else '전체',j=j,R=R,hold=f3[0]*W/(W-s0),turn=f3[2]*W/(W-s0),s0=s0)
    for nm,k in(('all',s),('a',s&(yr<2016)),('b',s&(yr>=2016)),('c',s&(yr>=2022))):
        if k.sum()>=150:d.update({f'{nm}':cg(r[k]),f'{nm}_ix':cg(b[k]),f'{nm}_ew':cg(EW[R][k])})
    y=np.array([np.prod(1+r[yr==a])-np.prod(1+EW[R][yr==a]) for a in np.unique(yr[s])]);d['win']=(y>0).mean()*100;rows.append(d)
for R in H:f3[:]=EF[R];add(-1,0,R,EW[R])
for i in range(22):
    for j in range(NB[i]):
        if baskets(B,np.array([i]),np.array([j]),A22,C22,pk,cn)==0:continue
        for R in H:
            if (cn>0).sum()<260:continue
            sim(pk,cn,0,0,R,O,LC,last,t0,W,COST,r,f3);add(i,j,R,r)
d=pd.DataFrame(rows);d.to_parquet(out);print(m,ui,I['name'],len(d),'초',round(time.time()-T));print(d[d.f=='전체'][['R','all','all_ix','a','b','c','c_ix','hold','turn']].round(1).to_string())
