from base import *
MANI='016710 003100 004690 017390 004360 032190 003380 030210 001070 004890 001080 003610 109860'.split()
C=json.load(open(H+'/cand.json'))[M];b0=[f"{'p3' if M=='KR' else 'p4'}|0|{M}|base"]
ex={'KR':['p3|4c|KR|rsi:14:7+vol:26:0~20주선 위+13주 양수~max_pos=10,max_w=0.15,rebalance=1,trail=20'],'US':['p4|4c|US|rev_yoy:9+macd_hist:3~5주선 위~max_pos=5,max_w=0.25,rebalance=1,trail=17','p4|4c|US|rev_yoy:9+macd_hist:3~5주선 위~max_pos=10,max_w=0.15,rebalance=1,trail=20']}[M]
f=open(f'{H}/out_{M}.jsonl','w')
for u in b0+ex+list(C):
    for md in ('','touch','touchd','bot')+(('touch-','bot-') if M=='KR' else ()):
        try:r=go(u,md.rstrip('-'),MANI if md.endswith('-') else ())
        except Exception as e:print('실패',u,md,repr(e)[:200],flush=True);break
        e=r['equity'];q=r['stats'];T=r['trades'];bm=r['bench'].dropna()
        f.write(json.dumps(dict(uid=u,md=md,why=C.get(u,['기준']),all=st(e),s10=st(e,'2016-12-07'),s5=st(e,'2021-12-07'),s3=st(e,'2023-12-07'),bm=[st(bm),st(bm,'2016-12-07'),st(bm,'2021-12-07'),st(bm,'2023-12-07')],n=q['매도건수'],win=q.get('승률')),ensure_ascii=False)+'\n');f.flush()
print('끝',flush=True)
