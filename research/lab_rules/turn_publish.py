# 정기 교체 성적을 맞춰 보고 사이트에 건다. python turn_publish.py 받은폴더 KR US …   한 시장이라도 빠지거나 검사에서 걸리면 그 시장은 바꾸지 않고 실패로 끝낸다. DRY=1 이면 올리지 않는다.
import sys,os,re,json,shutil,subprocess,tempfile,zipfile,time,datetime as dt
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))+'/../..');import fill_deals as FD
W=sys.argv[1];F='data/research/lab_turn_info.json';I=json.load(open(F)) if os.path.exists(F) else {};bad=[];done=[];KS=('all','x0','x1')
def gh(*a,n=5):
    for i in range(n):
        if subprocess.run(('gh',*a)).returncode==0:return
        time.sleep(20)
    raise SystemExit(f'실패: {a}')
def rd(p):
    d=tempfile.mkdtemp();zipfile.ZipFile(p).extractall(d);return json.load(open(d+'/meta.json')),{k:np.load(f'{d}/{k}.npy',mmap_mode='r') for k in('p','s','c','d','n')}
def same(X,M,z,n=40):                                  # 매매 내역 입력으로 다시 돌린 성적이 저장된 성적과 같은가
    g=np.random.default_rng(n);k=b=0
    while k<n:
        r,w=int(g.integers(len(z['c']))),int(g.integers(105))
        if z['c'][r,w]==-32768:continue
        k+=1;T,e,_,H,G=FD.view_turn(X,[M['it'][i] for i in z['p'][r] if i>=0],M['ways'][w],int(z['s'][r]),M['band']);c,d=FD.score(e.to_numpy(),0);a=(int(z['c'][r,w])/10,-int(z['d'][r,w])/10,int(z['n'][r,w]));q=int((T['구분']=='매도').sum())
        if abs(a[0]-c)>.06 or abs(a[1]-d)>.06 or a[2]!=q:b+=1;print('다름',M['ways'][w],a,(c,d,q))
    return b
def gate(a,b):                                         # 지난 판과 같은 조합끼리 연 수익률이 한두 주만큼만 달라졌는가
    (ma,x),(mb,y)=a,b;K=lambda M,z:[tuple(sorted(tuple(M['R'][M['it'][i][1]][:2]) for i in p if i>=0)) for p in np.asarray(z['p'])];at={k:i for i,k in enumerate(K(mb,y))};j=np.array([at.get(k,-1) for k in K(ma,x)]);h=j>=0
    c,d=np.asarray(x['c'])[h].astype(float),np.asarray(y['c'])[j[h]].astype(float);g=(c>-32768)&(d>-32768);e=np.percentile(np.abs(c-d)[g]/10,99);wk=(np.datetime64(mb['end'])-np.datetime64(ma['end'])).astype(int)/7;print('지난 판과 비교',ma['end'],'→',mb['end'],'없어진 조합',int((~h).sum()),'차이 99%',round(e,2),'상관',round(np.corrcoef(c[g],d[g])[0,1],4))
    return [t for t,v in(('끝 주가 뒤로 갔다',wk<0),('없어진 조합이 많다',(~h).mean()>.02),('수익률이 너무 많이 바뀌었다',e>4)) if v]
for m in sys.argv[2:]:
    Z={k:f'{W}/lab_turn_{m}_{k}.zip' for k in KS};Y={k:f'{W}/lab_turnyr_{m}_{k}.zip' for k in KS};DL=f'{W}/lab_deal_{m}_t.zip';miss=[p for p in(*Z.values(),*Y.values(),DL) if not os.path.exists(p)]
    if miss:bad.append(f'{m} 빠진 것 {miss}');continue
    new={k:rd(p) for k,p in Z.items()};es={v[0]['end'] for v in new.values()};fail=[]
    if len(es)!=1:fail.append(f'끝 주가 서로 다르다 {es}')
    end=max(es);v='w'+end.replace('-','');d=tempfile.mkdtemp();zipfile.ZipFile(DL).extractall(d);X=FD.Data(d)
    if X.D[-1]!=end:fail.append('매매 내역 입력의 끝 주가 다르다')
    else:fail+=[f'{k}: 다시 돌린 성적이 다르다 {b}개' for k in KS if (b:=same(X,*new[k]))]
    o=I.get(m)
    if o:
        while v in(o['ver'],o.get('prev')):v+='b'
        for k in KS:p=f'{W}/old_{m}_{k}.zip';gh('release','download','quant-panel','-p',f"lab_turn_{m}_{k}_{o['ver']}.zip",'-O',p,'--clobber');fail+=[f'{k}: {t}' for t in gate(rd(p),new[k])];os.remove(p)
    shutil.rmtree(d)
    if fail:bad.append(f'{m} '+' / '.join(fail));continue
    if os.environ.get('DRY'):print('시험이라 올리지 않는다',m,v);continue
    up=[(Z[k],f'lab_turn_{m}_{k}_{v}.zip') for k in KS]+[(Y[k],f'lab_turnyr_{m}_{k}_{v}.zip') for k in KS]+[(DL,f'lab_deal_{m}_t_{v}.zip')]
    for a,b in up:os.rename(a,f'{W}/{b}');gh('release','upload','quant-panel',f'{W}/{b}','--clobber')
    I[m]=dict(ver=v,end=end,prev=(o or {}).get('ver'),on=str(dt.date.today()));done.append(m)
if done:json.dump(I,open(F,'w'),ensure_ascii=False,indent=1)
open(f'{W}/done','w').write(' '.join(done))
if done:                                               # 두 판 넘게 지난 파일을 지운다(이 작업이 올린 이름만)
    keep={I[m].get(k) for m in I for k in('ver','prev')};R=os.environ['GH_REPO'];A=json.loads('['+','.join(subprocess.check_output(['gh','api','--paginate',f'repos/{R}/releases/tags/quant-panel','-q','.assets[]|{id,name}|tojson'],text=True).split('\n')[:-1])+']')
    for a in A:
        x=re.fullmatch(r'lab_(?:turn|turnyr|deal)_(KR|US)_(?:all|x0|x1|t)_(w\d{8}b*)\.zip',a['name'])
        if x and x[2] not in keep:print('지움',a['name']);subprocess.run(['gh','api','-X','DELETE',f"repos/{R}/releases/assets/{a['id']}"],check=True)
if bad:print('::error title=정기 교체 주간 갱신::'+' | '.join(bad));open(f'{W}/bad','w').write('\n'.join(bad))
