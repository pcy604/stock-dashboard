import os,sys,json
sys.path[:0]=['/home/user/stock-dashboard/research/op_turn',os.path.join(os.getcwd(),'research'),os.getcwd()]
import numpy as np,pandas as pd,fills;fills.patch('.')
import exhaustive_search as E
base=E.base_spec('KR',start='2004-08-16',end='2026-12-07');UQ=E._uq()[0];P=UQ._panel('KR');fills.attach(P,'fills_KR.parquet')
C='p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10,max_w=0.15,rebalance=1,trail=20'
def st(e,a=None,b=None):
    e=e.loc[a:b];y=(e.index[-1]-e.index[0]).days/365.25
    return round(((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100,1),round((e/e.cummax()-1).min()*100,1)
mode=sys.argv[1]
MANI='016710 003100 004690 017390 004360 032190 003380 030210 001070 004890 001080 003610 109860'.split()
def ban(codes):
    #   고른 종목은 그 주 시세를 비워 후보에서 뺀다
    orig=Q.run
syms=[str(x) for x in P.syms]
import quant_engine as Q
def go(drop=()):
    import inspect
    k=[i for i,s in enumerate(syms) if s[:6] in drop]
    old=Q.run
    def run(panel,spec,*a,**kw):
        eb=kw.get('entry_block')
        M=np.zeros((len(P.dates),len(syms)),bool);M[:,k]=True
        kw['entry_block']=M if eb is None else (eb|M)
        return old(panel,spec,*a,**kw)
    if k:
        Q.run=run
        for m in list(sys.modules.values()):
            if getattr(m,'run',None) is old and m is not Q:m.run=run
    try:return UQ.run_raw('KR',E.spec_of(C,base),P)
    finally:Q.run=old
r=go();e,T=r['equity'],r['trades'];b=r['bench'].dropna()
print('기준',st(e),{a:(st(e,a),st(b,a)) for a in ('2010','2017','2020')},flush=True)
s=T[T['구분']=='매도'].copy();g=s['수익률']/100;s['기여']=s['금액비중']*g/(1+g).clip(lower=.05)
c=s.groupby('코드')['기여'].sum().sort_values(ascending=False);nm=s.groupby('코드')['종목'].last()
codes=[str(x)[:6] for x in c.index]
if mode=='A':
    print('종목수',len(c),'기여 상위',[(nm[k],round(v,1)) for k,v in c.head(12).items()])
    print('매도 연평균',round(len(s)/22.3,1),'평균노출',round(float(r['exposure'].mean()),2),'최근1년',round(float(r['exposure'][-52:].mean()),2))
    x=s[s['코드'].astype(str).str[:6].isin(MANI)];print('조작의심',x[['날짜','종목','수익률','금액비중','사유']].to_string())
    print(T.tail(14).to_string());print(r['holdings'].tail(12).to_string() if len(r['holdings']) else '')
    d=e/e.cummax()-1;print('최대낙폭 바닥',d.idxmin());u=(d<0).astype(int);print('회복까지 최장(주)',int(u.groupby((u==0).cumsum()).sum().max()))
else:
    k={'M':MANI,'3':codes[:3],'10':codes[:10],'M10':list(set(MANI+codes[:10]))}[mode];q=go(k)['equity'];print(mode,st(q),{a:st(q,a) for a in ('2010','2017','2020')})
