# 이분법 신호 8개(흑자 전환·이익 가속·52주 신고가 …)를 rules_data.py 와 같은 틀(구간 0 = 해당, 1 = 해당 안 함)로 만든다. 값이 없는 종목은 어느 쪽에도 넣지 않는다.
# main 체크아웃에서 python sig_data.py KR|US 주가표 P자료 기존X자료 결과폴더 범위번호 — 기존 X 의 대상 종목(U)을 그대로 쓰고, 이평 정배열 구간을 다시 만들어 같은지 확인한다.
import sys,os,json;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
m,panel,pz,xz,out,ui=sys.argv[1:7];UQ=E._uq()[0];o=UQ.Q.Panel.from_parquet;UQ.Q.Panel.from_parquet=classmethod(lambda c,s,*a,**w:o(panel,*a,**w))
P=UQ._lab(m);P.attach_flags(os.environ['QOQ']+f'/runs_{m}.parquet');END='2026-12-07';z=np.load(pz);D=pd.DatetimeIndex(z['D']);t0=int(z['t0']);cols=P.base('close').columns
assert len(P.base('close').loc[:END])==len(D) and (cols.astype(str).to_numpy(str)==z['sym']).all()
S_=slice(t0,len(D)-1);x=np.load(xz);U=x['U'];g=lambda f:P.get(f).loc[:END].to_numpy(float)[S_]
F=json.load(open(xz.replace('.npz','.json')))['F'];v=np.where(U,g('ma_x:10-40'),np.nan);r=pd.DataFrame(v).rank(axis=1,pct=True).to_numpy();k=x['B'][F.index('ma_x:10-40')];c=np.full(U.shape,-1,'int8')
for j in range(10):c[(r>j/10)&(r<=(j+1)/10+(j==9))]=j
print(m,'기존 구간과 같은 비율',round(float((c==k)[U].mean()),6))
OP={'==':np.equal,'>':np.greater,'>=':np.greater_equal};B=np.full((len(E.DIGITAL),)+U.shape,-1,'int8')
# 흑자 전환·이익 가속은 재무 자료가 없는 종목도 0 으로 적혀 있다 → 전년과 견줄 이익이 있는(이익 개선폭 값이 있는) 종목만 '해당 안 함' 으로 센다
QOK={'op_turn_q':'ok_t','acc_q':'ok_a'};NEED={'op_turn':'oi_g','acc':'oi_g'}
for i,(n,f,op,val) in enumerate(E.DIGITAL):
    v=g(f);ok=U&np.isfinite(v)
    if f in QOK:                                      # 직전 분기와 비교하는 신호 — 비교할 분기가 있는 칸만(op_turn/qoq.py 의 ok 열)
        w=pd.read_parquet(os.environ['QOQ']+f'/{m}.parquet',columns=['sym','date',QOK[f]]);w=w[w[QOK[f]]==1];e=np.zeros((len(D),len(cols)),bool);r_=D.get_indexer(w.date);c_=pd.Index(cols.astype(str)).get_indexer(w.sym);k_=(r_>=0)&(c_>=0);e[r_[k_],c_[k_]]=True;ok&=e[S_]
    h=ok&OP[op](np.nan_to_num(v),val)
    if f in NEED:
        e=np.isfinite(g(NEED[f]));print(n,'해당 중 재무 비교값이 있는 비율',round(float((h&e).sum()/h.sum()),4));ok&=e|h
    B[i][ok]=1;B[i][h]=0
    y=pd.Series(h.sum(1),index=D[S_].year).groupby(level=0).mean().round(0).astype(int);y2=pd.Series(ok.sum(1)/np.maximum(U.sum(1),1),index=D[S_].year).groupby(level=0).mean().round(2)
    print(n,f,'값 종류',np.unique(v[ok])[:4],'해당 주평균',round(h.sum(1).mean(),1),'해당 연도별',y.tolist(),'값 있음',y2.tolist())
os.makedirs(out,exist_ok=True);np.savez(f'{out}/X_{m}_{ui}.npz',B=B,U=U,rs=x['rs']);json.dump(dict(name='신호',F=[d[0] for d in E.DIGITAL],NB=[2]*len(E.DIGITAL)),open(f'{out}/X_{m}_{ui}.json','w'),ensure_ascii=False)
