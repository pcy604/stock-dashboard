# 채점 결과 묶기. python gsum.py 결과폴더 이름표(WKR 등) → grade_<이름표>.json
import sys,glob,json,numpy as np
D,tag=sys.argv[1:3];T,m=tag[0],tag[1:];H=__import__('os').path.dirname(__import__('os').path.abspath(__file__));Q=sys.argv[3]
fs=sorted(glob.glob(f'{D}/**/g_{T}{m}_*.npz',recursive=True));L=[np.load(f) for f in fs];j=[json.load(open(f[:-3]+'json')) for f in fs];v=np.concatenate([x['v'] for x in L]).astype(float);i=np.concatenate([x['id'] for x in L]);IT,WY,NW=j[0]['IT'],j[0]['WY'],j[0]['NW'];P={k:p for x in j for k,p in x['P'].items()}
x='M' if T=='M' else '';J=json.load(open(f'{Q}/L{x}_{m}.json'));R=J['rows'];ST=json.load(open(f'{Q}/S{x}_{m}.json'));nS=len(ST)
def nm(t):
    k,a,b=IT[t]
    if k=='C':return f'{R[a][0]} {R[a][2]}' if R[a][0][:3]=='월간:' else f'{R[a][0]}[{R[a][2]}]'
    if k=='S':return f"{ST[a%nS][a>=nS]}이면 {('','새로 사지 않기','절반만','전부 현금')[b]}"
    if k=='R':return ['손절','고점 대비','RS 하락','보유','재매수 금지','불타기','상한'][a-6]+f' {b}'
    return '쉬는 달 '+'·'.join(str(i+1) for i in range(12) if a>>i&1)
pn=lambda p:(' 또는 ' if p[2] else ' + ').join(nm(t) for t in p[:2] if t>=0) or '아무 조건 없음'
s0=v[:,15];W=dict(W=52.1775,M=12.)[T];ln=s0.max()-s0                       # 자료가 3년뿐인 조건(전환사채)은 뺀다
old=(v[:,7]>=8)
c=[('자료 8년 이상',old),('전체: 수익률 지수보다 높음',v[:,0]>v[:,16]),('전체: 낙폭도 지수보다 얕음',v[:,1]>v[:,17]),('최근 5년 수익률도 지수보다 높음',v[:,2]>v[:,18]),('최근 3년 수익률도 지수보다 높음',v[:,4]>v[:,20]),('매도 30번 이상·평균 5종목 이상',(v[:,10]>=30)&(v[:,12]>=5)),('이긴 해가 절반 넘음',v[:,6]>v[:,7]/2),('5년 보유 시 이긴 때가 절반 넘음',v[:,9]>.5),('가장 좋은 해 빼도 이김',v[:,8]>0),('담는 방법을 바꿔도 절반 넘게 이김',v[:,14]>.5)]
k=np.ones(len(v),bool);F=[]
for n,q in c:k&=q;F.append([n,int(k.sum()),int(len(np.unique(i[k]//NW)))])
a=k&(v[:,1]>-25);F.append(['(참고) 여기에 낙폭 −25% 이내',int(a.sum()),int(len(np.unique(i[a]//NW)))])
row=lambda q:[pn(P[str(i[q]//NW)]),WY[i[q]%NW],*[round(float(z),2) for z in v[q]],int(i[q])]
def best(k,s,n=60):                                                         # 조건마다 하나씩만
    q=np.flatnonzero(k);q=q[np.argsort(-s[q])];_,f=np.unique(i[q]//NW,return_index=True);return [row(z) for z in q[np.sort(f)][:n]]
def seeds(q,NW,P,IT):                                                       # [조합, 조건, 통과한 방법 번호] — 세 개로 넓힐 때 그대로 읽는다
    q=np.sort(q.astype(np.int64));u,a=np.unique(q//NW,return_index=True);return [[P[str(x)],[IT[t] for t in P[str(x)][:2] if t>=0],(y%NW).tolist()] for x,y in zip(u,np.split(q,a[1:]))]
O=dict(전략=len(v),쌍=sum(x['쌍'] for x in j),깔때기=F,수익순=best(k,v[:,0]),낙폭대비=best(k,v[:,0]/np.maximum(-v[:,1],1)),최근5년순=best(k,v[:,2]),낙폭25이내=best(a,v[:,0]),통과=seeds(i[k],NW,P,IT),IT=IT,WY=WY)
json.dump(O,open(f'{D}/grade_{tag}.json','w'),ensure_ascii=False);print(tag,len(v));[print('  ',*f) for f in F]
