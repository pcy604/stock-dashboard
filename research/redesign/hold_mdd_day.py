# 보유하는 동안의 최대 낙폭을 **매일 종가**로 잰다(2026-12-29 — 전에는 주 첫 거래일 시가만 봐서 1주 보유는 산 날과 판 날 두 점뿐이었고 중앙값이 0 이었다).
# 사는 주 첫 거래일 시가 → 보유하는 동안의 매일 종가 → 파는 주 첫 거래일 시가. 수익률은 hold_mdd.py 와 같다(검산).
# python hold_mdd_day.py KR|US 범위 P폴더 X폴더 시총표 일봉폴더 지수일봉 출력
import sys;m,ui,p_,xd,mc,dd,ixd,out=sys.argv[1:9];sys.argv=['',m,ui,'1',p_,xd]
from blank import *
H=np.array((1,2,4,8,13,26,52,104));LF=pd.DataFrame(np.where(LC>0,LC,np.nan)).ffill().to_numpy();PX=np.where(O>0,O,LF)[t0+1:t0+1+W].T.copy();DW=pd.DatetimeIndex(D[t0+1:t0+1+W]);sym=list(z['sym']);N=len(sym)
MW=np.nan_to_num(np.load(mc).astype(float))[t0:t0+W];OK=O[t0+1:t0+1+W]>0;ixw=np.asarray(z['ix'],float)[t0:t0+W];DI=pd.DatetimeIndex(D[t0:t0+W])
I_=pd.read_parquet(ixd);I_=I_[np.isfinite(I_.close)&(I_.close>0)]
days=pd.DatetimeIndex(I_.index.values.astype('datetime64[ns]'));days=days[(days>=DW[0])&(days<DW[-1]+pd.Timedelta(days=7))];wk=DW.searchsorted(days,side='right')-1
ws=np.searchsorted(wk,np.arange(W+1)).astype(np.int64)+np.arange(W+1);T=int(ws[-1]);pos=np.arange(len(days))+wk+1        # 한 줄 = [시가, 종가, 종가, …] 을 주마다 이어 붙인 것
R1=np.full((N,T),np.nan,'float32');R1[:,ws[:-1]]=1.;ds=pd.Series(pos,index=days);bad=0
def put(j,dt,op,cl):
    global bad
    w=DW.searchsorted(dt,side='right')-1;k=(w>=0)&(dt<=days[-1]);w,op,cl,dt=w[k],op[k],cl[k],dt[k]
    if not len(w):return
    fo=np.maximum.accumulate(np.where(np.r_[True,w[1:]!=w[:-1]],np.arange(len(w)),0));p=ds.reindex(dt).to_numpy();g=np.isfinite(p);r=cl/op[fo];x=(r<.2)|(r>5);bad+=int(x.sum());g&=~x;R1[j,p[g].astype(int)]=r[g]
if m=='KR':
    d=pd.concat([pd.read_parquet(f'{dd}/px-{y}.parquet',columns=['Code','Open','Close','Volume','ChangesRatio','Date']) for y in range(2004,2027)]);d=d[d.Code.isin(set(sym))&(d.Volume>0)&(d.Open>0)&(d.Close>0)];d['Date']=pd.to_datetime(d.Date);d=d.sort_values(['Code','Date']);ix={s:i for i,s in enumerate(sym)}
    for s,g in d.groupby('Code',sort=False):a=np.cumprod(1+np.clip(g.ChangesRatio.to_numpy(float),-99,None)/100);put(ix[s],pd.DatetimeIndex(g.Date),a*g.Open.to_numpy(float)/g.Close.to_numpy(float),a)
else:
    for j,s in enumerate(sym):
        p=f'{dd}/{s}.npz'
        if os.path.exists(p):
            q=np.load(p);dt=pd.DatetimeIndex(pd.to_datetime(q['t'],unit='s')-pd.Timedelta(hours=5)).normalize();k=np.isfinite(q['open'])&np.isfinite(q['close'])&(q['open']>0)&(q['close']>0);f=q['adj'][k]/q['close'][k];put(j,dt[k],q['open'][k]*f,q['adj'][k])
