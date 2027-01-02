# 사이트에서 전략 하나의 매매 내역을 다시 계산할 때 쓰는 입력. python deal.py KR|US 입력폴더(L_*, S_*) 이름표(lab_panel_*.parquet) 나갈파일.zip
#  조건 표시는 줄마다 따로 압축해 필요한 줄만 푼다. 읽는 곳 = fill_deals.py
import sys,io,json,zlib,zipfile,numpy as np,pandas as pd
m,Q,PN,OUT=sys.argv[1:5];z=np.load(f'{Q}/L_{m}.npz');J=json.load(open(f'{Q}/L_{m}.json'));st=np.load(f'{Q}/S_{m}.npz')['st'];W,N=z['C'].shape;R=J['rows']
BD={'KR':['0 500','500 1000','1000 3000','3000 6000','6000 10000','10000 100000','100000 1e12'],'US':['0 3','3 10','10 30','30 100','100 1e12']}[m];pk=lambda x:np.packbits(x,axis=-1,bitorder='little')
b=[];ix=[];o=0;A=z['A']
for i,r in enumerate(R):
    if r[0].startswith('rs') and r[0][:3]!='rsi':ix.append([0,0]);continue
    c=zlib.compress(A[i].tobytes(),9);b.append(c);ix.append([o,len(c)]);o+=len(c)
n=pd.read_parquet(PN,columns=['sym','name']).drop_duplicates('sym',keep='last').astype(str).set_index('sym').name;sy=z['sym'].astype(str);t,j=np.nonzero(z['fe']>z['fs']);M=z['M']
a=dict(U=z['U'],od=z['od'][:2],band=np.concatenate([np.stack([pk((M>float(x.split()[0]))&(M<=float(x.split()[1]))) for x in BD]),z['bd'].view('uint8')[:,:,:(N+7)//8]]),st=st,bl=pk(z['bl']),dead=pk(z['dead']),mo=z['mo'],ix=z['ix'],fi=np.stack([t,j,z['fs'][t,j],z['fe'][t,j]],1).astype('int32'),fd=z['fd'],**{k:np.ascontiguousarray(z[k].T) for k in('O','C','L','F')})
with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as q:
    for k,v in a.items():f=io.BytesIO();np.save(f,v);q.writestr(k+'.npy',f.getvalue())
    q.writestr('A.bin',b''.join(b),zipfile.ZIP_STORED);q.writestr('deal.json',json.dumps(dict(m=m,A=ix,bands=BD+J['bd'],D=[str(d)[:10] for d in z['D']],sym=sy.tolist(),name=[n.get(s,s) for s in sy],cost=float(z['cost']),n=N,nS=len(st),first=1),ensure_ascii=False))
import os;print(m,W,N,round(os.path.getsize(OUT)/1e6,1),'MB')
