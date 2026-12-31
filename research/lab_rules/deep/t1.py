import sys,json,numpy as np
m=sys.argv[1];src=open('w3.py').read().split('\nbad=np')[0];sys.argv=['x',m,'0','1'];exec(src)
q=np.load(f'w5_{m}.npz');P5=q['P'];r5=q['res'].astype(float);x5=q['x'].astype(float);W2=q['W2'];ST=J['ST'] if 'ST' in J else json.load(open(f'../q2/S_{m}.json'));f=lambda i:np.unpackbits(A[i].view('uint8'),axis=1,bitorder='little')[:,:N_].astype(bool);N_=z['C'].shape[1]
def nm(t):
    k,a,b=IT[t]
    if k=='C':return f'{R[a][0]}[{R[a][2]}]'
    if k=='S':return f"{ST[a%nS][a>=nS]}→{('','안삼','절반','현금')[b]}"
    if k=='R':return ['손절','고점','RS','보유','재매수금지','불타기','상한'][a-6]+f' {b}'
    return '쉼 '+'·'.join(str(i+1) for i in range(12) if a>>i&1)
EN={(7,1):'고점-10',(7,2):'고점-15',(7,3):'고점-20',(7,4):'고점-25',(7,5):'고점-30',(9,1):'4주',(9,3):'13주',(9,4):'26주',(9,5):'52주'}
c=np.median(r5[...,0],2);cl=r5[...,0].min(2);ch=r5[...,0].max(2);d=np.median(r5[...,1],2);dl=r5[...,1].min(2);y5=np.median(r5[...,2],2);y3=np.median(r5[...,3],2);I=r5[:,:,0,4:];ok=(x5[...,0]>=30)&(x5[...,2]*W/(W-x5[...,3])>=5)&(x5[...,5]>=8);be=ok&(c>I[...,0]);g=be&(y5>x5[...,6])&(y3>x5[...,7]);full=x5[...,3]<60
def keep(p):
    M=np.zeros((W,N_),bool);has=False
    cs=[IT[t][1] for t in p[:2] if t>=0 and IT[t][0]=='C']
    if not cs:return None
    M=f(cs[0])
    if len(cs)>1:M=M|f(cs[1]) if p[2] else M&f(cs[1])
    s=S0[cs].max();x=M[s:-1];return (x&M[s+1:]).sum()/x.sum()
OUT={}
def top(t,k,s,n=6):
    print('##',m,t,int(k.sum()));s=np.where(k,s,-1e9);b=s.argmax(1);v=s.max(1);o=[]
    for i in np.argsort(-v)[:n]:
        a=b[i];w=W2[a];p=P5[i];kp=keep(p);e=dict(v=dict(c=c[i,a],cl=cl[i,a],ch=ch[i,a],dl=dl[i,a],c5=y5[i,a],ic=I[i,a,0],id=I[i,a,1],yr=int(str(z['D'][int(x5[i,a,3])])[:4]),keep=None if kp is None else 100*kp,win=100*(c[i]>I[i,:,0]).mean()),p=p.tolist(),w=w.tolist(),n=(' 또는 ' if p[2] else ' + ').join(nm(t) for t in p[:2] if t>=0));o.append(e)
        print(e['n'],'|',('시총큰','시총작')[w[0]],(0,5,10,20,30,50)[w[1]],EN[(w[2],w[3])],f"| {c[i,a]:.1f}({cl[i,a]:.1f}~{ch[i,a]:.1f}) / {d[i,a]:.1f}(최악{dl[i,a]:.1f}) 5y{y5[i,a]:.1f} 3y{y3[i,a]:.1f} | 지수 {I[i,a,0]:.1f}/{I[i,a,1]:.0f} 5y{x5[i,a,6]:.1f} 시작{str(z['D'][int(x5[i,a,3])])[:7]} | 매도{x5[i,a,0]:.0f} 투자{x5[i,a,1]*W/(W-x5[i,a,3]):.2f} 종목{x5[i,a,2]*W/(W-x5[i,a,3]):.1f} 이긴해{x5[i,a,4]:.0f}/{x5[i,a,5]:.0f} 최고해빼고{x5[i,a,8]:+.1f} 5년승률{x5[i,a,9]:.2f} | 90방법 이김 {(c[i]>I[i,:,0]).mean():.0%} 가운데 {np.median(c[i]):.1f}/{np.median(d[i]):.0f} | 유지 {'매크로·규칙만' if kp is None else f'{kp:.0%}'}")
    OUT[t]=o
top('수익',ok,c);top('수익 가장 나쁜 시작',ok,cl);top('낙폭',be,dl);top('종합',g,c/-dl)
if m=='KR':top('수익22년',ok&full,c);top('낙폭22년',be&full,dl);top('종합22년',g&full,c/-dl)
json.dump(OUT,open(f't1_{m}.json','w'),ensure_ascii=False,default=float)
