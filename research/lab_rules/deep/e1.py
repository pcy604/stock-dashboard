exec(open('core.py').read())
KK=[(('옛 ' if n.startswith('종합') and m=='KR' else '')+n,i,w) for n,i,w in K if not(n.startswith('종합'))]+[(n,i,w) for n,i,w in KN if n.startswith('종합') and '균등' not in n]+([q for q in K if q[0] in('종합2','종합3','종합4','종합5')] if m=='US' else [])
v,E=run([(i,w) for _,i,w in KK],eq=True);s=int(v[:,14].max());r=E[:,s+1:]/E[:,s:-1]-1;ir=ix[s+1:]/ix[s:-1]-1;C_=np.corrcoef(np.vstack([r,ir]));n=len(KK);NM=[q[0] for q in KK]
print(m,str(z['D'][s])[:7],'부터. 지수와 같이 움직임',{a:round(float(C_[i,-1]),2) for i,a in enumerate(NM)})
g=lambda p:[i for i,a in enumerate(NM) if a.startswith(p)]
for a,b in(('수익','수익'),('낙폭','낙폭'),('종합','종합'),('수익','종합'),('수익','낙폭')):
    x=[C_[i,j] for i in g(a) for j in g(b) if i!=j];print(a,b,'상관 중앙',round(float(np.median(x)),2))
def mix(ids,R=52):                                       # 같은 금액, 52주마다 다시 맞춤(옮기는 비용 포함)
    h=np.ones(len(ids))/len(ids);e=[1.]
    for t in range(r.shape[1]):
        h=h*(1+r[ids,t])
        if (t+1)%R==0:T=h.sum()/len(ids);h=np.full(len(ids),T-abs(h-T).sum()*cost/len(ids))
        e.append(h.sum())
    e=np.array(e);y=(len(e)-1)/PY;return round(((e[-1]/e[0])**(1/y)-1)*100,1),round((e/np.maximum.accumulate(e)-1).min()*100,1)
print('같은 기간 하나씩',{a:mix([i]) for i,a in enumerate(NM)});y=(len(ir))/PY;q=np.cumprod(np.r_[1,1+ir]);print('지수',round((q[-1]**(1/y)-1)*100,1),round((q/np.maximum.accumulate(q)-1).min()*100,1))
for t,ids in(('수익 5개',g('수익')),('종합 5개',g('종합')),('수익5+종합5',g('수익')+g('종합')),('수익5+낙폭5',g('수익')+g('낙폭')),('종합1+수익 5개 반반은 생략',[])):
    if ids:print(t,mix(ids))
if m=='KR':
    j=g('종합1')[0];print('종합1과 하나씩 반반',{NM[i]:mix([j,i]) for i in range(n) if i!=j})
np.savez(f'e1_{m}.npz',r=r,ir=ir,D=z['D'][s+1:],n=NM)
