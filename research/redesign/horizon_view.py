# 앞(~2015)·뒤(2016~) 두 기간 모두 같은 범위 평균과 지수를 이긴 팩터 구간. python horizon_view.py 폴더
import sys,pandas as pd,numpy as np
for k in('KR_0','KR_1','KR_2','US_0','US_1','US_4'):
    d=pd.read_parquet(f'{sys.argv[1]}/H_{k}.parquet');d=d[(d.f!='전체')&(d.hold>=10)];q=d.dropna(subset=['a','b']);n=q.groupby(['f','j']).ngroups
    ew=(q.a>q.a_ew)&(q.b>q.b_ew);ix=(q.a>q.a_ix)&(q.b>q.b_ix);ix3=ix&(q.c>q.c_ix);print(f'■ {k} 구간 {n}개 × 기간 8 · 앞뒤 모두 평균 이김 {ew.mean()*100:.0f}% · 앞뒤 모두 지수 이김 {ix.mean()*100:.0f}% · 2022~도 {ix3.mean()*100:.1f}% · 앞뒤 순위상관',round(float((q.a-q.a_ew).corr(q.b-q.b_ew,method='spearman')),2))
    print('   투자기간별 (평균 대비 초과의 앞뒤 상관 / 지수 이긴 구간%)',' '.join(f"{R}주 {(x.a-x.a_ew).corr(x.b-x.b_ew,method='spearman'):.2f}/{((x.a>x.a_ix)&(x.b>x.b_ix)).mean()*100:.0f}%" for R,x in q.groupby('R')))
    q=q.assign(m=np.minimum(q.a-q.a_ix,q.b-q.b_ix));t=q.sort_values('m',ascending=False).drop_duplicates(['f','j']).head(8);print(t[['f','j','R','hold','turn','all','a','a_ix','b','b_ix','c','c_ix','win']].round(1).to_string(index=False))
