# 월간·주간 막대와 상승 신호. MW=작업폴더 python mbuild.py KR|US → m_<M>.npz(월간) w_<M>.npz(주간)
import sys,json,glob,warnings;warnings.simplefilter('ignore')
import numpy as np,pandas as pd
import os
m=sys.argv[1];H=os.environ['MW']+'/';sys.path[:0]=['research','.'];z=dict(np.load(H+f'L_{m}.npz'));D=pd.DatetimeIndex(z['D']);W,N=z['C'].shape;sy=pd.Index(z['sym'].astype(str));U=np.unpackbits(z['U'].view('uint8'),axis=1,bitorder='little')[:,:N].astype(bool);nan=np.nan;ALL=os.environ.get('ALL')=='1'                   # ALL=1 이면 시총 하한 없이(시장 전체 순위로) 만든다
if ALL:U=np.isfinite(z['C'])&(z['C']>0)&(z['M']>0)
def sig(C,Hi,Lo,per,names):                             # C·Hi·Lo = 앞 기간까지 든 (시간,종목) 값, per = 달/주 단위 창(1·3·6·12개월에 해당)
    c=pd.DataFrame(C);h=pd.DataFrame(Hi);l=pd.DataFrame(Lo);f=c.ffill(limit=1);out=[]
    r={}
    for k,n in zip(per,names):r[n]=(f/f.shift(k)-1).to_numpy()
    k1,k12=per[0],per[-1];r[names[-1]+'(최근 '+names[0]+' 제외)']=(f.shift(k1)/f.shift(k12)-1).to_numpy()
    for k,n in list(zip(per,names))[1:]:
        ok=c.notna()&(c.rolling(k,min_periods=1).count()>=.8*k)&c.shift(k).ffill(limit=1).notna();out+=[(f'{n} 종가 신고가',(ok&(c>=c.rolling(k+1,min_periods=1).max())).to_numpy()),(f'{n} 종가 신저가',(ok&(c<=c.rolling(k+1,min_periods=1).min())).to_numpy()),(f'기간 중 {n} 최고가 경신',(ok&(h>h.shift(1).rolling(k,min_periods=1).max())).to_numpy()),(f'기간 중 {n} 최저가 경신',(ok&(l<l.shift(1).rolling(k,min_periods=1).min())).to_numpy())]
    ch=(c/c.shift(1)).to_numpy()
    for nm,g in(('연속 상승',ch>1),('연속 하락',ch<1)):
        run=np.zeros(C.shape,int)
        for t in range(1,len(C)):run[t]=np.where(g[t],run[t-1]+1,0)
        out+=[(k,nm,run>=k) for k in range(2,13)]
    return r,out
