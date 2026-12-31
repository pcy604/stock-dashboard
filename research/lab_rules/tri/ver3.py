import os,sys;T='/tmp/claude-0/s/669558434916/scratchpad/wt_rules/research/lab_rules/tri/';sys.path.insert(0,T);exec(open(T+'core3.py').read().replace("os.path.abspath(__file__)","T+'x'"))
z3=np.load(f'w3_{m}_0.npz');k=z3['k'];v3=z3['v'];g=np.random.default_rng(3).choice(len(k),600,replace=False);mx=0
for b in range(0,600,30):
    q=g[b:b+30];p=z3['P'][k[q,0]].astype(int);v,o,s,I,_,_=measure([spec3((*x,-1)) for x in p],W8);i=np.arange(30)*8+k[q,1];a=np.column_stack([v[i,0],v[i,1],o[i,2],o[i,4],s[i]]);mx=max(mx,np.abs(a-v3[q][:,[0,1,4,5,6]]).max())
print(m,'두 개 조합 600개 대조, 가장 큰 차이',mx)
SD=np.load(T+f'seed_{m}.npz')['P'].astype(int);S=SD[np.random.default_rng(2).choice(len(SD),25,replace=False)];t=triples(S);seen=set();n=0
for q,(i,j,r) in enumerate(S):                         # 하나씩 따져서 세기
    if j<0:continue
    for x in USE:
        if x in(i,j) or any(IT[y][0]==IT[x][0]=='C' and fa[IT[y][1]]==fa[IT[x][1]] for y in(i,j)) or any(IT[y][0]==IT[x][0] and IT[x][0] in 'SR' and IT[y][1]==IT[x][1] for y in(i,j)) or sum(IT[y][0]=='S' for y in(i,j,x))>2:continue
        key=(frozenset((i,j,x)),0) if not r else (frozenset((i,j)),x)
        if key in seen:continue
        seen.add(key);n+=1
print(m,'세 개 만들기 대조',len(t),n)
rng=np.random.default_rng(5);t=triples(SD);bad_=0      # 종목 표시를 느리게 다시 만들어 대조
for q,x in t[rng.choice(len(t),200,replace=False)]:
    i,j,r=SD[q];mk=spec3((i,j,r,x))[0];cs=[c for c in(i,j) if IT[c][0]=='C'];w=rng.integers(W);U_=lambda a:set(np.flatnonzero(np.unpackbits(a.view('uint8'),bitorder='little')));e=U_(A[U][w])
    if cs:e=U_(A[IT[cs[0]][1]][w]);
    if len(cs)>1:e=(e|U_(A[IT[cs[1]][1]][w])) if r else e&U_(A[IT[cs[1]][1]][w])
    if IT[x][0]=='C':e&=U_(A[IT[x][1]][w])
    bad_+=e!=U_(mk[w])
print(m,'종목 표시 불일치',bad_)
