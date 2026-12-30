# 여섯 가지 확인. python cause.py KR|US 후보.json 결과.json   후보 = [{id,PP,PH,OR,MB,RL}]
import os,sys,json,re,types,numpy as np,pandas as pd
B=os.environ['RW']+'/nf/pk/';sys.path.insert(0,B);import sim2 as Z
src=open(B+'sim2.py').read();a="v+=u[j]*F[t,j];ids[k]=j";assert src.count(a)==1
src=src.replace(a,"v+=u[j]*F[t,j];X[7][j]+=0;PN_[j]+=(u[j]*(F[t,j]-F[t-1,j])/Ep if t>0 and F[t-1,j]>0 else 0.);ids[k]=j").replace("resume,eq,I,X):","resume,eq,I,X,PN_):").replace("resume,eq,I,X);c,d","resume,eq,I,X,PO[g]);c,d").replace("YO,DO,EQ):","YO,DO,EQ,PO):").replace("X[7][j]+=0;","")
ZP=types.ModuleType('simp');exec(compile(src,'simp','exec'),ZP.__dict__)
m,cf,of=sys.argv[1:4];CA=json.load(open(cf));H={}
for k in('KR','US'):
    z=dict(np.load(f'{B}L_{k}.npz'));j=json.load(open(f'{B}L_{k}.json'));H[k]=(z,j,ZP.pack(z),{(r[0],str(r[1])):i for i,r in enumerate(j['rows'])})
def run(k,L,A=None):
    z,j,D,_=H[k];A=z['A'] if A is None else A;n=len(L);W,N=z['C'].shape;PP=np.array([c['PP'] for c in L]);PH=np.array([c['PH'] for c in L]);s=np.where(PP>=0,z['s0'].astype(int)[PP],0).max(1);o=np.zeros((n,6));y=np.zeros((n,len(z['ye'])));d=y.copy();E=np.zeros((n,W));P=np.zeros((n,N))
    ZP.run(A,PP,PH,np.array([c['OR'] for c in L]),np.array([c['MB'] for c in L]),z['od'],np.array([c['RL'] for c in L]),D,float(z['cost']),1,s,z['ye'].astype(int),o,y,d,E,P);return s,o,E,P
def idx(k,s):ix=H[k][0]['ix'].astype(float);return Z.score(ix,int(s),np.zeros(0,int),np.zeros(0),np.zeros(0))
def mask(k,c):
    z=H[k][0];A=z['A'];x=None
    for p,q in zip(c['PP'],c['PH']):
        if p<0:break
        y=np.bitwise_or.reduce(A[p:q+1],0);x=y if x is None else x|y if c['OR'] else x&y
    for b in c['MB']:
        if b>=0:x=x&A[b]
    return np.unpackbits(x.view('uint8'),axis=1,bitorder='little')[:,:z['C'].shape[1]].astype(bool)
z,j,D,at=H[m];R=j['rows'];C=pd.DataFrame(z['C'].astype(float)).where(lambda x:x>0);W,N=C.shape;U=np.unpackbits(z['U'].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);F=C.ffill(limit=4).to_numpy();f4=np.full((W,N),np.nan);f4[:-4]=F[4:]/F[:-4]-1;f1=np.full((W,N),np.nan);f1[:-1]=F[1:]/F[:-1]-1
f4=np.where(U,np.clip(f4,-.95,3),np.nan);f1=np.where(U,np.clip(f1,-.9,1.5),np.nan)
rk=lambda X,n:np.nan_to_num(np.ceil(pd.DataFrame(np.where(U,X,np.nan)).rank(axis=1,pct=True).to_numpy()*n),nan=0).astype(int)
cell=rk(z['M'].astype(float),5)*4+rk(z['rs'].astype(float),3);sec=np.zeros(N,int)
for r in range(13):sec[np.unpackbits(np.bitwise_or.reduce(z['A'][at[('sector',str(r))]],0).view('uint8'),bitorder='little')[:N].astype(bool)]=r+1
FU={'per','pbr','psr','rev_yoy','op_yoy','ni_yoy','rev_qoq','opm','roe','oi_g','debt','op_qoq','opm_chg','roa','ato','ag','opsd','gpa','cr','npm','gpm','streak','dy','dps_g','er','신호'}
import os;pass;sys.path[:0]=['research','.'];import exhaustive_search as EX;P=EX._uq()[0]._lab(m);off=P.dates.get_loc(pd.Timestamp(z['D'][0]));g=lambda f:P.get(f).to_numpy(float)[off:off+W]
op=g('op_yoy');om=g('opm');new=np.zeros((W,N),bool);new[1:]=np.isfinite(om[1:])&np.isfinite(om[:-1])&(om[1:]!=om[:-1]);opr=pd.DataFrame(np.where(U,op,np.nan)).rank(axis=1,pct=True).to_numpy();later=np.full((W,N),np.nan);later[:-52]=opr[52:]
amt=pd.DataFrame(P.base('close').to_numpy(float)*P.base('volume').to_numpy(float))[off:off+W].rolling(4,min_periods=1).mean().to_numpy()
def dem(X,K,G):                                          # 같은 묶음 평균을 뺀 값의 주별 평균(고른 종목)
    o=np.full(W,np.nan)
    for t in range(W):
        k=K[t]&np.isfinite(X[t])
        if k.sum()<3:continue
        c=G[t] if G.ndim==2 else G;v=np.isfinite(X[t]);n=np.bincount(c[v],minlength=30);s=np.bincount(c[v],X[t][v],minlength=30);nk=np.bincount(c[k],minlength=30);sk=np.bincount(c[k],X[t][k],minlength=30)
        q=(n-nk)>=3;
        if not q[c[k]].any():continue
        b=(s-sk)/np.maximum(n-nk,1);w=q[c[k]];o[t]=(X[t][k]-b[c[k]])[w].mean()
    return o