def pack(tag,T0,O,Cx,Hi,Lo,M,G,vol,Uu,ix,dates,per,names,unit,ev,yr,wa=None):
    r,ev_=sig(Cx,Hi,Lo,per,names);A=[];rows=[]
    put=lambda f,b,x:(A.append(x[T0:]&Uu),rows.append((f,b)))
    for f,x in r.items():
        X=pd.DataFrame(np.where(Uu,x[T0:],nan));q=np.ceil(X.rank(axis=1,pct=True).to_numpy()*10)
        for d in range(1,11):A.append(q==d);rows.append((f'{f} 수익률',f'하위 {d*10-10}~{d*10}%' if d<=5 else f'상위 {100-d*10}~{110-d*10}%'))
    for e in ev_:put(*(e[1],f'{e[0]}{unit} 이상') if len(e)==3 else (e[0],'해당'),e[-1])
    A=np.stack(A);pad=(-A.shape[2])%64;pk=lambda a:np.packbits(np.pad(a,[(0,0)]*(a.ndim-1)+[(0,pad)]),axis=-1,bitorder='little').view('uint64')
    ods=[(M,1),(M,0)]+[(x[T0:],1) for x in list(r.values())];nT=len(Uu);KM=int(Uu.sum(1).max());od=np.full((len(ods),nT,KM),-1,'int16')
    for a,(X,dn) in enumerate(ods):
        for w in range(nT):i=np.flatnonzero(Uu[w]&np.isfinite(X[w]));i=i[np.argsort(-X[w,i] if dn else X[w,i],kind='stable')];od[a,w,:len(i)]=i
    C=Cx[T0:];F=pd.DataFrame(Cx).ffill().to_numpy()[T0:];F[~np.isfinite(F)]=0;fin=np.isfinite(C);dead=np.zeros(C.shape,bool);g=2 if unit=='개월' else 5
    for w in range(nT-1):dead[w]=~fin[w:w+g].any(0)
    f=lambda a:np.ascontiguousarray(a,dtype='float32');dates=pd.DatetimeIndex(dates);ye=np.array([np.flatnonzero(dates.year==y)[-1] for y in sorted(set(dates.year))])
    np.savez(H+f'{tag}_{m}.npz',A=pk(A),U=pk(Uu),O=f(O[T0:]),C=f(C),L=f(Lo[T0:]),F=f(F),M=f(M),G=f(G),dead=dead,rs=np.zeros(C.shape,'float32'),vol=f(vol),od=od,ix=ix/ix[0],D=dates.values,st=np.zeros((4,nT),bool),bl=np.zeros((4,nT,1),bool),mo=dates.month.to_numpy(),cost=z['cost'],fs=np.zeros(C.shape,'int32'),fe=np.zeros(C.shape,'int32'),fd=np.zeros((1,5),'float32'),ye=ye,ev=np.array(ev),yr=yr,wa=np.arange(nT) if wa is None else wa)
    json.dump(dict(rows=rows,order=['시총 큰 순','시총 작은 순']+[f'{k} 많이 오른 순' for k in r]),open(H+f'{tag}_{m}.json','w'),ensure_ascii=False);n=A.sum((1,2))/nT;print(tag,m,A.shape,'종목',Uu.sum(1).mean().round(),'기간',dates[0].date(),dates[-1].date(),'지수 연',round((ix[-1]/ix[0])**(yr/(nT-1))*100-100,2));print({b if a[:2]=='연속' else a:round(float(v),1) for (a,b),v in zip(rows,n) if '수익률' not in a})
