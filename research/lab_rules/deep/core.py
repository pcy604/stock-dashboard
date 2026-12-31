import sys,json,re,numpy as np
G='/tmp/claude-0/s/669558434916/scratchpad/gr/q/';H='/tmp/claude-0/s/669558434916/scratchpad/wt_rules/research/lab_rules/';sys.path.insert(0,G)
import numba as nb,sim3 as Z
m=sys.argv[1];PY=52.1775;s=open(H+'grade.py').read();exec(s[s.index('@nb.njit\ndef win'):s.index('rl=np.zeros')])
z=dict(np.load(G+f'L_{m}.npz'));z['st']=np.load(G.replace('/q/','/q2/')+f'S_{m}.npz')['st'];A=np.concatenate([z['A'],z['U'][None]]);U=len(A)-1;S0=np.append(z['s0'].astype(int),0);ye=z['ye'].astype(int);NY=len(ye);W=A.shape[1];D=Z.pack(z);ix=z['ix'].astype(float);od=z['od'];cost=float(z['cost']);R=json.load(open(G+f'L_{m}.json'))['rows'];ST=json.load(open(G+f'S_{m}.json'));nS=len(ST);yrs=z['D'].astype('datetime64[Y]').astype(int)+1970;N=z['C'].shape[1]
def C(f,b):
    k=[i for i,q in enumerate(R) if q[0]==f and q[2]==b];assert len(k)==1,(f,b,k);return('C',k[0],0)
SN=[a for a,_ in ST]+[b for _,b in ST]
def Sg(n,a):assert n in SN,n;return('S',SN.index(n),a)
def nm(t):
    k,a,b=t
    if k=='C':return f'{R[a][0]}[{R[a][2]}]'
    if k=='S':return SN[a]+('','→안삼','→절반','→현금')[b]
    if k=='R':return ['손절','고점','RS','보유','재매수금지','불타기','상한'][a-6]+f' {b}'
    return '쉬는달 '+'·'.join(str(i+1) for i in range(12) if a>>i&1)
def spec(it,w,orr=0):
    PP=np.full(6,-1);r=np.zeros(16,int);r[4]=r[14]=-1;r[:4]=w;c=0;s=0
    for k,a,b in it:
        if k=='C':PP[c]=a;c+=1
        elif k=='S':
            if s:r[14],r[15]=a,b
            else:r[4],r[5]=a,b
            s+=1
        elif k=='R':r[a]=b
        else:r[13]|=a
    if not c:PP[0]=U
    return PP,orr,r
def run(L,A=A,od=od,D=D,cost=cost,ix=ix,ye=ye,S0=S0,eq=False,ms=0):       # L = [(조건들, 방법, 상한 또는 0)] → met10 + 매도·투자·종목·회전 + 시작 + 지수
    sp=[spec(*x[:2]) for x in L];PP=np.array([s[0] for s in sp]);r=np.array([s[2] for s in sp]);n=len(L);W=A.shape[1];NY=len(ye)
    for i,x in enumerate(L):
        if len(x)>2 and x[2]:r[i,12]=x[2]
    s=np.maximum(np.where(PP>=0,S0[PP],0).max(1),ms);o=np.zeros((n,6));E=np.zeros((n,W));Z.run(A,PP,PP,np.zeros(n,int),np.full((n,2),-1),od,r,D,cost,1,s,ye,o,np.full((n,NY),np.nan),np.zeros((n,NY)),E);v=met(E,s,ix,ye);im={int(q):met(ix[None],np.array([q]),ix,ye)[0] for q in np.unique(s)};I=np.array([im[int(q)] for q in s]);o=np.column_stack([v,o[:,2:],s,I[:,:6]]);return (o,E) if eq else o
