# 계산기 검증: ① 따로 짠 느린 계산기와 대조 ② 기존 장부(기본 규칙)와 비교. python rules_check.py KR 0 P폴더 X폴더 장부폴더
import sys;m,ui,p_,x_d,led=sys.argv[1:6];sys.argv=['',m,ui,'multi','5','0',p_,x_d]
import rules as Q,glob
from rules import *
Q.A,Q.C=Q.orders();g=np.random.default_rng(9)
def slow(c,rl):
    f,lo,hi=c;R,n,bf=RW[rl[0]],NN[rl[1]],BF[rl[3]];st,x=ST[rl[4]];rx=RX[rl[5]];p0,pa,ps,pn=PY[rl[6]];mk,ho=MA[rl[7]],MO[rl[8]];fill,eq,cap=rl[9],rl[10],CAP[rl[11]];cc=COST
    key,rev=((10,1),(22,0),(22,1),(f[rl[13]%len(f)],1),(f[rl[13]%len(f)],0),(23,0))[rl[2]];al=[];T=min(R,4)
    def cand(q):
        a=Q.A[key,q].tolist();v=Q.C[key,q];a=(a[:v][::-1] if rev else a[:v])+a[v:];ok=np.ones(O.shape[1],bool)
        for i,l,h in zip(f,lo,hi):ok&=(B[i,q]>=l)&(B[i,q]<=h)
        return [j for j in a if ok[j]],ok
    for s in range(T):
        cash=1.;H=[None]*n;E=[1.];cs=[];kk=1/n
        for q in range(W):
            u=t0+1+q;P=lambda j:O[u,j] if O[u,j]>0 else (LC[u,j] if np.isfinite(LC[u,j]) else 0);val=lambda h:h['s']*P(h['j']);tot=cash+sum(val(h) for h in H if h);rv=q==0 or q%R==s*(R//T);can=mk[u-1] and ho[u]
            def out(i,px=None):
                nonlocal cash;h=H[i];cash+=h['s']*(P(h['j']) if px is None else px)*(1-cc);H[i]=None
            for i in range(n):
                if H[i]:
                    j=H[i]['j']
                    if u>last[j] or (O[u,j]>0 and (not ho[u] or (rx and RS[u-1,j]<rx))):out(i)
            if rv:
                cs,ok=cand(q)
                if rl[12]:kk=1/min(n,max(len(cs),3))
                for i in range(n):
                    if bf and H[i] and O[u,H[i]['j']]>0:
                        j=H[i]['j']
                        if not (ok[j] if bf==99 else j in cs[:min(n*bf,150)]):out(i)
                if eq and pn==1:
                    for h in H:
                        if h and O[u,h['j']]>0 and val(h)>tot*kk:y=val(h)-tot*kk;cash+=y*(1-cc);h['s']-=y/P(h['j'])
                    for h in H:
                        if can and h and O[u,h['j']]>0 and val(h)<tot*kk:y=min(tot*kk-val(h),cash/(1+cc));cash-=y*(1+cc);h['s']+=y/P(h['j'])
                if cap<1:
                    for h in H:
                        if h and O[u,h['j']]>0 and val(h)>cap*tot:y=val(h)-cap*tot;cash+=y*(1-cc);h['s']-=y/P(h['j'])
            if pn>1 and can:
                for h in H:
                    if h and h['k']<pn and O[u,h['j']]>0 and LC[u-1,h['j']]>=h['e']*(1+ps*h['k']):
                        y=min(pa*tot*kk,cash/(1+cc))
                        if y>1e-6*tot:cash-=y*(1+cc);h['s']+=y/O[u,h['j']];h['k']+=1;h['l']=O[u,h['j']]
            if can and (rv or fill):
                hv={h['j'] for h in H if h};w=[j for j in cs[:n] if O[u,j]>0 and not(rx and RS[u-1,j]<rx) and j not in hv]
                for i in range(n):
                    if H[i] is None and w:
                        j=w.pop(0);y=min(p0*tot*min(kk,cap),cash/(1+cc))
                        if y>1e-6*tot:cash-=y*(1+cc);H[i]=dict(j=j,s=y/O[u,j],k=1,e=O[u,j],l=O[u,j],p=O[u,j])
            for i in range(n):
                h=H[i]
                if h:
                    if st:
                        v=(h['l'] if st==1 else h['p'])*(1-x)
                        if L[u,h['j']]>0 and L[u,h['j']]<=v:out(i,min(v,P(h['j'])));continue
                    h['p']=max(h['p'],LC[u,h['j']])
            E.append(cash+sum(h['s']*LC[u,h['j']] for h in H if h))
        al.append(np.diff(E)/np.array(E[:-1]))
    return np.mean(al,0)
e=entries(g);w=0
for k in range(14):
    c=next(e);rl=rule(g) if k else DEF+(0,);r=go(c,rl);v=slow(c,rl);w=max(w,abs(v-r).max());print(rl,'최대차 %.1e'%abs(v-r).max(),'누적 %.3f / %.3f'%(np.prod(1+v),np.prod(1+r)),flush=True)
if not glob.glob(f"{x_d}/R_{m}_{ui}_cell_*.parquet"):sys.exit(print("최대",w))
d=pd.concat([pd.read_parquet(p) for p in glob.glob(f'{x_d}/R_{m}_{ui}_cell_*.parquet')]);d=d[d.h==0].copy();F=I['F']
l=pd.concat([pd.read_parquet(p,columns=['uid','CAGR','MDD','매도']) for p in glob.glob(f'{led}/{m}.parquet')]);l['k']=l.uid.str.split('|').str[3];l=l[l.uid.str.contains(r'\|(?:1b|2a|2b)\|')].drop_duplicates('k').set_index('k')
def key(s):
    import ast;t=ast.literal_eval(s.replace(')(','),('));return '+'.join(sorted(f'{F[i]}:{j}' for i,j in zip(t[0],t[1])))
d['k']=d.cond.map(key);l.index=['+'.join(sorted(k.split('+'))) for k in l.index];l=l[~l.index.duplicated()];j=d.set_index('k').join(l,rsuffix='_L',how='inner');j=j[j['매도']>=30];print(m,ui,'장부와 짝지은 조건',len(j),'순위 상관 %.2f'%j.CAGR.corr(j.CAGR_L,method='spearman'),'중간 새 %.1f 장부 %.1f'%(j.CAGR.median(),j.CAGR_L.median()))
