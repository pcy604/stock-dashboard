# 조건을 깔지 않는 전략 측정 — 자료. main 체크아웃에서 python data.py KR|US 결과폴더 [상장시장]
# 사이트 계산기와 같은 주가표·지수·시작일을 쓴다. 순위(백분율)는 시장 전체(시총 하한 이상)에서 매긴다.
import sys,os,json;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E,quant_engine as Q
m,out=sys.argv[1:3];bd=sys.argv[3] if len(sys.argv)>3 else '';UQ=E._uq()[0];P=UQ._lab(m);P.attach_flags(f'data/research/qoq_{m}.parquet');END='2026-12-07'
b=E.base_spec(m,'v19',start={'KR':'2004-08-16','US':'2014-03-01'}[m]);liq=E._mod('factor_search')._liq_filter(b);print('비용',b.get('cost'),'하한',liq)
D=P.base('close').loc[:END].index;T=len(D);Cx=P.base('close').to_numpy(float);t0=int(D.searchsorted(pd.Timestamp(b['start'])));g=lambda f:P.get(f).loc[:END].to_numpy(float)
O,C,V,M=(P.base(k).loc[:END].to_numpy(float) for k in('open','close','volume','marcap'));sym=P.base('close').columns.astype(str).to_numpy(str)
MF=Q._cond(P.base('marcap').loc[:END],'>=',liq[0]['value']).to_numpy(bool) # 엔진과 같은 정밀도로 비교한다(정확히 1,000억인 종목)
U=MF&np.isfinite(C)&(C>0)
if bd:U&=g(f'board:{bd}')>=1
S_=slice(t0,T);F=[f for _,f in E.FIELDS];rows=[];mask=[]
# 구간 판정은 엔진 함수를 그대로 쓴다(백분율 경계의 등호까지 같게)
BS=MF.copy()
if bd:BS&=np.nan_to_num(g(f'board:{bd}'))>=1
dfl={}
for f in F:
    dfl={}
    for j in range(len(E.bins_of(f,'p3'))):
        q=np.ones((T-t0,U.shape[1]),bool)
        for c in E._cond_of(f,j,'p3' if m=='KR' else 'p4'):
            X=dfl.setdefault(c['field'],P.get(c['field']).loc[:END].iloc[t0:]);q&=np.asarray(Q._pct_cond(X,c['op'],c['value'],BS[S_]) if 'pct' in c['op'] else Q._cond(X,c['op'],c['value']),bool)
        mask.append(np.packbits(q&U[S_],axis=1,bitorder='little'));rows.append((f,j))
for n,f,o,val in E.DIGITAL:
    q=U[S_]&Q._cond(P.get(f).loc[:END].iloc[t0:],o,val).fillna(False).to_numpy(bool);mask.append(np.packbits(q,axis=1,bitorder='little'));rows.append(('신호',n))
A=np.stack(mask);pad=(-A.shape[2])%8;A=np.pad(A,((0,0),(0,0),(0,pad))).view('uint64')
k=bd if bd in ('KOSPI','KOSDAQ') else UQ._BM[m];k+='TR' if getattr(P,'tr',False) and k in ('KOSPI','KOSDAQ') else '';ix=UQ._index(k).reindex(D,method='ffill').to_numpy(float)
u8=np.packbits(U[S_],axis=1,bitorder='little');u8=np.pad(u8,((0,0),(0,pad))).view('uint64');tag=m+(f'_{bd}' if bd else '')
np.savez(f'{out}/D_{tag}.npz',A=A,U=u8,Cx=Cx,O=O,C=C,M=M,ix=ix,D=D.values,sym=sym,t0=t0,cost={'KR':.005,'US':.003}[m]);json.dump(rows,open(f'{out}/D_{tag}.json','w'),ensure_ascii=False)
x=C[1:]/C[:-1];print(tag,'지수',k,'주',T-t0,'주당 종목',int(U[S_].sum(1).mean()),'마스크',A.shape,'구간별 평균',[int(np.unpackbits(a.view('uint8')).sum()/(T-t0)) for a in A[:5]],'이상 상승(주 3.75배↑, 대상 안)',int(((x>3.75)&U[:-1])[t0:].sum()),((x>2.05)&U[:-1])[t0:].sum(),'이상 하락(-80%↓)',int(((x<.2)&U[:-1])[t0:].sum()))
