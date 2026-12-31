exec(open('/tmp/claude-0/s/669558434916/scratchpad/gr/dp/core.py').read())
import re as _r
base,EB=run([(i,w) for _,i,w in K],eq=True);OUT={}
# ---- 3 보유 기록
src=open(G+'sim3.py').read();src=src.replace("cost,resume,eq,I,X):","cost,resume,eq,I,X,UH):").replace("        nh=k;eq[t]=v;","        for q_ in range(k):UH[t,ids[q_]]=u[ids[q_]]\n        nh=k;eq[t]=v;")
a=src.index('@nb.njit\ndef sim(');b=src.index('@nb.njit\ndef score');ns=dict(Z.__dict__);exec(src[a:b],ns);simu=ns['sim']
F_=np.nan_to_num(z['F'].astype(float));Fp=np.vstack([F_[:1],F_[:-1]])
def held(it,w,cap=0):
    PP,o,r=spec(it,w);r=r.copy();r[12]=cap or r[12];I,X=Z.buf(N);e=np.empty(W);UH=np.zeros((W,N));simu(A,PP,PP,o,-1,-1,od[r[0]],r[1:],D,cost,1,e,I,X,UH);return e,UH
def drop(js,A=A):
    B=A.copy()
    for j in js:B[:,:,j>>6]&=~np.uint64(1<<(int(j)&63))
    return B
# ---- 4 순서
rg=np.random.default_rng(1);KM=od.shape[2];cn=(od[0]>=0).sum(1);OR=np.full((20,W,KM),-1,od.dtype)
for g in range(20):
    for t in range(W):OR[g,t,:cn[t]]=rg.permutation(od[0,t,:cn[t]])
ODX=np.concatenate([od,OR]);ON={0:'시총큰',1:'시총작은',3:'PER낮은',4:'PBR낮은',5:'ROE높은',6:'신고가'}
# ---- 5 옆 칸
def neigh(it,w):
    v=[]
    for q,t in enumerate(it):
        if t[0]=='C':
            f=R[t[1]][0]
            for d in(-1,1):
                k=t[1]+d
                if 0<=k<len(R) and R[k][0]==f:v.append(('구간',it[:q]+[('C',k,0)]+it[q+1:],w))
        elif t[0]=='S':
            nm_=SN[t[1]];x=_r.match(r'(.*) (\d+)(주|개월) 평균 (위|아래)$',nm_)
            if x:
                for k in((3,6,12) if x[3]=='개월' else (5,10,20,40)):
                    if str(k)!=x[2]:v.append(('신호기간',it[:q]+[Sg(f'{x[1]} {k}{x[3]} 평균 {x[4]}',t[2])]+it[q+1:],w))
            elif 'VIX' in nm_:
                for k in(20,25):v.append(('신호기간',it[:q]+[Sg(f'VIX {k} 미만',t[2])]+it[q+1:],w))
        elif t[0]=='R':
            for d in(-1,1):
                if 1<=t[2]+d<=5:v.append(('규칙',it[:q]+[('R',t[1],t[2]+d)]+it[q+1:],w))
    for d in(-1,1):
        if w[1] and 1<=w[1]+d<=5:v.append(('종목수',it,(w[0],w[1]+d,w[2],w[3])))
        if 0<=w[3]+d<=4:v.append(('교체주기',it,(*w[:3],w[3]+d)))
    return v
def shifted(k,L):                                        # 시작 주를 k주 늦춘 계산
    c=lambda x:x[k:];z2={q:(z[q][k:] if z[q].shape[:1]==(W,) and q not in('ye',) else z[q]) for q in z};z2['st']=z['st'][:,k:];z2['bl']=z['bl'][:,k:];y2=ye-k;y2=y2[y2>0];return run(L,A=A[:,k:],od=od[:,k:],D=Z.pack(z2),ix=ix[k:],ye=y2,S0=np.maximum(S0-k,0))
