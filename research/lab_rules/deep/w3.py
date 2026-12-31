# 모든 조합을 '매주 빈자리만 채우고 종목마다 따로 팔기'로. python w3.py KR|US 조각 조각수 [쌍 수]
import sys,time,json,numpy as np
m,sh,ns=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);LIM=int(sys.argv[4]) if len(sys.argv)>4 else 0
sys.path.insert(0,'/tmp/claude-0/s/669558434916/scratchpad/wt_rules/research/lab_rules');HH='/tmp/claude-0/s/669558434916/scratchpad/wt_rules/research/lab_rules/';src=open(HH+'pair.py').read().split('\nN=len(my)')[0].replace('sim3 as Z','simh as Z');av=sys.argv;sys.argv=['x',m,'0','1'];g_=dict(__name__='g',__file__='/tmp/claude-0/s/669558434916/scratchpad/gr/q2/x.py');exec(src,g_);globals().update({k:v for k,v in g_.items() if k[:2]!='__' and k not in('m','sh','ns','LIM')})
import numba as nb;s=open(HH+'grade.py').read();PY=52.1775;exec(s[s.index('@nb.njit\ndef win'):s.index('rl=np.zeros')])
bad=np.array([t[0]=='R' and t[1] in(6,7,8,9) for t in IT]);k=~((P[:,:2]>=0)&bad[np.maximum(P[:,:2],0)]).any(1);my=np.flatnonzero(k)[sh::ns];NA=len(my)
if LIM:my=my[:LIM]
WW=[(o,3,kk,v) for o in(0,1) for kk,v in((7,3),(7,5),(9,4),(9,5))];NW=8;BS=32;wy=np.array(WW);od3=od[:2].copy();CA=np.full((BS,2,W,od.shape[2]),-1,od.dtype);OUT=np.zeros((len(my),NW,10),'float32');T0=time.time();ixm={}
for b in range(0,len(my),BS):
    g=my[b:b+BS];sp=[spec(P[x]) for x in g];L=len(g);PP=np.repeat(np.array([s[0] for s in sp]),NW,0);r=np.repeat(np.array([s[2] for s in sp]),NW,0);w=np.tile(wy,(L,1));r[:,0]=w[:,0];r[:,1]=w[:,1];r[:,2:4]=0;r[np.arange(L*NW),w[:,2]]=w[:,3];s=np.where(PP>=0,S0[PP],0).max(1);t=len(PP);o=np.zeros((t,6));E=np.zeros((t,W))
    Z.cand(A,PP[::NW],np.array([s_[1] for s_ in sp]),od3,CA[:L]);Z.run(CA[:L],NW,r,D,cost,s,ye,o,np.full((t,NY),np.nan),np.zeros((t,NY)),E);v=met(E,s,ix,ye)
    for q in np.unique(s):
        if q not in ixm:ixm[int(q)]=met(ix[None],np.array([q]),ix,ye)[0]
    I=np.array([ixm[int(q)] for q in s]);OUT[b:b+L]=np.column_stack([v[:,:2],v[:,2],v[:,4],o[:,2],o[:,4],s,I[:,0],I[:,1],v[:,7]]).reshape(L,NW,10)
    if b==0:T0=time.time()
    elif b%(BS*200)==0:print(b,len(my),NA,round(time.time()-T0),flush=True)
up=OUT[:,:,0]>OUT[:,:,7];bo=up&(OUT[:,:,1]>OUT[:,:,8]);k=np.argwhere(up&(OUT[:,:,4]>=30)&(OUT[:,:,5]>=5)&(OUT[:,:,9]>=8));np.savez_compressed(f'w3_{m}_{sh}.npz',P=P[my].astype('int16'),up=up.sum(1).astype('int8'),bo=bo.sum(1).astype('int8'),med=np.median(OUT[:,:,:2],1).astype('float16'),k=k.astype('int32'),v=OUT[k[:,0],k[:,1]]);print('끝',m,len(my),NA,round(time.time()-T0),flush=True)