s,o,E,PO=run(m,CA);out=[]
for i,c in enumerate(CA):
    ic,im=idx(m,s[i]);r=dict(id=c.get('id'),연수익=o[i,0],낙폭=o[i,1],지수=ic,지수낙폭=im,종목수=o[i,4],시작=str(z['D'][s[i]])[:10])
    nb=[]
    for q in range(6):
        p,h=c['PP'][q],c['PH'][q]
        if p<0 or R[p][0]=='신호':continue
        for dlt in(-1,1):
            if 0<=p+dlt and h+dlt<int(z['nr']) and R[p+dlt][0]==R[p][0] and R[h+dlt][0]==R[p][0]:
                d=json.loads(json.dumps(c));d['PP'][q]+=dlt;d['PH'][q]+=dlt;nb.append(d)
    if nb:_,on,_,_=run(m,nb);e=on[:,0]-ic;r['옆칸']=dict(수=len(nb),이김=float((e>0).mean()),가운데=float(np.median(e)));r['1']=bool((e>0).mean()>=.5 and np.median(e)>0)
    else:r['1']=None
    ot='US' if m=='KR' else 'KR';d=json.loads(json.dumps(c));ok=not(c['MB'][1]>=0)
    for q in range(6):
        for w in('PP','PH'):
            p=c[w][q]
            if p>=0:
                a_=H[ot][3].get((R[p][0],str(R[p][1])));ok&=a_ is not None
                if ok:d[w][q]=a_
    if c['MB'][0]>=0 and ok:d['MB'][0]=H[ot][3][(R[c['MB'][0]][0],str(R[c['MB'][0]][1]))]
    if ok:s2,o2,_,_=run(ot,[d]);i2=idx(ot,s2[0])[0];r['다른시장']=dict(연수익=o2[0,0],지수=i2,종목수=o2[0,4]);r['2']=bool(o2[0,0]>i2 and o2[0,4]>=1)
    else:r['2']=None
    K=mask(m,c)&U;K[:s[i]]=False
    def tt(G):x=dem(f4,K,G)[s[i]::4];x=x[np.isfinite(x)];return (float(x.mean()*100),float(x.mean()/x.std(ddof=1)*len(x)**.5),len(x)) if len(x)>12 else (None,None,len(x))
    a_=tt(cell);r['시총RS']=a_;r['업종']=tt(np.broadcast_to(sec,(W,N)));r['3']=None if a_[0] is None else bool(a_[0]>0 and a_[1]>=2)
    x=np.argsort(-PO[i])[:5];kp=np.ones(z['A'].shape[2]*64,bool);kp[x]=False;A2=z['A']&np.packbits(kp,bitorder='little').view('uint64');_,o4,_,_=run(m,[c],A2);r['다섯종목빼고']=o4[0,0];r['4']=bool(o4[0,0]>ic)
    d1=dem(later,K,cell);d1=d1[np.isfinite(d1)];h=dem(f1,K&np.roll(new,-1,0),cell);l=dem(f1,K&~np.roll(new,-1,0),cell);hm,lm=np.nanmean(h) if np.isfinite(h).any() else None,np.nanmean(l) if np.isfinite(l).any() else None
    fund=any(R[p][0] in FU for p in c['PP'] if p>=0);r['경로']=dict(뒤이익순위=float(d1.mean()*100) if len(d1) else None,발표주=hm and hm*100,다른주=lm and lm*100);r['5']=None if not fund or hm is None or lm is None or not len(d1) else bool(d1.mean()>0 and hm>lm)
    ix=z['ix'].astype(float);n5=W-1-261
    if n5<=s[i]:n5=s[i]
    rel=E[i,s[i]:]/ix[s[i]:];pk=np.maximum.accumulate(rel);u_=0;best=0
    for v in rel<pk:u_=u_+1 if v else 0;best=max(best,u_)
    y=(W-1-n5)/52.1775;e5=((E[i,-1]/E[i,n5])**(1/y)-(ix[-1]/ix[n5])**(1/y))*100;r['최근5년']=e5;r['뒤진기간']=best/52.18;r['거래대금']=float(np.nanmedian(np.where(K,amt,np.nan)));r['6']=bool(e5>0);out.append(r)
json.dump(out,open(of,'w'),ensure_ascii=False,default=float);print(m,len(out),{k:[sum(r[k] is True for r in out),sum(r[k] is False for r in out)] for k in '123456'})
