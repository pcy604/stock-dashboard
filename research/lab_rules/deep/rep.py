import json,re,sys,os
G='/tmp/claude-0/s/669558434916/scratchpad/gr/dp/';ld=lambda f:json.load(open(G+f))
OR=('시총 큰 순','시총 작은 순');CT=('전부','5종목','10종목','20종목','30종목','50종목');WT=('같은 금액','시총','시총×12개월 상승률','시총 제곱근','변동성 낮을수록','앞 순위일수록');RB=('1주','4주','13주','26주','52주')
way=lambda w:[OR[w[0]] if w[1] else '순서 없음',CT[w[1]],WT[w[2]],RB[w[3]]]
NM={'per':'PER','psr':'PSR','dy':'배당수익률','streak':'연속 흑자','short':'공매도 잔고 비율','short_chg':'공매도 잔고 변화','npm':'순이익률','mom12_1':'12개월 상승률(최근 1개월 제외)','sector':'업종','op_yoy':'영업이익 증가율','frg4':'외국인 순매수(4주)','신호':'신호','macd_hist':'MACD','sector':'업종','ma_gap:5':'5주선 대비 괴리','cr':'유동비율','ret4':'4주 상승률','ag':'자산 증가율','ato':'자산회전율','ret:13':'13주 상승률','roa':'ROA','pbr':'PBR','debt':'부채비율','roe':'ROE','opm_chg':'영업이익률 변화','vol:26':'변동성(26주)','turn4':'회전율(4주)','rsi:14':'RSI','ma_gap:20':'20주선 대비 괴리','maxw13':'13주 최대 주간 상승률','gpa':'총자산 대비 매출총이익','gpm':'매출총이익률','er':'실적 발표 반응','insd':'내부자 매매','opsd':'이익률 흔들림'}
def pretty(t):
    x=re.match(r'(.+?)\[(.+)\]$',t)
    if x:return f'{NM[x[1]]} {x[2]}'
    t=t.replace('고점 5','고점 대비 30% 하락 시 매도').replace('쉬는달 8','8월 쉼')
    for a,b in(('→안삼','이면 새로 사지 않음'),('→절반','이면 절반만'),('→현금','이면 전부 현금')):t=t.replace(a,b)
    return t
def parse(f):                                            # a1 출력 → 이름, 조건, 방법, 1번 통과
    o={}
    for l in open(G+f):
        p=[x.strip() for x in l.split(' | ')]
        if len(p)>6:c,w=re.match(r'(.+) \((.+)\)$',p[1]).groups();o[p[0]]=([pretty(x) for x in c.split(' + ')],[int(x) for x in w.split(',')],p[-2]=='1통과')
    return o
J={}
for m in('KR','US'):
    a=parse(f'a1_{m}.txt');d=ld(f'a2_{m}.json');an=parse(f'a1n_{m}.txt');dn=ld(f'a2n1_{m}.json' if os.path.exists(G+f'a2n1_{m}.json') else f'a2n_{m}.json');S={}
    for g,e in(('수익','r'),('낙폭','d'),('종합','t')):
        for i in range(1,6):
            n=f'{g}{i}';s,q=((an[n],dn[n]) if g=='종합' and n in an else (a[n],d[n]));b=q['기본'];P=[s[2],*q['통과']]
            S[f'{e}{i}']=dict(name=' + '.join(s[0]),way=', '.join(way(s[1])),c=b[0],mdd=b[1],c5=b[2],p=', '.join(str(i+1) for i,x in enumerate(P) if not x) or '없음',n=sum(P),since=int(b[14]))
    J[m]=dict(s=S,full=sum(x['n']==6 for x in S.values()))
    L=[l for l in open(G+f'c1_{m}.txt') if '개 중' in l][:6];J[m]['cut']={f'k{i+1}':(lambda x:dict(name=pretty(x[1].strip()),tot=int(x[2]),share=int(x[3]),d=int(x[4]),c=float(x[5])))(re.match(r'(.+?)\s+(\d+)개 중 (\d+)% 낙폭 \+?(-?\d+) 수익 \+?(-?[\d.]+)',l)) for i,l in enumerate(L)}
    b=ld(f'b1_{m}.json');b=[o for o in b if o[8]>=5 and o[9]<100 and '[' in o[0]]
    def lab(t):
        return t
    J[m]['idx']=dict(KR=dict(c=10.5,mdd=-52.9,c5=13.0),US=dict(c=12.9,mdd=-31.7,c5=10.0))[m]
