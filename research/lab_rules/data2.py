# 구간 표시(비트) + 순서 + 규칙용 값. python data2.py KR|US 저장폴더
import sys,os,json,re;sys.path[:0]=['research','.'];S=os.environ['RW']
import numpy as np,pandas as pd,exhaustive_search as E,quant_engine as Q
m,out=sys.argv[1:3];UQ=E._uq()[0];P=UQ._lab(m);P.attach_flags(f'data/research/qoq_{m}.parquet');END=os.environ.get('END') or str(P.dates[-1])[:10];lo={'KR':1e11,'US':3e8}[m]
if os.environ.get('FULL')=='1':lo=1.;P.univ_floor=0          # FULL=1 = 시총 하한 없이 시장 전체(순위도 전체에서)
z=np.load(f'{out}/N_{m}.npz');Dn=pd.DatetimeIndex(z['D']);T=int(Dn.searchsorted(pd.Timestamp(END),'right'));D=Dn[:T];t0=int(D.searchsorted(pd.Timestamp({'KR':'2004-08-16','US':'2014-03-01'}[m])));sy=z['sym']
cl=P.base('close').loc[:END];assert (cl.index==D).all() and (cl.columns.astype(str)==sy).all()
base=lambda k:P.base(k).loc[:END].to_numpy(float);O,C,L,V,M=(base(k) for k in('open','close','low','volume','marcap'));Cx=P.base('close').to_numpy(float)
FX={k[4:]:pd.DataFrame(z[k][:T],D,cl.columns) for k in z if k.startswith('fix_')}
if m=='US':
    ov=pd.DataFrame(P.get('op_yoy').loc[:END].to_numpy(float),D,cl.columns);FX['op_yoy']=ov.fillna(FX['op_yoy']);FX['oi_g']=P.get('oi_g').loc[:END].astype(float).fillna(FX['oi_g'])
    for k in('op_turn','acc'):FX[k]=FX[k].fillna(0)                                    # 흑자 전환 = 이번 분기 흑자·전년 같은 분기 적자
get=lambda f:FX[f] if f in FX else P.get(f).loc[:END]
MF=Q._cond(P.base('marcap').loc[:END],'>=',lo).to_numpy(bool);U=MF&np.isfinite(C)&(C>0);N={k:pd.DataFrame(z[k][:T],D,cl.columns) for k in z if k not in('D','sym') and not k.startswith('fix_')}
rows=[];mask=[];G={};cov={}
def put(f,j,nm,q):mask.append(np.packbits((np.asarray(q)&U)[t0:],axis=1,bitorder='little'));rows.append((f,j,nm))
def cover(f,X):c=(np.isfinite(np.asarray(X,float))&U).sum(1)/np.maximum(U.sum(1),1);y=pd.Series(c[t0:]).groupby(D[t0:].year).mean();ok=y>=.1;bad=[a for a,b in ok.items() if not b];cov[f]=int(max(bad)+1 if bad else y.index[0])
for g,f in E.FIELDS:
    df={}
    if f not in('per','pbr'):cover(f,get(f))
    for j in range(len(E.bins_of(f,'p3'))):
        q=np.ones(U.shape,bool)
        for c in E._cond_of(f,j,'p3' if m=='KR' else 'p4'):
            X=df.setdefault(c['field'],get(c['field']));q&=np.asarray(Q._pct_cond(X,c['op'],c['value'],MF) if 'pct' in c['op'] else Q._cond(X,c['op'],c['value']).fillna(False),bool)
        put(f,j,E.bin_range(f,j,'p3'),q)
PCT=[k for k in('size','mom12_1','ret4','beta52','maxw13','illiq','turn4','op_qoq','opm_chg','roa','ato','ag','opsd','gpa','cr','frg4','frg13','ins4','ins13','short_chg','er') if k in N]
for f in PCT:
    cover(f,N[f]);R=N[f].where(U).rank(axis=1,pct=True).to_numpy()
    for j in range(10):put(f,j,f'{j*10}~{j*10+10}%',(R>j/10)&(R<=(j+1)/10) if j else R<=.1)
