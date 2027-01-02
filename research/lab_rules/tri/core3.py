# 세 개 조합(빈자리마다 그 주 신호로 채우는 방식) 공통. Q = 입력 폴더(L_*, 고친 S_*), 환경변수 M = KR|US
import sys,os,json,time,numpy as np,numba as nb
HERE=os.path.dirname(os.path.abspath(__file__));LR=os.path.dirname(HERE)+'/';sys.path.insert(0,LR);m=os.environ['M'];Q=os.environ['Q'];PY=52.1775
_s=open(LR+'pair.py').read().split('\nN=len(my)')[0].replace('sim3 as Z','simh as Z');_a=sys.argv;sys.argv=['x',m,'0','1'];g_=dict(__name__='g',__file__=f'{Q}/x.py');exec(_s,g_);sys.argv=_a;globals().update({k:v for k,v in g_.items() if k[:2]!='__' and k not in('m','sh','ns','LM','KO')})
_s=open(LR+'grade.py').read();exec(_s[_s.index('@nb.njit\ndef win'):_s.index('rl=np.zeros')])
isrs=np.array([(t[0]=='R' and t[1]==8) or (t[0]=='C' and R[t[1]][0].startswith('rs') and R[t[1]][0][:3]!='rsi') for t in IT]);bad=np.array([t[0]=='R' and t[1] in(6,7,8,9) for t in IT]);USE=np.flatnonzero(~isrs&~bad)   # RS 는 어디에도 쓰지 않는다. 손절·고점 대비·보유는 담는 방법이 정하므로 항목에서 뺀다
kd3=np.array(['CSRM'.index(t[0]) for t in IT]);a3=np.array([t[1] for t in IT]);f3=np.array([fa[t[1]] if t[0]=='C' else -1-i for i,t in enumerate(IT)])
def triples(SD):                                        # SD [n,3] = (항목,항목,또는). 더한 항목은 '모두 만족'. 같은 세 개가 여러 쌍에서 나오면 한 번만
    n=len(IT);rk=np.full((n,n),1<<30);x=np.flatnonzero((SD[:,2]==0)&(SD[:,1]>=0));rk[SD[x,0],SD[x,1]]=x;rk[SD[x,1],SD[x,0]]=x;o=[]
    for q,(i,j,r) in enumerate(SD):
        k=np.ones(len(USE),bool);nS_=0
        for x in(i,j):
            if x<0:continue
            nS_+=kd3[x]==1;k&=USE!=x
            if kd3[x]==0:k&=f3[USE]!=f3[x]
            if kd3[x] in(1,2):k&=~((kd3[USE]==kd3[x])&(a3[USE]==a3[x]))
        if nS_==2:k&=kd3[USE]!=1                         # 시장 상태는 계산기가 둘까지만 받는다
        if j<0:continue                                  # 하나짜리에 더하면 두 개 조합이라 이미 쟀다
        if not r:k&=(rk[i,USE]>q)&(rk[j,USE]>q)
        t=USE[k];o.append(np.column_stack([np.full(len(t),q),t]))
    return np.concatenate(o)
def spec3(p):                                           # p=(i,j,또는,t) → 종목 표시·규칙·시작 주
    r=np.zeros(16,int);r[4]=r[14]=-1;s=0;mk=None;s0=0
    for c,x in enumerate((p[0],p[1],*p[3:])):
        if x<0:continue
        k,a,b=IT[x]
        if k=='C':mk=A[a] if mk is None else (mk|A[a] if p[2] and c==1 else mk&A[a]);s0=max(s0,S0[a])
        elif k=='S':
            if s:r[14],r[15]=a,b
            else:r[4],r[5]=a,b
            s+=1
        elif k=='R':r[a]=b
        else:r[13]|=a
    return A[U] if mk is None else mk,r,s0
ixm={};CLEAN=os.environ.get('CLEAN')=='1'   # True 면 측정 시작 주 전에는 사지 않는다('또는' 조합은 한쪽 자료가 먼저 시작해 미리 산 종목을 들고 출발하던 것)
def IXM(q):
    if q not in ixm:ixm[q]=met(ix[None],np.array([q]),ix,ye)[0]
    return ixm[q]
od2=od[:2].copy();KM=od.shape[2]
def measure(sp,wy,shift=0,CA=None):                      # sp=[spec3], wy=[(순서,종목 수,매도 칸,값)] → v,o,s,지수
    L=len(sp);NW=len(wy);s0=np.array([x[2] for x in sp]);r=np.repeat(np.array([x[1] for x in sp]),NW,0);w=np.tile(wy,(L,1));r[:,0]=w[:,0];r[:,1]=w[:,1];r[:,2:4]=0;r[np.arange(L*NW),w[:,2]]=w[:,3]
    if CA is None:CA=np.full((L,2,W,KM),-1,od.dtype);PP=np.full((L,1),0);PP[:,0]=np.arange(L);Z.cand(np.stack([x[0] for x in sp]),PP,np.zeros(L,int),od2,CA)
    if shift or CLEAN:
        for i in range(L):CA[i,:,:s0[i]+shift]=-1
    s=np.repeat(s0+shift,NW);t=L*NW;o=np.zeros((t,6));E=np.zeros((t,W));Z.run(CA,NW,r,D,cost,s,ye,o,np.full((t,NY),np.nan),np.zeros((t,NY)),E);v=met(E,s,ix,ye);return v,o,s,np.array([IXM(int(q)) for q in s]),CA,E
W8=np.array([(o,3,kk,v) for o in(0,1) for kk,v in((7,3),(7,5),(9,4),(9,5))])
CRIT=('수익','낙폭','종합','수익(긴 기간)','낙폭(긴 기간)','종합(긴 기간)')
def crit(v,o,s,I):                                      # 줄마다 여섯 기준 점수(기준 밖은 -1e9). 낙폭·종합은 전체·최근 5년·3년 모두 지수를 넘은 것만
    ok=(o[:,2]>=30)&(o[:,4]*W/(W-s)>=5)&(v[:,7]>=8);be=ok&(v[:,0]>I[:,0]);g=be&(v[:,2]>I[:,2])&(v[:,4]>I[:,4])&(v[:,1]>I[:,1]);lo=s<60;n=-1e9;c=v[:,0];d=v[:,1];x=c/np.maximum(-d,1)
    return np.stack([np.where(ok,c,n),np.where(be,d,n),np.where(g,x,n),np.where(ok&lo,c,n),np.where(be&lo,d,n),np.where(g&lo,x,n)],1),ok,be
# 해마다의 끝 자산(로그 ×1000, 시작 주 = 0). 화면에서 아무 연도 구간이나 골라도 두 칸의 차이로 수익률이 나온다(2027-01-02 차니 "연도 필터 사용자가 걸 수 있게")
DY=z['D'].astype('datetime64[Y]').astype(int)+1970;YS=np.unique(DY);YE=np.array([np.flatnonzero(DY==y)[-1] for y in YS])
def yrs(E,s):
    with np.errstate(divide='ignore'):v=np.log(np.maximum(E[:,YE],1e-12)/E[np.arange(len(E)),s][:,None])*1000
    return np.where(YE[None]>s[:,None],np.clip(np.round(v),-32000,32000),-32768).astype('int16')
def yrmeta(s):return dict(years=YS.tolist(),ye=YE.tolist(),ix=[round(float(x),4) for x in np.log(ix[YE]/ix[0])],s={int(q):round(float(np.log(ix[q]/ix[0])),4) for q in np.unique(s)})