K=dict(KR=lambda:[
('수익1',[C('ma_gap:5','30~40%'),C('cr','50~60%')],(0,3,1,4)),('수익2',[C('ret4','30~40%'),C('ag','60~70%')],(1,3,2,3)),('수익3',[C('ret4','70~80%'),C('ato','60~70%')],(0,3,2,4)),('수익4',[C('ret:13','30~40%'),C('roa','50~60%')],(0,3,2,3)),('수익5',[C('pbr','2~2.5'),C('debt','30~40%')],(0,3,2,3)),
('낙폭1',[C('roe','10~20'),Sg('VIX 30 미만',1)],(1,5,4,1)),('낙폭2',[C('cr','10~20%'),Sg('VIX 30 미만',1)],(1,5,4,1)),('낙폭3',[C('cr','70~80%'),Sg('VIX 30 미만',1)],(0,5,4,1)),('낙폭4',[C('roa','40~50%'),Sg('VIX 30 미만',1)],(0,0,3,1)),('낙폭5',[C('ag','50~60%'),Sg('VIX 30 미만',1)],(1,0,5,1)),
('종합1',[C('macd_hist','40~50%'),Sg('미국 근원물가 12개월 평균 위',3)],(0,2,0,4)),('종합2',[C('opm_chg','80~90%'),Sg('미국 근원물가 12개월 평균 위',3)],(0,2,1,4)),('종합3',[C('vol:26','30~40%'),Sg('미국 근원물가 12개월 평균 위',3)],(0,5,2,3)),('종합4',[Sg('미국 근원물가 12개월 평균 위',3),Sg('VIX 40주 평균 아래',1)],(0,5,1,3)),('종합5',[Sg('10년-3개월 금리차 5주 평균 위',1),Sg('미국 근원물가 12개월 평균 위',3)],(0,0,2,4))],
US=lambda:[
('수익1',[C('ret:13','상위 10%'),C('turn4','90~100%')],(1,5,2,2)),('수익2',[C('rsi:14','70~80'),C('ag','0~10%')],(0,2,2,4)),('수익3',[C('ma_gap:20','상위 10%'),C('turn4','90~100%')],(1,5,2,3)),('수익4',[C('maxw13','90~100%'),C('gpa','60~70%')],(0,2,2,3)),('수익5',[C('roa','0~10%'),C('gpm','20~30%')],(0,3,2,1)),
('낙폭1',[C('er','70~80%'),Sg('미국 통화량 3개월 평균 아래',3)],(0,3,4,2)),('낙폭2',[Sg('미국 경기활동지수 12개월 평균 위',2),Sg('미국 통화량 3개월 평균 아래',3)],(0,3,5,4)),('낙폭3',[Sg('미국 통화량 3개월 평균 아래',3),('R',7,5)],(0,5,5,4)),('낙폭4',[Sg('미국 기준금리 3개월 평균 위',2),Sg('미국 통화량 3개월 평균 아래',3)],(0,3,0,1)),('낙폭5',[C('insd','순매도 0.1% 미만'),Sg('미국 통화량 3개월 평균 아래',3)],(0,5,5,1)),
('종합1',[C('opsd','80~90%'),Sg('금융여건지수 5주 평균 위',3)],(1,2,4,2)),('종합2',[C('roe','100 이상'),Sg('미국 통화량 3개월 평균 아래',3)],(1,4,2,1)),('종합3',[C('er','70~80%'),Sg('미국 통화량 3개월 평균 아래',3)],(0,3,3,2)),('종합4',[C('insd','순매도 0.1% 미만'),Sg('미국 통화량 3개월 평균 아래',3)],(0,4,3,3)),('종합5',[C('ma_gap:5','60~70%'),Sg('미국 통화량 3개월 평균 아래',3)],(0,4,2,2))])[m]()
KN=dict(KR=lambda:[
('종합1',[C('opm_chg','80~90%'),Sg('미국 근원물가 12개월 평균 위',3)],(0,2,1,4)),('종합2',[C('vol:26','30~40%'),Sg('미국 근원물가 12개월 평균 위',3)],(0,0,1,3)),('종합3',[Sg('미국 근원물가 12개월 평균 위',3),Sg('VIX 40주 평균 아래',1)],(0,5,1,3)),('종합4',[Sg('미국 근원물가 12개월 평균 위',3),('M',128,0)],(0,0,2,3)),('종합5',[Sg('10년-3개월 금리차 5주 평균 위',1),Sg('미국 근원물가 12개월 평균 위',3)],(0,0,2,4)),('긴수익1',[C('opm_chg','80~90%'),C('sector','화학·소재')],(1,2,2,1)),('종합1 균등',[C('opm_chg','80~90%'),Sg('미국 근원물가 12개월 평균 위',3)],(0,2,0,4))],
US=lambda:[('종합1',[C('opsd','80~90%'),Sg('금융여건지수 5주 평균 위',3)],(1,2,4,2))])[m]()
_nw=__import__('os').environ.get('NEW')
if _nw=='1':K=KN
_CO=lambda:Sg('미국 근원물가 12개월 평균 위',3);_KB=lambda:Sg('한국 10년 금리 12개월 평균 위',2)
if _nw=='3' and m=='KR':K=[('후보A 시총비중',[C('opm_chg','80~90%'),_CO(),_KB()],(0,2,1,4)),('후보B 균등',[C('opm_chg','80~90%'),_CO(),_KB()],(0,2,0,4)),('후보C 균등20',[C('opm_chg','80~90%'),_CO(),_KB()],(0,3,0,4)),('수익4+원달러',[C('ret:13','30~40%'),C('roa','50~60%'),Sg('원/달러 환율 40주 평균 위',1)],(0,3,2,3)),('수익4+근원물가',[C('ret:13','30~40%'),C('roa','50~60%'),_CO()],(0,3,2,3))]
f1=lambda v:f'{v[0]:.1f}/{v[1]:.0f}'
