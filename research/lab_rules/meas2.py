# 추린 쌍을 335가지 방법으로 다시 재고 쌍마다 다섯 잣대의 최고만 남긴다. python meas2.py KR|US 출력 쌍목록 조각 조각수 입력폴더
import sys,time,json,numpy as np
m,out,src,sh,ns=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]),int(sys.argv[5])
import os;G=sys.argv[6]+'/';H=os.path.dirname(os.path.abspath(__file__))+'/';sys.path.insert(0,H)
import numba as nb,sim3 as Z
PY=52.1775;s=open(H+'grade.py').read();exec(s[s.index('@nb.njit\ndef win'):s.index('rl=np.zeros')])
z=dict(np.load(G+f'L_{m}.npz'));z['st']=np.load(G+f'S_{m}.npz')['st'];A=np.concatenate([z['A'],z['U'][None]]);U=len(A)-1;S0=np.append(z['s0'].astype(int),0);ye=z['ye'].astype(int);NY=len(ye);W=A.shape[1];D=Z.pack(z);ix=z['ix'].astype(float);od=z['od'];cost=float(z['cost'])
d=json.load(open(H+f'out/grade_W{m}.json'));IT=d['IT'];WY=d['WY'];NW=335
def spec(p):
    PP=np.full(6,-1);r=np.zeros(16,int);r[4]=r[14]=-1;c=0;s=0
    for t in p[:2]:
        if t<0:continue
        k,a,b=IT[t]
        if k=='C':PP[c]=a;c+=1
        elif k=='S':
            if s:r[14],r[15]=a,b
            else:r[4],r[5]=a,b
            s+=1
        elif k=='R':r[a]=b
        else:r[13]|=a
    if not c:PP[0]=U
    return PP,p[2],r
if __name__=='__main__':
    if src=='pass':
        P=[x[0] for x in d['통과']];ID=np.arange(len(P))
    else:q=np.load(src);P=q['P'].tolist();ID=q['id']
    P=P[sh::ns];ID=ID[sh::ns];rl=np.array(WY);BS=16;OUT=[];I_=[];T=time.time();im={}
    for b in range(0,len(P),BS):
        sp=[spec(p) for p in P[b:b+BS]];L=len(sp);PP=np.repeat(np.array([s[0] for s in sp]),NW,0);r=np.repeat(np.array([s[2] for s in sp]),NW,0);r[:,:4]=np.tile(rl,(L,1));s=np.where(PP>=0,S0[PP],0).max(1);t=len(PP);o=np.zeros((t,6));E=np.zeros((t,W))
        Z.run(A,PP,PP,np.repeat(np.array([x[1] for x in sp]),NW),np.full((t,2),-1),od,r,D,cost,1,s,ye,o,np.full((t,NY),np.nan),np.zeros((t,NY)),E);v=met(E,s,ix,ye)
        for q in np.unique(s):
            if q not in im:im[int(q)]=met(ix[None],np.array([q]),ix,ye)[0]
        I=np.array([im[int(q)] for q in s]);k=(o[:,2]>=30)&(o[:,4]>=5)&(v[:,7]>=8);OUT.append(np.column_stack([v,o[:,2:],s,I[:,:6]])[k].astype('float32'));I_.append(((np.repeat(np.arange(b,b+L),NW)*ns+sh)*NW+np.tile(np.arange(NW),L))[k])
        if b==0:T=time.time()
        elif b%(BS*20)==0:print(b,len(P),round(time.time()-T),flush=True)
    v=np.concatenate(OUT).astype(float);i=np.concatenate(I_);be=v[:,0]>v[:,15];r=be&(v[:,2]>v[:,17])&(v[:,4]>v[:,19])&(v[:,1]>v[:,16]);ra=v[:,0]/np.maximum(-v[:,1],1);K=set()
    for k,x in((v[:,0]>-1e9,v[:,0]),(be,v[:,1]),(r,v[:,1]),(be,ra),(r,ra),(r,v[:,0])):
        q=np.flatnonzero(k);q=q[np.argsort(-x[q],kind='stable')];K|=set(q[np.unique(i[q]//NW,return_index=True)[1]].tolist())
    K=np.array(sorted(K));cnt=np.array([len(P),len(v),be.sum(),r.sum()]);np.savez_compressed(out,i=i[K],v=v[K].astype('float32'),cnt=cnt);print('끝',time.time()-T,cnt,len(K))
