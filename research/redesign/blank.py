# 백지 시험: 기본값 없음. 조건에 맞는 종목을 같은 금액으로 전액 매수. 손절·RS·지수 이평·불타기·비중 상한·최소 칸·쉬는 달 전부 없음.
# 종목이 많을 때 = 다 산다 / 시총 큰 순 N / 시총 작은 순 N (N 10·20·50). 교체 주기 1·4·12·26·52주를 모두 잰다(정하지 않는다). 맞는 종목이 0개일 때만 현금.
# MCAP=시총표 이면 같은 금액 대신 시총 비중으로 산다.
# python blank.py KR|US 범위 초 P폴더 X폴더 [조각/전체]   · FAKE=n 이면 신호를 엉뚱한 종목에 붙인 가짜 자료
import sys;m,ui,sec,p_,xd=sys.argv[1:6];LIM=float(sec);part=sys.argv[6] if len(sys.argv)>6 else '0/1';sys.argv=['',m,ui,'cell','1','0',p_,xd]
from rules import *
RR=(1,4,12,26,52);SEL=[(0,0)]+[(s,n) for s in(1,2) for n in(10,20,50)] # 0 전부, 1 큰 순, 2 작은 순
@nb.njit
def baskets(B,f,j,A22,C22,pk,cn):
    mx=0
    for q in range(len(cn)):
        c=0
        for a in range(C22[q]):
            s=A22[q,a];g=True
            for i in range(len(f)):
                if B[f[i],q,s]!=j[i]:g=False;break
            if g:pk[q,c]=s;c+=1
        cn[q]=c;mx=max(mx,c)
    return mx
