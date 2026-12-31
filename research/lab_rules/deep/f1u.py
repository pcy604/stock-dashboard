# 낙폭을 줄인 세 개 조합을 실제 운용 조건(종목당 10%, 비용 두 배)으로: 담는 방법 40가지에서 지수보다 높고 낙폭 25% 이내인 비율
src=open('b1.py').read().split("if __name__")[0];exec(src)
RW=json.load(open(f'c1_{m}.json'));B=[[tuple(t) for t in b] for b in json.load(open(f'c1b_{m}.json'))];name={nm(t):t for t in FT};WZ=[(o,c,w,r) for o in(0,1) for c in(2,3) for w in(0,1) for r in(1,2,3,4)]
c=[r for r in RW if r[6] and r[5]>=-28 and r[4]>=15];c.sort(key=lambda r:-(r[4]-0*r[5]));T=[(B[r[0]]+[name[r[1]]]) for r in c];seen=set();U_=[]
for q in T:
    k=frozenset(q)
    if k not in seen:seen.add(k);U_.append(q)
print(m,'낙폭 줄인 세 개 조합',len(U_));v=np.concatenate([run([(q,w,2) for q in U_[a:a+100] for w in WZ],cost=2*cost) for a in range(0,len(U_),100)]).reshape(len(U_),len(WZ),-1)
hi=(v[:,:,0]>v[:,:,15]).mean(1);ok=((v[:,:,0]>v[:,:,15])&(v[:,:,1]>=-25)).mean(1);h=np.median(v[:,:,12]*W/(W-v[:,:,14]),1);k5=(v[:,:,2]>v[:,:,17]).mean(1);k3=(v[:,:,4]>v[:,:,19]).mean(1);nw=(v[:,:,6]>v[:,:,7]/2).mean(1)
o=np.argsort(-(ok*1000+np.median(v[:,:,0],1)));O=[]
print('방법 3분의 2 넘게 (지수 이김 & 낙폭 25% 이내):',int((ok>=2/3).sum()),'절반 넘게',int((ok>.5).sum()))
for j in o[:25]:
    print(' + '.join(map(nm,U_[j])),f'| 가운데 {np.median(v[j,:,0]):.1f}/{np.median(v[j,:,1]):.0f} 지수 {v[j,0,15]:.1f} | 지수이김 {hi[j]:.2f} 둘다 {ok[j]:.2f} 5년 {k5[j]:.2f} 3년 {k3[j]:.2f} 이긴해절반 {nw[j]:.2f} | 5년 가운데 {np.median(v[j,:,2]):.0f} 종목 {h[j]:.0f} 시작 {str(z["D"][int(v[j,0,14])])[:4]}');O.append(U_[j])
json.dump(O,open(f'f1_{m}.json','w'))
