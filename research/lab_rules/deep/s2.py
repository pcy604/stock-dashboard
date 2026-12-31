# 원인: 한 주 차이로 무엇이 달라지나 — 고른 종목이 얼마나 겹치고, 수익이 어느 종목에서 갈렸나
exec(open('core.py').read());s=open('a2.py').read();a=s.index('# ---- 3 보유 기록');b=s.index('def drop(');exec(s[a:b])
f=lambda i:np.unpackbits(A[i].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool)
for n,it,w in [q for q in K if q[0][:2]=='수익']+[q for q in K if q[0][:2]=='낙폭']:
    M=np.ones((W,N),bool)
    for t in it:
        if t[0]=='C':M&=f(t[1])
    c=int(np.where(spec(it,w)[0]>=0,S0[spec(it,w)[0]],0).max());cnt=M[c:].sum(1);g=[]
    for d in(1,4,13):x=M[c:-d];y=M[c+d:];g.append((x&y).sum()/max(x.sum(),1))
    e,UH=held(it,w);V=UH*F_;EP=np.r_[1.,e[:-1]];UP=np.vstack([np.zeros((1,N)),UH[:-1]]);pl=np.nan_to_num(UP*(F_-Fp)/EP[:,None]);q=pl.sum(0);r=np.argsort(-q)[:3];T=[]
    for j in r:
        h=np.flatnonzero(UH[:,j]>0);st_=[h[0]]+[y for x,y in zip(h[:-1],h[1:]) if y-x>1];t0=max(st_,key=lambda t:pl[t:t+60,j].sum());sd=t0-1     # 고른 주 = 산 주의 전 주
        ok=[int(M[sd+d,j]) for d in(-2,-1,0,1,2,4) if 0<=sd+d<W];T.append((round(float(q[j]/q.sum()),2),str(z['D'][t0])[:10],f'{F_[min(t0+50,W-1),j]/z["O"][t0,j]:.1f}배',ok,f'비중 {V[t0,j]/e[t0]:.0%}'))
    print(n,'조건에 맞는 종목 수 가운데',int(np.median(cnt)),'최소',int(cnt.min()),'| 1주·4주·13주 뒤에도 조건에 남는 비율',[f'{x:.0%}' for x in g],'| 많이 번 종목(몫, 산 주, 1년 뒤, 전후 -2·-1·0·+1·+2·+4주에 조건에 맞았나)',T,flush=True)
