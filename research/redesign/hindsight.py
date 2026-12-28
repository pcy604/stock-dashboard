# 연 20% 이상·낙폭 −25% 이내였던 장부 전략의 매수 조건을 흔들어 본다: 20종목 · 이웃 구간 · 가장 많이 번 종목 제외. python hindsight.py KR|US 장부폴더 P폴더 X폴더 출력
import sys,glob,json;m,led,p_,xd,out=sys.argv[1:6];sys.argv=['',m,{'KR':'0','US':'3'}[m],'multi','5','0',p_,xd]
import rules as Q;sys.path.insert(0,'.');import lab_start as LS
from rules import *
Q.A,Q.C=Q.orders();F=I['F'];d=pd.concat([pd.read_parquet(f,columns=['uid','CAGR','MDD','매도']) for f in glob.glob(f'{led}/{m}*.parquet') if 'pure' not in f]).drop_duplicates('uid');d=d[(d.CAGR>=20)&(d.MDD>=-25)&(d['매도']>=30)].copy();d['k']=d.uid.str.split('|').str[3].str.split('~').str[0]
y=np.asarray(D[t0+1:].year);R=[]
def cg(r,y0=None):s=y>=(y0 or Y_);return (np.prod(1+r[s])**(52/s.sum())-1)*100
def con(k):f,j=zip(*[(F.index(x.rpartition(':')[0]),int(x.rpartition(':')[2])) for x in k.split('+')]);return f,j,j
for k,g in d.groupby('k'):
    Y_=max(LS.year(m,k.split('+')),2005 if m=='KR' else 2015);bm=cg(b);c=con(k);rl=list(DEF)+[0];a=cg(go(c,rl));w=cg(go(c,rl[:1]+[3]+rl[2:]));nb_=[]
    for i in range(len(c[0])):
        for e in(-1,1):
            v=list(c[1]);v[i]+=e
            if 0<=v[i]<NB[c[0][i]]:nb_.append(cg(go((c[0],tuple(v),tuple(v)),rl)))
    ok=np.ones(B.shape[1:],bool)
    for i,j in zip(c[0],c[1]):ok&=B[i]==j
    lo=a
    for j in np.flatnonzero(ok.any(0)):
        sv=B[c[0][0],:,j].copy();B[c[0][0],:,j]=-1;lo=min(lo,cg(go(c,rl)));B[c[0][0],:,j]=sv
    R.append(dict(cond=k,y0=Y_,bm=bm,n=len(g),led=float(g.CAGR.max()),ten=a,twenty=w,nb=float(np.mean(nb_)),nbmax=max(nb_),drop=lo))
r=pd.DataFrame(R);print(r.round(1).to_string());J=dict(bm=r.bm.median(),conds=len(r),strat=int(r.n.sum()),ten=r.ten.median(),twenty=r.twenty.median(),nb=r.nb.median(),drop=r['drop'].median(),surv=int(((r.twenty>r.bm)&(r.nb>r.bm)&(r['drop']>r.bm)).sum()),led=r.led.median());print(J);json.dump(J,open(out,'w'),default=float)
