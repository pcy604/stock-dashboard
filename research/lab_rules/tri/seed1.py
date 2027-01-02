# 조건 1·2개 전체 성적에서 세 개 조합의 출발점(운용 8가지 중 5가지 이상에서 지수를 이긴 두 개 조합) 뽑기. python seed1.py s_시장_all.zip 나갈.npz
import sys,io,json,zipfile,numpy as np
z=zipfile.ZipFile(sys.argv[1]);M=json.loads(z.read('meta.json'));f=lambda k:np.load(io.BytesIO(z.read(k+'.npy')));p,u=f('p'),f('u');S=((u&1)>0).sum(1)>=5
print(M['m'],M['end'],'조합',len(p),'출발점',int(S.sum()),'시장 신호',M['nS']);np.savez_compressed(sys.argv[2],P=p[S].astype('int16'),IT=np.array(json.dumps(M['it'])))
