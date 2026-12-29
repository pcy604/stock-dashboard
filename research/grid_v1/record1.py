# 장면 1 기록: 시도 장부와 조건별 판정. python record1.py 결과폴더 저장폴더
import sys,pandas as pd,numpy as np
S,o=sys.argv[1:3];d=pd.concat([pd.read_json(f'{S}/s1_{m}_{p}.jsonl',lines=True) for p in('dev','val') for m in('KR','US')]);d.to_json(f'{o}/trials_log.jsonl',orient='records',lines=True,force_ascii=False);print('N_total',int((d.period=='dev').sum()),'장부 줄',len(d),'겹치는 해시',int(d.params_hash.duplicated().sum()))
k=['market','factor','bin','rebalance'];x=d[d.axis_value==10].set_index(k);a,b=x[x.period=='dev'],x[x.period=='val'];c=['cagr','cagr_ex','mdd','calmar','worst5','win','n_trades','hold_wk','avg_pos','status'];t=a[c].join(b[c],rsuffix='_검증');ok=(t.status=='실행')&(t['status_검증']=='실행');t['판정']=np.select([~ok,(t.cagr_ex>0)&(t['cagr_ex_검증']>0),(t.cagr_ex<=0)&(t['cagr_ex_검증']<=0)],['보류','둘 다 지수 이김','둘 다 짐'],'엇갈림');NM={'per':'PER','psr':'PSR','pbr':'PBR','rev_yoy':'매출 증가율(전년비)','op_yoy':'영업이익 증가율(전년비)','ni_yoy':'순이익 증가율(전년비)','rev_qoq':'매출 증가율(전분기비)','opm':'영업이익률','roe':'ROE','oi_g':'영업이익 전환','rs':'상대강도(RS)','rs_chg:13':'RS 13주 변화','ma_gap:5':'5주선 이격','ma_gap:20':'20주선 이격','ma_x:10-40':'10·40주선 간격','dist_hi:52':'52주 고점 대비','ret:13':'13주 수익률','rsi:14':'RSI','macd_hist':'MACD','vol_x:4':'거래량 배수','vol:26':'변동성(26주)','debt':'부채비율'}
z=t.reset_index();r=pd.DataFrame({'시장':z.market.map({'KR':'한국','US':'미국'}),'팩터':z.factor.map(NM),'구간':z['bin'],'교체(주)':z.rebalance,'판정(두 기간)':z['판정']});assert r.notna().all().all()
for n,e in(('개발',''),('검증','_검증')):
    for h,b in(('연수익률%','cagr'),('지수 대비%p','cagr_ex'),('MDD%','mdd'),('최악5%','worst5'),('승률%','win')):r[f'{n} {h}']=(z[b+e]*100).round(1)
    r[f'{n} Calmar']=z['calmar'+e].round(2);r[f'{n} 거래수']=z['n_trades'+e];r[f'{n} 상태']=z['status'+e]
r.to_csv(f'{o}/scene1_conditions_N10.csv',index=False,encoding='utf-8-sig')
for m in('KR','US'):
    q=t.loc[m];print(m,q['판정'].value_counts().to_dict());g=q[q['판정']!='보류'].groupby(['factor','bin']).agg(n=('판정','size'),win=('판정',lambda s:(s=='둘 다 지수 이김').sum()),lose=('판정',lambda s:(s=='둘 다 짐').sum()),dev=('cagr_ex','median'),val=('cagr_ex_검증','median'),mdd=('mdd','median'),cal=('calmar','median'));g=g[g.n==4]
    print(' 네 주기 모두 둘 다 이김',int((g.win==4).sum()),'모두 짐',int((g.lose==4).sum()));print(g[g.win==4].sort_values('cal',ascending=False).head(12).round(3).to_string());print(g[g.lose==4].sort_values('dev').head(10).round(3).to_string())
    w=q[q['판정']!='보류'].groupby('rebalance').agg(n=('판정','size'),win=('판정',lambda s:round((s=='둘 다 지수 이김').mean()*100,1)),dev=('cagr_ex','median'),val=('cagr_ex_검증','median'));print(w.round(3).to_string())
