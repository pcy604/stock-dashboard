import json,sys,html
S=sys.argv[1];G=json.load(open(S+'/data.json'));K,U=G['KR'],G['US'];MK={'KR':'한국','US':'미국'}
SIX=len(sys.argv)>2
c=lambda n:f'{n:,}'
pct=lambda a,b,d=1:f'{a/b*100:.{d}f}%'
sg=lambda v:f'{v:+.1f}'.replace('-','−')
mn=lambda v,d=1:(lambda s:s[1:] if s.strip('-0.')=='' and s[0]=='-' else s.replace('-','−'))(f'{v:.{d}f}')
tot=K['cells']+U['cells'];val=K['valid']+U['valid'];win=K['win']+U['win'];surv=K['surv_uni']+U['surv_uni']
def nm(x):
    f,b=x;f=f.replace('이평 정배열(단기÷장기)(10-40주)','10주선÷40주선').replace('RS 방향(13주 변화)','RS 13주 변화').replace('RS 상대강도','RS').replace('MACD 오실레이터','MACD').replace('거래량 배수(4주)','거래량 배수')
    return f,b
cond=lambda r:' · '.join(f'<span>{nm(x)[0]} <b>{nm(x)[1]}</b></span>' for x in r['cond'])
T=lambda x,y,s,a='start',k='',f=11:f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{a}" font-size="{f}" class="{k}">{s}</text>'
# ── 산점도
def scatter(m,w,h,x0,x1,y0,y1,top=None,cloud=True,xt=20,yt=10):
    g=G[m];L,R,Tp,B=34,8,10,30;X=lambda v:L+(v-x0)/(x1-x0)*(w-L-R);Y=lambda v:Tp+(y1-v)/(y1-y0)*(h-Tp-B);o=[]
    if cloud:
        lv={}
        for i,row in enumerate(g['all']):
            for j,n in enumerate(row):
                xx,yy=-100+i,-40+j
                if n and x0<=xx<x1 and y0<=yy<y1: lv.setdefault(0 if n<10 else 1 if n<100 else 2 if n<1000 else 3,[]).append(f'M{X(xx):.1f} {Y(yy+1):.1f}h{X(1)-X(0):.1f}v{Y(0)-Y(1):.1f}h-{X(1)-X(0):.1f}z')
        o+=[f'<path d="{"".join(p)}" class="d{k}"/>' for k,p in sorted(lv.items())]
    for v in range(int(y0),int(y1)+1,yt):o.append(f'<path d="M{L} {Y(v):.1f}H{w-R}" class="{"zero" if v==0 else "grid"}"/>'+T(L-5,Y(v)+4,mn(v,0),'end','ax'))
    for v in range(int(x0),int(x1)+1,xt):o.append(T(X(v),h-B+15,mn(v,0),'middle' if v<x1 else 'end','ax'))
    o.append(T(w-R,h-2,'최대 낙폭 (%)','end','ax')+T(L+4,Tp+9,'연 수익률 (%)','start','ax'))
    pt=[(a,b) for a,b in g['pts'] if x0<=a<=x1 and y0<=b<=y1]
    o.append(f'<path d="{"".join(f"M{X(a):.1f} {Y(b):.1f}h0" for a,b in pt)}" class="win{"" if cloud else " big"}"/>')
    by,bx=g['bm'] if cloud else (g['top'][0]['bC'],g['top'][0]['bM']);o.append(f'<path d="M{X(bx)-6:.1f} {Y(by):.1f}h12M{X(bx):.1f} {Y(by)-6:.1f}v12" class="ix"/>'+T(X(bx),Y(by)+20,f'지수 {mn(by)}% / {mn(bx)}%','middle','ixt',12))
    if top:
        P=[(X(r['MDD']),Y(r['CAGR'])) for r in top];Q=[[x,y-20] for x,y in P]
        for _ in range(600):
            for i in range(len(Q)):
                fx=fy=0
                for q,rad in [(Q[j],21) for j in range(len(Q)) if j!=i]+[(p,17) for p in P]:
                    dx,dy=Q[i][0]-q[0],Q[i][1]-q[1];e=(dx*dx+dy*dy)**.5 or .1
                    if e<rad:fx+=dx/e*(rad-e)*.5+.01*(i-4.5);fy+=dy/e*(rad-e)*.5
                fx+=(P[i][0]-Q[i][0])*.015;fy+=(P[i][1]-Q[i][1])*.015
                Q[i][0]=min(max(Q[i][0]+fx,L+10),w-R-10);Q[i][1]=min(max(Q[i][1]+fy,Tp+10),h-B-10)
        for (x,y),(a,b) in zip(P,Q):o.append(f'<path d="M{x:.1f} {y:.1f}L{a:.1f} {b:.1f}" class="lead"/>')
        for i,((x,y),(a,b)) in enumerate(zip(P,Q)):o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="tp"/><circle cx="{a:.1f}" cy="{b:.1f}" r="9" class="tb"/>'+T(a,b+4,i+1,'middle','tn'))
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{MK[m]} 전략의 연 수익률과 최대 낙폭 산점도">{"".join(o)}</svg>'
# ── 격자 지도
FO=[('가치',['per','psr','pbr']),('성장',['rev_yoy','rev_qoq','op_yoy','ni_yoy','oi_g']),('수익성·재무',['opm','roe','debt']),('추세·모멘텀',['rs','rs_chg:13','ret:13','dist_hi:52','ma_gap:5','ma_gap:20','ma_x:10-40','rsi:14','macd_hist']),('위험·거래량',['vol:26','vol_x:4'])]
FN={'per':'PER','psr':'PSR','pbr':'PBR','rev_yoy':'매출 YoY','rev_qoq':'매출 QoQ','op_yoy':'영업이익 YoY','ni_yoy':'순이익 YoY','oi_g':'이익 개선폭','opm':'영업이익률','roe':'ROE','debt':'부채비율','rs':'RS 상대강도','rs_chg:13':'RS 13주 변화','ret:13':'13주 수익률','dist_hi:52':'52주 고점 대비','ma_gap:5':'5주선 대비 괴리','ma_gap:20':'20주선 대비 괴리','ma_x:10-40':'10주선÷40주선','rsi:14':'RSI(14주)','macd_hist':'MACD','vol:26':'변동성(26주)','vol_x:4':'거래량 배수(4주)'}
CUT={'per':'적자 | 0~100을 5 단위 | 100 이상','psr':'0~2를 0.5, 2~20을 2 단위 | 20 이상','pbr':'자본잠식 | 0~10을 0.5 단위 | 10 이상','opm':'적자 | 0~100%를 5 단위','roe':'적자 | 0~100%를 10 단위 | 100 이상','rs':'0~100을 10 단위','rsi:14':'0~100을 10 단위'}
NB={'per':22,'psr':14,'pbr':22,'opm':21,'roe':12}
def cls(v,n):
    if n<30:return 'na'
    return 'p2' if v>3 else 'p1' if v>0 else 'n1' if v>-5 else 'n2' if v>-10 else 'n3'
