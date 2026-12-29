# 대상 B: 팩터 구간 261개 × 교체 주기 5 — 규칙 없이 전액 매수한 주간 수익률. python curves_b.py KR|US 범위 P폴더 X폴더 출력
import sys;m,ui,p_,xd,out=sys.argv[1:6];sys.path.insert(0,__file__.rsplit('/',2)[0]+'/redesign');sys.argv=['',m,ui,'1',p_,xd]
from blank import *
U=x_['U'][:W];pk=np.zeros((W,O.shape[1]),'int32');cn=np.zeros(W,'int64');f3=np.zeros(3);R=[];K=[]
for i in range(22):
    for j in range(NB[i]):
        pk[:]=0
        for q in range(W):s=np.flatnonzero(B[i,q]==j);pk[q,:len(s)]=s;cn[q]=len(s)
        if cn.mean()<10:continue
        for r_ in RR:
            r=np.zeros(W);sim(pk,cn,0,0,r_,O,LC,last,t0,W,COST,r,f3);R.append(r.astype('float32'));K.append((I['F'][i],j,r_,f3[1],cn.mean()))
np.savez(out,R=np.array(R),b=b,dt=np.array(D[t0+1:],'datetime64[D]'));pd.DataFrame(K,columns=['f','j','R','inv','n']).to_parquet(out.replace('.npz','.parquet'));print(m,len(R),W,D[t0+1].date(),D[-1].date())
