import os,sys;sys.path[:0]=['research','.']
import numpy as np,pandas as pd,exhaustive_search as E
B=os.environ['RW']+'/nf/'
for m in sys.argv[1:]:
    z=np.load(f'{B}D2_{m}.npz');W,N=z['C'].shape;fs=np.zeros((W,N),'int32');fe=fs.copy();fd=np.zeros((1,5))
    if m=='KR':
        P=E._uq()[0]._lab(m);t0=P.dates.get_loc(pd.Timestamp(z['D'][0]));fd=P._fd;n=0
        for (t,j),(a,b) in P.fills.items():
            if 0<=t-t0<W:fs[t-t0,j]=a;fe[t-t0,j]=b;n+=1
        print('하한가 낀 주',n)
    np.savez(f'{B}F2_{m}.npz',fs=fs,fe=fe,fd=np.ascontiguousarray(fd))
