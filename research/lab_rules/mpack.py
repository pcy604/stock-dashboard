# 월간 신호 84개 뒤에 기존 종목 조건·상태를 월말 기준으로 붙인다. MW=작업폴더 python mpack.py KR|US → LM_<M>.npz/json, SM_<M>.npz/json
import sys,os,json,numpy as np
m=sys.argv[1];H=os.environ['MW']+'/';z=dict(np.load(H+f'm_{m}.npz'));j=json.load(open(H+f'm_{m}.json'));L=np.load(H+f'L_{m}.npz');J=json.load(open(H+f'L_{m}.json'));a=z['wa'].astype(int);assert (np.diff(a)>0).all()
n=len(j['rows']);A=L['A'][:,a]&z['U'][None];assert A.shape[1:]==z['A'].shape[1:]
z['A']=np.concatenate([z['A'],A]);s0=np.minimum(np.searchsorted(a,L['s0'].astype(int)),len(a)-14);z['s0']=np.concatenate([np.full(n,0 if m=='KR' else 13),s0]);z['rs']=L['rs'][a];z['nmon']=n
rows=[('월간:'+f,i,b) for i,(f,b) in enumerate(j['rows'])]+J['rows'];np.savez(H+f'LM_{m}.npz',**z);json.dump(dict(rows=rows,order=j['order'],st=J['st']),open(H+f'LM_{m}.json','w'),ensure_ascii=False)
np.savez_compressed(H+f'SM_{m}.npz',st=np.load(H+f'S_{m}.npz')['st'][:,a]);json.dump(json.load(open(H+f'S_{m}.json')),open(H+f'SM_{m}.json','w'),ensure_ascii=False);print(m,z['A'].shape,'월간 신호',n)
