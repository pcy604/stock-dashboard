import sys;m=sys.argv[1];sys.argv=['x',m,'','','0','1'];exec(open('remeas2.py').read().split("if __name__")[0])
R=json.load(open(G+f'L_{m}.json'))['rows'];ST=json.load(open(G+f'S_{m}.json'));nS=len(ST)
def nm(t):
    k,a,b=IT[t]
    return f'{R[a][0]}[{R[a][2]}]' if k=='C' else f"{ST[a%nS][a>=nS]}/{b}" if k=='S' else f'{k}{a}-{b}'
P=[];V=[];I=[];b=0
for x,y in((f'all_{m}',f'allp_{m}'),(f'rp_{m}',f'pass_{m}')):
    q=np.load(x+'.npz');p=np.load(y+'.npz')['P'];P+=p.tolist();V.append(q['v']);I.append(q['i']+b*335);b+=len(p)
pass
q=np.load(f'fin_{m}.npz');v=q['v'].astype(float);i=q['i'];P=np.array(P)
be=v[:,0]>v[:,15];r=be&(v[:,2]>v[:,17])&(v[:,4]>v[:,19])&(v[:,1]>v[:,16]);full=v[:,14]<60;ra=v[:,0]/-v[:,1]
D5=A.copy()
if m=='KR':
    for t in('008080','065810','010780','031800','038920'):
        for j in np.flatnonzero(z['sym']==t):D5[:,:,j>>6]&=~np.uint64(1<<(j&63))
def meas(p,ways,AA=A):
    PP,o_,r_=spec(p);n=len(ways);X=np.repeat(PP[None],n,0);RR=np.repeat(r_[None],n,0);RR[:,:4]=ways;s=np.repeat(np.where(PP>=0,S0[PP],0).max(),n);o=np.zeros((n,6));E=np.zeros((n,W));Z.run(AA,X,X,np.full(n,o_),np.full((n,2),-1),od,RR,D,cost,1,s,ye,o,np.full((n,NY),np.nan),np.zeros((n,NY)),E);return met(E,s,ix,ye),o,s[0]
def top(t,k,s,n=5):
    print('##',m,t);q=np.flatnonzero(k);q=q[np.argsort(-s[q],kind='stable')];u=set()
    for x in q:
        p=P[i[x]//335];key=tuple(p)
        if key in u:continue
        u.add(key);w=list(WY[i[x]%335]);f=w.copy();f[0]=1-w[0];a,o,s0_=meas(p,WY);I0=met(ix[None],np.array([s0_]),ix,ye)[0];c,_,_=meas(p,[w,f]);d5=meas(p,[w],D5)[0][0] if m=='KR' else c[0]
        print((' 또는 ' if p[2] else ' + ').join(nm(t) for t in p[:2] if t>=0),'|',w,f'{c[0,0]:.1f}/{c[0,1]:.1f} 5y{c[0,2]:.1f} 3y{c[0,4]:.1f} 매도{v[x,10]:.0f} 시작{str(z["D"][s0_])[:7]} 투자{v[x,11]*W/(W-s0_):.2f} 종목{v[x,12]*W/(W-s0_):.1f} 이긴해{v[x,6]:.0f}/{v[x,7]:.0f} | 순서반대 {c[1,0]:.1f}/{c[1,1]:.0f} | 335방법 이긴비율 {(a[:,0]>I0[0]).mean():.2f} 중간 {np.median(a[:,0]):.1f}/{np.median(a[:,1]):.0f} | 5종목뺌 {d5[0]:.1f}/{d5[1]:.0f}')
        if len(u)>=n:break
top('수익',v[:,0]>-1e9,v[:,0])
top('낙폭',be,v[:,1]);top('종합',r,ra)
if m=='KR':top('수익22년',full,v[:,0]);top('낙폭22년',be&full,v[:,1]);top('종합22년',r&full,ra)