@nb.njit
def sim(pk,cn,sel,n,R,O,LC,last,t0,W,cost,res,info):
    T=min(R,4);res[:]=0.;N=O.shape[1];w=np.zeros(N);ids=np.empty(N,np.int64);tg=np.zeros(N,np.bool_);hc=0.;inv=0.;tn=0.
    for s in range(T):
        nh=0;w[:]=0.;cash=1.;v0=1.;off=s*(R//T)
        for q in range(W):
            u=t0+1+q;tot=cash
            for i in range(nh):
                j=ids[i];p=O[u,j];r=(p if p>0 else LC[u,j])/LC[u-1,j];w[j]*=r if np.isfinite(r) else 1.;tot+=w[j]
            k=0
            for i in range(nh): # 상장폐지: 마지막 값에 정리
                j=ids[i]
                if u>last[j]:cash+=w[j]*(1-cost);tot-=w[j]*cost;w[j]=0.
                else:ids[k]=j;k+=1
            nh=k
            if q%R==off or q==0:
                c=cn[q];a=0;b_=c
                if sel==1 and c>n:a=c-n
                if sel==2 and c>n:b_=n
                mt=0
                for i in range(a,b_):
                    j=pk[q,i]
                    if O[u,j]>0:tg[j]=True;mt+=1
                lock=0.
                for i in range(nh):
                    if not O[u,ids[i]]>0:lock+=w[ids[i]]
                if mt and tot-lock<1e-9*tot: # 돈이 전부 거래정지 종목에 묶이면 살 수 없다
                    for i in range(a,b_):tg[pk[q,i]]=False
                    mt=0
                x=(tot-lock)/mt if mt else 0.;t_=0.
                for i in range(nh):
                    j=ids[i]
                    if O[u,j]>0:t_+=abs((x if tg[j] else 0.)-w[j])
                for i in range(a,b_):
                    j=pk[q,i]
                    if tg[j] and w[j]==0.:t_+=x
                fee=t_*cost;tn+=t_/2/tot;tot-=fee;x=(tot-lock)/mt if mt else 0.;k=0
                for i in range(nh):
                    j=ids[i]
                    if O[u,j]>0:
                        if tg[j]:w[j]=x;tg[j]=False;ids[k]=j;k+=1
                        else:w[j]=0.
                    else:ids[k]=j;k+=1
                nh=k
                for i in range(a,b_):
                    j=pk[q,i]
                    if tg[j]:tg[j]=False;w[j]=x;ids[nh]=j;nh+=1
                cash=0. if mt else tot-lock
            v=cash
            for i in range(nh):
                j=ids[i];r=LC[u,j]/(O[u,j] if O[u,j]>0 else LC[u,j]);w[j]*=r if np.isfinite(r) else 1.;v+=w[j]
            hc+=nh;inv+=1-cash/v;res[q]+=(v/v0-1)/T;v0=v
    info[0]=hc/W/T;info[1]=inv/W/T;info[2]=tn/T/W*52
import inspect
TAG='m' if os.environ.get('MCAP') else ''
MC=np.load(os.environ['MCAP']).astype(float)[t0:t0+W] if os.environ.get('MCAP') else None
if MC is not None: # 같은 계산기에서 목표 금액만 시총에 비례하게
    t=inspect.getsource(sim.py_func).replace('@nb.njit','').replace('def sim(','def simw(').replace('cost,res,info)','cost,res,info,MC)')
    A="if O[u,j]>0:tg[j]=True;mt+=1";assert t.count(A)==1;t=t.replace(A,'if O[u,j]>0:tg[j]=True;mt+=1;ms+=MC[q,j]').replace('mt=0\n                for i in range(a,b_):\n                    j=pk','mt=0;ms=0.\n                for i in range(a,b_):\n                    j=pk',1)
    t=t.replace('(x if tg[j] else 0.)-w[j]','(x*mt*MC[q,j]/ms if tg[j] else 0.)-w[j]').replace('t_+=x\n','t_+=x*mt*MC[q,j]/ms\n');n_=t.count('w[j]=x;');t=t.replace('w[j]=x;','w[j]=x*mt*MC[q,j]/ms;');assert n_==2 and t.count('MC[q,j]/ms')==4 and 'ms=0.' in t,(n_,t.count('MC[q,j]/ms'));exec(t);simw=nb.njit(simw);sim=lambda *a:simw(*a,MC)
if __name__=='__main__':
    K=np.load(f'{xd}/K_{m}_{ui}.npy',mmap_mode='r')
    if FAKE:K=fake(K)
    k22=np.where(np.isfinite(K[22]),K[22],9.);A22=np.argsort(k22,axis=1,kind='stable').astype('int32');C22=(k22<9).sum(1);del K
    pk=np.empty((W,A22.shape[1]),'int32');cn=np.zeros(W,'int64');r=np.zeros(W);f3=np.zeros(3);a,n=(int(v) for v in part.split('/'));rows=[];Y=[];T0=0;done=True
    for q,(f,lo,hi) in enumerate(itertools.islice(entries(None),32597)):
        if q>=32597:break
        if q%n!=a:continue
        mx=baskets(B,np.array(f),np.array(lo),A22,C22,pk,cn);w0=np.flatnonzero(cn>0)
        if not T0:sim(pk,cn,1,10,4,O,LC,last,t0,W,COST,r,f3);T0=time.time()
        if time.time()-T0>LIM:done=False;break
        if len(w0)==0 or W-w0[0]<260:continue
        s0=int(w0[0]);B0=np.prod(1+b[s0:]);y52=52/(W-s0);bc=(B0**y52-1)*100
        for vi,(s,N_) in enumerate(SEL):
            if s and mx<=N_:continue
            for ri,R in enumerate(RR):
                sim(pk,cn,s,N_,R,O,LC,last,t0,W,COST,r,f3);x=r[s0:];y=np.zeros((4,NY));cg,dd=summ(x,b[s0:],yi[s0:],y[0],y[1],y[2]);y[3]=np.bincount(yi[s0:],minlength=NY);rows.append((q,len(f),vi,ri,s0,cg,bc,dd,f3[0]*W/(W-s0),f3[1]*W/(W-s0),f3[2]*W/(W-s0),str(f)+str(lo)));Y.append(y.astype('float32'))
    d=pd.DataFrame(rows,columns=['q','nf','sel','ri','s0','CAGR','BM','MDD','hold','inv','turn','cond']);d.to_parquet(f'{xd}/R_{m}_{ui}_blank_{TAG}{FAKE}_{a}.parquet');np.save(f'{xd}/Y_{m}_{ui}_blank_{TAG}{FAKE}_{a}.npy',np.array(Y));print(m,ui,'가짜%d'%FAKE+TAG,len(d),'조건',d.q.nunique(),'초',round(time.time()-T0),'다 끝남' if done else '시간 끝',flush=True)
