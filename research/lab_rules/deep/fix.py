# 신호가 고쳐진 쌍: 쌍마다 남겨 둔 전략을 새 신호로 다시 재고, 위쪽 쌍은 335가지 전부 다시 잰다
exec(open('chk.py').read().split('v=np.concatenate(V)')[0].replace("remeas.py","remeas2.py"))
fx={tuple(p) for p in np.load(f'fx_{m}.npz')['P'].tolist()};v0=np.concatenate(V).astype(float);i0=np.concatenate(I);bad=np.array([tuple(p) in fx for p in P]);kp=~bad[i0//335]
def runL(L):                                             # L=[(p,way)]
    sp=[spec(p) for p,_ in L];PP=np.array([s[0] for s in sp]);r=np.array([s[2] for s in sp]);r[:,:4]=[w for _,w in L];n=len(L);s=np.where(PP>=0,S0[PP],0).max(1);o=np.zeros((n,6));E=np.zeros((n,W));Z.run(A,PP,PP,np.array([s_[1] for s_ in sp]),np.full((n,2),-1),od,r,D,cost,1,s,ye,o,np.full((n,NY),np.nan),np.zeros((n,NY)),E);v=met(E,s,ix,ye);im={int(q):met(ix[None],np.array([q]),ix,ye)[0] for q in np.unique(s)};return np.column_stack([v,o[:,2:],s,np.array([im[int(q)] for q in s])[:,:6]])
j=np.flatnonzero(~kp);L=[(P[i0[x]//335],WY[i0[x]%335]) for x in j];nv=np.concatenate([runL(L[a:a+4000]) for a in range(0,len(L),4000)]);k=(nv[:,10]>=30)&(nv[:,12]>=5)&(nv[:,7]>=8);nv=nv[k];ni=i0[j][k];print(m,'다시 잰 전략',len(j),flush=True)
be=nv[:,0]>nv[:,15];ra=nv[:,0]/np.maximum(-nv[:,1],1);T=set()
for s in(nv[:,0],np.where(be,nv[:,1],-999),np.where(be,ra,-999),np.where(be&(nv[:,14]<60),ra,-999),np.where(nv[:,14]<60,nv[:,0],-999)):
    c=0;u=set()
    for x in np.argsort(-s):
        u.add(int(ni[x]//335))
        if len(u)>=40:break
    T|=u
L=[(P[q],w) for q in sorted(T) for w in WY];I2=np.array([q*335+a for q in sorted(T) for a in range(335)]);v2=np.concatenate([runL(L[a:a+4000]) for a in range(0,len(L),4000)]);k=(v2[:,10]>=30)&(v2[:,12]>=5)&(v2[:,7]>=8)
np.savez(f'fin_{m}.npz',v=np.concatenate([v0[kp],nv,v2[k]]).astype('float32'),i=np.concatenate([i0[kp],ni,I2[k]]));print('335가지 다시',len(T))
