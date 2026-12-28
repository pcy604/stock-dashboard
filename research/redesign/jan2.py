# 버틴 후보 더 흔들기: 옆 구간·넓힌 구간·비용 2배·많이 번 종목 제외·시작 해·상장폐지 충격. python jan2.py KR|US 주가표|- 시작일 결과 '조건' n w trail
import sys,json,time;A=sys.argv[:];sys.argv=[A[0],A[1],A[2],A[3],'/dev/null','0/1000000'];import os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import jan as J
import numpy as np,pandas as pd
out,c,n,w,tr=A[4],A[5],int(A[6]),float(A[7]),float(A[8]);UQ,P,m=J.UQ,J.P,J.m;fo=open(out,'w');K=dict(n=n,w=w,trail=tr);t=time.time()
def go(tag,s,**k):
    try:r=J.meas(tag,c,s,**k)
    except Exception as e:r=dict(tag=tag,err=repr(e)[:200])
    fo.write(json.dumps(r,ensure_ascii=False)+'\n');fo.flush();return r
r0=go('기준',J.spec(c,**K));s=J.spec(c,**K);base=UQ.run_raw(m,s,P);T=base['trades']
for x in J.near(c):go('옆:'+x,J.spec(x,**K))
def wide(c,k): # 모든 백분율 구간을 양옆으로 k 칸 넓힘
    s=J.spec(c,**K)
    for f in s['filters']:
        if f['op']=='pct_between':f['value']=[max(0,round(f['value'][0]-.1*k,2)),min(1,round(f['value'][1]+.1*k,2))]
    return s
for k in(1,2):go(f'넓힘{k}',wide(c,k))
s=J.spec(c,**K);d=UQ.Q.merged(s)['cost'];go('비용2배',J.spec(c,cost=d*2,**K),cost=d);go('비용3배',J.spec(c,cost=d*3,**K))
for y in range(int(A[3][:4])+1,2023,2):go(f'시작{y}',J.spec(c,start=f'{y}-01-01',**K))
for t_ in(10,12,15,20,25,30,0):
    for nn,ww in((5,.2),(8,.125),(10,.1),(12,.1),(15,.1),(20,.05),(30,.05)):go(f'규칙 {nn}·{ww}·{t_}',J.spec(c,n=nn,w=ww,trail=t_),n=nn,w=ww,trail=t_)
for sd in range(3):r=UQ.run_raw(m,J.spec(c,**K),P,shock=.001,seed=sd)['equity'];fo.write(json.dumps(dict(tag=f'상장폐지충격{sd}',cagr=float((r.iloc[-1]/r.iloc[0])**(365.25/(r.index[-1]-r.index[0]).days)-1)*100,mdd=float((r/r.cummax()-1).min())*100))+'\n')
print(T.columns.tolist(),T.head(3).to_dict('records'));sym=next(x for x in T.columns if x in('코드','종목코드','티커','sym'));pn=next((x for x in T.columns if '손익' in x or '수익' in x),None);print(sym,pn)
H=T[T['구분']=='매도'].groupby(sym)[pn].sum().sort_values(ascending=False);print(H.head(5).to_dict())
for k in(1,3,5,10):
    M=P.base('marcap');cols=[z for z in H.index[:k] if z in M.columns];sv=M[cols].copy();M.loc[:,cols]=np.nan
    for q in('_cache','cache','_c'):getattr(P,q,{}).clear() if isinstance(getattr(P,q,None),dict) else None
    go(f'상위{k}종목 제외',J.spec(c,**K),names=len(cols));M.loc[:,cols]=sv
print(round(time.time()-t))