# 후보: i1.py(종목당 10%, 원래 비용)·a2(비용 두 배)·1주 값 제한
EN={(7,1):'고점 대비 10% 하락',(7,2):'고점 대비 15% 하락',(7,3):'고점 대비 20% 하락',(7,4):'고점 대비 25% 하락',(7,5):'고점 대비 30% 하락',(9,1):'4주 뒤',(9,3):'13주 뒤',(9,4):'26주 뒤',(9,5):'52주 뒤'}
def nice(n):return ' 또는 '.join(' + '.join(pretty(y.replace('안삼','안삼').replace('쉼 ','쉬는달 ')) for y in x.split(' + ')) for x in n.split(' 또는 ')).replace('신호 13주 양수','13주 수익률이 양수')
for m in('KR','US'):
    t=ld(f't1_{m}.json');w6=ld(f'w6_{m}.json');H={}
    for g,e in(('수익 가장 나쁜 시작','r'),('낙폭','d'),('종합','t'))+((('종합22년','l'),) if m=='KR' else ()):
        for i,x in enumerate(t[g][:5]):
            w=x['w'];v=x['v'];q=w6[str((x['p'],w))];H[f'{e}{i+1}']=dict(name=nice(x['n']),way=f"{OR[w[0]]}, {(0,5,10,20,30,50)[w[1]]}종목, {EN[(w[2],w[3])]}",keep='–' if v['keep'] is None else f"{v['keep']:.0f}%",**{k:round(v[k],2) for k in('c','cl','ch','dl','c5','ic','id')},yr=str(v['yr']),x2=round(q['cost2'][0],2),beat=round(100*q['beat'],1))
    J[m]=dict(h=H,cut=J[m]['cut'],n=dict(KR=851174,US=790864)[m])
json.dump(J,open('report/data/deep.json','w'),ensure_ascii=False,indent=1)
def T1(m,ko):
    o=[f"{{tab {ko}: 빈자리를 그 주의 신호로 채우는 방식의 상위 전략 | 출처: research/lab_rules/deep/w3~w6.py(연구 브랜치). 2026년 12월 11일까지, 매매 비용 반영. CAGR은 첫 매수일 12가지의 중앙값과 범위, MDD는 그중 가장 깊은 값. 유지는 조건에 맞은 종목이 다음 주에도 맞는 비율(시장 상태만 쓰면 –)}}",'| 순위 기준 | 전략 | 담는 순서, 종목 수, 매도 | 시작 | CAGR (범위) | MDD | 지수 CAGR | 유지 |','|---|---|---|---:|---:|---:|---:|---:|']
    for g,t in (('r','수익'),('d','낙폭'),('t','종합'))+((('l','종합([[2004년]]부터)'),) if m=='KR' else ()):
        for i in range(1,6):k=f'deep.{m}.h.{g}{i}';o.append(f'| {t if i==1 else ""} | {{{{{k}.name}}}} | {{{{{k}.way}}}} | {{{{{k}.yr}}}} | {{{{{k}.c|.1f}}}}% ({{{{{k}.cl|.1f}}}}~{{{{{k}.ch|.1f}}}}) | {{{{{k}.dl|.0f}}}}% | {{{{{k}.ic|.1f}}}}% | {{{{{k}.keep}}}} |')
    return '\n'.join(o)
