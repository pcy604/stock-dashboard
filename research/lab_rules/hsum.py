# 추세 보유(두 개 조합) 결과 묶기. python hsum.py 결과폴더 KR|US 입력폴더 조각수 → hold_<시장>.json
import sys,glob,json,os,numpy as np
D,m,Q,n0=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4])
fs=sorted(glob.glob(f'{D}/**/h_{m}_*.npz',recursive=True));assert len(fs)==n0,(len(fs),n0)
L=[np.load(f) for f in fs];j=[json.load(open(f[:-3]+'json')) for f in fs];my=np.concatenate([x['my'] for x in L]);assert len(np.unique(my))==len(my),'조각이 겹친다'
v=np.concatenate([x['v'] for x in L]).astype(float);i=np.concatenate([x['id'] for x in L]);IT,WY,NW,KT=j[0]['IT'],j[0]['WY'],j[0]['NW'],j[0]['KT'];P={k:p for x in j for k,p in x['P'].items()}
J=json.load(open(f'{Q}/L_{m}.json'));R=J['rows'];ST=json.load(open(f'{Q}/S_{m}.json'));nS=len(ST);z=np.load(f'{Q}/L_{m}.npz');ix=z['ix'].astype(float);ye=z['ye'].astype(int);yr=[int(str(d)[:4]) for d in z['D'][ye]]
def nm(t):
    k,a,b=IT[t]
    if k=='C':return f'{R[a][0]}[{R[a][2]}]'
    if k=='S':return f"{ST[a%nS][a>=nS]}이면 {('','새로 사지 않기','절반만','전부 현금')[b]}"
    if k=='R':return ['손절','고점 대비','RS 하락','보유','재매수 금지','불타기','상한'][a-6]+f' {b}'
    return '쉬는 달 '+'·'.join(str(i+1) for i in range(12) if a>>i&1)
pn=lambda p:(' 또는 ' if p[2] else ' + ').join(nm(t) for t in p[:2] if t>=0) or '아무 조건 없음'
N8=['자료 8년 이상','전체: 수익률 지수보다 높음','전체: 낙폭도 지수보다 얕음','최근 5년·3년 수익률도 지수보다 높음','매도 30번 이상·평균 5종목 이상','이긴 해가 절반 넘음','5년 보유 시 이긴 때가 절반 넘음','가장 좋은 해 빼도 이김','담는 방법을 바꿔도 절반 넘게 이김']
FN=sum(x['FN'] for x in L);FP=sum(x['FP'] for x in L);F=[[a,int(b),int(c)] for a,b,c in zip(N8,FN,FP)]
A=(v[:,6]>v[:,7]/2)&(v[:,9]>.5)&(v[:,8]>0)&(v[:,14]>.5);assert A.sum()==FN[8] and len(v)==FN[4];a=A&(v[:,1]>-25);F.append(['(참고) 여기에 낙폭 −25% 이내',int(a.sum()),int(len(np.unique(i[a]//NW)))])
row=lambda q:[pn(P[str(i[q]//NW)]),WY[i[q]%NW],*[round(float(x),2) for x in v[q]],int(i[q])]
def best(k,s,n=60):
    q=np.flatnonzero(k);q=q[np.argsort(-s[q])];_,f=np.unique(i[q]//NW,return_index=True);return [row(x) for x in q[np.sort(f)][:n]]
pk=np.concatenate([x['pk'] for x in L]);f=np.concatenate([x['F'] for x in L]);T={KT[c]:[int((pk==c).sum()),*[round(float(x),4) for x in f[pk==c].mean(0)]] for c in np.unique(pk)}
WC=sum(x['WC'] for x in L).sum(0)                                          # 담는 방법별 [개수, 지수보다 높음, 낙폭까지]
way={};wy=np.array(WY)
for c,n in enumerate(('순서','종목수','고점대비','RS')):way[n]={int(x):[round(float(y),4) for y in (WC[wy[:,c]==x].sum(0)/WC[wy[:,c]==x,0].sum())[1:]] for x in np.unique(wy[:,c])}
PK={}
for k in j[0]['pick']:
    u=sorted((tuple(x) for y in j for x in y['pick'].get(k,[])),reverse=True)[:100];nm_,y=k.rsplit('|',1);y=int(y);PK.setdefault(nm_,{})[yr[y]]=[round(float(np.mean([x[1] for x in u[:n]])),2) if u else None for n in (1,5,20,100)]+[round(float(ix[ye[y]]/ix[ye[y-1]]-1)*100,2)]
def seeds(q,NW,P,IT):                                                       # [조합, 조건, 통과한 방법 번호] — 세 개로 넓힐 때 그대로 읽는다
    if not len(q):return []
    q=np.sort(q.astype(np.int64));u,a=np.unique(q//NW,return_index=True);return [[P[str(x)],[IT[t] for t in P[str(x)][:2] if t>=0],(y%NW).tolist()] for x,y in zip(u,np.split(q,a[1:]))]
O=dict(쌍=int(len(my)),전략=int(len(my)*NW),깔때기=F,종류별=T,담는방법=way,해마다고르기=PK,수익순=best(A,v[:,0]),낙폭대비=best(A,v[:,0]/np.maximum(-v[:,1],1)),최근5년순=best(A,v[:,2]),낙폭25이내=best(a,v[:,0]),마지막기준만빼고수익순=best(v[:,8]>-1e9,v[:,0],30),통과=seeds(i[A],NW,P,IT),IT=IT,WY=WY)
json.dump(O,open(f'{D}/hold_{m}.json','w'),ensure_ascii=False);print(m,len(my),'통과 조합',len(O['통과']));[print('  ',*x) for x in F]
