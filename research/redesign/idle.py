# 기본 규칙의 노는 현금은 어디서 오나: 같은 매수 조건에서 규칙을 하나씩 바꾼다. python idle.py KR|US 범위 P폴더 X폴더 초 출력
import sys,json;m,ui,p_,xd,sec,out=sys.argv[1:7];sys.argv=['',m,ui,'cell','1','0',p_,xd]
LIM=float(sec)
import rules as Q
from rules import *
Q.A,Q.C=orders();c_=lambda **k:tuple(k.get(a,v) for a,v in zip(AX,DEF))+(0,)
V={'기본 규칙':c_(),'처음부터 전액 매수':c_(pyr=0),'빈자리를 있는 종목에 나눔':c_(dv=1,cap=0),'전액 매수 + 빈자리 나눔':c_(pyr=0,dv=1,cap=0),'+ 지수 5주선 조건 없음':c_(pyr=0,dv=1,cap=0,ma=0),'+ RS 70 매도·선별 없음':c_(pyr=0,dv=1,cap=0,ma=0,rx=0),'+ 고점 -20% 매도 없음':c_(pyr=0,dv=1,cap=0,ma=0,rx=0,stop=0)}
R=[];T=time.time();r=np.zeros(W);f=np.zeros(3);cg=lambda r:(np.prod(1+r)**(52/W)-1)*100
def md(r):e=np.cumprod(1+r);return (e/np.maximum.accumulate(np.maximum(e,1))-1).min()*100
for q,c in enumerate(entries(None)):
    if q>=32597 or time.time()-T>LIM:break
    for v,rl in V.items():go(c,rl,r,f);R.append((q,v,cg(r),md(r),f[2]*100,f[0],f[1]))
d=pd.DataFrame(R,columns=['q','v','c','d','inv','sell','hold']);ok=d[(d.v=='기본 규칙')&(d.sell>=30)&(d.hold>=1)].q;d=d[d.q.isin(ok)];B_=cg(b);g=d.groupby('v',sort=False).agg(투자비중=('inv','mean'),연수익=('c','median'),낙폭=('d','median'),지수초과=('c',lambda x:(x>B_).mean()*100));print(m,I['name'],'조건',d.q.nunique(),'지수 %.1f/%.0f'%(B_,md(b)));print(g.round(1).to_string());json.dump(dict(n=int(d.q.nunique()),v={k:x.to_dict() for k,x in g.iterrows()}),open(out,'w'),ensure_ascii=False,default=float)
