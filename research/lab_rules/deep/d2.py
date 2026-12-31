# 한국 종합1: 실제로 살 수 있나 — 시가 갭, 실제 주가 상한
exec(open('core.py').read());import pandas as pd,glob
cand=[('종합1 시총비중 상한10%',KN[0][1],(0,2,1,4),2),('균등10종목 1년',KN[0][1],(0,2,0,4),2),('균등10종목 반년',KN[0][1],(0,2,0,3),2),('균등10종목 13주',KN[0][1],(0,2,0,2),2),('균등20종목 1년',KN[0][1],(0,3,0,4),2)]
sy=list(z['sym']);Dd=pd.to_datetime(z['D']);PX=np.full((W,N),np.nan,'float32');ix_={s:i for i,s in enumerate(sy)}
for p in sorted(glob.glob('../bot/px-*.parquet')):
    d=pd.read_parquet(p,columns=['Code','Close','Date'],filters=[('Code','in',sy)]);d['t']=Dd.searchsorted(pd.to_datetime(d.Date),'right')-1;d['j']=d.Code.map(ix_);d=d[(d.t>=0)].sort_values('Date').drop_duplicates(['j','t'],keep='last');PX[d.t.to_numpy(),d.j.to_numpy()]=d.Close
PX=pd.DataFrame(PX).ffill(limit=4).to_numpy();np.save('px_raw.npy',PX.astype('float32'));print('주가 있는 칸',np.isfinite(PX).mean().round(2))
def masked(ok):
    B=A.copy();q=np.zeros((W,B.shape[2]*64),bool);q[:,:N]=ok;q=np.packbits(q,axis=1,bitorder='little').view('uint64');return B&q[None]
for n,i,w,c in cand:
    out=[]
    for lim in(None,1e6,5e5,3e5,2e5,1e5,5e4):
        v=run([(i,w,c)],A=A if lim is None else masked(PX<=lim),cost=.005)[0];out.append(f"{'없음' if lim is None else f'{lim/1e4:.0f}만'} {f1(v)}")
    print(n,'| 1주 값이 이 이하만:',' '.join(out))
O_,C_=z['O'].astype(float),z['C'].astype(float);Cp=pd.DataFrame(np.where(C_>0,C_,np.nan)).ffill().shift(1).to_numpy();gap=O_/Cp-1
f=np.unpackbits(A[KN[0][1][0][1]].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);g=gap[1:][f[:-1]];g=g[np.isfinite(g)];print('조건 종목 월요일 시가 갭 +10% 넘음',(g>.1).mean().round(4),'하한가급 -14%',(g<-.14).mean().round(4));print('조건 종목 수(주별) 최소/중앙',np.sort(f[:-1].sum(1))[[10,W//2]],'지금',f[-1].sum())
