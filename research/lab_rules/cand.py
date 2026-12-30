# 후보 뽑기(사전기준) — python cand.py 결과폴더 → cand_KR.json, cand_US.json, rnd_*.json(비교용 무작위)
import os,sys,glob,json,re,numpy as np
W=sys.argv[1];NF=os.environ['RW']+'/nf/'
for m in('KR','US'):
    IX=json.load(open(glob.glob(f'{W}/**/ix_{m}.json',recursive=True)[0]));y0=IX[0][3];L=[];RN=[];rg=np.random.default_rng(7)
    ixr=lambda k:(y0[k]/y0[k-1]-1)*100
    for ly in(1,3):
        P={}
        for f in glob.glob(f'{W}/**/pick_{m}_{ly}_*.json',recursive=True):
            sh=int(re.search(r'_(\d+)\.json$',f).group(1))
            for k,v in json.load(open(f)).items():P.setdefault(k,[]).extend([(*x,sh) for x in v])
        T={}
        for key,v in P.items():
            k=int(key.split('|')[1])
            for s,nx,i,sh in sorted(v,reverse=True)[:100]:T.setdefault((sh,i),{})[k]=nx-ixr(k)
        Q=[(len(d),float(np.mean(list(d.values()))),a) for a,d in T.items() if len(d)>=3 and np.mean(list(d.values()))>0];Q.sort(reverse=True);print(m,'층',ly,'뽑힌 전략',len(T),'3개 해 이상',sum(len(d)>=3 for d in T.values()),'그중 다음 해 평균이 지수보다 높음',len(Q))
        Fz={};seen=set();n=0
        def spec(sh,i):
            if sh not in Fz:Fz[sh]=np.load(glob.glob(f'{W}/**/out_{m}_{ly}_{sh}.npz',recursive=True)[0]);Fz[sh]={k:Fz[sh][k] for k in(('C','my','WY') if ly==1 else ('K',))}
            z=Fz[sh]
            if ly==1:
                c=z['C'][np.flatnonzero(z['my']==i//335)[0]];p=[int(x) for x in c]+[-1]*4;return dict(PP=p,PH=p,OR=0,MB=[-1,-1],RL=[int(x) for x in z['WY'][i%335]]+[-1]+[0]*9)
            r=[int(x) for x in z['K'][i]];return dict(PP=r[:6],PH=r[6:12],OR=r[12],MB=r[13:15],RL=r[15:29])
        for a,b,(sh,i) in Q:
            c=spec(sh,i);k=json.dumps([sorted(zip(c['PP'],c['PH'])),c['OR']])
            if k in seen:continue
            seen.add(k);L.append(dict(id=f'{ly}-{sh}-{i}',해=a,다음해초과=b,**c));n+=1
            if n>=10:break
        sh0=sorted({int(re.search(r'_(\d+)\.npz$',f).group(1)) for f in glob.glob(f'{W}/**/out_{m}_{ly}_*.npz',recursive=True)})
        spec(sh0[0],0) if ly==3 else spec(sh0[0],int(np.load(glob.glob(f'{W}/**/out_{m}_1_{sh0[0]}.npz',recursive=True)[0])['my'][0])*335)
        for _ in range(10*n):
            z=Fz[sh0[0]];i=int(rg.choice(z['my']))*335+int(rg.integers(335)) if ly==1 else int(rg.integers(len(z['K'])));RN.append(dict(id=f'{ly}-{sh0[0]}-{i}',**spec(sh0[0],i)))
    json.dump(L,open(f'{W}/cand_{m}.json','w'),ensure_ascii=False);json.dump(RN,open(f'{W}/rnd_{m}.json','w'))
