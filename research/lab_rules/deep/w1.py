exec(open('core.py').read())
# ---- 3 보유 기록
src=open(G+'sim3.py').read();src=src.replace("cost,resume,eq,I,X):","cost,resume,eq,I,X,UH):").replace("        nh=k;eq[t]=v;","        for q_ in range(k):UH[t,ids[q_]]=u[ids[q_]]\n        nh=k;eq[t]=v;")
a=src.index('@nb.njit\ndef sim(');b=src.index('@nb.njit\ndef score');ns=dict(Z.__dict__);exec(src[a:b],ns);simu=ns['sim']
F_=np.nan_to_num(z['F'].astype(float));Fp=np.vstack([F_[:1],F_[:-1]])
def held(it,w,cap=0):
    PP,o,r=spec(it,w);r=r.copy();r[12]=cap or r[12];I,X=Z.buf(N);e=np.empty(W);UH=np.zeros((W,N));simu(A,PP,PP,o,-1,-1,od[r[0]],r[1:],D,cost,1,e,I,X,UH);return e,UH

for n,it,w in [KN[0]]:
    for cap in(0,2):
        e,UH=held(it,w,cap);V=UH*F_/e[:,None];mx=V.max(1);cnt=(V>0).sum(1);k=cnt>0;top=np.sort(V,1)[:,::-1]
        rb=np.flatnonzero(k&~np.r_[False,k[:-1]]);y=np.r_[rb]
        print('상한',cap,f'{met(e[None],np.array([0]),ix,ye)[0][:2]}','보유 주',k.sum(),'1위 비중 중앙',np.median(mx[k]).round(3),'최대',mx.max().round(3),str(z['D'][mx.argmax()])[:10],'상위3 합 중앙',np.median(top[k,:3].sum(1)).round(3),'1위 40%초과 주 비율',(mx[k]>.4).mean().round(2),'종목 중앙',np.median(cnt[k]),'새로 담은 주 1위 비중',mx[rb].round(2),'투자비중 중앙',np.median(V.sum(1)[k]).round(2))
