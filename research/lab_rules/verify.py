# 새 계산기 ↔ 사이트 엔진 — 무작위 조건·규칙. python verify.py KR|US 개수 씨앗
import os,sys,time;sys.path[:0]=['research','.',os.environ['RW']+'/nf']
import numpy as np,pandas as pd,sim2 as Z,exhaustive_search as E,quant_engine as Q,ui_steps as US
import inspect
_s=inspect.getsource(Q.run)                      # 대조용: ① 다시 짜는 주에도 팔기 → 덜기 → 더 사기 → 새로 사기 ② 순위 조건의 모수는 시총 하한만
_a="pyr, init, tws)\n";assert _s.count(_a)==1
_s=_s.replace(_a,_a+"                _x={y[1] for y in pend if y[0] in('sell','trim')};pend=sorted([y for y in pend if y[0]!='add' or y[1] not in _x],key=lambda y:('sell','trim','add','buy').index(y[0]))\n")
exec(_s,Q.__dict__)
m,n,sd=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);z,j=Z.load(os.environ['RW']+'/nf',m);D=Z.pack(z);rows=j['rows'];nr=int(z['nr']);UQ=E._uq()[0];P=UQ._lab(m);P.attach_flags(f'data/research/qoq_{m}.parquet');
rg=np.random.default_rng(sd);old={f for _,f in E.FIELDS}-({'op_yoy','oi_g'} if m=='US' else set());can=[i for i,r in enumerate(rows[:nr]) if r[0] in old and np.bitwise_count(z['A'][i]).sum()/len(z['D'])>40];on=list(j['order']);mo_=['없음','+5·10%','+10·20%','+20·40%'];T=[]
for i in range(n):
    one=i%12;r=np.zeros(14,int);r[4]=-1;r[0]=rg.integers(2) if one<10 else rg.integers(7);r[1]=rg.integers(1,6);r[2]=rg.integers(3);r[3]=rg.integers(5);hi=lambda k:rg.integers(1,k)
    ru={'way':f"{'big' if r[0]==0 else 'small'}10-{('equal','mcap','score')[r[2]]}-{Z.EV[r[3]]}",'max_pos':str(Z.CNT[r[1]-1])};ma=-1
    if r[0]>1:ru['order']=on[r[0]]
    al=one==11;pick=lambda k:al and rg.random()<.4 or one==k
    if pick(0):r[6]=hi(7);ru['stop']=str(Z.STOP[r[6]])
    if pick(1):r[7]=hi(6);ru['trail']=str(Z.TRAIL[r[7]])
    if pick(2):r[8]=hi(5);ru['rs_exit']=str(Z.RSX[r[8]])
    if pick(3):r[9]=hi(6);ru['max_hold']=str(Z.HOLD[r[9]])
    if pick(4):r[10]=hi(5);ru['cooldown']=str(Z.COOL[r[10]]);r[7]=max(r[7],1);ru['trail']=str(Z.TRAIL[r[7]])
    if pick(5):r[11]=hi(4);ru['pyramid']=mo_[r[11]]
    if pick(6):q=hi(5);ma=nr+q-1;ru['ma_entry']=str(Z.MAE[q])
    if pick(7):r[12]=hi(6);ru['max_w']=str(Z.MW[r[12]])
    if pick(8):r[4]=rg.integers(4);r[5]=1;ru['index_ma']=str(Z.MAE[r[4]+1])
    if pick(9):k=rg.integers(1,13);r[13]=1<<(k-1);ru['months']=','.join(str(x) for x in range(1,13) if x!=k)
    c=int(rg.choice(can));f,b,_=rows[c];pl='p3' if m=='KR' else 'p4';s=US.spec(E,m,[US.alts(E,f,(b,b),pl)],ru,{'KR':'2004-08-16','US':'2014-03-01'}[m],'2026-12-07');s['pct_base']=[0];gate=m=='US' and (s.get('exposure') or {}).get('index');x=UQ.run_raw(m,s,P) if not gate else Q.run(P,dict(s,exposure=dict(s['exposure'],index='')),entry_block=np.pad(z['bl'][r[4]],((P.dates.get_loc(pd.Timestamp(z['D'][0])),len(P.dates)-P.dates.get_loc(pd.Timestamp(z['D'][0]))-len(z['D'])),(0,0))));e=x['equity'];pp=np.full((1,6),-1);pp[0,0]=c;o=np.zeros((1,6));EQ=np.zeros((1,len(z['D'])));Z.run(z['A'],pp,pp,np.zeros(1,int),np.array([[ma,-1]]),z['od'],r[None],D,float(z['cost']),0,np.zeros(1,int),np.zeros(1,int),o,np.zeros((1,1)),np.zeros((1,1)),EQ);a,b_=EQ[0],e.to_numpy()/e.iloc[0]
    k=min(len(a),len(b_));T.append((one,float(np.abs(np.log(a[:k]/b_[:k])).max()),round(a[-1],3),round(b_[-1],3)));print(T[-1],{q:v for q,v in ru.items()},rows[c][0],flush=True)
