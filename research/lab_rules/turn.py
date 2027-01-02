# 정기 교체: 정해진 주마다 조건에 맞는 종목으로 다시 짜고 비중을 맞춘다. 편입 범위 7 × 비중 3 × 교체 주기 5 = 105가지(2027-01-02 차니 "정기 교체도 수시 편입 UI 기준으로", "데이터 업데이트 되면 반영되어야").
#  M=KR|US Q=입력폴더(L_*) BAND=''|KOSPI|KOSDAQ|SP500|NASDAQ python turn.py 나갈폴더 나갈폴더(연도) [시험용 개수]
#  조합 = 조건 하나는 전부, 2~6개는 data/research/turn_list_<시장>.npz(평균 5종목 이상 담기던 조합, 성적으로 거르지 않음). 상대강도는 쓰지 않는다.
#  체결 순서는 research/lab_ways/fast.py 와 같고, 시작 주(조건 자료가 모이는 해)부터 교체 주기를 센다. 사이트에서 하나를 다시 돌리는 것 = fill_deals.turn
import os,sys,json,time,numpy as np,numba as nb
HERE=os.path.dirname(os.path.abspath(__file__));sys.path[:0]=[HERE,HERE+'/../..'];import fill_deals as FD
PY=52.1775;BAD=-32768;WAYS=FD.TWAYS;NS=np.array([x[1] for x in FD.THOLD]);SM=np.array([x[0] for x in FD.THOLD]);EV=np.array(FD.TEV)
@nb.njit
def members(A,p,od,s0,mem,cnt):
    for t in range(s0,A.shape[1]):
        c=0
        for a in range(od.shape[1]):
            j=od[t,a]
            if j<0:break
            g=True
            for x in p:
                if x<0:break
                if not (A[x,t,j>>6]>>np.uint64(j&63))&np.uint64(1):g=False;break
            if g:mem[t,c]=j;c+=1
        cnt[t]=c
@nb.njit
def sim(mem,cnt,small,n,wt,R,M,MG,O,C,F,dead,cost,s0,eq,u,av,inb,ids,pk,tw,st):
    W=len(cnt);cash=1.;nh=0;hasp=False;wt_=False;np_=0;Ep=1.;sells=0;hc=0.;eq[:s0+1]=1.
    for t in range(s0,W):
        if wt_ and not hasp:                                  # 거래정지로 못 판 종목 — 풀린 주의 시가에
            k=0;wt_=False
            for i in range(nh):
                j=ids[i];px=O[t,j]
                if inb[j]==-1 and px>0:cash+=u[j]*px*(1-cost);sells+=1;u[j]=0.;inb[j]=0
                else:
                    if inb[j]==-1:wt_=True
                    ids[k]=j;k+=1
            nh=k
        if hasp:                                              # 시가 체결: 팔기 → 덜기 → 더 사기·새로 사기
            for i in range(nh):inb[ids[i]]=0
            for a in range(np_):inb[pk[a]]=a+1
            k=0;wt_=False
            for i in range(nh):
                j=ids[i];px=O[t,j]
                if inb[j]==0 and px>0:cash+=u[j]*px*(1-cost);sells+=1;u[j]=0.
                else:
                    if inb[j]==0:inb[j]=-1;wt_=True
                    ids[k]=j;k+=1
            nh=k;need=0.
            for a in range(np_):
                j=pk[a];px=O[t,j]
                if not px>0:continue
                if tw[a]<0:
                    if u[j]>0:cut=max(0.,u[j]*px+tw[a]*Ep);u[j]-=cut/px;cash+=cut*(1-cost)
                else:need+=tw[a]
            need*=Ep*(1+cost);sc=min(1.,cash/need) if need>0 else 1.
            for a in range(np_):
                j=pk[a];px=O[t,j]
                if tw[a]<=0 or not px>0:continue
                amt=tw[a]*Ep*sc
                if amt<=Ep*1e-4:continue
                cash-=amt*(1+cost)
                if u[j]>0:av[j]=(av[j]*u[j]+amt)/(u[j]+amt/px);u[j]+=amt/px
                else:u[j]=amt/px;av[j]=px;ids[nh]=j;nh+=1
            for a in range(np_):
                if inb[pk[a]]>0:inb[pk[a]]=0
            hasp=False
        k=0;v=0.
        for i in range(nh):
            j=ids[i]
            if dead[t,j]:cash+=u[j]*F[t,j]*(1-cost);sells+=1;u[j]=0.;inb[j]=0
            else:v+=u[j]*F[t,j];ids[k]=j;k+=1
        nh=k;v+=cash;eq[t]=v;hc+=nh
        if t+1>=W:break
        if (t-s0)%R==0:
            c=cnt[t];np_=c if n==0 else min(n,c);s=0.
            for a in range(np_):j=mem[t,c-1-a] if small else mem[t,a];pk[a]=j;x=1. if wt==0 else (M[t,j] if wt==1 else MG[t,j]);tw[a]=x;s+=x
            for a in range(np_):
                j=pk[a];x=tw[a]/s
                if u[j]>0:cur=u[j]*C[t,j]/v;tw[a]=-x if cur>x else x-cur
                else:tw[a]=x
            hasp=True;Ep=v
    for i in range(nh):u[ids[i]]=0.;inb[ids[i]]=0
    return sells,hc/(W-s0)
