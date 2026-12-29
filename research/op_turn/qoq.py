# -*- coding: utf-8 -*-
"""흑자 전환·이익 가속의 QoQ 판(직전 분기와 비교)을 연구실 주가표의 (종목, 주)에 붙인다. python qoq.py KR|US 재무 연구실주가표 출력 (KR 은 quant_panel.py 가 있는 체크아웃에서)
흑자 전환 QoQ = 이번 분기 영업이익 > 0, 직전 분기 ≤ 0. 이익 가속 QoQ = 매출의 직전 분기 대비 증가율과 이익 개선폭((영업익 − 직전 분기 영업익) ÷ |매출|)이 둘 다 그 전 분기의 값보다 커짐(YoY 판과 같은 한도).
먼저 기존 YoY 신호를 같은 재료로 다시 만들어 주가표와 맞는지 본다. ok = 비교할 분기가 있어 '해당 안 함' 으로 셀 수 있는 칸."""
import sys,numpy as np,pandas as pd,warnings;warnings.filterwarnings('ignore')
m,fin,panel,out=sys.argv[1:5]
L=pd.read_parquet(panel,columns=['sym','date','op_turn','acc','rev_qoq']);L['date']=pd.to_datetime(L.date).astype('datetime64[ns]');L['sym']=L.sym.astype(str)
def sig(r,o,r1,o1,g1,e1,lo,cap):
    g=(r/r1.where(r1>0)-1)*100;big=r.abs().where(r.abs()>=lo);e=(o-o1)/big
    return g,e,((o>0)&(o1<=0)).astype('int8'),((g-g1>0)&(e-e1>0)&((e-e1).abs()<=cap)).astype('int8')
if m=='KR':
    sys.path[:0]=['research','.'];import quant_panel as Q
    from tools.kr_filing_dates import known
    q=pd.read_parquet(fin);q['sym']=q.sym.astype(str).str.zfill(6);q['end']=pd.to_datetime(q.year.astype(int).astype(str)+'-'+(q.q.astype(int)*3).astype(str)+'-01')+pd.offsets.MonthEnd(0)
    k0=pd.to_datetime(q.known);k1,r1=known(q.sym,q.year,q.q);k1=pd.Series(pd.to_datetime(k1),index=q.index);r1=pd.Series(np.asarray(r1,bool),index=q.index);q['known']=k1.where(r1,k0.where(k0.notna(),k1))
    q=Q.kr_quarterize(q);g=q.groupby('sym');o4=g.op_income.shift(4);q['t0']=((q.op_income>0)&(o4<=0)).astype('int8');q['a0']=Q.kr_acc(q)
    R1,O1=g.revenue.shift(1),g.op_income.shift(1);gr,e,_,_=sig(q.revenue,q.op_income,R1,O1,R1*0,O1*0,Q.KR_MIN_QREV,Q.MAX_OIA);q['gr'],q['e']=gr,e
    _,_,q['op_turn_q'],q['acc_q']=sig(q.revenue,q.op_income,R1,O1,q.groupby('sym').gr.shift(1),q.groupby('sym').e.shift(1),Q.KR_MIN_QREV,Q.MAX_OIA)
    q['ok_t']=(q.op_income.notna()&O1.notna()).astype('int8');q['ok_a']=(q.gr.notna()&q.e.notna()&q.groupby('sym').gr.shift(1).notna()&q.groupby('sym').e.shift(1).notna()).astype('int8')
    q=q[q._orig&q.known.notna()].sort_values(['known','pi'],kind='stable')[['sym','known','t0','a0','op_turn_q','acc_q','ok_t','ok_a','gr']];q['known']=q.known.astype('datetime64[ns]')
    w=pd.merge_asof(L.sort_values('date'),q,left_on='date',right_on='known',by='sym',direction='backward',tolerance=pd.Timedelta(days=Q.STALE_DAYS))
else:
    q=pd.read_parquet(fin+'/q.parquet');q['sym']=q.sym.astype(str)
    def ago(d,t,cs):
        a=q[['sym','pe','date']].assign(k=q.pe-pd.Timedelta(days=d)).reset_index().sort_values('k');o={}
        for c in cs:
            b=q[['sym','pe','date',c]].dropna(subset=[c]).rename(columns={'pe':'p2','date':'d2'}).sort_values('p2');x=pd.merge_asof(a[['index','sym','k','date']],b,left_on='k',right_on='p2',by='sym',direction='nearest',tolerance=pd.Timedelta(days=t)).set_index('index').sort_index();o[c]=x[c].where(x.d2<=x.date+pd.Timedelta(days=6))
        return pd.DataFrame(o)
    a1=ago(91,25,['revenue','op_income']);q['gr'],q['e'],_,_=sig(q.revenue,q.op_income,a1.revenue,a1.op_income,a1.revenue*0,a1.op_income*0,1e7,10)
    p=ago(91,25,['gr','e']);_,_,q['op_turn_q'],q['acc_q']=sig(q.revenue,q.op_income,a1.revenue,a1.op_income,p.gr,p.e,1e7,10)
    q['ok_t']=(q.op_income.notna()&a1.op_income.notna()).astype('int8');q['ok_a']=(q.gr.notna()&q.e.notna()&p.gr.notna()&p.e.notna()).astype('int8')
    q['a0']=((q.rev_yoy-q.ry1>0)&(q.oi_g-q.oi1>0)&((q.oi_g-q.oi1).abs()<=1000)).astype('int8');o4=ago(365,35,['op_income']).op_income;q['t0']=((q.op_income>0)&(o4<=0)).astype('int8')
    f=pd.read_parquet(fin+'/fin.parquet',columns=['sym','date','pe']);f['sym']=f.sym.astype(str);f['date']=f.date.astype('datetime64[ns]')
    w=L.merge(f.drop_duplicates(['sym','date']),on=['sym','date'],how='left').merge(q[['sym','pe','t0','a0','op_turn_q','acc_q','ok_t','ok_a','gr']].drop_duplicates(['sym','pe']),on=['sym','pe'],how='left')
assert len(w)==len(L);C=['t0','a0','op_turn_q','acc_q','ok_t','ok_a'];w[C]=w[C].fillna(0).astype('int8')
k=w.rev_qoq.notna()&w.gr.notna();print(m,'칸',len(w),'매출 QoQ 가 주가표와 같은 비율',round(float(((w.rev_qoq-w.gr).abs()<=.02+.02*w.gr.abs())[k].mean()),4),'재무 짝 있는 칸',round(float(k.mean()),3),'주가표',round(float(w.rev_qoq.notna().mean()),3))
for a,b in(('op_turn','t0'),('acc','a0')):print(a,'기존과 일치',round(float((w[a]==w[b]).mean()),4),'기존 1 가운데 재현',round(float((w[b]==1)[w[a]==1].mean()),4),'새로 1 가운데 기존도 1',round(float((w[a]==1)[w[b]==1].mean()),4))
print('비율% (연도별)',{c:(w.groupby(w.date.dt.year)[c].mean()*100).round(1).tolist() for c in('op_turn','op_turn_q','acc','acc_q','ok_t')});print('겹침: 전환 YoY∩QoQ/QoQ',round(float(w.op_turn[w.op_turn_q==1].mean()),3),'가속',round(float(w.acc[w.acc_q==1].mean()),3))
w[['sym','date','op_turn_q','acc_q','ok_t','ok_a']].to_parquet(out,index=False,compression='zstd')