inf=np.inf
def absb(f,ed,nm):
    if f not in N:return
    X=N[f].to_numpy(float);cover(f,X)
    for j,(a,b) in enumerate(zip(ed[:-1],ed[1:])):put(f,j,nm[j],(X>=a)&(X<b))
absb('npm',[-inf,*range(0,51,5),inf],['0% 미만',*[f'{a}~{a+5}%' for a in range(0,50,5)],'50% 이상'])
absb('gpm',[-inf,*range(10,91,10),inf],['10% 미만',*[f'{a}~{a+10}%' for a in range(10,90,10)],'90% 이상'])
absb('dy',[0,1e-9,1,2,3,4,5,inf],['무배당','0~1%','1~2%','2~3%','3~4%','4~5%','5% 이상'])
absb('dps_g',[-inf,-1e-6,1e-6,10,20,50,inf],['감소','동결','0~10% 증가','10~20%','20~50%','50% 이상'])
absb('iss',[-inf,-.5,.5,2,5,10,20,inf],['감소','±0.5% 이내','0.5~2% 증가','2~5%','5~10%','10~20%','20% 이상'])
absb('short',[0,.25,.5,1,2,3,5,inf],['0.25% 미만','0.25~0.5%','0.5~1%','1~2%','2~3%','3~5%','5% 이상'])
absb('cb',[0,1e-9,5,10,20,inf],['없음','5% 미만','5~10%','10~20%','20% 이상'])
absb('streak',[0,1,2,3,4,8,12,20,inf],['0분기','1분기','2분기','3분기','4~7분기','8~11분기','12~19분기','20분기 이상'])
absb('insd',[-inf,-.5,-.1,-1e-9,1e-9,.1,.5,inf],['순매도 0.5% 이상','순매도 0.1~0.5%','순매도 0.1% 미만','거래 없음','순매수 0.1% 미만','순매수 0.1~0.5%','순매수 0.5% 이상'])
SN=['반도체·전자','소프트웨어·인터넷','제약·의료','자동차','기계·전기장비','화학·소재','철강·금속','에너지·유틸리티','금융','부동산·건설','소비재','유통·서비스·운송','미디어·통신']
if m=='KR':
    rx=[('반도체|전자부품|통신 및 방송 장비|영상 및 음향기기|컴퓨터 및 주변|마그네틱|사진장비',0),('소프트웨어|프로그래밍|자료처리|정보 서비스',1),('의약|의료|자연과학',2),('자동차',3),('가스|전기업|증기|석유 정제|연료 소매|폐기물',7),('금융|보험|은행|신탁|재 보험',8),('건설|건축|건물|토목|부동산|공사업|시멘트|요업|비금속 광물|기반조성|엔지니어링',9),('영화|방송업|광고|서적|오디오|영상·오디오|전기 통신업|창작|텔레비전',12),('철강|비철금속|금속 가공|구조용 금속|금속 주조',6),('화학|플라스틱|고무|종이|펄프|유리|비료|목재|나무|섬유제품 염색',5),('기계|전동기|전지|전기장비|절연선|선박|항공기|측정|조명|가정용 기기|무기|운송장비 제조',4),('식품|음료|사료|의복|가죽|신발|직물|섬유|방적|가구|담배 제조|낙농|육류|수산물|곡물|떡|과실|어업|작물|귀금속|악기|그외 기타 제품|운동 및 경기|도시락',10)]
    s=pd.read_parquet(f'{S}/db/lab_panel_KR.parquet',columns=['sym','sector']).drop_duplicates('sym').set_index('sym').sector;k=[next((i for r_,i in rx if re.search(r_,str(v))),11) if isinstance(v,str) else -1 for v in s.reindex(sy)]