def grid():
    o=[]
    for t,fs in FO:
        o.append(f'<tr class="gh"><th colspan="4">{t}</th></tr>')
        for f in fs:
            n=NB.get(f,10);row=[]
            for g in(K,U):
                row.append('<td><div class="cells">'+''.join((lambda q:f'<i class="{cls(*q)}" title="{FN[f]} {i+1}번째 구간: 지수 대비 연 {sg(q[0])}%p · 매도 {q[1]}건"></i>')(g['one'].get(f'{f}:{i}',(0,0))) for i in range(n))+'</div></td>')
            o.append(f'<tr><th class="name">{FN[f]}</th><td class="cut">{CUT.get(f,"그 주 종목 순위로 10등분")}</td>{"".join(row)}</tr>')
    return '\n'.join(o)
assert sum(NB.get(f,10) for _,fs in FO for f in fs)==261
# ── TOP 10
def top(m):
    g=G[m];o=[]
    for i,r in enumerate(g['top'],1):
        o.append(f'<tr><td class="rk"><b>{i}</b></td><td class="cond">{cond(r)}</td><td class="n hi">{mn(r["CAGR"])}</td><td class="n">{sg(r["CAGR"]-r["bC"])}</td><td class="n">{mn(r["MDD"])}</td><td class="n">{r["Sharpe"]:.2f}</td><td class="n">{r["win"]:.0f}</td><td class="n">{c(r["sells"])}</td><td class="n">{r["y0"]}</td><td class="n">{r["p"]}/{r["t"]}</td><td class="n">{f'{r["nbw"]}/{len(r["nb"])}' if r["nb"] else "–"}</td></tr>')
    return ''.join(o)
def upto(y,ys,last=2024):
    p=1;n=0
    for v,k in zip(y,ys):
        if v is not None and k<=last:p*=1+v/100;n+=1
    return (p**(1/n)-1)*100,n
def ex(m):
    g=G[m];o=[]
    for r in g['top']:
        a,n=upto(r['y'],g['years']);b,_=upto([v if k>=r['y0'] else None for v,k in zip(g['bench_y'],g['years'])],g['years']);o.append((a,b))
    return o
