# 후보B를 따로 짠 단순 계산기로 대조 + 해마다 성적 + 다음 신호
exec(open('core.py').read());st=z['st'].astype(bool);n,q,w=K[1];X=q[0][1];f=np.unpackbits(A[X].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);co=st[q[1][1]];kb=st[q[2][1]];O,F_,dead,C_=z['O'],z['F'],z['dead'],z['C']
def naive(cost=cost,extra=False):
    cash=1.;H={};eq=[1.];tgt=None;prev=1.;orders=None
    for t in range(W):
        if orders is not None:
            sells=[j for j in H if j not in orders];E0=eq[-1]
            for j in sells:
                if O[t,j]>0:cash+=H.pop(j)*O[t,j]*(1-cost)
            for j in list(H):
                if j in orders and O[t,j]>0:
                    v=H[j]*O[t,j];d=orders[j]*E0-v
                    if d<0:H[j]+=d/O[t,j];cash-=d*(1-cost)
            need={j:orders[j]*E0-H.get(j,0)*O[t,j] for j in orders if O[t,j]>0};need={j:v for j,v in need.items() if v>E0*1e-4};T=sum(need.values())*(1+cost);sc=min(1,cash/T) if T>0 else 1
            for j,v in need.items():H[j]=H.get(j,0)+v*sc/O[t,j];cash-=v*sc*(1+cost)
            orders={j:1 for j in H} if False else None
        for j in list(H):
            if dead[t,j] and not C_[t,j]>0:cash+=H.pop(j)*F_[t,j]*(1-cost)
        eq.append(cash+sum(u*F_[t,j] for j,u in H.items()));g=0. if co[t] else .5 if kb[t] else 1.
        if t%52==0 or g!=prev:
            pk=[j for j in od[0,t] if j>=0 and f[t,j]][:10];orders={j:g/len(pk) if g/len(pk)<=.1 else .1 for j in pk} if g>0 else {}
        prev=g
    return np.array(eq[1:])
e=naive();y=(W-1)/PY;print('따로 짠 계산',round((e[-1]**(1/y)-1)*100,1),round((e/np.maximum.accumulate(e)-1).min()*100,1));v,E=run([(q,w,2)],eq=True);print('빠른 계산기',f1(v[0]),'주간 수익 상관',np.corrcoef(np.diff(np.log(e)),np.diff(np.log(E[0])))[0,1].round(3))
for k,nn in((0,'A'),(1,'B'),(2,'C')):
    E=run([(K[k][1],K[k][2],2)],eq=True)[1][0];p=0;o=[]
    for k_ in ye:o.append(f'{yrs[k_]} {(E[k_]/E[p]-1)*100:+.0f}({(ix[k_]/ix[p]-1)*100:+.0f})');p=k_
    print(nn,' '.join(o))
g=np.where(co,0,np.where(kb,.5,1));print('현금 비율',(g==0).mean().round(2),'절반',(g==.5).mean().round(2),'전부',(g==1).mean().round(2),'현금 기간 길이(주)',[len(x) for x in ''.join('c' if a==0 else ' ' for a in g).split()])
