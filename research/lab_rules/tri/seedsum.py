# 출발점 목록(3개 조합, 시작 주 전 매수 금지 반영)을 세고, 앞서 낸 2단계 후보(f3_*)와 견준다. M=KR python seedsum.py 결과폴더
import sys,os,glob,json,numpy as np
m=os.environ['M'];T=os.path.dirname(os.path.abspath(__file__))+'/';S=[np.load(f) for f in glob.glob(f'{sys.argv[1]}/**/s3_{m}_*.npz',recursive=True)];F=[np.load(f) for f in glob.glob(f'{sys.argv[1]}/**/t3_{m}_*.npz',recursive=True)]
up=np.concatenate([s['up'] for s in S]);print(m,'조각',len(S),len(F),'잰 조합',sum(int(f['cnt'][1]) for f in F),'이긴 방법 수별',sum(f['H'] for f in F)[:,0].tolist());print('출발점: 8가지 모두',int((up==8).sum()),'5가지 이상',len(up))
P=np.concatenate([f['P'] for f in F]).astype(int);B=np.concatenate([f['best'] for f in F]);q=np.load(T+f'../out/tri/f3_{m}.npz');P0=q['P'].astype(int);B0=q['best'];new={tuple(p):b for p,b in zip(P.tolist(),B)};old={tuple(p):b for p,b in zip(P0.tolist(),B0)}
for k,t in enumerate(('수익','낙폭','종합','수익 긴','낙폭 긴','종합 긴')):
    for n in(5,30,160):
        a=[tuple(P0[i]) for i in np.argsort(-B0[:,k],kind='stable')[:n] if B0[i,k]>-1e8];b=[tuple(P[i]) for i in np.argsort(-B[:,k],kind='stable')[:n] if B[i,k]>-1e8];print(t,'상위',n,'그대로',len(set(a)&set(b)),'/',len(a),'1위 점수',round(float(old[a[0]][k]),3),'→',round(float(new[b[0]][k]),3),end=' | ')
    print()
d=[(abs(new[p]-old[p])[old[p]>-1e8]).max() for p in old if p in new and (old[p]>-1e8).any() and (new[p]>-1e8).all()==(old[p]>-1e8).all()];print('함께 있는 조합',len(d),'점수 차이 0.01 초과',int((np.array(d)>.01).sum()),'또는 조합',sum(p[2] for p in old))
