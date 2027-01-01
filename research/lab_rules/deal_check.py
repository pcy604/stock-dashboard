# 매매 내역 입력으로 다시 돌린 성적이 저장된 성적과 같은지. python deal_check.py lab_deal_*.zip lab_fill_*.zip [개수]   하나라도 다르면 실패
import sys,os,json,tempfile,zipfile,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))+'/../..');import fill_deals as FD
a,b=tempfile.mkdtemp(),tempfile.mkdtemp();zipfile.ZipFile(sys.argv[1]).extractall(a);zipfile.ZipFile(sys.argv[2]).extractall(b);n=int(sys.argv[3]) if len(sys.argv)>3 else 60
X=FD.Data(a);M=json.load(open(b+'/meta.json'));g=np.random.default_rng(n);bad=0;k=0;S={q:{x:np.load(f'{b}/{q}{x}.npy',mmap_mode='r') for x in('p','c','d','n','s')} for q in('','one_')}
if X.D[-1]!=M['end']:sys.exit(f"끝 주가 다르다 {X.D[-1]} {M['end']}")
while k<n:
    q='one_' if k%3==0 else '';z=S[q];W=M['w90' if q else 'w8'];r=int(g.integers(len(z['c'])));w=int(g.integers(len(W)))
    if z['c'][r,w]==-32768:continue
    p=[int(z['p'][r])] if q else [int(x) for x in z['p'][r][:2] if x>=0];T,e,(c,d)=FD.deals(X,[tuple(M['it'][i]) for i in p],not q and z['p'][r][2]>0,W[w],int(z['s'][r]),M.get('band') or '');k+=1;v=(int(z['c'][r,w])/10,-int(z['d'][r,w])/10,int(z['n'][r,w]));u=(c,d,int((T['구분']=='매도').sum()))
    if abs(v[0]-u[0])>.051 or abs(v[1]-u[1])>.051 or v[2]!=u[2]:bad+=1;print('다름',[M['it'][i] for i in p],W[w],v,u)
print(sys.argv[2],n,'개 중 다른 것',bad,flush=True);sys.exit(bad>0)
