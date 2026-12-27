# 느린 독립 구현과 대조 + 비정상 주간 수익 찾기
import sys,itertools,json,numpy as np,pandas as pd
m,out=sys.argv[1:3];z=np.load(f'{out}/P_{m}.npz');O,LC,M,dec,t0,D,sym=(z[k] for k in('O','LC','M','dec','t0','D','sym'));t0=int(t0);Z=np.load(f'{out}/Z_{m}.npy',mmap_mode='r');U=np.load(f'{out}/U_{m}.npy');I=np.load(f'{out}/I_{m}_0.npy');R=np.load(f'{out}/R_{m}_0.npy',mmap_mode='r')
SUB=[s for r in range(1,6) for s in itertools.combinations(range(Z.shape[1]),r)]
for q in np.random.default_rng(7).choice(len(I),6,replace=False):
    a,b,n,sq,H,st=I[q];fs=list(SUB[b]);X=Z[a][fs];h=np.isfinite(X).sum(0);s=np.where(U[a]&(h*2>=len(fs)),np.nan_to_num(X,nan=.5).mean(0)+np.arange(X.shape[2])*1e-9,np.nan)
    tot=[]
    for sl in range(H//4):
        cash,sh=1.,{};eq=[1.]
        for u in range(t0+1,LC.shape[0]):
            g=(u-t0-1)//4
            if (u-t0-1)%4==0 and g<len(dec) and (g==0 or g%(H//4)==sl):
                px=lambda j:O[u,j] if O[u,j]>0 else LC[u,j]
                val=cash+sum(k*px(j) for j,k in sh.items());p=[j for j in np.argsort(-np.nan_to_num(s[g],nan=-1),kind='stable')[:n] if np.isfinite(s[g,j]) and O[u,j]>0]
                w=np.sqrt(M[dec[g]][p]) if sq else np.ones(len(p));w=w/w.sum()*len(p)/n if len(p) else w;tg=dict(zip(p,w*val));tr=sum(abs(tg.get(j,0)-(sh[j]*px(j) if j in sh else 0)) for j in set(tg)|set(sh));f=1-.003*tr/val;cash=(val-sum(tg.values()))*f;sh={j:x*f/O[u,j] for j,x in tg.items()}
            eq.append(cash+sum(k*LC[u,j] for j,k in sh.items()))
        tot.append(np.diff(eq)/np.array(eq[:-1]))
    v=np.mean(tot,0);print(m,fs,n,sq,H,'최대 차이 %.6f'%abs(v-R[q]).max(),'누적 %.2f / %.2f'%(np.prod(1+v),np.prod(1+R[q].astype(float))))
x=pd.DataFrame(LC).pct_change(fill_method=None).to_numpy();x[:t0]=0;b=np.argwhere(x>3);print('주간 +300% 초과',len(b),[(str(D[i])[:10],sym[j],round(float(x[i,j]),1)) for i,j in b[:20]])
