"""1차 528 + 2차 184 규칙을 한 표로: 같은 200개 조합에서 규칙마다 성적. 대표 규칙 고르기용."""
import sys,pandas as pd,numpy as np
S='/tmp/claude-0/s/669558434916/scratchpad/grid';m=sys.argv[1]
D=pd.concat([pd.read_pickle(f'{S}/rules_{m}_{k}.pkl') for k in('s1','s2')],ignore_index=True);D['e1']=D.h1c-D.h1bc;D['e2']=D.h2c-D.h2bc
c=[x for x in('trail','out','hold','idx','buy','n_','reb') if x in D]
G=D.groupby('r').agg(중앙=('c','median'),평균=('c','mean'),낙폭=('d','median'),비중=('ex','mean'),매도=('n','median'),이김=('w','mean'),낙폭도=('g','mean'),앞=('w1','mean'),뒤=('w2','mean'),앞뒤=('w12','mean'))
print(m,'규칙',len(G),'조합',D.u.nunique());print('이김 상위');print(G.sort_values('이김',ascending=False).head(14).round(3).to_string())
s2=D[D.reb.isin(['13','26'])|D.get('hold',pd.Series(index=D.index)).notna()|(D.out=='교체')]
for k in(['out','reb'],['hold','reb'],['hold','trail'],['out','trail']):
    q=s2[s2[k].notna().all(axis=1)];print(q.groupby(k).agg(칸=('c','size'),평균=('c','mean'),중앙=('c','median'),낙폭=('d','median'),비중=('ex','mean'),매도=('n','median'),이김=('w','mean'),앞뒤=('w12','mean')).round(3).to_string())
G.to_pickle(f'{S}/G_{m}.pkl')
