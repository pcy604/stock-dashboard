# 세 개 조합 결과 묶기. python tsum.py 결과폴더 R|H KR|US 입력폴더 통과파일 조각수 → trip_<방식><시장>.json (원래 두 개 조합보다 수익률·낙폭이 모두 나아지고 기준을 다 넘은 것만 온다)
import sys,glob,json,os,numpy as np
D,K,m,Q,SF,n0=*sys.argv[1:6],int(sys.argv[6]);fs=sorted(glob.glob(f'{D}/**/t_{K}{m}_*.npz',recursive=True));assert len(fs)==n0,len(fs);L=[np.load(f) for f in fs]
v=np.concatenate([x['v'] for x in L]).astype(float);i=np.concatenate([x['id'] for x in L]).astype(int);FN=sum(x['FN'] for x in L);IM=sum(x['IM'] for x in L);c=np.array([x['cnt'] for x in L]);assert c[:,1].sum()==c[0,0]
SD=json.load(open(SF));IT,WY,seed=SD['IT'],SD['WY'],SD['통과'];R=json.load(open(f'{Q}/L_{m}.json'))['rows'];ST=json.load(open(f'{Q}/S_{m}.json'));nS=len(ST)
def nm(t):
    k,a,b=IT[t]
    if k=='C':return f'{R[a][0]}[{R[a][2]}]'
    if k=='S':return f"{ST[a%nS][a>=nS]}이면 {('','새로 사지 않기','절반만','전부 현금')[b]}"
    if k=='R':return ['손절','고점 대비','RS 하락','보유','재매수 금지','불타기','상한'][a-6]+f' {b}'
    return '쉬는 달 '+'·'.join(str(x+1) for x in range(12) if a>>x&1)
def nam(s,t):p=seed[s][0];return ('('*(p[2]>0))+(' 또는 ' if p[2] else ' + ').join(nm(x) for x in p[:2] if x>=0)+(')'*(p[2]>0))+(' + '+nm(t) if t>=0 else '')
rs=np.array([(k=='R' and a==8) or (k=='C' and R[a][0].startswith('rs') and R[a][0][:3]!='rsi') for k,a,b in IT]+[False]);sr=np.array([any(rs[x] for x in q[0][:2] if x>=0) for q in seed])                       # RS 는 쓰지 않는다(2026-12-31 차니)
k=(i[:,1]>=0)&~rs[i[:,1]]&~sr[i[:,0]];v,i=v[k],i[k];key=i[:,0]*5000+i[:,1];u,f,cn=np.unique(key,return_index=True,return_counts=True);sh=dict(zip(u.tolist(),cn.tolist()))   # 통과한 방법 수
way=np.array([len(seed[a][2]) for a in i[:,0]]);frac=np.array([sh[x] for x in key.tolist()])/way
row=lambda q:[nam(*i[q,:2]),WY[i[q,2]],*[round(float(x),2) for x in v[q]],round(float(frac[q]),2),int(way[q]),*map(int,i[q])]
def best(k,s,n=60):
    q=np.flatnonzero(k);q=q[np.argsort(-s[q])];_,f=np.unique(key[q],return_index=True);return [row(x) for x in q[np.sort(f)][:n]]
a=np.ones(len(v),bool);b=v[:,1]>-25;it=[[nm(t) if t>=0 else '원래',*[round(float(x),4) for x in np.r_[IM[t,0],IM[t,1:]/max(IM[t,0],1)]]] for t in np.flatnonzero(IM[:-1,0]>0)];it.sort(key=lambda x:-x[4])
O=dict(조합=int(c[0,0]-len(seed)),잰조합=int(c[:,2].sum()),전략=int(c[:,3].sum()),깔때기=FN.tolist(),통과조합=len(u),낙폭25조합=int(len(np.unique(key[b]))),수익순=best(a,v[:,0]),낙폭대비=best(a,v[:,0]/np.maximum(-v[:,1],1)),최근5년순=best(a,v[:,2]),낙폭25이내=best(b,v[:,0]),절반넘는방법에서도=best(frac>.5,v[:,0]),더하면나아진비율=it[:60],나빠진비율=it[-30:])
json.dump(O,open(f'{D}/trip_{K}{m}.json','w'),ensure_ascii=False);print(K,m,{x:O[x] for x in('조합','잰조합','전략','깔때기','통과조합','낙폭25조합')},len(v))
