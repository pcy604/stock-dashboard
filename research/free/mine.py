# 평균 5종목 이상(자료가 있는 첫 주부터 끝까지) 담기는 조합을 빠짐없이 찾는다. 조건을 더하면 종목은 줄기만 하므로, 부모가 5 미만이면 자식은 볼 필요가 없다. 성적은 보지 않는다.
# python mine.py KR 결과폴더 [팩터 최대]
import sys,json,time,numpy as np,numba as nb
tag,out=sys.argv[1:3];mx=int(sys.argv[3]) if len(sys.argv)>3 else 6;z=np.load(f'{out}/D_{tag}.npz');A=z['A'];rows=json.load(open(f'{out}/D_{tag}.json'));W=A.shape[1]-1;A=np.ascontiguousarray(A[:,:W]).copy();n=len(rows)
FL=list(dict.fromkeys(r[0] for r in rows if r[0]!='신호'));fid=np.array([FL.index(r[0]) if r[0]!='신호' else 100+i for i,r in enumerate(rows)])
@nb.njit(inline='always')
def pc(x):
    x=x-((x>>np.uint64(1))&np.uint64(0x5555555555555555));x=(x&np.uint64(0x3333333333333333))+((x>>np.uint64(2))&np.uint64(0x3333333333333333));x=(x+(x>>np.uint64(4)))&np.uint64(0x0f0f0f0f0f0f0f0f);return (x*np.uint64(0x0101010101010101))>>np.uint64(56)
@nb.njit(parallel=True)
def ext(A,par,cand,ptr,need,st,cnt):
    # par[i] 의 비트를 만들고 cand 와 겹치는 수를 센다. 시작 주 = 조합 안에서 가장 늦은 자료 시작
    for i in nb.prange(len(par)):
        W,K=A.shape[1],A.shape[2];b=np.empty((W,K),np.uint64);s0=0
        for w in range(W):
            for k in range(K):b[w,k]=A[par[i,0],w,k]
        for x in par[i]:
            if x<0:break
            s0=max(s0,st[x])
            for w in range(W):
                for k in range(K):b[w,k]&=A[x,w,k]
        for c in range(ptr[i],ptr[i+1]):
            t=0;s=max(s0,st[cand[c]]);a=A[cand[c]]
            for w in range(s,W):
                for k in range(K):t+=pc(b[w,k]&a[w,k])
            cnt[c]=t/(W-s)
w0=np.array([[int(np.unpackbits(a[w].view('uint8')).sum()) for w in range(W)] for a in A]);fst={}
for f in set(fid):
    c=w0[fid==f].sum(0);fst[f]=int(np.argmax(c>=.5*np.median(c[c>0]) if f<99 else c>0)) # 팩터 자료가 자리 잡은 첫 주
st=np.array([fst[f] for f in fid]);
import os
if os.path.exists(f'{out}/st_{tag}.npy'):st=np.load(f'{out}/st_{tag}.npy')
nf=n;lv=[(i,) for i in range(n) if w0[i,st[i]:].mean()>=5];res=[];T=time.time();print(tag,'팩터 시작 주',{FL[f]:v for f,v in fst.items() if f<99 and v});print(1,len(lv),'/',nf)
sig=np.arange(nf,n);keep=[np.array(lv)]
for d in range(2,mx+1):
    S=set(lv);ok2={}
    par=[];cand=[];ptr=[0]
    one=np.array(sorted({x for p in lv for x in p}))
    for p in lv:
        cs=[int(c) for c in one if c>p[-1] and fid[c]>fid[p[-1]]] if d<=2 else [int(c) for c in nxt.get(p[1:],()) if fid[c]>fid[p[-1]] and all(p[:i]+p[i+1:]+(int(c),) in S for i in range(len(p)))]
        if cs:par.append(p);cand+=cs;ptr.append(len(cand))
    if not cand:print(d,0);break
    cnt=np.zeros(len(cand));ext(A,np.array(par),np.array(cand),np.array(ptr),5.,st,cnt);new=[]
    for i,p in enumerate(par):
        for c in range(ptr[i],ptr[i+1]):
            if cnt[c]>=5:new.append(p+(cand[c],))
    print(d,'후보',len(cand),'남음',len(new),'초',round(time.time()-T),flush=True);keep.append(np.array(new));nxt={}
    lv=new if d<3 else [p for p in new if fid[p[-1]]<99] # 매수 신호가 든 조합은 조건 3개까지, 팩터만으로는 6개까지
    for p in lv:nxt.setdefault(p[:-1],[]).append(p[-1])
    if not lv:break
np.savez(f'{out}/K_{tag}.npz',st=st,**{f'n{i+1}':k for i,k in enumerate(keep)})
