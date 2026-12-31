# 수익 상위 전략 각각에 항목 하나를 더해 낙폭이 얼마나 줄어드나 (원래 담는 방법 + 옆 방법 6가지의 가운데)
src=open('b1.py').read().split("if __name__")[0];exec(src)
S=[q for q in K if q[0].startswith('수익')]+([q for q in KN if q[0] in('종합1','종합1 균등','긴수익1')] if m=='KR' else [q for q in K if q[0] in('종합2',)]+KN)
for n,q,w in S:
    q=[tuple(t) for t in q];o,c,wt,r=w;ws=list(dict.fromkeys([w]+[(o,min(max(c+d,1),5),wt,r) if c else w for d in(-1,1)]+[(o,c,wt,min(max(r+d,0),4)) for d in(-1,1)]+[(o,c,a,r) for a in(0,1,2) if a!=wt]))
    f=lambda t:R[t[1]][0] if t[0]=='C' else None
    T=[t for t in FT if t not in q and not(t[0]=='C' and f(t) in [f(x) for x in q]) and not(t[0] in 'SR' and any(x[0]==t[0] and x[1]==t[1] for x in q)) and not(t[0]=='S' and sum(x[0]=='S' for x in q)==2)]
    x=np.concatenate([run([(q+[t],y) for t in T[a:a+300] for y in ws]) for a in range(0,len(T),300)]).reshape(len(T),len(ws),-1);b={}
    for s in np.unique(x[:,0,14]):b[s]=run([(q,y) for y in ws],ms=int(s))
    bs=np.array([b[s] for s in x[:,0,14]]);dm=np.median(x[:,:,1]-bs[:,:,1],1);md=np.median(x[:,:,0],1);mm=np.median(x[:,:,1],1);h=np.median(x[:,:,12]*W/(W-x[:,:,14]),1);g=(dm>=5)&((x[:,:,0]>x[:,:,15]).mean(1)>.5)&(h>=4)
    b0=run([(q,y) for y in ws]);print('##',m,n,' + '.join(map(nm,q)),w,'원래',f1(b0[0]),'옆 방법 가운데',f'{np.median(b0[:,0]):.1f}/{np.median(b0[:,1]):.0f}','| 줄이는 항목',int(g.sum()),'/',len(T))
    k=np.flatnonzero(g)
    for t_,sc in(('낙폭 25% 이내에서 수익 큰 순',np.where(mm[k]>=-25,md[k],-99)),('수익÷낙폭',md[k]/np.maximum(-mm[k],1))):
        print('  ',t_,'; '.join(f'{nm(T[i])} 원래방법 {f1(x[i,0])} 가운데 {md[i]:.1f}/{mm[i]:.0f} 5년 {np.median(x[i,:,2]):.0f}' for i in k[np.argsort(-sc)][:4] if sc[list(k).index(i)]>-99),flush=True)
