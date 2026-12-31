# 전략마다 전체 기간·최근 5년·3년 연수익률과 최대 낙폭, 매도 횟수, 건강도를 잰다. python grade.py W|M KR|US 조각 조각수 입력폴더 [앞선 결과 폴더]
#  앞선 결과 폴더가 있으면 '담는 방법을 바꿔도 절반 넘게 지수를 이긴 쌍'만 다시 잰다(건강도 기준 가운데 하나라 최종 통과 전략은 빠지지 않는다). 없으면 조건 하나짜리만 잰다.
import sys,os,json,glob,time,numpy as np,numba as nb
T,m,sh,ns,Q=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),sys.argv[5];PRE=sys.argv[6] if len(sys.argv)>6 else '';PY=dict(W=52.1775,M=12.)[T];HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
src=open(f"{HERE}/{'pair' if T=='W' else 'pairm'}.py").read().split('\nN=len(my)')[0];sys.argv=['x',m,'0','1','0','' if PRE else '하나만,아무 조건 없음'] if T=='W' else ['x',m,'0','1'];G=dict(__name__='g',__file__=f'{Q}/x.py');exec(src,G);globals().update({k:v for k,v in G.items() if k[:2]!='__' and k not in('m','sh','ns')})
if PRE:
    k=[]
    for f in glob.glob(f"{PRE}/**/{'p' if T=='W' else 'q'}_{m}_*.npz",recursive=True):
        x=np.load(f);assert np.array_equal(P[x['my']],x['P']);k.append(x['my'][x['F'][:,0]>.5])
    my=np.sort(np.concatenate(k))[sh::ns]
elif T=='M':my=np.flatnonzero(np.isin(pk,[code['하나만'],code['아무 조건 없음']]))[sh::ns]
@nb.njit
def win(e,a):                                           # a 부터 끝까지 연수익률·최대 낙폭
    y=(len(e)-1-a)/PY;b=e[-1]/e[a] if e[a]>0 else 0.;p=0.;d=0.
    for t in range(a,len(e)):p=max(p,e[t]);d=min(d,e[t]/p-1)
    return ((b**(1/y)-1)*100 if b>0 else -100.),d*100
@nb.njit(parallel=True)
def met(EQ,s0,ix,ye):                                   # 0 전체수익 1 전체낙폭 2·3 최근5년 4·5 최근3년 6 이긴 해 7 해 수 8 가장 좋은 해 뺀 초과(연 %p) 9 5년 들고 있을 때 지수를 이긴 비율
    n,W=EQ.shape;o=np.full((n,10),np.nan);h=int(round(5*PY))
    for g in nb.prange(n):
        e=EQ[g];s=s0[g];o[g,0],o[g,1]=win(e,s);o[g,2],o[g,3]=win(e,max(s,W-1-h));o[g,4],o[g,5]=win(e,max(s,W-1-int(round(3*PY))))
        a=s;w=0;c=0;le=0.;li=0.;bd=-1e9;be=0.;bi=0.
        for k in range(len(ye)):
            if ye[k]<=a or (c==0 and ye[k]-a<PY/4):continue
            x=np.log(max(e[ye[k]],1e-12)/max(e[a],1e-12));i=np.log(ix[ye[k]]/ix[a]);a=ye[k];c+=1;w+=x>i;le+=x;li+=i
            if x-i>bd:bd=x-i;be=x;bi=i
        o[g,6]=w;o[g,7]=c
        if c>1:o[g,8]=(np.exp((le-be)/(c-1))-np.exp((li-bi)/(c-1)))*100
        q=0;r=0
        for t in range(s,W-h):r+=1;q+=e[t+h]/max(e[t],1e-12)>ix[t+h]/ix[t]
        if r:o[g,9]=q/r
    return o
rl=np.zeros((NW,4),int);rl[:]=WY;BS=8;OUT=[];ID=[];T0=time.time();ixm={}
for b in range(0,len(my),BS):
    g=my[b:b+BS];sp=[spec(P[x]) for x in g];L=len(g);PP=np.repeat(np.array([s[0] for s in sp]),NW,0);r=np.repeat(np.array([s[2] for s in sp]),NW,0);r[:,:4]=np.tile(rl,(L,1));s=np.where(PP>=0,S0[PP],0).max(1);t=len(PP);o=np.zeros((t,6));E=np.zeros((t,W))
    Z.run(A,PP,PP,np.repeat(np.array([s_[1] for s_ in sp]),NW),np.full((t,2),-1),od,r,D,cost,1,s,ye,o,np.full((t,NY),np.nan),np.zeros((t,NY)),E)
    v=met(E,s,ix,ye);assert np.allclose(v[:,:2],o[:,:2],atol=1e-6)
    for q in np.unique(s):
        if q not in ixm:ixm[int(q)]=met(ix[None],np.array([q]),ix,ye)[0]
    I=np.array([ixm[int(q)] for q in s[::NW]]);I=np.repeat(I,NW,0);k=(v[:,0]>I[:,0])&(v[:,1]>I[:,1]) if PRE else np.ones(t,bool)
    # 같은 조건의 다른 담는 방법 가운데 지수보다 많이 번 비율
    nb_=np.repeat((v[:,0]>I[:,0]).reshape(L,NW).mean(1),NW);OUT.append(np.column_stack([v,o[:,2:],nb_,s,I[:,:6]])[k].astype('float32'));ID.append((np.repeat(g,NW)*NW+np.tile(np.arange(NW),L))[k])
    if b%(BS*100)==0:print(b,len(my),round(time.time()-T0),sum(map(len,ID)),flush=True)
np.savez_compressed(f'g_{T}{m}_{sh}.npz',id=np.concatenate(ID),v=np.concatenate(OUT));u=np.unique(np.concatenate(ID)//NW);json.dump(dict(쌍=len(my),IT=IT,WY=WY,NW=NW,P={int(a):[int(x) for x in P[a]] for a in u},지수={k:list(map(float,x)) for k,x in ixm.items()}),open(f'g_{T}{m}_{sh}.json','w'),ensure_ascii=False);print('끝',T,m,sh,len(my),round(time.time()-T0),flush=True)
