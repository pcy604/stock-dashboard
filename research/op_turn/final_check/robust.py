import sys;M=sys.argv[1]
from base import *
from dep import MANI
F={'KR':['p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10,max_w=0.15,rebalance=1,trail=20','p3|2b|KR|ma_gap:20:3+rsi:14:7+vol:26:3','p3|2b|KR|dist_hi:52:9+vol:26:5+vol_x:4:3'],
'US':['p4|4c|US|rev_yoy:9+macd_hist:3~5주선 위~max_pos=5,max_w=0.25,rebalance=1,trail=17','p4|2b|US|psr:5+ret:13:9+vol_x:4:9','p4|1b|US|psr:5']}[M]
def nb(u):
    p=u.split('|');body,*rest=p[3].split('~');fs=body.split('+');o=[]
    for i,x in enumerate(fs):
        f_,_,b=x.rpartition(':')
        if b.isdigit():
            for d in (-1,1):
                if 0<=int(b)+d<len(E.bins_of(f_,p[0])):o.append('|'.join(p[:3]+['~'.join(['+'.join(fs[:i]+[f'{f_}:{int(b)+d}']+fs[i+1:])]+rest)]))
    return o
pr=lambda *a:print(*a,flush=True);EQ={}
for u in F:
    n=u.split('|',3)[3];pr('\n##',n)
    for md in ('touch','moc','bot'):
        r=go(u,md);e=r['equity'];EQ[n[:30]+md]=e
        pr(md,st(e),'~2014',st(e,None,'2014-12-31'),'2015~',st(e,'2015-01-01'),'2020~',st(e,'2020-01-01'))
        if md!='moc':
            T=r['trades'];x=T[T['구분'].isin(['매도','덜기'])].copy();x['pnl']=x['금액비중']*x['수익률']/(100+x['수익률']);g=x.groupby('코드').pnl.sum().sort_values(ascending=False);q=go(u,md,list(map(str,g.index[:3])));pr('  이익 상위3 제외',list(T.drop_duplicates('코드').set_index('코드')['종목'].reindex(g.index[:3])),st(q['equity']),'종목수',len(g))
        if md=='touch':
            y=(e.groupby(e.index.year).last()/e.groupby(e.index.year).last().shift(1).fillna(e.iloc[0])-1)*100;b=r['bench'].dropna();yb=(b.groupby(b.index.year).last()/b.groupby(b.index.year).last().shift(1).fillna(b.iloc[0])-1)*100;pr('연도',{k:(round(v,1),round(yb[k],1)) for k,v in y.items()});pr('평균 주식비중',round(r['exposure'].mean(),2),'연 매도',round(r['stats']['매도건수']/len(y),1))
    for w in (1e7,2e7):
        s=copy.deepcopy(E.spec_of(u,base));s['lot_capital']=w if M=='KR' else w/1450;r=go(s,'touch');pr('  1주 단위',int(w/1e4),'만원 고정 시작',st(r['equity']))
    for c in (.005,.01):
        s=copy.deepcopy(E.spec_of(u,base));c0=s.get('cost');s['cost']=c;r=go(s,'touch');pr('  비용',c0,'→',c,st(r['equity']))
    pr('  이웃(닿으면/봇)',[(x.split('|',3)[3].split('~')[0],st(go(x,'touch')['equity']),st(go(x,'bot')['equity'])) for x in nb(u)])
pd.DataFrame(EQ).to_pickle(f'{H}/eq_{M}.pkl')
