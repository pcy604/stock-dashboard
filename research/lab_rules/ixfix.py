# 미국 비교 지수 바로잡기 — 처음 측정 때 S&P 500(배당 포함) 대신 KOSPI(배당 포함)가 들어갔다. 전략 수익률은 그대로 두고 지수만 바꿔 쓴다.
#  python ixfix.py 입력폴더 [결과폴더]
import sys,glob,json,os,numpy as np,pandas as pd
B=sys.argv[1];sys.path[:0]=['research','.',B];import sim2 as Z,exhaustive_search as EX;UQ=EX._uq()[0]
z=dict(np.load(f'{B}/L_US.npz'));D=pd.DatetimeIndex(z['D']);ye=z['ye'].astype(int);NY=len(ye);old=z['ix'].astype(float);mk=lambda n:(lambda x:x/x[0])(UQ._index(n).reindex(D,method='ffill').to_numpy(float));new=mk('SPXTR')
y=pd.Series(new,D).resample('YE').last().pct_change()*100;y={k.year:round(v,1) for k,v in y.items()};print('S&P 500 해별',y)
for k,v in {2016:12.0,2018:-4.4,2019:31.5,2020:18.4,2021:28.7,2022:-18.1,2023:26.3,2024:25.0}.items():assert abs(y[k]-v)<3.5,(k,y[k],v)      # 알려진 연간 수익률과 대조
def sc(ix,s):a,b=np.zeros(NY),np.zeros(NY);c,d=Z.score(ix,int(s),ye,a,b);return c,d,a,b
z['ix']=new.astype(z['ix'].dtype);np.savez(f'{B}/L_US.npz',**z);chk=[]
if len(sys.argv)>2:
    W=sys.argv[2];C={}
    def f(s):
        if s not in C:C[s]=(sc(old,s)[:2],sc(new,s))
        return C[s]
    def sw(S,X):
        u,i=np.unique(S,return_inverse=True);o=np.array([f(int(s))[0] for s in u])[i];chk.append(float(np.abs(o-X).max()));return np.array([f(int(s))[1][:2] for s in u])[i]
    for p in sorted(glob.glob(f'{W}/**/out_US_*.npz',recursive=True)):
        q=dict(np.load(p))
        if 'ixc' in q:q['ixc'][:,1:3]=sw(q['ixc'][:,0],q['ixc'][:,1:3])
        elif 'ix' in q:q['ix']=sw(q['s'],q['ix'])
        else:q['O'][:,6:8]=sw(q['K'][:,-1],q['O'][:,6:8])
        np.savez(p,**q)
    for p in glob.glob(f'{W}/**/ix_US.json',recursive=True):
        J=json.load(open(p));json.dump([[r[0],*[list(map(float,v)) if np.ndim(v) else float(v) for v in f(int(r[0]))[1]]] for r in J],open(p,'w'))
    print('파일',len(chk),'옛 지수로 되짚은 값과의 차이 최대',max(chk));assert max(chk)<1e-2
print('지수 2014~',sc(new,0)[:2],'옛',sc(old,0)[:2])
