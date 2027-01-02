import sys,os,logging,json,numpy as np;sys.path[:0]=['.','report/cards'];logging.disable(50)
import ui_fill as F
m,lab=sys.argv[1:3];L=F.load(m,'all');print('====',m,lab,{s['k']:len(s['P']) for s in L['src']},'지수',L['meta']['ix'][min(L['meta']['ix'],key=int)][:4])
R=F.collect.__wrapped__(m,'all',(),'AND',(),(),(),0,(),None,(None,None,50),F.ver(m),F._top(m));print('전략',R['n'],'우수',R['win'])
for k in('eff','ret'):
    for a in R[k][:5]:
        x=F.detail(L,a);print(k,x['c'],x['d'],'최근5/3',x['c5'],x['c3'],'매도',x['n'],F.name(L,a[2],a[3]),'|',F.way(x['w']),x['start'])
it=L['meta']['it'];s=next(s for s in L['src'] if s['k']==2);P=s['P'].astype(int);c=np.asarray(s['c']).astype(float);d=np.asarray(s['d']).astype(float);u=np.asarray(s['u']);ok=c>-32768;w=ok&((u&3)==3);print('2개 우수비율',round(w.sum()/ok.sum()*100,2))
o=[]
for i in range(len(it)):
    if it[i][0]!='S':continue
    h=(P[:,:2]==i).any(1);n=ok[h].sum()
    if n>500:o.append((round(w[h].sum()/n*100,2),int(n),round(float(np.median(c[h][ok[h]]))/10,1),round(float(np.median(d[h][ok[h]]))/10,1),L['text'][i]))
o.sort(reverse=True);print('신호',len(o));[print(' 상위',x) for x in o[:12]]
for r,x in enumerate(o,1):
    if any(z in x[4] for z in('해','대통령','선거','년차','홀','짝')):print(' 해',r,x)