else:
    d=pd.read_csv('data/us_domicile.csv',keep_default_na=False).drop_duplicates('sym').set_index('sym').sic;sic=pd.to_numeric(d.reindex(sy),errors='coerce').to_numpy()
    def g(c):
        if not np.isfinite(c):return -1
        c=int(c);J=lambda *r:any(a<=c<=b for a,b in r)
        for i,r in((0,[(3570,3579),(3650,3699),(3810,3829)]),(1,[(7370,7379)]),(2,[(2830,2836),(3840,3851),(8000,8099),(8731,8734),(5122,5122),(5047,5047)]),(3,[(3710,3716),(5010,5015),(5500,5599)]),(7,[(1200,1399),(2900,2999),(4900,4999)]),(9,[(6500,6599),(6798,6798),(1500,1799),(3240,3299),(8711,8711),(2430,2459)]),(8,[(6000,6999)]),(12,[(4800,4899),(7800,7999),(2700,2799)]),(6,[(3300,3499),(1000,1199),(1400,1499)]),(5,[(2800,2829),(2840,2899),(2600,2699),(3000,3099),(2400,2429)]),(4,[(3500,3569),(3580,3649),(3700,3709),(3717,3809),(3830,3839),(3860,3899)]),(10,[(100,999),(2000,2399),(2500,2599),(3100,3199),(3900,3999)])):
            if J(*r):return i
        return 11
    k=[g(c) for c in sic]
k=np.array(k);cov['sector']=int(D[t0].year)
for j in range(13):put('sector',j,SN[j],np.broadcast_to(k==j,U.shape))
print('업종 종목수',{SN[j]:int((k==j).sum()) for j in range(13)},'없음',int((k<0).sum()))
for n,f,o,val in E.DIGITAL:put('신호',n,n,Q._cond(get(f),o,val).fillna(False))
nr=len(rows);mag={n:get(f'ma_gap:{n}').to_numpy(float) for n in(5,10,20,40)}
for n in mag:put('ma',n,f'{n}주선 위',mag[n]>0)
A=np.stack(mask);pad=(-A.shape[2])%8;A=np.pad(A,((0,0),(0,0),(0,pad))).view('uint64');u8=np.packbits(U[t0:],axis=1,bitorder='little');u8=np.pad(u8,((0,0),(0,pad))).view('uint64')
OR=[('시총 큰','marcap',1),('시총 작은','marcap',0),('RS','rs',1),('PER 낮은','per',0),('PBR 낮은','pbr',0),('ROE 높은','roe',1),('신고가','dist_hi:52',1)];W=T-t0;KM=int(U[t0:].sum(1).max());od=np.full((7,W,KM),-1,'int16')
for a,(nm,f,d) in enumerate(OR):
    X=(M if f=='marcap' else P.get(f).loc[:END].to_numpy(float))[t0:]
    for w in range(W):i=np.flatnonzero(U[t0+w]&np.isfinite(X[w]));i=i[np.argsort(-X[w,i] if d else X[w,i],kind='stable')];od[a,w,:len(i)]=i
rs=P.get('rs').loc[:END].to_numpy(float)[t0:];f_=pd.DataFrame(C);r1=pd.DataFrame(P.get('ret:1').loc[:END].to_numpy(float));vol=r1.rolling(26,min_periods=8).std().to_numpy()[t0:]
bm='KOSPITR' if m=='KR' and getattr(P,'tr',False) else UQ._BM[m];ix=UQ._index(bm).reindex(D,method='ffill').to_numpy(float)
# 시장 상태(1 = 나쁨). 그 주 금요일까지 발표된 값만
fri=D+pd.Timedelta(days=4);F=pd.read_parquet('data/research/macro_long_fred.parquet');F['date']=pd.to_datetime(F.date);ser=lambda s:F[F.sid==s].set_index('date').v.astype(float).sort_index()
av=lambda s,lag:pd.Series(s.values,s.index+pd.Timedelta(days=lag)).groupby(level=0).last().reindex(fri,method='ffill').to_numpy(float);print('거시',{s:(str(x.index.min())[:10],str(x.index.max())[:10]) for s in F.sid.unique() for x in [ser(s)] if s in('VIXCLS','T10Y2Y','T10Y3M','NFCI','UNRATE','BAA10Y','DGS10')})
pr=UQ._index('KOSPI' if m=='KR' else UQ._BM[m]);ST={};bl=np.zeros((4,T,len(sy)),bool)
for i,n in enumerate((5,10,20,40)):
    b=lambda p:(lambda x:(x<x.rolling(n,min_periods=n).mean()).fillna(False).to_numpy())(p.reindex(D,method='ffill'));ST[f'지수 {n}주선 아래']=b(pr)
    if m=='KR':
        mk=P.sym_market;bl[i]=np.asarray(Q.market_block(P,mk,{'KOSPI':UQ._index('KOSPI'),'KOSDAQ':UQ._index('KOSDAQ')},n),bool)[:T]
    else:bl[i]=ST[f'지수 {n}주선 아래'][:,None]
