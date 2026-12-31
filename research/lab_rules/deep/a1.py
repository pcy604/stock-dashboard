exec(open('/tmp/claude-0/s/669558434916/scratchpad/gr/dp/core.py').read())
v,E=run([(i,w) for _,i,w in K],eq=True);st=z['st'].astype(bool);on=lambda g,t:st[g,t] if g<nS else ~st[g-nS,t]
def timed(sigs,s):                                       # 신호만 지수에: 금요일 상태로 다음 주 비중. 비용은 바뀔 때만
    e=np.ones(W);p=1.
    for t in range(1,W):
        x=1.
        for _,g,a in sigs:
            if on(g,t-1):x=min(x,{1:1.,2:.5,3:0.}[a])
        e[t]=e[t-1]*(1+x*(ix[t]/ix[t-1]-1))*(1-abs(x-p)*cost);p=x
    return met(e[None],np.array([s]),ix,ye)[0]
if __name__=='__main__':
    print('현재 신호',str(z['D'][-1])[:10])
    for (n,it,w),x in zip(K,v):
        one=[run([([t],w)],ms=int(x[14]))[0] for t in it];sg=[t for t in it if t[0]=='S' and t[2]>1];t=timed(sg,int(x[14])) if sg else None
        r=lambda q:q[0]/max(-q[1],1);ok=all(r(x)>r(o) for o in one) and (t is None or (x[0]>t[0] and r(x)>r(t)))
        print(n,'|',' + '.join(map(nm,it)),w,'| 함께',f1(x),'| 하나씩',' , '.join(f'{nm(a)} {f1(o)}' for a,o in zip(it,one)),'| 신호만 지수',f1(t) if t is not None else '-','| 지수',f'{x[15]:.1f}/{x[16]:.0f}','| 1통과' if ok else '| 1탈락','| 지금',[bool(on(a[1],W-1)) for a in it if a[0]=='S'])
