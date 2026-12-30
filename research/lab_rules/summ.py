# 두 개 조합 집계 — python sum2.py 결과폴더 입력폴더 → pairsm.json
import sys,glob,json,os,numpy as np
W,B=sys.argv[1:3];OUT={};G=lambda t:(np.prod(1+np.array(t)/100)**(1/len(t))-1)*100
for m in('KR','US'):
    fs=sorted(glob.glob(f'{W}/**/q_{m}_*.npz',recursive=True))
    if not fs:continue
    L=[dict(np.load(f)) for f in fs];j=[json.load(open(f[:-3]+'json')) for f in fs];c=lambda k:np.concatenate([x[k] for x in L]);P,pk,F,CM,YM,MD,my=map(c,('P','pk','F','CM','YM','MD','my'));WC=sum(x['WC'] for x in L);KT=j[0]['KT'];IT=j[0]['IT'];nt=j[0]['n'];assert len(set(my.tolist()))==len(my) and all(x['KT']==KT and x['n']==nt for x in j)
    J=json.load(open(f'{B}/LM_{m}.json'));R=J['rows'];ST=json.load(open(f'{B}/SM_{m}.json'));nS=len(ST);z=np.load(f'{B}/LM_{m}.npz');S0=np.append(z['s0'].astype(int),0);nO=len(J['order']);NW=nO*120+(5+nO)*4;IX={r[0]:r for x in j for r in x['ix']}
    ps=np.zeros(len(P),int)
    for q in(0,1):t=P[:,q];ps=np.maximum(ps,np.array([S0[IT[a][1]] if a>=0 and IT[a][0]=='C' else 0 for a in t]))
    def nm(t):
        k,a,b=IT[t]
        if k=='C':return f'{R[a][0]} {R[a][2]}' if R[a][0][:3]=='월간:' else f'{R[a][0]}[{R[a][2]}]'
        if k=='S':return f"{ST[a%nS][a>=nS]}이면 {('','새로 사지 않기','절반만','전부 현금')[b]}"
        if k=='R':return ['손절','고점 대비','RS 하락','보유','재매수 금지','불타기','상한'][a-6]+f' {b}'
        return '쉬는 달 '+'·'.join(str(i+1) for i in range(12) if a>>i&1)
    pn=lambda p:(' 또는 ' if p[2] else ' + ').join(nm(t) for t in p[:2] if t>=0) or '아무 조건 없음'
    o=dict(쌍=len(P),전체쌍=nt,전략=len(P)*NW,이김=float(F[:,0].astype(float).mean()),둘다=float(F[:,1].astype(float).mean()),이김5=float(F[:,6].astype(float).mean()),둘다5=float(F[:,7].astype(float).mean()),절반이상=int((F[:,0]>=.5).sum()),만든쌍=j[0]['cnt'])
    o['종류']={KT[k]:dict(쌍=int(q.sum()),이김=float(F[q,0].astype(float).mean()),둘다=float(F[q,1].astype(float).mean()),초과중간=float(np.median(F[q,2])),절반이상=int((F[q,0]>=.5).sum()),최고초과=float(F[q,5].max())) for k in range(len(KT)) for q in [pk==k] if q.any()}
    WY=[(a,b_,w,e) for b_ in range(1,6) for a in range(nO) for w in range(6) for e in range(4)]+[(a,0,w,e) for w in range(6) for a in(range(nO) if w==5 else (0,)) for e in range(4)];wy=np.array(WY);o['방법']={n:{int(v):[float((lambda s:s[k]/s[0])(WC[:,wy[:,c_]==v].sum((0,1)))) for k in(1,2)] for v in np.unique(wy[:,c_])} for c_,n in enumerate(('순서','종목 수','비중','교체'))}
    # 335가지 방법 대부분에서 좋았던 쌍
    o['쌍상위']={}
    for t,q in(('이긴 비율',F[:,0]*1000+F[:,2]),('수익·낙폭 모두',F[:,1]*1000+F[:,2])):
        q=np.where(F[:,4]>=5,q,-1e9);i=np.argsort(-q)[:60];o['쌍상위'][t]=[[pn(P[a]),KT[pk[a]],*[round(float(v),3) for v in F[a]]] for a in i]
    # 항목마다: 그 항목이 든 두 개 조합 전체의 이긴 비율
    a=np.concatenate([P[:,0],P[:,1]]);v=np.concatenate([F[:,0]]*2).astype(float);b2=np.concatenate([F[:,1]]*2).astype(float);h=a>=0;n=np.bincount(a[h],minlength=len(IT));w1=np.bincount(a[h],v[h],minlength=len(IT))/np.maximum(n,1);w2=np.bincount(a[h],b2[h],minlength=len(IT))/np.maximum(n,1);o['항목']=[[nm(t),IT[t][0],int(n[t]),round(float(w1[t]),4),round(float(w2[t]),4)] for t in np.argsort(-w1) if n[t]]
    byid={int(a):i for i,a in enumerate(my)}
    T={}
    for x in j:
        for k,u in x['top'].items():T.setdefault(k,[]).extend(u)
    o['전략상위']={k:[[pn(P[byid[r[1]//NW]]),KT[pk[byid[r[1]//NW]]],list(WY[r[1]%NW]),*[round(q,2) for q in [r[0],*r[2:]]],r[1]] for r in sorted(u,key=lambda r:-r[0])[:40]] for k,u in T.items()}
    # 과거만 보고 고르기 ①전략 ②쌍
    y0=np.array(IX[min(IX)][3],float);Y0=2004 if m=='KR' else 2014;NY=len(y0);xi=[None]+[(y0[k]/y0[k-1]-1)*100 for k in range(1,NY)];H={}
    def add(key,a):
        if not a:return
        ys,v=zip(*a);x=[xi[k] for k in ys];b=int(np.argmax(np.array(v)-np.array(x)));r=[i for i in range(len(v)) if i!=b];H[key]=dict(시작=Y0+ys[0],해=len(v),연수익=G(v),지수=G(x),이긴해=int(sum(p>q for p,q in zip(v,x))),최고해빼고=G([v[i] for i in r]) if r else None,지수빼고=G([x[i] for i in r]) if r else None,해별=[[Y0+k,round(float(p),1),round(float(q),1)] for k,p,q in zip(ys,v,x)])
    PT={}
    for x in j:
        for k,u in x['pick'].items():PT.setdefault(k,[]).extend(u)
    ks={}
    for n_ in sorted({k.split('|')[0] for k in PT}):
        for N in(1,20,100):add(f'전략|{n_}|{N}',[(k,np.mean([q[1] for q in sorted(PT[f'{n_}|{k}'],reverse=True)[:N]])) for k in range(1,NY) if len(PT.get(f'{n_}|{k}',[]))>=min(N,20)])
        for k in range(1,NY):
            for q in sorted(PT.get(f'{n_}|{k}',[]),reverse=True)[:100]:ks.setdefault(q[2],{})[k]=q[1]-xi[k]
    ye=z['ye'].astype(int);e=lambda k:(ye[k]-ps)/12.;pp={}
    for n_ in('수익','수익÷낙폭'):
        A={1:[],20:[],100:[]}
        for k in range(1,NY):
            g=(e(k-1)>=5)&(F[:,4]>=5)&np.isfinite(CM[:,k-1])&np.isfinite(YM[:,k])
            if g.sum()<100:continue
            v=np.where(g,CM[:,k-1] if n_=='수익' else CM[:,k-1]/np.maximum(-MD[:,k-1],1),-1e9);i=np.argsort(-v)[:100]
            for N in A:A[N].append((k,float(YM[i[:N],k].mean())))
            for a in i:pp.setdefault(int(a),{})[k]=float(YM[a,k])-xi[k]
        for N in A:add(f'쌍|{n_}|{N}',A[N])
    o['고르기']=H;rep=lambda d:sorted([(len(u),float(np.mean(list(u.values()))),a) for a,u in d.items() if len(u)>=3 and np.mean(list(u.values()))>0],reverse=True)[:40]
    o['거듭뽑힌전략']=[[pn(P[byid[a//NW]]),KT[pk[byid[a//NW]]],list(WY[a%NW]),n_,round(x_,1),a] for n_,x_,a in rep(ks)];o['거듭뽑힌쌍']=[[pn(P[a]),KT[pk[a]],n_,round(x_,1),*[round(float(v),3) for v in F[a]],P[a].tolist()] for n_,x_,a in rep(pp)]
    # 앞선 측정과 맞는지(조건 둘 모두 만족, 평균 5종목 이상)
    q=(pk==KT.index('종목조건×종목조건(모두 만족)'));o['대조']=dict(쌍=int(q.sum()),이김=float(F[q,0].astype(float).mean()));OUT[m]=o;print(m,{k:v for k,v in o.items() if not isinstance(v,(dict,list))},o['대조']);[print('  ',k,round(v['연수익'],1),round(v['지수'],1),v['이긴해'],'/',v['해']) for k,v in H.items()]
json.dump(OUT,open(f'{W}/pairsm.json','w'),ensure_ascii=False,default=lambda x:x.item())
