# 두 판의 차이가 규칙 때문인지 자료 때문인지 가른다
import sys,json,zipfile,os,io,numpy as np;sys.path.insert(0,'.')
import fill_deals as FD
def ex(z,d):
    os.makedirs(d,exist_ok=True);zipfile.ZipFile(z).extractall(d);return d
K=sys.argv[1];a,b=ex('old.zip','a'),ex('new.zip','b');A,Bm=FD.Data(ex('oldd.zip','da')),FD.Data(ex('newd.zip','db'))
print('first',A.meta.get('first'),Bm.meta.get('first'),'주',len(A.D),len(Bm.D),A.D[-1],Bm.D[-1],'종목',A.N,Bm.N)
sa,sb=A.meta['sym'],Bm.meta['sym'];print('종목 빠짐',sorted(set(sa)-set(sb))[:20],'더해짐',sorted(set(sb)-set(sa))[:20])
com=[(i,sb.index(s)) for i,s in enumerate(sa) if s in set(sb)];ia=[i for i,_ in com];ib=[j for _,j in com];n=min(A.W,Bm.W)
for k in('O','C','L','F'):
    x,y=np.asarray(getattr(A,k))[ia][:,:n].astype(float),np.asarray(getattr(Bm,k))[ib][:,:n].astype(float);q=~(np.isclose(x,y,rtol=1e-4,equal_nan=True));print(k,'다른 칸',int(q.sum()),'종목',int(q.any(1).sum()),[sa[ia[t]] for t in np.flatnonzero(q.any(1))[:15]])
ub=lambda X,M:np.unpackbits(np.asarray(M).view('uint8'),axis=1,bitorder='little')[:,:X.N]
q=ub(A,A.U)[:n][:,ia]!=ub(Bm,Bm.U)[:n][:,ib];print('대상 표 다른 칸',int(q.sum()),'종목',int(q.any(0).sum()))
bi=int(K[1:]);x=np.unpackbits(A.band[bi],axis=1,bitorder='little')[:n][:,ia]!=np.unpackbits(Bm.band[bi],axis=1,bitorder='little')[:n][:,ib];print('시총 구간 다른 칸',int(x.sum()),'종목',int(x.any(0).sum()))
ma,mb=[json.load(open(f'{d}/meta.json')) for d in(a,b)]
nm=lambda M,t:None if t<0 else (M['it'][t][0],tuple(M['R'][M['it'][t][1]]) if M['it'][t][0]=='C' else divmod(M['it'][t][1],M['nS']) if M['it'][t][0]=='S' else M['it'][t][1],M['it'][t][2])
I={nm(mb,i):i for i in range(-1,len(mb['it']))};L=lambda d,k:np.load(f'{d}/{k}.npy')
ca,cb,pa,pb=L(a,'c').astype(float),L(b,'c').astype(float),L(a,'p').astype(int),L(b,'p').astype(int);sA,sB=L(a,'s'),L(b,'s')
pos={tuple(r):i for i,r in enumerate(pb.tolist())};rows=np.array([pos.get((I.get(nm(ma,r[0]),-9),I.get(nm(ma,r[1]),-9),*r[2:]),-1) for r in pa.tolist()]);ok=rows>=0;print('짝',ok.mean())
x,y=ca[ok],cb[rows[ok]];g=(x>-32768)&(y>-32768);e=np.where(g,(y-x)/10,np.nan);W=ma.get('w8') or ma['W']
for j in range(x.shape[1]):print('규칙',W[j],'차이 1/50/99',np.nanpercentile(e[:,j],[1,50,99]).round(2),'|99|',np.nanpercentile(abs(e[:,j]),99).round(2))
# 조건 표가 달라진 것
di={}
for i in range(len(ma['it'])):
    if ma['it'][i][0]!='C':continue
    j=I.get(nm(ma,i),-9)
    try:u,v=ub(A,A.row(ma['it'][i][1]))[:n][:,ia],ub(Bm,Bm.row(mb['it'][j][1]))[:n][:,ib]
    except Exception:continue
    c=int((u!=v).sum())
    if c:di[i]=(c,int(u.sum()),str(nm(ma,i)[1][0])+str(nm(ma,i)[1][2]))
print('달라진 조건 표',len(di),sorted(di.values(),reverse=True)[:25])
st=int((A.st[:,:n]!=Bm.st[:A.st.shape[0],:n]).sum()) if A.st.shape[0]<=Bm.st.shape[0] else -1;print('신호 다른 칸',st,A.st.shape,Bm.st.shape)
# 차이가 큰 전략 30개와 무작위 60개: 옛 자료+옛/새 규칙, 새 자료+옛/새 규칙
idx=np.flatnonzero(ok);fl=np.argwhere(g);v=abs(e[g]);o=np.argsort(-v);R=np.random.default_rng(1);pick=[('큰',*fl[t]) for t in o[R.choice(len(o)//100,30,replace=False)]]+[('무작위',*fl[t]) for t in R.choice(len(fl),60,replace=False)]
def sim(X,M,it,orr,w,s,f):
    X.meta['first']=f;_,eq,_=FD.deals(X,it,orr,w,s,M.get('band') or '');return round(((eq.iloc[-1]/eq.iloc[0])**(365.25/(eq.index[-1]-eq.index[0]).days)-1)*100,1)
for t,r,j in pick:
    ra,rb=idx[r],rows[idx[r]];w=tuple(int(z) for z in W[j]);A_=lambda f:sim(A,ma,[tuple(ma['it'][i]) for i in pa[ra][:2] if i>=0],bool(pa[ra][2]),w,int(sA[ra]),f);B_=lambda f:sim(Bm,mb,[tuple(mb['it'][i]) for i in pb[rb][:2] if i>=0],bool(pb[rb][2]),w,int(sB[rb]),f)
    print(t,w,'저장',x[r,j]/10,y[r,j]/10,'| 옛자료 옛/새규칙',A_(0),A_(1),'| 새자료 옛/새',B_(0),B_(1),'시작',int(sA[ra]),int(sB[rb]),flush=True)