@nb.njit
def win(e,a):
    y=(len(e)-1-a)/PY;b=e[-1]/e[a];p=0.;d=0.
    for t in range(a,len(e)):p=max(p,e[t]);d=min(d,e[t]/p-1)
    return ((b**(1/y)-1)*100 if b>0 else -100.),d*100
@nb.njit(parallel=True)
def work(P,S,A,od,M,MG,O,C,F,dead,cost,YE,V,Y):              # V [조합,105,(수익 낙폭 5년 3년 매도 평균 종목)] Y [조합,105,해]
    W,N=O.shape;KM=od.shape[1];h5=int(round(5*PY));h3=int(round(3*PY))
    for g in nb.prange(len(P)):
        s=S[g];mem=np.empty((W,KM),np.int32);cnt=np.zeros(W,np.int64);members(A,P[g],od,s,mem,cnt)
        if cnt[s:].mean()<5:V[g,:,5]=0.;continue              # 조건에 맞는 종목 자체가 평균 5개가 안 되면 성적으로 세지 않는다
        eq=np.empty(W);u=np.zeros(N);av=np.zeros(N);inb=np.zeros(N,np.int64);ids=np.empty(N,np.int64);pk=np.empty(KM,np.int64);tw=np.empty(KM);st=np.empty(KM,np.int64);mx=cnt.max()
        for h in range(7):
            for w in range(3):
                for e in range(5):
                    k=h*15+w*5+e
                    if h and mx<=NS[h]:V[g,k]=V[g,w*5+e];Y[g,k]=Y[g,w*5+e];continue
                    a,b=sim(mem,cnt,SM[h]>0,NS[h],w,EV[e],M,MG,O,C,F,dead,cost,s,eq,u,av,inb,ids,pk,tw,st);V[g,k,0],V[g,k,1]=win(eq,s);V[g,k,2]=win(eq,max(s,W-1-h5))[0];V[g,k,3]=win(eq,max(s,W-1-h3))[0];V[g,k,4]=a;V[g,k,5]=b
                    for y in range(len(YE)):
                        if YE[y]>s:Y[g,k,y]=max(-32000.,min(32000.,np.rint(np.log(max(eq[YE[y]],1e-12)/eq[s])*1000)))
def combos(m,IT,R):                                          # 조건 하나는 전부 + 적어 둔 목록. 목록의 조건은 (팩터, 구간)으로 이어 번호가 바뀌어도 따라간다
    z=np.load(f'{HERE}/../../data/research/turn_list_{m}.npz');at={tuple(R[t][:2]):i for i,t in enumerate(IT)};mp=np.array([at.get(tuple(x),-9) for x in json.loads(str(z['cond']))]+[-1]);P=mp[z['P'].astype(int)]
    lost=(P==-9).any(1);print('목록에서 없어진 조건이 든 조합',int(lost.sum()),'/',len(P));assert lost.mean()<.002
    P=P[~lost];P=P[(P>=0).sum(1)>1];one=np.full((len(IT),6),-1);one[:,0]=np.arange(len(IT));P=np.concatenate([one,P]);return P[np.argsort((P>=0).sum(1),kind='stable')]
