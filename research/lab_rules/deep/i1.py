src=open('a4.py').read().split("print(pd.DataFrame")[0];exec(src);src=open('a1.py').read().split("if __name__")[0].split("\n",3)[3]
st=z['st'].astype(bool);on=lambda g,t:st[g,t] if g<nS else ~st[g-nS,t]
i=src.index('def timed') if 'def timed' in src else 0
exec(open('a1.py').read()[open('a1.py').read().index('def timed'):open('a1.py').read().index("if __name__")])
def sign(yy=yn,k=12,lag=45):
    y=yy.dropna();r=yy.rolling(k,min_periods=k-1).mean().reindex(y.index);s=(y>r).astype(float);s.index=s.index+pd.Timedelta(days=lag);return s.reindex(fri,method='ffill').fillna(0).astype(bool).to_numpy()
P0=np.load('px_raw.npy')
def masked(ok):
    B=A.copy();q=np.zeros((W,B.shape[2]*64),bool);q[:,:N]=ok;return B&np.packbits(q,axis=1,bitorder='little').view('uint64')[None]
kr=SN.index('한국 10년 금리 12개월 평균 위');kx=fr('IRLTLT01KRM156N');print('한국 10년 금리 지금',bool(st[kr,-1]),'마지막',str(kx.index[-1])[:7],kx.tail(3).tolist(),'12개월 평균',round(kx.tail(12).mean(),2),'근원 신호 지금(12-07주)',bool(st[row,-1]))
f=np.unpackbits(A[C('opm_chg','80~90%')[1]].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);o0=[j for j in od[0,-1] if j>=0 and f[-1,j]][:10];print('조건 맞는 큰 순 10종목 1주 값(만원)',np.sort((P0[-1,o0]/1e4).round(1)))
for n,q,w in K[:3]:
    L=[(q,w,2)];b=run(L)[0];print('##',n,'상한10% 원비용',f1(b),f'5년 {b[2]:.1f}/{b[3]:.0f} 3년 {b[4]:.1f}/{b[5]:.0f} 지수 5년 {b[17]:.1f}/{b[18]:.0f} 3년 {b[19]:.1f}/{b[20]:.0f} 투자 {b[11]:.2f} 매도 {b[10]:.0f} 5년보유승률 {b[9]:.2f}')
    print(' 하나씩 뺌',[(nm(t),f1(run([([x for x in q if x!=t],w,2)])[0])) for t in q],'신호만 지수',f1(timed([t for t in q if t[0]=='S'],0)))
    rg=np.random.default_rng(3);e=np.array([go(L,sign(yn+pd.Series(rg.normal(0,.1,len(yn)),yn.index)))[0] for _ in range(20)]);print(' +4주',f1(go(L,sign(lag=73))[0]),'소수1자리',f1(go(L,sign(yn.round(1)))[0]),'±0.1 가운데',f'{np.median(e[:,0]):.1f}/{np.median(e[:,1]):.0f}','나쁜쪽',f'{np.quantile(e[:,0],.1):.1f}/{np.quantile(e[:,1],.1):.0f}')
    print(' 1주 값 제한',[(f'{l/1e4:.0f}만',f1(run(L,A=masked(P0<=l))[0])) for l in(1e6,5e5,3e5,2e5,1e5)],flush=True)
