# 네 개 조합 상위(f3)의 조건 묶음을 지금 사이트의 상위 목록에 이어 붙인다. 성적은 tops.py 가 새로 잰다. python join4.py 사이트파일 f3파일 나갈파일
import sys,numpy as np
a,f,o=sys.argv[1:4];t=np.load(a);q=np.load(f);assert str(t['it'])==str(q['IT']);P=t['P']
if P.shape[1]>4:P=P[P[:,4]<0][:,:4]
P=np.concatenate([np.column_stack([P,np.full(len(P),-1)]),q['P']]).astype('int16');np.savez_compressed(o,P=P,it=t['it']);print(P.shape,(P[:,4]>=0).sum())
