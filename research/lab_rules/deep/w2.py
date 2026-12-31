# 매주 신호로 사기: 빈자리만 그 주에 조건에 맞는 종목으로 채우고, 종목마다 따로 판다(고점 대비 하락 / 산 지 N주). 시작 주 13가지로 흔들림까지
exec(open('core.py').read());sys.path.insert(0,H);import simh as Y,time
KK=[q for q in K if q[0][:2]!='종합']+([q for q in KN if q[0][:2]=='종합' and '균등' not in q[0]] if m=='KR' else [KN[0]]+[q for q in K if q[0] in('종합2','종합3','종합4','종합5')])
if m=='KR':KK.append(('후보20',[C('opm_chg','80~90%'),Sg('미국 근원물가 12개월 평균 위',3),Sg('한국 10년 금리 12개월 평균 위',2)],(0,3,0,4)))
EX=[('고점10%',7,1),('고점15%',7,2),('고점20%',7,3),('고점25%',7,4),('고점30%',7,5),('4주',9,1),('13주',9,3),('26주',9,4),('52주',9,5)];WW=[(o,c,k,v) for o in(0,1) for c in(1,2,3,4,5) for _,k,v in EX];NW=len(WW)
n=len(KK);sp=[spec(i,w) for _,i,w in KK];PP=np.array([s[0] for s in sp]);r=np.repeat(np.array([s[2] for s in sp]),NW,0);D2=Y.pack(z)
for g in range(n*NW):
    o,c,kk,v=WW[g%NW];r[g,:4]=(o,c,0,0);r[g,kk]=v
s00=np.where(PP>=0,S0[PP],0).max(1);CA0=np.full((n,2,W,od.shape[2]),-1,od.dtype);Y.cand(A,PP,np.zeros(n,int),od[:2].copy(),CA0)
def go(k):                                              # 첫 매수를 k주 미룬다
    CA=CA0.copy()
    for i in range(n):CA[i,:,:s00[i]+k]=-1
    s=np.repeat(s00+k,NW);o=np.zeros((n*NW,6));E=np.zeros((n*NW,W));Y.run(CA,NW,r,D2,cost,s,ye,o,np.full((n*NW,NY),np.nan),np.zeros((n*NW,NY)),E);return met(E,s,ix,ye),o,s
KS=(0,1,2,3,5,8,13,21,26,34,39,47);V=[];O=[]
for k in KS:
    v,o,s=go(k);V.append(v);O.append(o)
    if k==0:s0_=s
V=np.array(V);n=len(KK);J={}
for i,(nm_,it,w) in enumerate(KK):
    I=met(ix[None],np.array([s0_[i*NW]]),ix,ye)[0];c=V[:,i*NW:(i+1)*NW,0];d=V[:,i*NW:(i+1)*NW,1];md=np.median(c,0);lo=c.min(0);hi=c.max(0);wd=np.median(d,0);b=np.argsort(-md)[:3];print(f'{nm_} 지수 {I[0]:.1f}/{I[1]:.0f} | 90가지 가운데 {np.median(md):.1f}/{np.median(wd):.0f}, 지수보다 높은 방법 {(md>I[0]).mean():.0%}, 시작 주에 따른 폭 가운데 {np.median(hi-lo):.1f}%p |',' ; '.join(f"{('큰','작')[WW[x][0]]}{(0,5,10,20,30,50)[WW[x][1]]} {[e[0] for e in EX if e[1:]==WW[x][2:]][0]} {md[x]:.1f}({lo[x]:.1f}~{hi[x]:.1f})/{wd[x]:.0f}({d[:,x].min():.0f})" for x in b),flush=True)
    J[nm_]=dict(c=c.round(2).tolist(),d=d.round(2).tolist())
ec=np.median(np.median(V[:,:,0],0).reshape(n,2,5,9),(0,1,2));ew=np.median((V[:,:,0].max(0)-V[:,:,0].min(0)).reshape(n,2,5,9),(0,1,2));ed=np.median(np.median(V[:,:,1],0).reshape(n,2,5,9),(0,1,2))
print('파는 방법별(가운데)',[f'{e[0]} {a:.1f}/{b:.0f} 폭{q:.1f}' for e,a,b,q in zip(EX,ec,ed,ew)]);json.dump(dict(J=J,WW=WW),open(f'w2_{m}.json','w'))
