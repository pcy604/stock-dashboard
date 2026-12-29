# 52주 신고가 검산: 지도 계산과 따로, 주가표에서 직접
import numpy as np,pandas as pd,json
S='/tmp/claude-0/s/669558434916/scratchpad/';z=np.load(S+'rw/P_KR.npz');U=np.load(S+'rr/X_KR_2.npz')['U'];O,LC=z['O'],z['LC'];t0=int(z['t0']);n=len(U);C=np.where(LC>0,LC,np.nan);F=pd.DataFrame(C).ffill()
hi=F.rolling(52,min_periods=52).max().to_numpy();N=np.isfinite(C)&(C>=hi);nh=N[t0:t0+n]&U
prev=pd.DataFrame(N.astype(float)).shift(1).rolling(26,min_periods=1).max().fillna(0).to_numpy()[t0:t0+n]>0
F=F.to_numpy();ix=z['ix'];print('주당 신고가 종목 수',nh.sum(1).mean().round(1),'신고가 비율',round(nh.sum()/U.sum()*100,1))
R={}
for h in(1,4,13,26,52,104):
    w=n-h-1;a=O[t0+1:t0+1+w];e=np.where(O[t0+1+h:t0+1+h+w]>0,O[t0+1+h:t0+1+h+w],F[t0+1+h:t0+1+h+w]);r=np.where(a>0,e/np.where(a>0,a,1)-1,np.nan)
    def m(k):
        x=np.where(k[:w],r,np.nan);c=np.isfinite(x).sum(1);return np.nanmean(x[c>0],axis=1).mean()*100
    R[h]={'전 종목':m(U),'신고가':m(nh),'26주 만의 첫 신고가':m(nh&~prev),'연속 신고가':m(nh&prev),'안 함':m(U&~nh),'신고가 종목별 중앙값':np.nanmedian(np.where(nh[:w],r,np.nan))*100,'신고가 이긴 비율':np.nanmean(np.where(nh[:w]&np.isfinite(r),r>0,np.nan))*100}
print(pd.DataFrame(R).round(1).to_string())