def years(m):
    g=G[m];a=min(r['y0'] for r in g['top']);i0=g['years'].index(a);ys=g['years'][i0:]
    def cell(v):
        if v is None:return '<td class="n na">–</td>'
        k='y3' if v>=30 else 'y2' if v>=10 else 'y1' if v>=0 else 'm1' if v>-10 else 'm2'
        return f'<td class="n {k}">{mn(v,0)}</td>'
    h='<tr><th class="name"></th>'+''.join(f'<th class="n">{y}</th>' for y in ys)+'<th class="n ex">2024년까지<br>연 수익률</th></tr>'
    return f'<thead>{h}</thead><tbody>'+''.join(f'<tr><th class="name">{i}위</th>{"".join(cell(v) for v in r["y"][i0:])}<td class="n ex hi">{mn(ex(m)[i-1][0])}</td></tr>' for i,r in enumerate(g['top'],1))+f'<tr class="ixr"><th class="name">지수</th>{"".join(cell(v) for v in g["bench_y"][i0:])}<td class="n ex">{mn(ex(m)[0][1])}</td></tr></tbody>'
# ── 시점 검사 막대
def bars(m,w=345,h=225):
    q=G[m]['split'];L,Tp,B=30,14,34;mx=50;bw=(w-L)/len(q);o=[];Y=lambda v:Tp+(mx-v)/mx*(h-Tp-B)
    for v in(0,25,50):o.append(f'<path d="M{L} {Y(v)}H{w}" class="{"zero" if v==0 else "grid"}"/>'+T(L-5,Y(v)+4,v,'end','ax'))
    for i,r in enumerate(q):
        x=L+bw*i+bw*.5
        for j,(k,cl) in enumerate((('top_win','b1'),('all_win','b0'))):
            o.append(f'<rect x="{x+(-17 if j==0 else 1)}" y="{Y(r[k]):.1f}" width="16" height="{Y(0)-Y(r[k]):.1f}" class="{cl}"/>'+T(x+(-9 if j==0 else 9),Y(r[k])-4,f'{r[k]:.0f}','middle','ax',10))
        o.append(T(x,h-B+15,f"{r['mid']}년",'middle','ax',10.5))
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{MK[m]} 시점 검사 결과">{"".join(o)}{T(w,h-3,"이 해까지의 성적으로 고름","end","ax",10.5)}</svg>'
def nbr(m,w=345):
    g=G[m];rh=24;h=rh*10+34;L=34;x0,x1=-5,25;X=lambda v:L+(v-x0)/(x1-x0)*(w-L-8);o=[]
    for v in range(-5,26,5):o.append(f'<path d="M{X(v):.1f} 4V{h-30}" class="{"zero" if v==0 else "grid"}"/>'+T(X(v),h-16,mn(v,0),'middle','ax',10.5))
    b=g['top'][0]['bC'];o.append(f'<path d="M{X(b):.1f} 0V{h-30}" class="bmk"/>')
    for i,r in enumerate(g['top']):
        y=16+i*rh;o.append(T(L-8,y+4,f'{i+1}위','end','ax'))
        if r['nb']:o.append(f'<path d="M{X(min(r["nb"]+[r["CAGR"]])):.1f} {y}H{X(r["CAGR"]):.1f}" class="rng"/>')
        else:o.append(T(X(0)+6,y+4,'측정된 옆 구간 없음','start','ax',10))
        o+=[f'<circle cx="{X(v):.1f}" cy="{y}" r="4" class="nb"/>' for v in r['nb']]+[f'<circle cx="{X(r["CAGR"]):.1f}" cy="{y}" r="5" class="tp"/>']
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{MK[m]} TOP 10의 옆 구간 성적">{"".join(o)}{T(w-8,h-2,"연 수익률 (%)","end","ax",10.5)}</svg>'
def by():
    o=[]
    for m in('KR','US'):
        for i,r in enumerate(G[m]['by']):
            p=r['b']/r['valid']*100
            o.append(f'<tr{" class=sep" if i==0 else ""}><td>{MK[m] if i==0 else ""}</td><td class="n">{r["n"]}개</td><td class="n">{c(r["tested"])}</td><td class="n">{c(r["valid"])}</td><td class="n">{mn(r["med"])}</td><td class="n">{c(r["c"])}</td><td class="n hi">{c(r["b"])}</td><td class="barc"><i style="width:{p/4*100:.1f}%"></i><span>{p:.1f}%</span></td></tr>')
    return ''.join(o)
