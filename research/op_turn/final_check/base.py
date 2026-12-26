import os,sys,time,json,copy
H=os.path.dirname(os.path.abspath(__file__));M=sys.argv[1];os.chdir(f"{H}/{M.lower()}")
sys.path[:0]=[H,'/home/user/stock-dashboard/research/op_turn',os.path.join(os.getcwd(),'research'),os.getcwd()]
import numpy as np,pandas as pd,logging
import exhaustive_search as E,dayexit as DX
A0={'KR':'2004-08-16','US':'2014-03-01'}[M];base=E.base_spec(M,start=A0,end='2026-12-07');UQ=E._uq()[0];P=UQ._panel(M)
import quant_engine as Q
assert H in Q.__file__,Q.__file__
if M=='KR':
    import fills;fills.attach(P,'fills_KR.parquet');P.D=DX.KR(P,H+'/../dpx')
else:P.D=DX.US(P)
def st(e,a=None,b=None):
    e=e.loc[a:b];y=max((e.index[-1]-e.index[0]).days/365.25,.01)
    return round(((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100,1),round((e/e.cummax()-1).min()*100,1)
def go(u,mode='',drop=(),end=None):
    P.mode=mode;k=[i for i,s in enumerate(P.syms) if str(s) in set(drop)];old=Q.run;s=E.spec_of(u,base) if isinstance(u,str) else u
    if not k:return UQ.run_raw(M,copy.deepcopy(s),P)
    def run(panel,spec,*a,**kw):
        eb=kw.get('entry_block');X=np.zeros((len(P.dates),len(P.syms)),bool);X[:,k]=True;kw['entry_block']=X if eb is None else (np.asarray(eb)|X);return old(panel,spec,*a,**kw)
    ms=[m for m in list(sys.modules.values()) if getattr(m,'run',None) is old]
    for m in ms:m.run=run
    try:return UQ.run_raw(M,copy.deepcopy(s),P)
    finally:
        for m in ms:m.run=old
