# 매년 초, 그때까지의 성적만 보고 고른 전략을 다음 해 1년 들었을 때. python research/lab_ways/walk.py KR <그 시장 json> <D_·P_·Y_ 가 있는 폴더>
import sys,os,json;sys.path[:0]=['.','research','research/lab_ways']
import numpy as np,lab_start as L,fast as F,glob
S=sys.argv[3];tag=sys.argv[1];m=tag[:2]
rows=json.load(open(f'{S}/D_{tag}.json'));P=np.load(f'{S}/P_{tag}.npy');Y=np.load(f'{S}/Y_{tag}.npy',mmap_mode='r')
meta=json.load(open(sys.argv[2]));ys=meta['years'];b=np.array([meta['bench'][str(y)][0] for y in ys])/1e4
lab=lambda p:'+'.join('%s:%s'%tuple(rows[i][:2]) for i in p if i>=0) or '조건 없음'
y0=np.array([L.year(m,[f'{rows[i][0]}:{rows[i][1]}' for i in p if i>=0 and rows[i][0]!='신호']) for p in P]);K=100;first=max(L.BASE[m]+5,ys[0]+5)
best={}
for k in range(105):
    A=np.asarray(Y[:,k]).astype('float32');r,hi,lo,dd=(A[...,j]/1e4 for j in range(4));n=A[...,4]
    cum=np.zeros(len(P),'f4');peak=cum.copy();mdd=cum.copy();ns=cum.copy();ex=cum.copy();yrs=cum.copy()
    for i,y in enumerate(ys):
        if y>=first:
            ok=(yrs>=5)&(ns>=30)
            for nm,sc in (('수익',ex/np.maximum(yrs,1)),('수익÷낙폭',(cum/np.maximum(yrs,1))/np.maximum(-np.expm1(mdd),.05))):
                q=np.where(ok,sc,-9);t=np.argpartition(-q,K)[:K]
                best.setdefault((nm,y),[]).extend((float(q[j]),k,int(j),float(r[j,i])) for j in t if q[j]>-9)
        u=y>=y0;mdd=np.where(u,np.minimum(mdd,np.minimum(dd[:,i],cum+lo[:,i]-peak)),mdd);peak=np.where(u,np.maximum(peak,cum+hi[:,i]),peak);cum=np.where(u,cum+r[:,i],cum);ns+=n[:,i]*u;ex+=u*(r[:,i]-b[i]);yrs+=u
Yr=[y for y in ys if y>=first];ann=lambda v:round((np.exp(np.mean(v))-1)*100,1)
print(tag,Yr[0],Yr[-1],'지수',ann([b[ys.index(y)] for y in Yr]))
OUT=dict(tag=tag,y0=int(Yr[0]),y1=int(Yr[-1]),idx=float(ann([b[ys.index(y)] for y in Yr])),rows=[])
for nm in('수익','수익÷낙폭'):
    for k in(1,10,100):
        R=[];W=[]
        for y in Yr:
            z=sorted(best[nm,y],reverse=True)[:k];R.append(np.log(np.mean(np.exp([x[3] for x in z]))));W.append(R[-1]>b[ys.index(y)])
        OUT['rows'].append([nm,k,float(ann(R)),int(sum(W)),len(W)])
        print(nm,'상위',k,'연',ann(R),'지수보다 나은 해',sum(W),'/',len(W),[round((np.exp(x)-1)*100) for x in R])
print('해마다 1등',[(y,F.HN[(q:=max(best['수익',y]))[1]//15][0],F.WT[q[1]%15//5],F.EV[q[1]%5],lab(P[q[2]])) for y in Yr[-6:]])

json.dump(OUT,open(f'{S}/W_{tag}.json','w'),ensure_ascii=False)
