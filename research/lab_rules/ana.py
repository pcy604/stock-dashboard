# 결과 정리 — python ana.py 결과폴더 → sum.json
import os,sys,glob,json,numpy as np,os
W=sys.argv[1];NF=os.environ['RW']+'/nf/pk/';OUT={}
G=json.load(open(NF+'L_KR.json'))
for m in('KR','US'):
    J=json.load(open(f'{NF}L_{m}.json'));R=J['rows'];o={}
    fs=sorted(glob.glob(f'{W}/**/out_{m}_1_*.npz',recursive=True));C,X,S0,WY=[],[],[],None
    for f in fs:z=np.load(f);C.append(z['C']);X.append(z['X']);S0.append(z['s0']);WY=z['WY'];ixc={int(a):(b,c) for a,b,c in z['ixc']};nC=int(z['nC'])
    if fs:
        C=np.concatenate(C);X=np.concatenate(X);S0=np.concatenate(S0);ic=np.array([ixc[int(s)][0] for s in S0]);im=np.array([ixc[int(s)][1] for s in S0]);win=X[:,:,0]>ic[:,None];both=win&(X[:,:,1]>im[:,None])
        o['L1']=dict(조합=len(C),전체=nC,전략=int(X.shape[0]*X.shape[1]),이김=float(win.mean()),둘다=float(both.mean()))
        dm=lambda k,names:{names[v]:[float(win[:,WY[:,k]==v].mean()),float(np.median(X[:,WY[:,k]==v,0])),float(np.median(X[:,WY[:,k]==v,1])),float(both[:,WY[:,k]==v].mean())] for v in sorted(set(WY[:,k]))}
        o['L1w']={'순서':dm(0,['시총 큰 순','시총 작은 순']),'종목 수':dm(1,['전부','5','10','20','30','50']),'비중':dm(2,['같은 금액','시가총액','시가총액×모멘텀','시가총액 제곱근','변동성 낮을수록','앞 순위일수록']),'교체':dm(3,['매주','4주','13주','26주','52주'])}
        # 순서·종목 수를 함께
        o['L1oc']={f'{a}|{c}':[float(win[:,(WY[:,0]==a)&(WY[:,1]==c)].mean()),float(np.median(X[:,(WY[:,0]==a)&(WY[:,1]==c),0]))] for a in(0,1) for c in range(6) if ((WY[:,0]==a)&(WY[:,1]==c)).any()}
        one=C[:,1]<0;o['bin']=[[*R[C[i,0]],float(win[i].mean()),float(np.median(X[i,:,0]-ic[i])),float(np.median(X[i,:,1]))] for i in np.flatnonzero(one)]
        # 칸별 — 그 칸이 든 두 조건 조합 전체
        w=win.mean(1);md=np.median(X[:,:,0],1)-ic;o['bin2']=[[*R[k],int(q.sum()),float(w[q].mean()),float(np.median(md[q]))] for k in range(len(R)) for q in [((C==k).any(1))] if q.any()]
    fs=sorted(glob.glob(f'{W}/**/out_{m}_2_[0-9]*.npz',recursive=True))
    if fs:
        V=json.load(open(glob.glob(f'{W}/**/out_{m}_2_V.json',recursive=True)[0]));z=[np.load(f) for f in fs];B=np.concatenate([a['B'] for a in z]);Q=np.concatenate([a['Q'] for a in z],1);ix=np.concatenate([a['ix'] for a in z]);r=np.concatenate([a['r'] for a in z]);b0=(B[:,0]>ix[:,0]).mean();o['L2']=dict(n=len(B),이김=float(b0),낙폭=float(np.median(B[:,1])),규칙=[])
        for i,(a,k,v) in enumerate(V):
            q=Q[i];s=np.ones(len(B),bool)
            if k in(0,1,2,3):s=r[:,k]!=v
            if a=='담는 순서':s&=True
            d=q[s,0]-B[s,0];dd=q[s,1]-B[s,1];o['L2']['규칙'].append([a,v,int(s.sum()),float(np.median(d)),float((d>0).mean()),float(np.median(dd)),float((B[s,0]>ix[s,0]).mean()),float((q[s,0]>ix[s,0]).mean()),float(((q[s,0]>ix[s,0])&(q[s,1]>ix[s,1])).mean()),float(((B[s,0]>ix[s,0])&(B[s,1]>ix[s,1])).mean()),float(np.median(q[s,3])),float(np.median(q[s,0])),float(np.median(q[s,1]))])
        # 표본 수가 다른 축 — 순서·종목 수·비중·주기는 그 값으로 통일한 성적(전체 표본)
        o['L2lv']=[[a,v,float((Q[i][:,0]>ix[:,0]).mean()),float(np.median(Q[i][:,0])),float(np.median(Q[i][:,1])),float(((Q[i][:,0]>ix[:,0])&(Q[i][:,1]>ix[:,1])).mean())] for i,(a,k,v) in enumerate(V) if k in(0,1,2,3)]
    fs=sorted(glob.glob(f'{W}/**/out_{m}_3_*.npz',recursive=True))
    if fs:
        n=0;w=b=0;top=[];nc=np.zeros((7,3))
        for f in fs:
            z=np.load(f);K,O=z['K'],z['O'];e=O[:,0]-O[:,6];h=(e>0);g=h&(O[:,1]>O[:,7]);n+=len(O);w+=h.sum();b+=g.sum();c=(K[:,:6]>=0).sum(1)
            for k in range(1,7):nc[k]+=[(c==k).sum(),h[c==k].sum(),g[c==k].sum()]
            for nm,v in(('수익',e),('낙폭 25% 이내',np.where(O[:,1]>-25,e,-99)),('20종목 이상·낙폭 지수보다 작음',np.where((O[:,4]>=20)&(O[:,1]>O[:,7]),e,-99))):
                i=np.argsort(-v)[:5];top+=[(nm,float(v[q]),O[q].tolist(),K[q].tolist()) for q in i]
        o['L3']=dict(전략=n,이김=w/n,둘다=b/n,개수별=[[k,int(a[0]),a[1]/max(a[0],1),a[2]/max(a[0],1)] for k,a in enumerate(nc) if k]);o['top']=sorted(top,key=lambda t:(t[0],-t[1]))
    # 과거만 보고 고르기
    Y0=2004 if m=='KR' else 2014;IX=json.load(open(glob.glob(f'{W}/**/ix_{m}.json',recursive=True)[0]));y0=IX[0][3];o['pick']={}
    for L in(1,3):
        P={}
        for f in glob.glob(f'{W}/**/pick_{m}_{L}_*.json',recursive=True):
            for k,v in json.load(open(f)).items():P.setdefault(k,[]).extend(v)
        for nm in sorted({k.split('|')[0] for k in P}):
            for N in(1,20,100):
                a=[];x=[];ys=[]
                for k in sorted(int(q.split('|')[1]) for q in P if q.startswith(nm+'|')):
                    v=sorted(P[f'{nm}|{k}'],reverse=True)[:N]
                    if len(v)<min(N,20):continue
                    a.append(np.mean([q[1] for q in v]));x.append((y0[k]/y0[k-1]-1)*100);ys.append(Y0+k)
                if a:
                    g=lambda t:(np.prod(1+np.array(t)/100)**(1/len(t))-1)*100;o['pick'][f'{L}|{nm}|{N}']=dict(시작=ys[0],해=len(ys),연수익=g(a),지수=g(x),이긴해=int(sum(p>q for p,q in zip(a,x))),해별=[[y,round(p,1),round(q,1)] for y,p,q in zip(ys,a,x)])
    OUT[m]=o
json.dump(OUT,open(f'{W}/sum.json','w'),ensure_ascii=False)
for m,o in OUT.items():print(m,{k:(v if k in('L1','L3') else len(v)) for k,v in o.items()})
