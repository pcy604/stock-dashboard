"""작업 폴더에 주봉·분기재무를 넣는다. 주봉은 야후 원본(2007~) → leaders_build.fetch_px 와 같은 조정·같은 집계."""
import sys,os,json,glob,concurrent.futures as F
S=os.environ['S'];W=S+'/us10/w';os.chdir(W);sys.path[:0]=[W,W+'/tools']
import pandas as pd,numpy as np,leaders_build as LB,price_store as PS,fsds_to_fq as FQ
END='2019-01-07'
def px(s):
    p=f'{S}/us10/raw/{s}.json'
    r=json.load(open(p))['chart']['result'][0];q=r['indicators']['quote'][0]
    if 'close' not in q:return s,None
    adj=(r['indicators'].get('adjclose') or [{}])[0].get('adjclose')
    d=pd.DataFrame({'Open':q['open'],'High':q['high'],'Low':q['low'],'Close':q['close'],'Volume':q['volume'],'Adj':adj or q['close']},index=pd.to_datetime(r['timestamp'],unit='s')).dropna(subset=['Close'])
    d.index=d.index.normalize();k=d.Adj/d.Close
    for c in('Open','High','Low'):d[c]*=k
    d['Close']=d.Adj;d=d[d.index<END]
    if len(d)<100:return s,None
    return s,LB.to_weekly(d[['Open','High','Low','Close','Volume']])
if __name__=='__main__':
    syms=[x.strip() for x in open(S+'/us10/all.txt')]
    con=PS.ensure();n=0
    with F.ProcessPoolExecutor(4) as ex:
        for s,w in ex.map(px,syms,chunksize=20):
            if w is not None and len(w)>=80:PS.put(s,w,'US',conn=con);n+=1
    con.commit();print('주봉',n,con.execute('select min(date),max(date),count(*) from prices').fetchone())
    cm=LB.cikmap();fs=pd.read_parquet(S+'/us10/dl/fsds_q.parquet');fs['cik']=fs.cik.astype(str).str.zfill(10);fs=fs[fs.known.notna()&(fs.known<END)];by=dict(tuple(fs.groupby('cik')));k=0
    U=[]
    for s in syms:
        U.append(s);g=by.get(cm.get(s.upper(),''))
        if g is None:g=fs.iloc[:0]
        else:k+=1
        FQ.overlay(None,g.drop(columns=['cik'])).to_csv(f'data/leaders_cache/fq_{s}.csv',index=False)
    nm=pd.read_parquet(S+'/us10/dl/lab_panel_US.parquet',columns=['sym','name']).drop_duplicates('sym',keep='last').set_index('sym').name
    U=[s for s in U if s in nm.index]
    pd.DataFrame(dict(sym=U,name=[nm[s] for s in U])).to_csv('data/leaders_cache/_universe.csv',index=False);print('재무',k,'종목',len(U))