vx=av(ser('VIXCLS'),0)
for n in(20,25,30):ST[f'VIX {n} 이상']=vx>=n
ST['장단기 금리 역전']=av(ser('T10Y2Y'),0)<0;ST['금융여건 긴축']=av(ser('NFCI'),5)>0
un=ser('UNRATE');sm=un.rolling(3).mean();ST['실업률 상승(삼의 법칙)']=av(sm-sm.shift(1).rolling(12).min(),38)>=.5-1e-9
mo=(fri+pd.Timedelta(days=7)).month.to_numpy()
sc=None
c=pd.DataFrame(C);f=c.ffill(limit=4);x=((f.shift(4)/f.shift(52)-1)/f.pct_change(fill_method=None).rolling(52,min_periods=45).std()).to_numpy()[t0:];G=np.ones((W,len(sy)),'float32')
for w in range(W):
    v=np.where(U[t0+w],x[w],np.nan);kk=np.isfinite(v)
    if kk.sum()>=2:q=np.clip((v-v[kk].mean())/max(v[kk].std(),1e-12),-3,3);G[w]=np.where(np.isfinite(q),np.where(q>0,1+q,1/(1-np.minimum(q,0))),1.)
FC=pd.DataFrame(Cx).ffill().to_numpy()[t0:T];fin=np.isfinite(Cx[t0:]);dead=np.zeros((W,len(sy)),bool)
for w in range(W):
    if w+1<len(fin):dead[w]=~fin[w:min(w+5,len(fin))].any(0)
np.savez(f'{out}/D2_{m}.npz',A=A,U=u8,O=O[t0:],C=C[t0:],L=L[t0:],M=M[t0:],F=FC,G=G,dead=dead,rs=rs.astype('float32'),vol=vol.astype('float32'),od=od,ix=ix[t0:]/ix[t0],D=D.values[t0:],sym=sy,st=np.stack([v[t0:] for v in ST.values()]),bl=bl[:,t0:],mo=mo[t0:],cost={'KR':.005,'US':.003}[m],nr=nr)
json.dump(dict(rows=rows,st=list(ST),order=[o[0] for o in OR],start=cov),open(f'{out}/D2_{m}.json','w'),ensure_ascii=False)
print('표시 합계',int(np.bitwise_count(A).sum()));print(m,A.shape,'칸',nr-10,'팩터',len({r[0] for r in rows[:nr]})-1,'상태 비율',{k:round(float(v[t0:].mean())*100) for k,v in ST.items()});print('시작',cov)
if os.path.exists(f'{S}/free/D_{m}.npz'):
    o=np.load(f'{S}/free/D_{m}.npz')['A'];oj=json.load(open(f'{S}/free/D_{m}.json'));nw={(r[0],str(r[1])):i for i,r in enumerate(rows)};bad=[(tuple(r),int(np.bitwise_count(o[i]^A[nw[(r[0],str(r[1]))]]).sum())) for i,r in enumerate(oj)];print('앞선 표시와 다른 칸',[b for b in bad if b[1]][:50])
