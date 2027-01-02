# 거래정지가 낀 주의 시가·고가·저가를 거래된 날만으로 되살린다(2027-01-02 차니 지적: 동일산업 −57.6%).
#  정지된 날은 거래소 시·고·저가가 0 이라 주봉의 저가가 0(빈칸)이 되고, 그 주에 매도선을 지나도 보지 못했다. 주중에 풀린 주는 시가가 0 이라 팔지 못했다.
#  python haltfix.py lab_panel_KR.parquet 일봉폴더      (얼린 원본은 그대로 두고 작업본만 고친다. 종가·나머지 열은 손대지 않는다)
import glob,os,sys,numpy as np,pandas as pd
sys.path[:0]=[os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..'),os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')]
import kr_adjust
def week(d):
    """일봉(Code·Date·시고저종·ChangesRatio·Stocks) → 거래된 날만으로 묶은 주봉. 눈금은 그 주 종가 대비 비율."""
    d=d.copy();d['Date']=pd.to_datetime(d.Date);d=d[d.Close>0].drop_duplicates(['Code','Date'],keep='last').sort_values(['Code','Date']).reset_index(drop=True);f=kr_adjust.factor(d).values
    for k in('Open','High','Low','Close'):d[k]=d[k]/f
    d['date']=d.Date-pd.to_timedelta(d.Date.dt.weekday,unit='D');c=d.groupby(['Code','date']).Close.last().rename('c');t=d[(d.Open>0)&(d.High>0)&(d.Low>0)].groupby(['Code','date']).agg(o=('Open','first'),h=('High','max'),l=('Low','min'))
    t=t.join(c).reset_index().rename(columns={'Code':'sym'})
    for k in 'ohl':t[k]/=t.c
    return t
def main(p,px):
    P=pd.read_parquet(p);key=P[['sym','date','open','high','low','close']].copy();key['sym']=key.sym.astype(str);key['date']=pd.to_datetime(key.date)
    bad=((key.close>0)&~((key.open>0)&(key.low>0)&(key.high>0))).to_numpy();sy=set(key.sym[bad]);R=[]
    for f in sorted(glob.glob(f'{px}/px-*.parquet')):
        x=pd.read_parquet(f,columns=['Code','Date','Open','High','Low','Close','ChangesRatio','Stocks']);x['Code']=x.Code.astype(str).str.zfill(6);R.append(x[x.Code.isin(sy)])
    m=key.merge(week(pd.concat(R)),on=['sym','date'],how='left');g=(key.open>0).to_numpy()&(key.low>0).to_numpy()&key.sym.isin(sy).to_numpy()&m.l.notna().to_numpy()
    ok=(abs(m.l*m.close/m.low-1)<.002)[g].mean();z=bad&m.l.notna().to_numpy();print('거래정지가 낀 주',int(bad.sum()),'거래된 날이 있어 되살린 주',int(z.sum()),'그중 저가만 비었던 주',int((z&g_(key)).sum()),'멀쩡한 주에서 같은 식이 맞는 비율',round(float(ok),5),flush=True)
    assert ok>.99,'일봉과 주가표가 맞지 않는다'
    for a,b in(('open','o'),('high','h'),('low','l')):x=P[a].to_numpy(copy=True);x[z]=(m[b]*m.close).to_numpy()[z];P[a]=x
    P.to_parquet(p,index=False,compression='zstd');return P,z
def g_(k):return (k.open>0).to_numpy()&~(k.low>0).to_numpy()
if __name__=='__main__':
    P,z=main(*sys.argv[1:3]);q=P[(P.sym.astype(str)=='004890')&(pd.to_datetime(P.date)=='2023-06-12')]
    assert len(q)==0 or abs(float((q.low/q.close).iloc[0])-1)<.002,'동일산업 2023-06-12 저가'      # 그 주 저가 154,000 = 종가(수요일 하한가 뒤 정지)
