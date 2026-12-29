import json,time,urllib.request as r,pandas as pd,numpy as np,concurrent.futures as cf
S='/tmp/claude-0/s/669558434916/scratchpad/pub/'
US='''SPY 지수(S&P500)|QQQ 나스닥100|SPMO S&P 모멘텀(S&P500 상위100)|MTUM MSCI 모멘텀|QMOM 웨스 그레이 퀀트 모멘텀|PDP 도시라이트 모멘텀|FFTY IBD50(오닐식)|QUAL MSCI 퀄리티|SPHQ S&P 퀄리티|JQUA JP모건 퀄리티|VLUE MSCI 가치|QVAL 웨스 그레이 퀀트 가치|COWZ 현금흐름 가치|SYLD 메브 파버 주주환원|PKW 자사주매입|USMV MSCI 저변동|SPLV S&P 저변동|MOAT 모닝스타 해자|RSP S&P500 같은금액|IWM 소형주|AVUV 소형 가치(아반티스)|DSTL 퀄리티 가치|VFMO 뱅가드 모멘텀|JMOM JP모건 모멘텀|XMMO 중형 모멘텀|SPGP S&P 성장+가격|OMFL 국면별 팩터 교체|LRGF 멀티팩터|GVIP 헤지펀드 보유 상위|GURU 대가 보유 추종|BRK-B 버크셔|SCHD 배당 퀄리티|CALF 소형 현금흐름|XSMO 소형 모멘텀|FDMO 피델리티 모멘텀|TRTY 메브 파버 추세|GMOM 메브 파버 자산배분 모멘텀'''.split('|')
KR='''069500 KODEX 200|226490 KODEX 코스피|275280 KODEX 모멘텀주|275300 KODEX 우량주|275290 KODEX 가치주|279540 KODEX 최소변동성|223190 KODEX 200가치저변동|211900 KODEX 코리아배당성장|210780 TIGER 코스피고배당|147970 TIGER 모멘텀|174350 TIGER 로우볼|227570 TIGER 우량가치|337140 KODEX 코스피대형주|226980 KODEX 200중소형|244620 KODEX 모멘텀Plus|244670 KODEX 밸류Plus|161510 PLUS 고배당주|237370 KODEX 배당성장채권혼합|292150 TIGER 코리아TOP10|325010 KODEX Fn성장'''.split('|')
def get(x):
    t,n=x.split(' ',1);y=t+('.KS' if t[0].isdigit() else '')
    for k in range(3):
        try:
            u=f'https://query1.finance.yahoo.com/v8/finance/chart/{y}?period1=1000000000&period2=1798500000&interval=1mo&events=div%2Csplit'
            j=json.load(r.urlopen(r.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))['chart']['result'][0]
            s=pd.Series(j['indicators']['adjclose'][0]['adjclose'],index=(pd.to_datetime(j['timestamp'],unit='s')+pd.Timedelta(hours=10)).to_period('M')).dropna();return t,n,s[~s.index.duplicated(keep='last')]
        except Exception as e:err=e;time.sleep(1.5)
    return t,n,str(err)[:60]
for nm,L,b in(('US',US,'SPY'),('KR',KR,'069500')):
    with cf.ThreadPoolExecutor(4) as p:D={t:(n,s) for t,n,s in p.map(get,L)}
    B=D[b][1];rows=[];fail=[]
    for t,(n,s) in D.items():
        if isinstance(s,str) or len(s)<24:fail.append((t,n,s if isinstance(s,str) else len(s)));continue
        i=s.index.intersection(B.index);a,c=s[i],B[i];y=(len(i)-1)/12;f=lambda v:((v.iloc[-1]/v.iloc[0])**(1/y)-1)*100;dd=lambda v:((v/v.cummax()).min()-1)*100
        q=i>=pd.Period('2021-12');h=len(i)//2
        ya=a.groupby(a.index.year).last().pct_change().dropna();yc=c.groupby(c.index.year).last().pct_change().dropna()
        e=(np.log(a).diff()-np.log(c).diff()).dropna();rows.append((t,n,str(i[0]),round(y,1),f(a),f(c),f(a)-f(c),dd(a),dd(c),f'{(ya>yc).sum()}/{len(ya)}',e.mean()/e.std()*len(e)**.5 if e.std()>0 else 0,((a[q].iloc[-1]/a[q].iloc[0])-1)*100,((c[q].iloc[-1]/c[q].iloc[0])-1)*100))
    d=pd.DataFrame(rows,columns='코드 이름 시작 년 연수익 지수 차이 낙폭 지수낙폭 이긴해 t 2022~ 지수2022~'.split());d.to_csv(S+f'etf_{nm}.csv',index=False);print(d.sort_values('차이',ascending=False).round(1).to_string(index=False));print('실패',fail)
