# 두 개 조합 전체에서 다시 잴 후보만 추린다(RS 항목 제외, 자료 8년 이상). python cut2.py 결과폴더 입력폴더 → cut2_<시장>.npz
#  F 열: 0 이긴 비율 1 수익·낙폭 모두 2 초과 중간 3 낙폭 중간 4 종목 수 5 가장 큰 초과 6 이긴 비율(5종목↑) 7 둘 다(5종목↑)
import sys,glob,json,numpy as np
W,B=sys.argv[1:3]
for m in('KR','US'):
    fs=sorted(glob.glob(f'{W}/**/p_{m}_*.npz',recursive=True));L=[np.load(f) for f in fs];j=json.load(open(fs[0][:-3]+'json'));c=lambda k:np.concatenate([x[k] for x in L]);my,P,F=c('my'),c('P'),c('F');IT=j['IT'];assert len(np.unique(my))==len(my)==j['n'],(len(my),j['n'])
    R=json.load(open(f'{B}/L_{m}.json'))['rows'];z=np.load(f'{B}/L_{m}.npz');S0=np.append(z['s0'].astype(int),0);n=z['A'].shape[1]
    st=np.array([S0[a] if k=='C' else 0 for k,a,b in IT]+[0]);bad=np.array([(k=='C' and str(R[a][0]).startswith('rs') and not str(R[a][0]).startswith('rsi')) or (k=='R' and a==8) for k,a,b in IT]+[False])
    s=np.maximum(st[P[:,0]],st[P[:,1]]);ok=~(bad[P[:,0]]|bad[P[:,1]])&((n-1-s)/52.1775>=8);k=ok&(F[:,6]>0);o=np.argsort(-np.where(k,F[:,5],-1e9))
    print(m,'전체',len(my),'RS 뺀·8년',int(ok.sum()),'지수 이긴 방법이 있음(5종목↑)',int(k.sum()),'둘 다',int((k&(F[:,7]>0)).sum()),[int((k&(F[:,7]>x)).sum()) for x in(.02,.05,.1)],'초과 10%p↑',int((k&(F[:,5]>10)).sum()),flush=True)
    r=lambda v,n:np.argsort(-v)[:n];i=np.unique(np.concatenate([r(np.where(k,F[:,5],-1e9),6000),r(np.where(k&(F[:,7]>0),F[:,3],-1e9),6000),r(np.where(k&(F[:,1]>.05),F[:,5]/np.maximum(-F[:,3],5),-1e9),4000)]));print('다시 잴 쌍',len(i));np.savez_compressed(f'cut2_{m}.npz',id=my[i].astype('int32'),P=P[i].astype('int16'),F=F[i][:,[3,5,6,7]].astype('float16'));json.dump(IT,open(f'cut2_{m}.json','w'))