def main(O1,O2,LIM=0):
    m,Q=os.environ['M'],os.environ['Q'];B=os.environ.get('BAND','');T0=time.time();z=np.load(f'{Q}/L_{m}.npz');J=json.load(open(f'{Q}/L_{m}.json'));R=[list(map(str,r)) for r in J['rows']];U=z['U'];N=z['C'].shape[1];W=len(U);D=z['D'];s0=z['s0'].astype(int)
    if B:U=U&z['bd'][J['bd'].index(B)]
    A=z['A']&U[None];ok=lambda r:not(r[0]=='rs' or r[0].startswith('rs_') or r[0]=='board');IT=[i for i,r in enumerate(R) if ok(r) and A[i].any()] if not B else [i for i,r in enumerate(R) if ok(r) and z['A'][i].any()];A=A[IT];S0=s0[IT]
    un=np.unpackbits(U.view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);x=z['od'][0].astype(int);g=(x>=0)&un[np.arange(W)[:,None],np.maximum(x,0)];o=np.argsort(~g,axis=1,kind='stable');od=np.where(np.take_along_axis(g,o,1),np.take_along_axis(x,o,1),-1)[:,:int(g.sum(1).max())].astype('int32')
    C,O,F=(z[k].astype(float) for k in 'COF');M=np.nan_to_num(z['M'].astype(float));MG=M*FD.momentum(C,un);dead=z['dead'].astype(bool)[:,:N];cost=float(z['cost']);ix=z['ix'].astype(float);P=combos(m,IT,R)
    if LIM:P=P[np.sort(np.random.default_rng(3).permutation(len(P))[:LIM])]
    n=len(P);S=np.where(P>=0,S0[P],0).max(1);DY=D.astype('datetime64[Y]').astype(int)+1970;YS=np.unique(DY);YE=np.array([np.flatnonzero(DY==y)[-1] for y in YS]);IX={int(s):[round(float(v),2) for v in(*win(ix,int(s)),win(ix,max(int(s),W-1-int(round(5*PY))))[0],win(ix,max(int(s),W-1-int(round(3*PY))))[0])]+[str(D[int(s)])[:10]] for s in np.unique(S)}
    K={k:np.zeros((n,105),t) for k,t in(('c','int16'),('d','uint16'),('c5','int16'),('c3','int16'),('n','uint16'),('u','uint8'))};Y=np.full((len(YS),105,n),BAD,'int16');q=lambda v:np.clip(np.round(v*10),-32000,32000).astype('int16');BS=2000;ir=np.random.default_rng(1).permutation(n)
    for b in range(0,n,BS):
        g=np.sort(ir[b:b+BS]);V=np.zeros((len(g),105,6));y=np.full((len(g),105,len(YS)),BAD,'int16');work(P[g],S[g],A,od,M,MG,O,C,F,dead,cost,YE,V,y);I=np.array([IX[int(s)][:4] for s in S[g]])[:,None]
        ok=(V[:,:,4]>=30)&(V[:,:,5]>=5)&(((W-1-S[g])/PY)[:,None]>=7.92);K['c'][g]=np.where(ok,q(V[:,:,0]),BAD);K['d'][g]=np.clip(np.round(-V[:,:,1]*10),0,1000);K['c5'][g]=q(V[:,:,2]);K['c3'][g]=q(V[:,:,3]);K['n'][g]=np.clip(V[:,:,4],0,65000);K['u'][g]=ok*((V[:,:,0]>I[:,:,0])*1+(V[:,:,1]>I[:,:,1])*2+(V[:,:,2]>I[:,:,2])*4+(V[:,:,3]>I[:,:,3])*8);Y[:,:,g]=y.transpose(2,1,0)
        print(b+len(g),n,round(time.time()-T0),'초',flush=True)
    keep=(K['c']>BAD).any(1)|((P>=0).sum(1)==1)                # 105가지 모두 성적이 없는 조합은 뺀다
    for d in(O1,O2):os.makedirs(d,exist_ok=True)
    np.save(f'{O1}/p.npy',P[keep].astype('int16'));np.save(f'{O1}/s.npy',S[keep].astype('int16'))
    for k,v in K.items():np.save(f'{O1}/{k}.npy',v[keep])
    json.dump(dict(m=m,band=B,it=[['C',i,0] for i in IT],R=R,ways=WAYS,ix=IX,start0=str(D[0])[:10],end=str(D[-1])[:10],n=int(keep.sum()),tried=n),open(f'{O1}/meta.json','w'),ensure_ascii=False)
    np.save(f'{O2}/y.npy',Y[:,:,keep]);l=np.log(ix/ix[0]);json.dump(dict(years=YS.tolist(),ye=YE.tolist(),ix=[round(float(x),4) for x in l[YE]],s={int(s):round(float(l[int(s)]),4) for s in np.unique(S)}),open(f'{O2}/yr.json','w'))
    c=K['c'][keep];print('끝',m,B,int(keep.sum()),'/',n,'성적 있는 칸',int((c>BAD).sum()),'지수 대비 우수',int((K['u'][keep]&3==3).sum()),round(time.time()-T0),'초')
if __name__=='__main__':main(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 0)
