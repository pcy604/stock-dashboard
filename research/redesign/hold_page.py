# 팩터별 보유 기간 수익률 화면(스위치 포함). python hold_page.py 자료폴더 출력html
import sys,json,re,pandas as pd
D,out=sys.argv[1:3];src=open('horizon_fig.py',encoding='utf-8').read();BN=json.load(open(f'{D}/bins.json'));H=[1,2,4,8,13,26,52,104]
exec(src[src.index('NM={'):src.index('MX={}')])
def lab2(f,j):
    b=BN[f][1][j]
    if b[0]=='pct' and 0<j<9:return f'하위 {j*10}~{j*10+10}%' if j<5 else f'상위 {90-j*10}~{100-j*10}%'
    if f in('opm','roe') and b[1]!='None':return lab(f,j)+'%'
    return lab(f,j)
M=[]
for k,n,ix,c in(('KR_2','한국','코스피',1.0),('US_0','미국','S&P 500',.6)):
    d=pd.read_parquet(f'{D}/P_{k}.parquet');g=lambda q,c_:[None if r not in q.index else round(float(q[c_][r]),2) for r in H];rows=[]
    for f in NM:
        z=d[(d.f==f)&(d.hold>=10)];js=sorted(z.j.unique());v=[j for j in js if not(f in('per','pbr') and j==0)];ends={v[0],v[-1]} if v else set()
        G=[]
        def flush():
            if G:x,y=BN[f][1][G[0]],BN[f][1][G[-1]];t='%' if f in('opm','roe') else '';e=lambda v:str(float(v)).rstrip('0').rstrip('.');rows.append([NM[f],(lab2(f,G[0]) if len(G)==1 else f'{e(x[1])} 이상' if y[2]=='None' else f'{e(x[1])}~{e(y[2])}{t}') if x[0]=='abs' else lab2(f,G[0]),2]);G.clear()
        for j in range(len(BN[f][1])):
            if j not in js:G.append(j);continue
            flush();q=z[z.j==j].set_index('R');rows.append([NM[f],lab2(f,j),int(j in ends),g(q,'ret'),g(q,'ix')])
        flush()
    M.append(dict(n=n,ix=ix,c=c,avg=g(d[d.f=='전체'].set_index('R'),'ret'),idx=g(d[d.f=='지수'].set_index('R'),'ret'),rows=rows))
T=open('hold_page.html',encoding='utf-8').read();open(out,'w',encoding='utf-8').write(T.replace('/*DATA*/',json.dumps(M,ensure_ascii=False,separators=(',',':'))));print(len(M[0]['rows']),len(M[1]['rows']))
