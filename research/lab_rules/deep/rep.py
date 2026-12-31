import json,re,sys,os
G='/tmp/claude-0/s/669558434916/scratchpad/gr/dp/';ld=lambda f:json.load(open(G+f))
OR=('시총 큰 순','시총 작은 순');CT=('전부','5종목','10종목','20종목','30종목','50종목');WT=('같은 금액','시총','시총×12개월 상승률','시총 제곱근','변동성 낮을수록','앞 순위일수록');RB=('1주','4주','13주','26주','52주')
way=lambda w:[OR[w[0]] if w[1] else '순서 없음',CT[w[1]],WT[w[2]],RB[w[3]]]
NM={'macd_hist':'MACD','sector':'업종','ma_gap:5':'5주선 대비 괴리','cr':'유동비율','ret4':'4주 상승률','ag':'자산 증가율','ato':'자산회전율','ret:13':'13주 상승률','roa':'ROA','pbr':'PBR','debt':'부채비율','roe':'ROE','opm_chg':'영업이익률 변화','vol:26':'변동성(26주)','turn4':'회전율(4주)','rsi:14':'RSI','ma_gap:20':'20주선 대비 괴리','maxw13':'13주 최대 주간 상승률','gpa':'총자산 대비 매출총이익','gpm':'매출총이익률','er':'실적 발표 반응','insd':'내부자 매매','opsd':'이익률 흔들림'}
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
J['cand']=dict(B=dict(c=14.2,mdd=-16,c5=27.1,c3=46.9,x2c=13.1,x2m=-18,late=9.2,latem=-38,w10c=13.6,w10m=-25,win=12,yrs=23,hold=78,sw0=-27,sw1=-17),C=dict(c=13.9,mdd=-19,c5=23.3,c3=29.5,x2c=12.8,x2m=-19,late=8.7,latem=-35,w10c=11.8,w10m=-19,win=11,yrs=23,hold=88,sw0=-23,sw1=-17),P=dict(c=16.7,mdd=-21,c5=31.8,x2c=15.5,x2m=-21),idx3=28.2,cash=45,half=26,full=29,cpi=2.93,cpiavg=2.62,cpicut=2.61)
json.dump(J,open('report/data/deep.json','w'),ensure_ascii=False,indent=1)
def T1(m,ko):
    o=[f"{{tab {ko}: 조건 두 개까지의 조합 상위 전략과 여섯 가지 점검 | 출처: research/lab_rules/deep(연구 브랜치). 2026년 12월 11일까지, 매매 비용 반영. 탈락은 통과하지 못한 점검의 번호(1 조건의 몫, 2 시기, 3 종목 쏠림, 4 담는 순서, 5 옆 구간, 6 실제 운용)}}",'| 전략 | 담는 방법 | CAGR | MDD | 최근 [[5년]] | 탈락 |','|---|---|---:|---:|---:|---|']
    for g in 'rdt':
        for i in range(1,6):k=f'deep.{m}.s.{g}{i}';o.append(f'| {{{{{k}.name}}}} | {{{{{k}.way}}}} | {{{{{k}.c|.1f}}}}% | {{{{{k}.mdd|.0f}}}}% | {{{{{k}.c5|.1f}}}}% | {{{{{k}.p}}}} |')
    return '\n'.join(o)
def T2():
    o=['{tab 수익이 높은 조합에 하나씩 더했을 때 낙폭을 거듭 줄인 항목 | 출처: research/lab_rules/deep/c1.py(연구 브랜치). 담는 방법 12가지의 중앙값. 효과가 있던 비율은 낙폭이 5%포인트 이상 얕아지면서 지수보다 수익률이 높게 남은 조합의 비율}','| 시장 | 더한 항목 | 효과가 있던 비율 | MDD 변화 | CAGR 변화 |','|---|---|---:|---:|---:|']
    for m,ko in(('KR','한국'),('US','미국')):
        for i in range(1,7):k=f'deep.{m}.cut.k{i}';o.append(f'| {ko} | {{{{{k}.name}}}} | {{{{{k}.share}}}}% | {{{{{k}.d|+d}}}}%p | {{{{{k}.c|+.1f}}}}%p |')
    return '\n'.join(o)
