import json,glob,sys,pandas as pd,os
S=os.path.dirname(os.path.abspath(__file__))
for m in('US','KR'):
    R=[json.loads(l) for f in glob.glob(f'{S}/{m}?.jsonl') for l in open(f)]
    if not R:continue
    d=pd.DataFrame(R);print(m,'오류',int(d.err.notna().sum()) if 'err' in d else 0)
    full=d.groupby('uid').rule.nunique();d=d[d.uid.isin(full[full==9].index)]
    b=d[d.rule=='지금 규칙'].set_index('uid').c
    rows=[]
    for r,g in d.groupby('rule',sort=False):
        g=g.set_index('uid');rows.append(dict(규칙=r,조합=len(g),수익중앙=g.c.median(),상위10퍼=g.c.quantile(.9),지수중앙=g.bc.median(),지수넘음=int((g.c>g.bc).sum()),낙폭도=int(((g.c>g.bc)&(g.d>g.bd)).sum()),낙폭중앙=g.d.median(),매도중앙=g.n.median(),지금보다나음=round((g.c>b.reindex(g.index)).mean()*100),차이중앙=(g.c-b.reindex(g.index)).median()))
    print(pd.DataFrame(rows).round(2).to_string(index=False))
    # 저RS/가치 성격별: RS70 매도의 영향
