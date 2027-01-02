# 조건 1·2개 전체 성적(사이트와 같은 파일)에서 세 개 조합의 출발점(운용 8가지 중 5가지 이상에서 지수를 이긴 두 개 조합) 뽑기 + 과거를 채우기 전과 견주기. python seed2.py 새.zip 옛.zip 나갈.npz
import sys,io,json,zipfile,numpy as np
def rd(p):
    z=zipfile.ZipFile(p);return json.loads(z.read('meta.json')),{k:np.load(io.BytesIO(z.read(k+'.npy'))) for k in('p','c','d','u','c5','c3','n')}
(ma,a),(mb,b)=rd(sys.argv[2]),rd(sys.argv[1]);assert ma['it']==mb['it'] and ma['R']==mb['R'],'조건 번호가 다르다';print('끝',ma['end'],mb['end'],'조합',len(a['p']),len(b['p']),'지수',list(ma['ix'].values())[0],list(mb['ix'].values())[0])
def sd(x):return ((x['u']&1)>0).sum(1)>=5
K=lambda p:(p[:,0].astype('int64')+1)*10**8+(p[:,1]+1)*10+p[:,2];ka,kb=K(a['p']),K(b['p']);o=np.argsort(kb);j=np.minimum(np.searchsorted(kb[o],ka),len(o)-1);h=kb[o][j]==ka;r=o[j][h]
x,y=a['c'][h].astype(float),b['c'][r].astype(float);g=(x>-32768)&(y>-32768);e=(y-x)[g]/10;print('같은 조합',int(h.sum()),'수익률 상관',round(float(np.corrcoef(x[g],y[g])[0,1]),4),'차이(새−옛) 분위 1·10·50·90·99%',np.percentile(e,[1,10,50,90,99]).round(1).tolist(),'낙폭 차이 중앙',float(np.median((a['d'][h].astype(float)-b['d'][r])[g]/10)))
w=lambda v:((v['u']&3)==3).sum();q=lambda v:(v['c']>-32768).sum();print('둘 다 지수보다 나은 비율 %',round(w(a)/q(a)*100,2),'→',round(w(b)/q(b)*100,2))
for nm,f in(('수익률',lambda v:v['c'].astype(float)),('수익÷낙폭',lambda v:np.where((v['u']&3)==3,v['c']/np.maximum(v['d'],10.),-1e9))):
    fa=f(a)[h];fb=f(b)[r];ta=np.argsort(-fa.ravel())[:100];tb=set(np.argsort(-fb.ravel())[:100].tolist());print(nm,'옛 상위 100 중 새 상위 100 에도 있는 것',len(set(ta.tolist())&tb),'옛 상위 100 의 수익률 중앙',float(np.median(x.ravel()[ta])/10),'→',float(np.median(y.ravel()[ta])/10))
S=sd(b);P=b['p'][S];print('출발점 옛',int(sd(a).sum()),'새',int(S.sum()));np.savez_compressed(sys.argv[3],P=P.astype('int16'),IT=np.array(json.dumps(mb['it'])))