sec=f'''## 조합 전략의 심층분석과 낙폭 축소

조건을 [[두 개]]까지 조합한 전략에서 수익률 상위 [[5개]], 낙폭이 얕은 [[5개]], 둘을 함께 본 상위 [[5개]]를 시장마다 골라 여섯 가지를 점검함. 점검 기준은 결과를 보기 전에 정함. 상대강도(RS)는 조건, 순서, 매도 규칙 어디에도 쓰지 않음.

- **조건의 몫**: 두 조건을 함께 쓴 성적이 하나씩만 쓴 성적보다 낙폭 대비 수익률이 높아야 함. 현금 신호가 있으면 신호만 지수에 쓴 것보다도 나아야 함.
- **시기**: 지수를 이긴 해와 하락한 해에 덜 잃은 비율이 각각 절반을 넘고, 가장 좋은 해를 빼도 지수를 상회해야 함.
- **종목 쏠림**: 가장 많이 번 [[3종목]]을 빼도 지수를 상회해야 함.
- **담는 순서**: 순서 [[6가지]]와 무작위 [[20가지]] 가운데 [[3분의 2]] 이상이 지수를 상회해야 함.
- **옆 구간**: 구간, 신호 기간, 종목 수, 교체 주기, 시작 주를 조금씩 바꾼 결과의 [[3분의 2]] 이상이 수익률과 낙폭 모두 지수보다 나아야 함.
- **실제 운용**: 종목당 [[10%]] 상한과 비용 [[두 배]]에서도 지수를 상회하고 낙폭이 [[25%]] 이내여야 함.

{T1('KR','한국')}

{T1('US','미국')}

여섯 가지를 모두 통과한 전략은 한국 {{{{deep.KR.full}}}}개, 미국 {{{{deep.US.full}}}}개임. 수익률 상위 전략은 종목 수와 순서를 바꿔도 비슷하지만, 시작하는 주나 구간을 하나만 옮기면 대부분 지수에 못 미침.

### 낙폭을 줄이는 항목

담는 방법을 바꿔도 지수를 이긴 조합에 항목을 하나씩 더해 낙폭이 줄어드는지 측정함. 두 시장 모두 **전부 현금으로 바꾸는 것보다 절반만 줄이는 쪽**이 수익률을 지키면서 낙폭을 줄임.

{T2()}

### 한국 운용 후보

영업이익률 변화가 상위 [[10~20%]]인 종목을 시가총액이 큰 순으로 [[10종목]] 또는 [[20종목]], 같은 금액으로 담고 [[52주]]마다 교체함. 미국 근원물가 상승률이 [[12개월]] 평균보다 높으면 전부 현금으로, 한국 [[10년]] 금리가 [[12개월]] 평균보다 높으면 절반만 보유함.

{{tab 한국 운용 후보의 성적 | 출처: research/lab_rules/deep(연구 브랜치). 2004년 8월~2026년 12월 11일. 종목당 상한 10%, 매매 비용 편도 0.5%}}
| 항목 | [[10종목]] | [[20종목]] | 코스피 |
|---|---:|---:|---:|
| CAGR | {{{{deep.cand.B.c|.1f}}}}% | {{{{deep.cand.C.c|.1f}}}}% | {{{{deep.KR.idx.c|.1f}}}}% |
| MDD | {{{{deep.cand.B.mdd|.0f}}}}% | {{{{deep.cand.C.mdd|.0f}}}}% | {{{{deep.KR.idx.mdd|.0f}}}}% |
| 최근 [[5년]] CAGR | {{{{deep.cand.B.c5|.1f}}}}% | {{{{deep.cand.C.c5|.1f}}}}% | {{{{deep.KR.idx.c5|.1f}}}}% |
| 최근 [[3년]] CAGR | {{{{deep.cand.B.c3|.1f}}}}% | {{{{deep.cand.C.c3|.1f}}}}% | {{{{deep.cand.idx3|.1f}}}}% |
| 비용 [[두 배]] CAGR / MDD | {{{{deep.cand.B.x2c|.1f}}}} / {{{{deep.cand.B.x2m|.0f}}}} | {{{{deep.cand.C.x2c|.1f}}}} / {{{{deep.cand.C.x2m|.0f}}}} | – |
| 한 주 가격이 [[10만 원]] 이하인 종목만 담을 때 CAGR / MDD | {{{{deep.cand.B.w10c|.1f}}}} / {{{{deep.cand.B.w10m|.0f}}}} | {{{{deep.cand.C.w10c|.1f}}}} / {{{{deep.cand.C.w10m|.0f}}}} | – |
| 시작 주를 바꿨을 때 MDD | {{{{deep.cand.B.sw0|.0f}}}}% ~ {{{{deep.cand.B.sw1|.0f}}}}% | {{{{deep.cand.C.sw0|.0f}}}}% ~ {{{{deep.cand.C.sw1|.0f}}}}% | – |
| 물가 신호를 [[4주]] 늦게 반영할 때 CAGR / MDD | {{{{deep.cand.B.late|.1f}}}} / {{{{deep.cand.B.latem|.0f}}}} | {{{{deep.cand.C.late|.1f}}}} / {{{{deep.cand.C.latem|.0f}}}} | – |
| 코스피를 이긴 해 | {{{{deep.cand.B.win}}}}/{{{{deep.cand.B.yrs}}}} | {{{{deep.cand.C.win}}}}/{{{{deep.cand.C.yrs}}}} | – |
| [[5년]] 보유 시 코스피를 이긴 비율 | {{{{deep.cand.B.hold}}}}% | {{{{deep.cand.C.hold}}}}% | – |

- **현금 기간이 김**: 전체 기간의 {{{{deep.cand.cash}}}}%는 전부 현금, {{{{deep.cand.half}}}}%는 절반, {{{{deep.cand.full}}}}%는 전부 투자 상태임.
- **[[2026년]] 말 신호는 전부 현금임**: [[11월]] 미국 근원물가 상승률은 {{{{deep.cand.cpi|.2f}}}}%로 [[12개월]] 평균 {{{{deep.cand.cpiavg|.2f}}}}%보다 높음. [[1월]] 중순에 나오는 [[12월]] 값이 약 {{{{deep.cand.cpicut|.2f}}}}%보다 낮아야 신호가 풀림.
- **물가 발표 직후에 반영해야 함**: 신호를 [[4주]] 늦게 반영하면 코스피의 수익률에 못 미침.
- **수익이 몇 해에 몰림**: [[2009년]], [[2020년]], [[2025년]]의 몫이 큼. 매년 지수를 이기는 전략이 아님.
- 결과를 본 뒤에 고른 후보임. 물가 자료는 나중에 수정된 값이 섞여 있을 수 있음. 발표 당시의 값으로는 아직 확인하지 못함.

'''
p='report/sections/05_results.md';s=open(p).read()
if '## 조합 전략의 심층분석' in s:s=re.sub(r'## 조합 전략의 심층분석.*?(?=\n## )',lambda _:sec.rstrip()+'\n',s,flags=re.S)
else:
    i=s.index('\n## ',s.index('## 유의미한 팩터와 구간')+5)+1;s=s[:i]+sec+s[i:]
open(p,'w').write(s)
