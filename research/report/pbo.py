"""과최적화 확률(Bailey 외 CSCV): 연도를 반으로 나누는 모든(또는 무작위) 방법에서 앞 반의 1등이 나머지 반에서 몇 등인가. 블록 = 1년, 점수 = 연 로그수익 평균(그리고 샤프식)."""
import sys,itertools,json;sys.path[:0]=['.','research']
import numpy as np,pandas as pd,lab_real as R
m=sys.argv[1];J=json.load(open(f'results/lab_real/{m}.json'));d=R.read(m);y0=J['years'][0]+1
d=d[(d['매도'].fillna(0)>=30)&(d.y0<=y0)&d.uid.str.split('|').str[1].isin(['1b','2a'])];ys=[y for y in J['years'] if y>=y0]
X=np.nan_to_num(d[[f'r{y}' for y in ys]].to_numpy(float))/1e4;X=np.unique(X.round(6),axis=0);B=np.array([J['bench'][str(y)][0]/1e4 for y in ys]);n=len(ys)
rng=np.random.default_rng(7);C=list(itertools.combinations(range(n),n//2));C=[C[i] for i in rng.choice(len(C),924,replace=False)] if len(C)>924 else C
o={}
for name in('수익','샤프'):
    rk=[];w=[];t1=[];p1=[]
    for c in C:
        a=np.zeros(n,bool);a[list(c)]=1
        f=(lambda M:M.mean(1)) if name=='수익' else (lambda M:M.mean(1)/(M.std(1)+1e-3))
        s,q=f(X[:,a]),X[:,~a];os_=f(q);i=s.argmax();rk.append((os_<os_[i]).mean());w.append(q[i].mean()>B[~a].mean());k=np.argpartition(-s,len(s)//100)[:len(s)//100];t1.append((q[k].mean(1)>B[~a].mean()).mean())
        p1.append((q.mean(1)>B[~a].mean()).mean())
    o[name]=dict(PBO=round(float(np.mean(np.array(rk)<.5))*100,1),순위중앙=round(float(np.median(rk))*100,1),일등이_지수이김=round(float(np.mean(w))*100,1),상위1=round(float(np.mean(t1))*100,1),전체=round(float(np.mean(p1))*100,1))
print(m,'전략',len(X),'연도',n,'나눔',len(C),o);json.dump(dict(n=len(X),**o),open(f'{sys.argv[2]}/pbo_{m}.json','w'),ensure_ascii=False)
