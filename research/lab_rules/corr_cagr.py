import sys,re,json,numpy as np
m=sys.argv[1];src=open('../chani.py').read().split("B=dict(")[0].replace('L_KR',f'L_{m}').replace("U=532","U=len(z['A'])");exec(src)
d=json.load(open(f'corr_{m}.json'));G=[o['i'] for o in d['구간']];n=len(G);T=[]
for e in range(5):
    X=np.full((n+1,6),-1);X[:,0]=G+[U];s=np.append(s0[G],0);t=np.zeros((n+1,6));E=np.zeros((n+1,W));r=np.array([[0,0,0,e,-1,0,0,0,0,0,0,0,0,0,-1,0]]*(n+1))
    Z.run(A,X,X.copy(),np.zeros(n+1,int),np.full((n+1,2),-1),od,r,D,C,1,s,ye,t,np.full((n+1,len(ye)),np.nan),np.zeros((n+1,len(ye))),E);T.append(met(E,s,ix,ye)[:,:6])
T=np.array(T);md=np.median(T,0);idx={}
for a,o in enumerate(d['구간']):
    s=int(s0[o['i']]);idx.setdefault(s,met(ix[None],np.array([s]),ix,ye)[0][:6]);o['굴림']=[round(float(v),1) for v in md[a]];o['지수']=[round(float(v),1) for v in idx[s]];o['시작주']=str(z['D'][s])[:10]
d['시장굴림']=[round(float(v),1) for v in md[-1]];d['지수굴림']=[round(float(v),1) for v in met(ix[None],np.array([0]),ix,ye)[0][:6]];json.dump(d,open(f'corr_{m}.json','w'),ensure_ascii=False);print(m,d['시장굴림'],d['지수굴림'])
for o in sorted([o for o in d['구간'] if o['단계'][3]],key=lambda o:-o['굴림'][0])[:14]:print(o['f'],o['b'],o['굴림'],o['지수'],o['시작주'])
