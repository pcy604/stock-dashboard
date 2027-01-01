import sys,os
T='/tmp/claude-0/s/669558434916/scratchpad/wt_rules/research/lab_rules/tri/'
sys.argv=['run4.py','0','1','s'];__file__=T+'run4.py';__name__='x';exec(open(T+'run4.py').read())
# 1) 빠짐·겹침: 씨앗 전체에서 (씨앗,더할 것)을 단순 집합으로 만든 것과 비교
def can(i,j,r,t,x):return ('o',min(i,j),max(i,j),*sorted((t,x))) if r else ('a',*sorted((i,j,t,x)))
Sset=[tuple(map(int,s)) for s in SD];A_=set();B_=[]
for q in range(len(Sset)):
    i,j,r,t=Sset[q];B_+=[can(*Sset[q],int(x)) for x in more(q)]
    k=CP_[i,USE]&CP_[j,USE]&CP_[t,USE]
    if sum(kd3[x]==1 for x in(i,j,t))==2:k&=kd3[USE]!=1
    A_|={can(*Sset[q],int(x)) for x in USE[k]}
print('씨앗',len(Sset),'단순 집합',len(A_),'계산기',len(B_),'겹침',len(B_)-len(set(B_)),'빠짐',len(A_-set(B_)),'더 많음',len(set(B_)-A_),flush=True)
N_=z['C'].shape[1];F=lambda i:np.unpackbits(A[i].view('uint8'),axis=1,bitorder='little')[:,:N_].astype(bool)
k=open(T+'k6.py').read();body=k[k.index("O,C_,L_,F_,dead="):k.index("K_=int(sys.argv[1])")];exec(body)
rng=np.random.default_rng(1);bad=0;t0=time.time();c=0
while time.time()-t0<45 and c<80:
    q=int(rng.integers(len(SD)));x=int(rng.choice(more(q)));p=(*map(int,SD[q]),x)
    if any(IT[y][0]=='R' for y in(p[0],p[1],p[3],p[4])):continue
    w=tuple(int(v) for v in W8[rng.integers(8)]);sp=spec3(p)
    e=measure([sp],np.array([w]))[5][0];se,_=slow(p,w,sp[2]);a=np.asarray(e[sp[2]:]);b=np.asarray(se[sp[2]:]);d=np.abs(b/a-1).max();c+=1
    if d>1e-4:bad+=1;print(p,w,d,a[-1],b[-1])
print('독립 계산기 비교',c,'불일치',bad)