def T2():
    o=['{tab 수익이 높은 조합에 하나씩 더했을 때 낙폭을 거듭 줄인 항목 | 출처: research/lab_rules/deep/c1.py(연구 브랜치). 담는 방법 12가지의 중앙값. 효과가 있던 비율은 낙폭이 5%포인트 이상 얕아지면서 지수보다 수익률이 높게 남은 조합의 비율}','| 시장 | 더한 항목 | 효과가 있던 비율 | MDD 변화 | CAGR 변화 |','|---|---|---:|---:|---:|']
    for m,ko in(('KR','한국'),('US','미국')):
        for i in range(1,7):k=f'deep.{m}.cut.k{i}';o.append(f'| {ko} | {{{{{k}.name}}}} | {{{{{k}.share}}}}% | {{{{{k}.d|+d}}}}%p | {{{{{k}.c|+.1f}}}}%p |')
    return '\n'.join(o)
sec=f'''## 조합 전략의 재시험과 낙폭 축소

조건을 [[두 개]]까지 조합한 전략을 **빈자리가 생기면 그 주의 조건에 맞는 종목으로 채우고, 종목마다 따로 매도하는 방식**으로 전부 다시 측정함. 한국 {{{{deep.KR.n|,}}}}개, 미국 {{{{deep.US.n|,}}}}개 조합임. 상대강도(RS)는 조건, 순서, 매도 규칙 어디에도 쓰지 않음.

정해진 주기에만 종목을 바꾸던 앞선 상위 전략의 성적은 폐기함. 교체 주가 언제인지에 따라 성적이 크게 달라졌고, 수익률 상위에는 교체 주가 우연히 맞은 전략이 올라와 있었음. 원인은 세 가지임.

- **빠르게 바뀌는 가격 조건**: 재무 조건은 다음 주에도 [[90%]] 넘게 유지되지만, [[5주선]] 대비 괴리는 [[19%]], [[4주]] 상승률은 [[22%]]만 유지됨.
- **교체 주 사이의 신호를 버림**: [[52주]]마다 바꾸면 나머지 [[51주]]의 신호를 쓰지 않음.
- **한 종목에 쏠림**: 시가총액 비율로 담아 한 종목의 비중이 [[90%]]를 넘기도 함.

모든 조합을 [[8가지]] 방법으로 먼저 측정하고, 상위 조합만 담는 방법 [[90가지]]와 첫 매수일 [[12가지]]로 다시 측정함. 수익은 첫 매수일이 가장 불리할 때의 CAGR, 낙폭은 지수보다 수익률이 높은 전략 가운데 MDD가 얕은 순, 종합은 CAGR을 MDD로 나눈 값으로 순위를 매김. 종합에는 전체 기간과 최근 [[5년]], [[3년]]의 수익률이 모두 지수보다 높은 전략만 넣음.

{T1('KR','한국')}

{T1('US','미국')}

- 한국의 낙폭과 종합 상위는 모두 미국 실업률 신호와 공매도 조건을 함께 쓴 전략임. 공매도 자료가 [[2016년]]부터라 측정 기간이 짧음.
- 미국의 낙폭 상위는 모두 미국 통화량 신호를 씀. 신호 하나에 성적이 달려 있음.
- '새로 사지 않음'은 보유 종목을 그대로 두고 빈자리만 채우지 않는 것임. '절반만'은 새로 사는 종목의 금액을 절반으로 줄이는 것임.
- 결과를 본 뒤에 고른 순위임. 미국은 상장폐지 종목이 빠져 실제보다 높게 나왔을 수 있음.

### 낙폭을 줄이는 항목

정해진 주기로 교체하는 방식에서 측정한 결과이며, 위의 방식으로는 아직 다시 측정하지 않음. 두 시장 모두 **전부 현금으로 바꾸는 것보다 절반만 줄이는 쪽**이 수익률을 지키면서 낙폭을 줄임.

{T2()}

'''
p='report/sections/05_results.md';s=open(p).read()
if '## 조합 전략의 ' in s:s=re.sub(r'## 조합 전략의 .*?(?=\n## )',lambda _:sec.rstrip()+'\n',s,flags=re.S)
else:
    i=s.index('\n## ',s.index('## 유의미한 팩터와 구간')+5)+1;s=s[:i]+sec+s[i:]
open(p,'w').write(s)