have=np.isfinite(R1).sum();R1=pd.DataFrame(R1.T).ffill().to_numpy('float32').T          # 거래가 없던 날 = 바로 앞 값(주가 바뀌면 시가 1 부터 다시)
cv=np.isfinite(R1[:,ws[:-1]+1])[OK.T&x_['U'][:W].T].mean();wi=np.repeat(np.arange(W),np.diff(ws));Y=np.where(np.isfinite(PX),PX,0)[:,wi].astype('float32')*R1;del R1
iw=pd.Series(np.r_[I_.close.to_numpy(float)],index=pd.DatetimeIndex(I_.index.values.astype('datetime64[ns]')))
# 지수: 주간 배당 포함 값(ix) 사이를 그 주의 매일 종가 비율로 잇는다
IXW=ixw;fd=np.searchsorted(iw.index,DW);base=np.asarray(z['px'],float)[t0:t0+W]          # 주간 지수 = 사기 직전 주의 종가
print(m,'주간 지수가 직전 주 마지막 종가와 다른 정도(%) 중간·최대',*(round(float(f(abs(base/iw.to_numpy()[fd-1]-1))*100),4) for f in(np.median,np.max)));IY=np.empty(T);IY[ws[:-1]]=1.;IY[pos]=iw.reindex(days).to_numpy()/base[wk];IY=IY*IXW[wi]
@nb.njit(parallel=True,fastmath={'contract','reassoc','nsz','arcp'})
def go(C,nb_,Y,PX,OK,MW,IY,ws,W,H):
    R=np.full((2,nb_,W,8,2),np.nan);X=np.full((W,8),np.nan);S=PX.shape[0]
    for q in nb.prange(W):
        L=min(104,W-1-q);a0=ws[q];M_=ws[q+L]-a0+1;V=np.zeros((2,nb_,M_));K=np.zeros((2,nb_))
        for s in range(S):
            c=C[q,s]
            if c<0 or c>=nb_ or not OK[q,s]:continue
            a=1/PX[s,q];g=MW[q,s]*a;K[0,c]+=1;K[1,c]+=MW[q,s];y=Y[s,a0:a0+M_];v0=V[0,c];v1=V[1,c]
            for k in range(M_):v0[k]+=y[k]*a;v1[k]+=y[k]*g
        for w in range(3):
            for c in range(nb_ if w<2 else 1):
                if w<2 and K[w,c]<=0:continue
                v=V[w,c] if w<2 else IY[a0:a0+M_];pk=v[0];d=0.;h=0
                for k in range(1,M_):
                    if h<8 and H[h]<=L and k==ws[q+H[h]]-a0:                    # 파는 날 = 그 주 첫 거래일 시가
                        e=min(d,v[k]/max(pk,v[k])-1)
                        if w<2:R[w,c,q,h,0]=v[k]/v[0]-1;R[w,c,q,h,1]=e
                        else:X[q,h]=e
                        h+=1
                    pk=max(pk,v[k]);d=min(d,v[k]/pk-1)
    return R,X
rows=[];IR=np.full((W,8),np.nan)
for a,h in enumerate(H):IR[:W-h,a]=ixw[h:]/ixw[:-h]-1
def add(f,C,n):
    R,X=go(C.astype(np.int64),n,Y,PX,OK,MW,IY,ws,W,H)
    for w in range(2):
        for j in range(n):
            for a,h in enumerate(H):
                v=np.isfinite(R[w,j,:,a,0])
                if v.sum()>=260:rows.append((f,j,h,w,R[w,j,v,a,0].mean()*100,R[w,j,v,a,1].mean()*100,X[v,a].mean()*100,R[w,j,v,a,1].min()*100,np.median(R[w,j,v,a,0])*100,np.median(R[w,j,v,a,1])*100,np.median(IR[v,a])*100,np.median(X[v,a])*100))
    return X
if __name__=='__main__':
    X=add('전체',np.where(x_['U'][:W],0,-1),1)
    for a,h in enumerate(H):v=np.isfinite(X[:,a]);rows+=[('지수',0,h,w,(ixw[h:]/ixw[:-h]-1).mean()*100,X[v,a].mean()*100,X[v,a].mean()*100,X[v,a].min()*100,np.median(IR[v,a])*100,np.median(X[v,a])*100,np.median(IR[v,a])*100,np.median(X[v,a])*100) for w in(0,1)]
    for i in range(len(I['F'])):add(I['F'][i],B[i][:W],NB[i])
    d=pd.DataFrame(rows,columns=['f','j','R','w','ret','mdd','dx','mx','ret_m','mdd_m','ix_m','dx_m']);d.to_parquet(out)
    i=I['F'].index('pbr') if 'pbr' in I['F'] else I['F'].index('52주신고가');J=1 if 'pbr' in I['F'] else 0;q=400;s=np.flatnonzero((B[i,q]==J)&OK[q]);p=Y[s,ws[q]:ws[q+52]+1]/PX[s,q][:,None];v=p.astype(float).mean(0);x=(v/np.maximum.accumulate(v)-1).min();R,_=go(B[i][:W].astype(np.int64),NB[i],Y,PX,OK,MW,IY,ws,W,H)
    print(m,'검산',len(s),round(x*100,4),round(R[0,J,q,6,1]*100,4),'대상 종목 중 일봉이 있는 비율',round(float(cv),4),'버린 값',bad,'거래일',len(days));print(d[d.f.isin(['전체','지수'])&(d.w==0)][['f','R','ret','mdd','mdd_m']].round(2).to_string())
