import pandas as pd,numpy as np,os
S=os.environ['S'];pd.set_option('display.width',250);O=['RS','RS낮은','큰','작은','PER','PBR','ROE','신고가']
for m in('KR','US'):
    D=pd.read_pickle(f'{S}/grid/ord_{m}.pkl');D['e']=D.c-D.bc;D['e1']=D.h1c-D.h1bc;D['e2']=D.h2c-D.h2bc
    K=['u','trail','n_'];P={k:D.pivot_table(index=K,columns='rank',values=k) for k in('c','d','e1','e2')};n=len(P['c'])
    rng=np.random.default_rng(0);us=P['c'].index.get_level_values(0);T=[]
    for o in O:
        g=D[D['rank']==o];r=dict(순서=o,평균=g.c.mean(),중앙=g.c.median(),낙폭중앙=g.d.median(),매도30미만=int((g.n<30).sum()),지수초과=int((g.c>g.bc).sum()),낙폭도=int(g.g.sum()),앞뒤=int(g.w12.sum()),비중=g.ex.mean())
        if o!='RS':
            x=(P['c'][o]-P['c']['RS']);b=x.groupby(us).mean();bs=[b.sample(len(b),replace=True,random_state=int(s)).mean() for s in rng.integers(1e9,size=500)]
            r.update(RS대비=x.mean(),하한=np.percentile(bs,2.5),상한=np.percentile(bs,97.5),나아짐=(x>0).mean()*100,낙폭차=(P['d'][o]-P['d']['RS']).mean(),앞=(P['e1'][o]-P['e1']['RS']).mean(),뒤=(P['e2'][o]-P['e2']['RS']).mean())
        T.append(r)
    print(m,'칸/순서',n);print(pd.DataFrame(T).round(2).to_string(index=False))
    x=D.pivot_table(index=['trail','n_'],columns='rank',values='c')[O];print(x.round(1).to_string())
    v=D[~D.u.str.contains('per|pbr|psr|dist_hi|rs')];print('가치·신고가·RS 조건 없는 조합',v.u.nunique(),v.groupby('rank').c.mean()[O].round(1).to_dict())
    D['sel']=D.u.map(D[D['rank']=='RS'].groupby('u').ex.mean());q=pd.qcut(D.sel,3,labels=['적음','중간','많음']);print(D.groupby([q,'rank'],observed=True).c.mean().unstack()[O].round(1).to_string())