better=lambda v:(v[:,0]>v[:,15])
SH={k:shifted(k,[(i,w) for _,i,w in K]) for k in(1,2,4,6,8,10,13,17,20,26,30,39,45) }
RP=(1,4,13,26,52);up=[y for y in range(NY)]
tot={}
for a_,(n,it,w) in enumerate(K):
    x=base[a_];s=int(x[14]);e=EB[a_];I0=x[15];o={};S=str(z['D'][s])[:7];o['기본']=[round(float(q),2) for q in x]
    # 2
    ys=[];p=s
    for k in ye:
        if k<=p or (not ys and k-p<13):continue
        ys.append((int(yrs[k]),(e[k]/e[p]-1)*100,(ix[k]/ix[p]-1)*100));p=k
    dn=[q for q in ys if q[2]<0];o['해']=[[q[0],round(q[1]),round(q[2])] for q in ys];w1=sum(q[1]>q[2] for q in ys);w2=sum(q[1]>q[2] for q in dn)
    x_=e[s:];pk=np.maximum.accumulate(x_);dd=x_/pk-1;lo=int(np.argmin(dd));hi=int(np.argmax(x_[:lo+1]));rc=np.flatnonzero(x_[lo:]>=x_[hi]);und=0;c=0
    for q in dd:c=c+1 if q<-1e-9 else 0;und=max(und,c)
    o['최대낙폭']=[str(z['D'][s+hi])[:7],str(z['D'][s+lo])[:7],str(z['D'][s+lo+rc[0]])[:7] if len(rc) else '아직'];o['가장긴회복주']=und;ok2=w1>len(ys)/2 and (w2>len(dn)/2 if dn else True) and x[8]>0
    # 3
    ee,UH=held(it,w);assert abs(ee[-1]/e[-1]-1)<1e-6,(ee[-1],e[-1]);EP=np.r_[1.,ee[:-1]];UP=np.vstack([np.zeros((1,N)),UH[:-1]]);pl=(UP*(F_-Fp)/EP[:,None]);pl[~np.isfinite(pl)]=0;pl[:s]=0;q=pl.sum(0);r=np.argsort(-q);o['기여']=[round(float(q[r[:k]].sum()/q.sum()),2) for k in(1,3,5)];o['종목']=int((UH[s:]>0).any(0).sum())
    d=[run([(it,w)],A=drop(r[:k]))[0] for k in(1,3,5)];o['뺌']=[[round(float(y[0]),1),round(float(y[1]))] for y in d];ok3=d[1][0]>I0
    # 4
    vo=run([(it,(k,*w[1:])) for k in ON]+[(it,(7+k,*w[1:])) for k in range(20)],od=ODX);o['순서']={ON[k]:[round(float(y[0]),1),round(float(y[1]))] for k,y in zip(ON,vo)};o['무작위']=[round(float(v),1) for v in(np.median(vo[6:,0]),vo[6:,0].min(),vo[6:,0].max(),np.median(vo[6:,1]))];r4=better(vo).mean();ok4=r4>=2/3;o['순서비율']=round(float(r4),2)
    # 5
    L=neigh(it,w);vn=run([(i,w_) for _,i,w_ in L]);g=better(vn)&(vn[:,1]>vn[:,16]);sh=[SH[k][a_] for k in SH if k<RP[w[3]]];gs=[y[0]>y[15] and y[1]>y[16] for y in sh];r5=np.mean(list(g)+gs);ok5=r5>=2/3;o['옆칸']={};
    for t in dict.fromkeys(q[0] for q in L):k=[i for i,q in enumerate(L) if q[0]==t];o['옆칸'][t]=[[round(float(vn[i,0]),1),round(float(vn[i,1]))] for i in k]
    o['시작주']=[[round(float(y[0]),1),round(float(y[1]))] for y in sh];o['옆칸비율']=round(float(r5),2)
    # 6
    c1=run([(it,w,2)])[0];c2=run([(it,w,2)],cost=2*cost)[0];o['상한10']=[round(float(v),1) for v in c1[:6]];o['상한10비용2']=[round(float(v),1) for v in c2[:6]];ok6=c2[0]>I0 and c2[1]>=-25
    o['통과']=[bool(ok2),bool(ok3),bool(ok4),bool(ok5),bool(ok6)];OUT[n]=o;P=''.join('OX'[not q] for q in o['통과'])
    print(f"{n} {f1(x)} 5y{x[2]:.0f} {S} | 2 이긴해 {w1}/{len(ys)} 내린해 {w2}/{len(dn)} 최고해뺌{x[8]:.1f} 낙폭 {o['최대낙폭']} 회복{und}주 | 3 기여{o['기여']} 종목{o['종목']} 뺌{o['뺌']} | 4 {o['순서']} 무작위{o['무작위']} 비율{r4:.2f} | 5 {o['옆칸']} 시작주{o['시작주']} 비율{r5:.2f} | 6 상한 {f1(c1)} 비용2 {f1(c2)} 5y{c2[2]:.0f} | 통과2~6 {P}",flush=True)
json.dump(OUT,open(f'a2{("n"+__import__("os").environ["NEW"]) if __import__("os").environ.get("NEW") else ""}_{m}.json','w'),ensure_ascii=False)
