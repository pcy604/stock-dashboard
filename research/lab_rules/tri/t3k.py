# 상위 조합 정리. M Q [BAND TAG CLEAN] python t3k.py → t3k_<시장><TAG>.json
import os,sys;T=os.path.dirname(os.path.abspath(__file__))+'/';sys.path.insert(0,T);TG=os.environ.get('TAG','');FD=os.environ.get('FD') or('band' if TG else 'tri');exec(open(T+'core3.py').read())
F=lambda i:np.unpackbits(A[i].view('uint8'),axis=1,bitorder='little')[:,:N_].astype(bool);N_=z['C'].shape[1];ST=json.load(open(T+f'S_{m}.json'))
q=np.load(T+f'../out/{FD}/f3_{m}{TG}.npz');P5=q['P'];r5=q['res'].astype(float);x5=q['x'].astype(float);W2=q['W2'];H=q['H']
def nm(t):
    k,a,b=IT[t]
    if k=='C':return f'{R[a][0]}[{R[a][2]}]'
    if k=='S':return f"{ST[a%nS][a>=nS]}→{('','안삼','절반','현금')[b]}"
    if k=='R':return {10:'재매수금지',11:'불타기',12:'상한'}[a]+f' {b}'
    return '쉼 '+'·'.join(str(i+1) for i in range(12) if a>>i&1)
EN={(7,1):'고점-10',(7,2):'고점-15',(7,3):'고점-20',(7,4):'고점-25',(7,5):'고점-30',(9,1):'4주',(9,3):'13주',(9,4):'26주',(9,5):'52주'}
c=np.median(r5[...,0],2);cl=r5[...,0].min(2);ch=r5[...,0].max(2);dl=r5[...,1].min(2);y5=np.median(r5[...,2],2);y3=np.median(r5[...,3],2);I=r5[:,:,0,4:];ok=(x5[...,0]>=30)&(x5[...,2]*W/(W-x5[...,3])>=5)&(x5[...,5]>=8);be=ok&(c>I[...,0]);g=be&(y5>x5[...,6])&(y3>x5[...,7]);full=x5[...,3]<60
def nam(p):a=(nm(p[0])+(' 또는 ' if p[2] else ' + ')+nm(p[1])) if p[1]>=0 else nm(p[0]);return (f'({a})' if p[2] else a)+''.join(' + '+nm(x) for x in p[3:] if x>=0)
def keep(p):
    pp=[x for x in(p[0],p[1],*p[3:]) if x>=0 and IT[x][0]=='C']
    if not pp:return np.nan
    mk,_,s=spec3(p);M=np.unpackbits(mk.view('uint8'),axis=1,bitorder='little')[:,:N_].astype(bool);x=M[s:-1];return (x&M[s+1:]).sum()/max(x.sum(),1)
OUT={}
def top(t,k,s,n=5):
    s=np.where(k,s,-1e9);b=s.argmax(1);v=s.max(1);o=[];print('##',m,t,int((v>-1e8).sum()))
    for i in np.argsort(-v)[:n]:
        if v[i]<-1e8:break
        a=b[i];w=W2[a];o.append((P5[i].tolist(),w.tolist()));print(nam(P5[i]),'|',('큰','작')[w[0]],(0,5,10,20,30,50)[w[1]],EN[(w[2],w[3])],f"| {c[i,a]:.1f}({cl[i,a]:.1f}~{ch[i,a]:.1f})/{dl[i,a]:.0f} 5y{y5[i,a]:.1f} 3y{y3[i,a]:.1f} 지수{I[i,a,0]:.1f}/{I[i,a,1]:.0f} 5y{x5[i,a,6]:.1f} 3y{x5[i,a,7]:.1f}|시작{str(z['D'][int(x5[i,a,3])])[:4]} 매도{x5[i,a,0]:.0f} 투자{x5[i,a,1]*W/(W-x5[i,a,3]):.2f} 종목{x5[i,a,2]*W/(W-x5[i,a,3]):.1f} 이긴해{x5[i,a,4]:.0f}/{x5[i,a,5]:.0f} 90방법{(c[i]>I[i,:,0]).mean():.0%} 유지{keep(P5[i]):.0%}")
    OUT[t]=o
if __name__=='__main__':
    if FD=='band':assert str(q['IT'])==json.dumps(IT);nu=q['nu'];print('종목 수 평균·처음·끝',round(float(nu.mean())),int(nu[0]),int(nu[-1]),'지수와 차이(10·25·50·75·90% 자리) 수익',np.round(q['med'].mean(0)[:,0],1).tolist(),'낙폭',np.round(q['med'].mean(0)[:,1],1).tolist())
    print(m,'잰 것',q['cnt'][:,1].sum(),q['cnt'][0,0],'빠진 조각',q['miss'],'이긴 방법 수별',H[:,0].tolist(),'낙폭까지',H[:,1].tolist())
    top('수익',ok,cl);top('낙폭',be,dl);top('종합',g,c/-dl);top('수익 긴',ok&full,cl);top('낙폭 긴',be&full,dl);top('종합 긴',g&full,c/-dl)
    json.dump(OUT,open(f't3k_{m}{TG}.json','w'),ensure_ascii=False,default=int)
