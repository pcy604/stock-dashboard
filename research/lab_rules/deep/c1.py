# 수익 큰 조합에 항목 하나씩 더해 낙폭이 줄어드는지. python c1.py KR|US
import sys;src=open('b1.py').read().split("if __name__")[0];exec(src)
P=[];V=[];I=[];b=0
for x,y in((f'all_{m}',f'allp_{m}'),(f'rp_{m}',f'pass_{m}')):
    q=np.load(f'../t2/{x}.npz');p=np.load(f'../t2/{y}.npz')['P'];P+=p.tolist();V.append(q['v'][:,0]);I.append(q['i']+b*335);b+=len(p)
c=np.concatenate(V).astype(float);i=np.concatenate(I)//335;best=np.full(len(P),-99.);np.maximum.at(best,i,c);u=[];seen=set()
for j in np.argsort(-best):
    p=P[j]
    if p[2] or tuple(p) in seen or any(isrs(IT[t]) for t in p[:2] if t>=0):continue
    seen.add(tuple(p));u.append([tuple(IT[t]) for t in p[:2] if t>=0])
    if len(u)>=8000:break
rl=[w for w in WY][::10];v=np.concatenate([run([(q,w) for q in u[a:a+200] for w in rl]) for a in range(0,len(u),200)]).reshape(len(u),len(rl),-1);ok=(v[:,:,13-1]>=0);sh=(v[:,:,0]>v[:,:,15]).mean(1);md=np.median(v[:,:,0]-v[:,:,15],1);ho=np.median(v[:,:,12]*W/(W-v[:,:,14]),1)
k=[j for j in np.argsort(-md) if sh[j]>=2/3 and ho[j]>=5];B=[];cnt={}
for j in k:                                               # 같은 항목이 겹쳐 쏠리지 않게 항목마다 셋까지
    if any(cnt.get(t,0)>=3 for t in u[j]):continue
    for t in u[j]:cnt[t]=cnt.get(t,0)+1
    B.append(j)
    if len(B)>=30:break
print(m,'본 쌍',len(u),'후보',len(k),'바탕',len(B),flush=True)
for j in B:print(' + '.join(map(nm,u[j])),'가운데',np.median(v[j,:,0]).round(1),np.median(v[j,:,1]).round(0),'지수 이긴 방법',sh[j].round(2),'시작',str(z['D'][int(v[j,0,14])])[:7])
json.dump([u[j] for j in B],open(f'c1b_{m}.json','w'))
rows=[];agg={}
fa=lambda t:R[t[1]][0] if t[0]=='C' else None
for a_,j in enumerate(B):
    q=u[j];T=[t for t in FT if t not in q and not(t[0]=='C' and fa(t) in [fa(x) for x in q]) and not(t[0] in 'SR' and any(x[0]==t[0] and x[1]==t[1] for x in q)) and not(t[0]=='S' and sum(x[0]=='S' for x in q)==2)]
    L=[(q+[t],w) for t in T for w in W12];x=run(L).reshape(len(T),12,-1);bs={}
    for t,y in zip(T,x):
        s=int(y[0,14])
        if s not in bs:bs[s]=run([(q,w) for w in W12],ms=s)
        o=bs[s];h=np.median(y[:,12])*W/(W-s);dm=y[:,1]-o[:,1];g=bool(((dm>=5)&(y[:,0]>y[:,15])).mean()>.5 and h>=5);r=[a_,nm(t),float(np.median(dm)),float(np.median(y[:,0]-o[:,0])),float(np.median(y[:,0])),float(np.median(y[:,1])),g,float(h),s,float((y[:,0]>y[:,15]).mean())];rows.append(r);agg.setdefault(nm(t),[]).append(r)
    print(a_,flush=True) if a_%10==9 else 0
json.dump(rows,open(f'c1_{m}.json','w'),ensure_ascii=False)
A_=[(k,len(x),np.mean([r[6] for r in x]),np.median([r[2] for r in x]),np.median([r[3] for r in x])) for k,x in agg.items() if len(x)>=20]
print('## 거듭 낙폭을 줄이는 항목');[print(f'{k:36s} {n}개 중 {f:.0%} 낙폭 {d:+.0f} 수익 {c_:+.1f}') for k,n,f,d,c_ in sorted(A_,key=lambda q:(-q[2],-q[3]))[:25]]
