# 조건 → 수익률 관계: 335가지 방법 전부 잰 단독·쌍 자료에서, 그 항목을 뺀 같은 상대와 비교
exec(open('/tmp/claude-0/s/669558434916/scratchpad/gr/dp/core.py').read())
gd=json.load(open(H+f'out/grade_W{m}.json'));IT=gd['IT'];WY=[tuple(w) for w in gd['WY']]
isrs=lambda t:(t[0]=='R' and t[1]==8) or (t[0]=='C' and R[t[1]][0].startswith('rs') and not R[t[1]][0].startswith('rsi'))
FT=[tuple(t) for t in IT if not isrs(t)]
# 항목 하나 + 담는 방법 12가지(순서 큰·작은 × 10·20종목 × 같은·시총 금액 × 13·52주에서 고르게)
W12=[(o,c,w,r) for o in(0,1) for c in(2,3) for w,r in((0,2),(1,4),(2,3))]
if __name__=='__main__':
    ref=run([([],w) for w in W12]);L=[([t],w) for t in FT for w in W12];v=run(L).reshape(len(FT),12,-1);out=[]
    print(m,'아무 조건 없음 중앙',np.median(ref[:,0]).round(1),np.median(ref[:,1]).round(0))
    base={}
    for i,t in enumerate(FT):
        s=int(v[i,0,14])
        if s not in base:base[s]=run([([],w) for w in W12],ms=s)
        b=base[s];x=v[i];out.append([nm(t),float(np.median(x[:,0]-b[:,0])),float(np.median(x[:,1]-b[:,1])),float((x[:,0]>b[:,0]).mean()),float((x[:,1]>b[:,1]).mean()),float(np.median(x[:,0])),float(np.median(x[:,1])),float(np.median(x[:,0]-x[:,15])),float(np.median(x[:,12]*W/(W-s))),s,float(np.median(x[:,2]-b[:,2]))])
    json.dump(out,open(f'b1_{m}.json','w'),ensure_ascii=False);g=[o for o in out if o[8]>=5]
    for nm_,k in(('수익 올림',lambda o:-o[1]),('수익 내림',lambda o:o[1]),('낙폭 줄임',lambda o:-o[2])):
        print('##',m,nm_)
        for o in sorted(g,key=k)[:18]:print(f'{o[0]:34s} 수익차 {o[1]:+.1f} 낙폭차 {o[2]:+.0f} 12중 수익↑{o[3]:.2f} 낙폭↓{o[4]:.2f} | {o[5]:.1f}/{o[6]:.0f} 지수대비{o[7]:+.1f} 5년차{o[10]:+.1f} 종목{o[8]:.0f}')