C_,O_,L_=(np.where(z[k]>0,z[k].astype(float),nan) for k in('C','O','L'));vol,G=z['vol'],z['G']
MN=['1개월','3개월','6개월','12개월']
import exhaustive_search as E;UQ=E._uq()[0]
if m=='KR':
    import kr_adjust
    d=pd.concat([pd.read_parquet(f,columns=['Code','Date','Open','High','Low','Close','Volume','Marcap','Stocks','ChangesRatio','MarketId']) for f in sorted(glob.glob(H+'px/px-*.parquet'))],ignore_index=True);d=d[d.MarketId.isin(['STK','KSQ'])&(d.Close>0)];d['Code']=d.Code.astype(str).str.zfill(6);d=d[d.Code.isin(sy)].drop_duplicates(['Code','Date'],keep='last').sort_values(['Code','Date']).reset_index(drop=True);d['f']=kr_adjust.factor(d).values
    for k in('Open','High','Low','Close'):d[k]=d[k].where(d[k]>0)/d.f
    d['wk']=d.Date-pd.to_timedelta(d.Date.dt.weekday,unit='D');d['j']=sy.get_indexer(d.Code)
    w=d.groupby(['j','wk']).agg(c=('Close','last'),h=('High','max'),l=('Low','min')).reset_index();AW=pd.date_range(w.wk.min(),D[-1],freq='7D')
    AW=pd.DatetimeIndex(sorted(set(w.wk[w.wk<D[0]])|set(D)));gr=lambda q,k,I,kk:q.pivot(index=kk,columns='j',values=k).reindex(index=I,columns=range(N)).to_numpy(float)
    cw,hw,lw=(gr(w,k,AW,'wk') for k in 'chl');hw=np.fmax(hw,cw);lw=np.fmin(lw,cw);p=len(AW)-W;dv=pd.DataFrame(C_/cw[p:]);print('배당 배율 범위(종목별 최대/최소의 99%)',round(float(np.nanpercentile(dv.max()/dv.min(),99)),2));dv=dv.ffill().bfill()
    V=pd.DataFrame(dv.to_numpy(),index=D,columns=range(N)).reindex(pd.date_range(d.wk.min(),d.wk.max(),freq='7D'),method='ffill').bfill()
    x=V.stack();d['dv']=x.reindex(pd.MultiIndex.from_arrays([d.wk,d.j])).to_numpy()
    d['mth']=d.Date.dt.to_period('M');fo=d[(d.Open>0)&(d.Volume>0)].drop_duplicates(['j','mth'])[['j','mth','Open','dv']];fo['o']=fo.Open*fo.dv;d['ct']=d.Close*d.dv;d['lt']=d.Low*d.dv;q=d.groupby(['j','mth']).agg(c=('Close','last'),h=('High','max'),l=('Low','min'),ct=('ct','last'),lt=('lt','min'),mc=('Marcap','last')).reset_index()
    I=pd.period_range(q.mth.min(),q.mth.max(),freq='M');T0=I.get_loc(pd.Period('2004-08','M'));c,h,l,ct,lt,mc=(gr(q,k,I,'mth') for k in('c','h','l','ct','lt','mc'));o=gr(fo,'o',I,'mth');h=np.fmax(h,c);l=np.fmin(l,c)
    me=I[T0:].to_timestamp(how='end').normalize();a=np.maximum(D.searchsorted(me-pd.Timedelta(days=4),side='right')-1,0)       # 그 달 안에 끝난 마지막 주(앞을 미리 보지 않음)
    X=pd.read_parquet('data/research/macro_long_px.parquet').KOSPI.dropna();X.index=pd.to_datetime(X.index);kt,kp=UQ._index('KOSPITR'),UQ._index('KOSPI');rt=(kt/kp).dropna();ix=X.resample('ME').last().reindex(me).to_numpy()*rt.reindex(me-pd.Timedelta(days=4),method='ffill').to_numpy()
    Uu=U[a]&np.isfinite(c[T0:])&(mc[T0:]>=(1. if ALL else 1e11))
    # 신호는 배당 뺀 수정주가, 체결은 배당 포함 가격
    def mix(tag,T0,O,Csig,Ctr,Hi,Lo,Ltr,*r):
        global sig
        s0=sig;res=s0(Csig,Hi,Lo,*r[6:8]);sig=lambda *_:res;pack(tag,T0,O,Ctr,Hi,Ltr,*r);sig=s0
    mix('m',T0,o,c,ct,h,l,lt,mc[T0:]/1e8,G[a],vol[a],Uu,ix,me,(1,3,6,12),MN,'개월',(1,3,6,12),12.,a)
    k0=lambda a:np.concatenate([np.full((p,N),nan),a]);mix('w',p,k0(O_),cw,k0(C_),hw,lw,k0(L_),z['M'],G,vol,U,z['ix'].astype(float),D,(4,13,26,52),MN,'주',(1,4,13,26,52),52.1775)
else:
    P=UQ._lab(m);off=P.dates.get_loc(D[0]);b=lambda k:P.base(k).to_numpy(float)[:off+W];cp,hp,lp,op=(b(k) for k in('close','high','low','open'));print('앞 기간 주',off,'맞음',np.nanmax(np.abs(cp[off:]/C_-1)))
    AD=P.dates[:off+W];p=off;hp=np.fmax(hp,cp);lp=np.fmin(lp,cp);cp[~(cp>0)]=nan;op[~(op>0)]=nan
    pack('w',p,op,cp,hp,lp,z['M'],G,vol,U,z['ix'].astype(float),D,(4,13,26,52),MN,'주',(1,4,13,26,52),52.1775)
    mm=AD.to_period('M');I=pd.period_range(mm[0],mm[-1],freq='M');fr=lambda X,h:pd.DataFrame(X).groupby(np.asarray(mm.astype(str))).agg(h).reindex(I.astype(str)).to_numpy(float);T0=I.get_loc(pd.Period('2014-04','M'));la=np.array([np.flatnonzero(mm==q)[-1] for q in I])[T0:]-p
    fw=np.array([np.flatnonzero(mm==q)[0] for q in I]);c=cp[[np.flatnonzero(mm==q)[-1] for q in I]]      # 미국은 주간 자료뿐이라 '그 달에 시작한 첫 주'의 시가
    pack('m',T0,op[fw],c,fr(hp,'max'),fr(lp,'min'),z['M'][la],G[la],vol[la],U[la]&np.isfinite(c[T0:]),z['ix'].astype(float)[la],I[T0:].to_timestamp(how='end').normalize(),(1,3,6,12),MN,'개월',(1,3,6,12),12.,la)
