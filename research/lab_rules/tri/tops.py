# 전부 잰 결과에서 뽑아 둔 상위 조합(data/research/fill_top3_<시장>.npz)을 새 자료로 다시 잰다: 담는 방법 90가지 × 첫 매수일 12가지.
#  M Q CLEAN=1 python tops.py 지난파일 나갈파일 [시험용 개수]      수익률은 12가지의 가운데 값, 낙폭은 가장 깊은 값
import sys;FI,FO=sys.argv[1:3];LIM=int(sys.argv[3]) if len(sys.argv)>3 else 0
import os;exec(open(os.path.dirname(os.path.abspath(__file__))+'/core3.py').read());assert CLEAN
with np.load(FI) as f:old={k:f[k] for k in f.files}
oi=json.loads(str(old['it']));nS=lambda I:(max(t[1] for t in I if t[0]=='S')+1)//2;key=lambda t,n:(t[0],tuple(R[t[1]][:3]) if t[0]=='C' else (t[1]>=n,t[1]%n) if t[0]=='S' else t[1],t[2]);IL=[list(map(lambda v:v.item() if hasattr(v,'item') else v,t)) for t in IT];at={key(t,nS(IL)):i for i,t in enumerate(IL)}
P3=old['P'].astype(int);mp=np.array([at.get(key(t,nS(oi)),-9) for t in oi]+[-1]);cl=[i for i in range(P3.shape[1]) if i!=2];P3[:,cl]=mp[P3[:,cl]];assert (P3>-9).all(),'없어진 조건이 있다'     # 조건 번호가 바뀌었으면 새 번호로
if LIM:P3=P3[:LIM]
W90=np.array([(o,c,a,b) for o in(0,1) for c in(1,2,3,4,5) for a,b in((7,1),(7,2),(7,3),(7,4),(7,5),(9,1),(9,3),(9,4),(9,5))]);KS=(0,1,2,3,5,8,13,21,26,34,39,47);n=len(P3);r=np.zeros((n,90,12,4));x=np.zeros((n,90,4));b=np.zeros((n,4));Y=np.zeros((len(YS),90,n),'int16');T0=time.time()
for i in range(0,n,16):
    sp=[spec3(p) for p in P3[i:i+16]];L=len(sp);CA=None
    for a,k in enumerate(KS):
        v,o,s,I,CA,E=measure(sp,W90,k,CA);r[i:i+L,:,a]=v[:,[0,1,2,4]].reshape(L,90,4)
        if a==0:Y[:,:,i:i+L]=yrs(E,s).reshape(L,90,-1).transpose(2,1,0)
        if a==0:x[i:i+L]=np.stack([o[:,2],o[:,4],s,v[:,7]],1).reshape(L,90,4);b[i:i+L]=I[::90][:,[0,1,2,4]]
    if i%160==0:print(i,n,round(time.time()-T0),flush=True)
s=x[...,2];ok=(x[...,0]>=30)&(x[...,1]*W/(W-s)>=5)&(x[...,3]>=8);me=[np.median(r[...,0],2),r[...,1].min(2),np.median(r[...,2],2),np.median(r[...,3],2)];q=lambda v:np.round(v*10).astype('int16')
ix_=np.round(b,2);u=sum((me[k]>ix_[:,k:k+1])*w for k,w in enumerate((1,2,4,8)))*ok;c=q(me[0]);c[~ok]=-32768
np.savez_compressed(FO,P=P3.astype('int16'),c=c,d=np.round(-me[1]*10).astype('uint16'),c5=q(me[2]),c3=q(me[3]),n=x[...,0].astype('uint16'),s=s[:,0].astype('int16'),u=u.astype('uint8'),it=np.array(json.dumps(IL)));print('끝',m,n,'최고',c.max()/10,round(time.time()-T0),'초',flush=True)
np.savez_compressed(FO.replace('fill_top3_','lab_yrtop_'),y=Y,P=P3.astype('int16'),meta=np.array(json.dumps(yrmeta(s[:,0].astype(int)))))