def sv():
    L=[(m,r) for m in('KR','US') for r in G[m]['surv'] if (m=='US' or r['y0']<2008) and r['MDD']>r['bM']]
    L=[x for x in L if x[0]=='KR'][:6]+[x for x in L if x[0]=='US'][:6]
    return ''.join(f'<tr><td>{MK[m]}</td><td class="cond">{cond(r)}</td><td class="n hi">{mn(r["CAGR"])}</td><td class="n">{mn(r["bC"])}</td><td class="n">{mn(r["MDD"])}</td><td class="n">{mn(r["bM"])}</td><td class="n">{c(r["sells"])}</td><td class="n">{r["y0"]}</td></tr>' for m,r in L)
allnb=lambda g,k:(sum(r['nbw'] for r in g[k]),sum(len(r['nb']) for r in g[k]))
ta,tb=[sum(x) for x in zip(allnb(K,'top'),allnb(U,'top'))]
lossK=sum(any(x[0]=='ROE' and '미만' in x[1] for x in r['cond']) for r in K['top']);hv=sum(any('변동성' in x[0] and x[1]=='60~70%' for x in r['cond']) for r in K['top'])
lossU=sum(any('적자' in x[1] or (x[0]=='ROE' and '미만' in x[1]) for x in r['cond']) for r in U['top'])
six_txt=f'한국은 팩터 {K["by"][-1]["n"]}개까지, 미국은 {U["by"][-1]["n"]}개까지의 결과다.'+('' if K['by'][-1]['n']==6 else ' 한국 팩터 6개 조합 270,096개는 측정 중이다.')
mw=lambda g:(min(r['top_win'] for r in g['split']),max(r['top_win'] for r in g['split']))
RJ=json.load(open(S+'/rules.json'));RK,RU=RJ['KR'],RJ['US'];PB={m:json.load(open(f'{S}/pbo_{m}.json')) for m in('KR','US')};BA=json.load(open(S+'/bmadd.json'))
EN=[('out=없음','상대강도 70 매도 빼기'),('out=조건','조건 벗어나면 매도'),('reb=4','4주마다 새로 매수'),('n_=20','10 → 20종목'),('buy=한번','한 번에 매수'),('idx=0','지수 5주선 규칙 빼기'),('trail=30','손절 −20 → −30%'),('trail=15','손절 −20 → −15%')]
def eff(q,w=345):
    rh=40;h=rh*len(EN)+30;x0,x1=-3,8;X=lambda v:8+(v-x0)/(x1-x0)*(w-24);o=[]
    for v in range(-2,9,2):o.append(f'<path d="M{X(v):.1f} 2V{h-28}" class="{"zero" if v==0 else "grid"}"/>'+T(X(v),h-14,mn(v,0),'middle','ax',10.5))
    for i,(k,n) in enumerate(EN):
        a,l,u=q['eff'][k][:3];d=q['eff'][k][3];y=30+i*rh;o.append(T(8,y-11,n,'start','',11.5)+T(w-8,y-11,f'연 {sg(a)}%p · 낙폭 {"" if d>0 else ""}{abs(d):.1f}%p '+('감소' if d>0 else '증가'),'end','ax',10.5)+f'<path d="M{X(l):.1f} {y}H{X(u):.1f}" stroke="#c9ced6" stroke-width="5" stroke-linecap="round"/><circle cx="{X(a):.1f}" cy="{y}" r="5" class="tp"/>')
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="운용 규칙을 하나씩 바꿨을 때 연 수익률 변화">{"".join(o)}{T(w-8,h-1,"연 수익률 변화 (%p)","end","ax",10.5)}</svg>'
V=dict(locals());exK,exU=ex('KR'),ex('US');wK,wU=(sum(a>b for a,b in x) for x in(exK,exU));md=lambda x:sorted(a for a,_ in x)[4]/2+sorted(a for a,_ in x)[5]/2;lt=(min(r['top_win'] for r in K['split_late']),max(r['top_win'] for r in K['split_late']))
t=open(S+'/tpl.html',encoding='utf-8').read()
import re
out=re.sub(r'\{\{(.+?)\}\}',lambda q:eval('f"""{('+q.group(1)+')}"""',globals()) if not re.search(r':\.\df$',q.group(1)) else eval('f"""{'+q.group(1)+'}"""',globals()),t)
open(S+'/index.html','w',encoding='utf-8').write(out);print(len(out)//1024,'KB','이웃',ta,tb,exK,exU,wK,wU,'적자',lossK,hv,lossU,mw(K),mw(U),surv)
