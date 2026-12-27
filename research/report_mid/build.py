import json,re
d=json.load(open('d.json'));css=re.search(r'<style>.*?</style>',open('../rep/tpl.html',encoding='utf-8').read(),re.S).group(0)
css=css.replace('</style>','.dl{stroke:#c9ced6;stroke-width:3;stroke-linecap:round}.df{fill:#fff;stroke:#5a616b;stroke-width:1.6}.db{fill:var(--b)}.dbx{fill:var(--o)}.bar2{display:flex;align-items:center;gap:7px;white-space:nowrap}.bar2 i{height:12px;background:var(--b);flex:none;border-radius:0 3px 3px 0}.bar2.o i{background:#b4bac4}.ck td:first-child{width:27%;font-weight:600}.ck td:last-child{width:22%}.pg h3{line-height:1.35}</style>')
mn=lambda v,n=1:f'{v:.{n}f}'.replace('-','−');sg=lambda v,n=1:f'{v:+.{n}f}'.replace('-','−')
def slope(m,w=345):
    C=sorted(d[m]['cand'],key=lambda r:-r['bx']);rh=11.5;top=22;h=top+rh*20+26;X=lambda v:10+(v+9)/26*(w-20);o=[]
    for v in(-5,0,5,10,15):o.append(f'<path d="M{X(v):.1f} {top-6}V{h-22}" class="{"zero" if v==0 else "grid"}"/><text x="{X(v):.1f}" y="{h-8}" text-anchor="middle" font-size="10.5" class="ax">{sg(v,0) if v else "지수"}</text>')
    o.append(f'<text x="{X(0)-4:.1f}" y="10" text-anchor="end" font-size="10.5" class="ax">지수에 짐</text><text x="{X(0)+4:.1f}" y="10" font-size="10.5" class="ax">지수보다 높음</text>')
    for i,r in enumerate(C):
        y=top+rh*(i+.5);o.append(f'<path d="M{X(r["bx"]):.1f} {y:.1f}H{X(r["fx"]):.1f}" class="dl"/><circle cx="{X(r["fx"]):.1f}" cy="{y:.1f}" r="3.6" class="df"/><circle cx="{X(r["bx"]):.1f}" cy="{y:.1f}" r="4.2" class="{"db" if r["bx"]>0 else "dbx"}"/>')
    return f'<svg viewBox="0 0 {w} {h:.0f}" role="img" aria-label="앞 기간 상위 20개 전략의 뒤 기간 성적">{"".join(o)}</svg>'
R=json.load(open('/home/user/stock-dashboard/research/rule_grid/rules12.json'))
def rd(r):
    p=[f"고점 −{r['trail']}% 매도" if r['trail'] else '손절 없음'];h=r.get('hold')
    if r['out']=='RS70':p.append('RS 70 아래면 매도')
    if r['out']=='교체':p.append(f"{r['reb']}주마다 전부 교체")
    else:p.append('매주 편입' if r['reb']==1 else f"{r['reb']}주마다 편입")
    if h:p.append(f'{h}주 뒤 매도')
    p+=[f"{r['n']}종목",'나눠 매수' if r['buy']=='나눠' else '한 번에 매수','지수 5주선 적용' if r['idx'] else '지수 조건 없음']
    return ' · '.join(p)
def rules():
    o=[]
    for i,r in enumerate(R,1):
        k,u=d['KR']['rule'][str(i)],d['US']['rule'][str(i)];b=lambda v:f'<div class="bar2{" o" if i==1 else ""}"><i style="width:{max(v*4.4,1):.0f}px"></i><span>{v:.1f}%</span></div>'
        o.append(f'<tr><td class="n">{i}</td><td>{"<b>옛 고정 규칙.</b> " if i==1 else ""}{rd(r)}</td><td>{b(k[0])}</td><td>{b(u[0])}</td></tr>')
    return ''.join(o)
def fam():
    n=['모멘텀 × 변동성','추세 × 변동성','모멘텀 × 추세','성장 × 모멘텀','성장 × 추세','가치 × 모멘텀','가치 × 퀄리티','퀄리티','가치'];o=[]
    for k in n:
        a,b=d['KR']['fam'][k],d['US']['fam'][k];o.append(f'<tr><td>{k}</td><td class="n">{a[0]:.1f}</td><td class="n hi">{a[1]:.1f}</td><td class="n">{b[0]:.1f}</td><td class="n hi">{b[1]:.1f}</td></tr>')
    return ''.join(o)
by=[('1개',4.72,2.36,6.43,2.34),('2개',1.68,1.17,2.70,2.06),('3개',2.01,1.24,2.35,1.57),('4개',.76,.40,.37,.19),('5개',1.73,.88,.43,.16),('6개',3.18,1.34,.30,.11)]
byt=''.join(f'<tr><td>{a}</td><td class="n">{b:.2f}</td><td class="n hi">{c:.2f}</td><td class="n">{e:.2f}</td><td class="n hi">{f:.2f}</td></tr>' for a,b,c,e,f in by)
nz=''.join(f'<tr><td>{k}종목</td><td>{"<div class=bar2><i style=width:%dpx></i><span>%.1f%%p</span></div>"%(v*60,v)}</td></tr>' for k,v in d['noise'].items() if k in('3','5','10','20','30'))
L=lambda *x:' · '.join(f'<span>{a} <b>{b}</b></span>' for a,b in x)
A=[(L(('RSI','70~80'),('변동성','하위 10%'))+' · 20주선 위 · 13주 수익 양수 · 3종목','25.7','−31.4','21.3','7.5','2004'),
(L(('52주 고점 근접','상위 10%'),('ROE','0 미만'),('변동성','60~70%')),'24.2','−26.0','11.8','4.4','2016')]
B=[(L(('RS','80~90'),('RSI','80~90')),'20.3','−31.0','15.2'),(L(('MACD','30~40%'))+' · 52주 신고가 신호','19.7','−36.6',''),(L(('52주 고점 근접','상위 10%'),('5주선 간격','80~90%'),('13주 수익률','상위 10%')),'19.3','−38.3',''),(L(('변동성','10~20%'))+' · 지수 아닌 종목의 5주선 위','18.7','−39.8',''),(L(('52주 고점 근접','상위 10%'),('거래량 배수','10~20%')),'18.6','−35.3',''),(L(('RSI','70~80'),('변동성','하위 10%')),'17.6','−26.0','')]
n=6;F=lambda i:f'<footer><span>Stock Studian 퀀트 리서치 · 중간 리포트</span><span>{i} / {n}</span></footer>'
kb=[r for r in d['KR']['cand'] if r['bx']>0];ub=[r for r in d['US']['cand'] if r['bx']>0];assert len(kb)==4 and len(ub)==8 and not any(r['bx']>0 and r['bd']>-25 for m in('KR','US') for r in d[m]['cand'])
H=f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>전략 재검증 중간 리포트</title>
<meta name="claude:search" content="Stock Studian이 한국·미국 주식 전략 백테스트를 다시 검증한 중간 리포트. 한국 배당 반영 전후 비교, 상위 전략, 운용 규칙 12가지 비교, 후보 선정 결과, 검증을 마친 것과 남은 것을 A4 세로형 6쪽으로 정리했다.">
<meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css">
{css}</head><body>
<section class="pg cover"><header><p>Stock Studian 퀀트 리서치 · 중간 리포트 · 2026-12-27 작성 · 자료 기준일 2026-12-11(금) 종가</p>
<h1>과거에 가장 좋았던 전략 40개는 그 뒤 기간에 하나도 기준을 지키지 못했다</h1>
<p>한국 수익률에 배당을 넣고, 운용 규칙을 12가지로 넓혀 다시 시험한 결과다.</p></header>
<div class="fun"><div><b>1.5% → 1.0%</b><span>수익률과 최대 낙폭이 모두<br>지수보다 나은 전략의 비율</span></div><div><b>4,597개</b><span>배당 반영 뒤 한국의 우수 전략<br>반영 전 7,809개</span></div><div><b>78만 번</b><span>운용 규칙 12가지로<br>새로 돌린 시험</span></div><div><b>0개</b><span>미리 정한 기준을<br>끝까지 지킨 후보</span></div></div>
<h3>앞 기간 상위 20개가 뒤 기간에 낸 성적 (지수 대비 연 수익률, %p)</h3>
<div class="two"><div><h3>한국 · 앞 2004~2015년, 뒤 2016~2026년</h3>{slope('KR')}</div><div><h3>미국 · 앞 2010~2018년, 뒤 2019~2026년</h3>{slope('US')}</div></div>
<div class="key"><span><i style="background:#fff;border:1.6px solid #5a616b;border-radius:50%"></i>앞 기간(고를 때 본 성적)</span><span><i style="background:#2453c8;border-radius:50%"></i>뒤 기간, 지수보다 높음</span><span><i style="background:#d9480f;border-radius:50%"></i>뒤 기간, 지수보다 낮음</span></div>
<p class="note">이 그림의 한국 성적은 배당 제외 기준이다. 배당 포함으로 다시 재고 있으며, 끝나면 같은 기준으로 후보를 다시 고른다. 미국은 상장폐지 종목이 빠져 실제보다 좋게 나온 값이다.</p>
<ul><li><b>뒤 기간에 지수보다 더 번 것은 한국 4개, 미국 8개다.</b> 이 12개도 최대 낙폭이 모두 25%를 넘어 기준에서 떨어졌다.</li>
<li><b>고르는 방법이 쓸모없지는 않다.</b> 앞 기간을 통과한 전략이 뒤 기간에 지수를 이긴 비율은 한국 7.1%로, 아무 전략이나 골랐을 때의 2.1%보다 높다. 미국은 17.5%와 8.4%다. 그래도 대부분은 실패한다.</li>
<li><b>그래서 지금은 어느 전략도 큰돈을 맡길 만큼 검증됐다고 말할 수 없다.</b> 실제 운용에 대한 의견은 5쪽에 적었다.</li></ul>
{F(1)}</section>

<section class="pg air"><h2>배당을 넣자 한국의 우수 전략이 41% 줄었다</h2>
<p>그동안 한국은 전략과 코스피 모두 배당을 빼고 비교했다. 양쪽에서 똑같이 뺐으니 공정해 보였지만 그렇지 않았다. 코스피는 늘 주식을 100% 들고 있어 배당을 전부 받는다. 전략은 평균 35%만 투자하고 나머지는 현금이라 배당도 그만큼 적게 받는다.</p>
<div class="scroll"><table><thead><tr><th></th><th class="n">배당 제외</th><th class="n">배당 포함</th><th class="n">변화</th></tr></thead><tbody>
<tr><td>코스피 연 수익률 (2004-08부터)</td><td class="n">8.70%</td><td class="n hi">10.52%</td><td class="n">+1.83%p</td></tr>
<tr><td>전략 연 수익률의 평균 변화</td><td class="n"></td><td class="n"></td><td class="n">+0.63%p</td></tr>
<tr><td>한국 우수 전략</td><td class="n">7,809개 (1.78%)</td><td class="n hi">4,597개 (1.05%)</td><td class="n">−3,212개</td></tr>
<tr><td>그중 2004년부터 잰 전략</td><td class="n">3,546개</td><td class="n hi">2,486개</td><td class="n">−1,060개</td></tr>
<tr><td>미국 우수 전략 (원래 배당 포함)</td><td class="n">1,743개 (0.9%)</td><td class="n hi">1,743개 (0.9%)</td><td class="n">없음</td></tr>
<tr class="sep"><td>두 시장 합계</td><td class="n">9,552개 (1.5%)</td><td class="n hi">6,340개 (1.0%)</td><td class="n">−3,212개</td></tr></tbody></table></div>
<p class="note">우수 전략 = 매도 30건 이상이면서, 같은 기간 지수보다 수익률이 높고 최대 낙폭이 얕은 전략. 기존 7,809개 중 3,792개가 남고 805개가 새로 들어왔다.</p>
<h3>팩터를 늘려도 나아지지 않았다. 배당을 넣은 뒤에도 같다</h3>
<div class="scroll"><table><thead><tr><th>팩터 수</th><th class="n">전체<br>배당 제외</th><th class="n">전체<br>배당 포함</th><th class="n">2004년부터<br>배당 제외</th><th class="n">2004년부터<br>배당 포함</th></tr></thead><tbody>{byt}</tbody></table></div>
<p class="note">한국에서 지수보다 수익률이 높은 전략의 비율(%). 6개 조합의 1.34%는 대부분 2016년 이후 자료만 있는 전략이다. 2004년부터 잰 것만 보면 0.11%로 가장 낮다.</p>
<h3>배당 계산은 이렇게 확인했다</h3>
<ul><li>지수의 배당 효과를 KODEX 200의 실제 배당과 비교했다. 2008년 이후 연 1.99%p와 1.90%p로 거의 같다.</li><li>개별 종목 8개를 Yahoo의 배당 반영 주가와 비교했다. 6개는 연 0.5%p 안에서 맞았다. SK텔레콤은 1.5%p, SK하이닉스는 1.0%p 작게 나왔고 원인은 아직 찾지 못했다.</li></ul>
{F(2)}</section>

<section class="pg air"><h2>한국 상위 전략은 바뀌었지만, 숫자를 그대로 믿기는 어렵다</h2>
<p>배당을 넣고 매도 100건 이상인 우수 전략을 수익률 순으로 다시 세웠다. 새 1위는 2판에 없던 전략이고, 상위 10개 중 8개가 이 전략의 규칙만 조금씩 바꾼 것이다. 2판의 1위는 5위로 내려갔다.</p>
<div class="scroll"><table class="top"><thead><tr><th></th><th>조건</th><th class="n">연 수익률 (%)</th><th class="n">최대 낙폭 (%)</th><th class="n">2024년까지 (%)</th><th class="n">같은 때 코스피 (%)</th><th class="n">시작</th></tr></thead><tbody>{''.join(f'<tr><td>{t}</td><td class="cond">{c}</td><td class="n hi">{a}</td><td class="n">{b}</td><td class="n">{e}</td><td class="n">{f}</td><td class="n">{g}</td></tr>' for t,(c,a,b,e,f,g) in zip(('새 1위','2판 1위'),A))}</tbody></table></div>
<p class="note">'2024년까지'를 따로 적은 이유: 코스피가 2025년에 76% 올라 최근 2년이 전체 성적을 크게 바꾼다. 2판 1위는 2024년까지로 자르면 수익률이 절반 아래로 준다.</p>
<h3>적자 조건 없이, 기본 규칙으로 2004년부터 잰 상위 전략</h3>
<div class="scroll"><table class="top"><thead><tr><th></th><th>조건</th><th class="n">연 수익률 (%)</th><th class="n">최대 낙폭 (%)</th></tr></thead><tbody>{''.join(f'<tr><td>{i}</td><td class="cond">{c}</td><td class="n hi">{a}</td><td class="n">{b}</td></tr>' for i,(c,a,b,_) in enumerate(B,1))}</tbody></table></div>
<p class="note">같은 기간 코스피는 연 10.5%, 최대 낙폭 −52.9%. 1위는 2024년까지만 재면 연 15.2%다. 이 목록은 전 기간을 다 보고 고른 순위이므로 앞으로의 기대 수익률이 아니다.</p>
<div class="two"><div><h3>종목 수가 적을수록 성적이 흔들린다</h3><p>배당은 주가를 조금 바꿀 뿐인데, 3종목 전략 하나는 연 16.1%에서 24.2%로 뛰었다. 매도 시점이 한 주만 달라져도 다음에 사는 종목이 달라지기 때문으로 보인다. 3종목 전략의 높은 성적에는 우연의 몫이 크다.</p></div>
<div><h3>배당 반영에 따른 변화의 흩어짐</h3><table><tbody>{nz}</tbody></table><p class="note">연 수익률 변화의 표준편차</p></div></div>
{F(3)}</section>

<section class="pg"><h2>운용 규칙은 결과를 크게 바꿨다. 옛 고정 규칙은 대부분의 팩터에 불리했다</h2>
<p>2판은 거의 모든 전략을 한 가지 규칙으로 쟀다. 이번에는 팩터 1~2개 조합 32,597개를 시장마다 12가지 규칙으로 전부 돌렸다(782,328회, 누락·중복·오류 0건). 아래 막대는 수익률과 최대 낙폭이 모두 지수보다 나은 비율이다.</p>
<div class="scroll"><table style="min-width:640px"><thead><tr><th class="n"></th><th>운용 규칙</th><th style="width:120px">한국</th><th style="width:130px">미국</th></tr></thead><tbody>{rules()}</tbody></table></div>
<h3>팩터군별: 옛 규칙과 가장 잘 맞은 규칙</h3>
<div class="scroll"><table><thead><tr><th>팩터군</th><th class="n">한국 옛 규칙</th><th class="n">한국 최고 규칙</th><th class="n">미국 옛 규칙</th><th class="n">미국 최고 규칙</th></tr></thead><tbody>{fam()}</tbody></table></div>
<p class="note">우수 비율(%). 최고 규칙은 결과를 보고 고른 것이라 실제보다 좋게 보인다.</p>
<ul><li><b>한국은 가격으로 고르는 전략이 나았다.</b> 변동성·추세·모멘텀을 둘씩 묶은 조합은 규칙을 바꾸면 11~18%까지 올라간다. 가치와 퀄리티는 어떤 규칙에서도 3%를 넘지 못했다.</li>
<li><b>미국의 큰 숫자는 할인해서 봐야 한다.</b> 상장폐지된 회사가 자료에 없어, 손절을 느슨하게 하는 규칙일수록 좋게 나온다. 얼마나 부풀었는지는 재지 못했다.</li>
<li><b>이 쪽의 한국 숫자는 아직 배당 제외 기준이다.</b> 배당 포함으로 다시 재는 중이며, 비율은 내려갈 것으로 예상한다.</li></ul>
{F(4)}</section>

<section class="pg air"><h2>후보를 고르는 기준을 먼저 정했고, 통과한 전략은 없었다</h2>
<p>전 기간 성적을 보고 1위를 뽑으면 운이 좋았던 전략을 고르게 된다. 그래서 결과를 보기 전에 기준을 문서로 고정하고, 앞 기간만 보고 고른 뒤 뒤 기간으로 확인했다.</p>
<ol class="steps"><li><b>앞 기간 통과</b>매도 30건 이상, 지수보다 높은 수익률, 최대 낙폭 25% 이내</li><li><b>옆 조건 확인</b>조건을 한 칸 옮긴 전략도 절반 이상이 지수를 이겨야 함</li><li><b>시장별 20개</b>자기 성적과 옆 조건 성적 중 낮은 쪽으로 순위</li><li><b>뒤 기간 확인</b>지수보다 높은 수익률이면서 최대 낙폭 25% 이내</li></ol>
<h3>뒤 기간에 지수보다 더 번 12개도 낙폭에서 떨어졌다</h3>
<div class="scroll"><table><thead><tr><th>시장</th><th class="n">고른 전략</th><th class="n">뒤 기간 지수 초과</th><th class="n">그 전략들의 최대 낙폭</th><th class="n">둘 다 지킴</th></tr></thead><tbody><tr><td>한국</td><td class="n">20개</td><td class="n">4개</td><td class="n">{mn(max(r['bd'] for r in kb))}% ~ {mn(min(r['bd'] for r in kb))}%</td><td class="n hi">0개</td></tr><tr><td>미국</td><td class="n">20개</td><td class="n">8개</td><td class="n">{mn(max(r['bd'] for r in ub))}% ~ {mn(min(r['bd'] for r in ub))}%</td><td class="n hi">0개</td></tr></tbody></table></div>
<p>미국 PBR 6.0~6.5 전략은 −25.1%로 0.1%p 차이로 떨어졌다. 기준을 조금 풀면 통과하지만, 결과를 본 뒤 기준을 바꾸면 검증의 의미가 없어 그대로 두었다.</p>
<h3>종목을 고르는 순서를 바꿔도 결론은 같았다</h3>
<p>조건에 맞는 종목이 많을 때 상대강도 대신 시가총액, PER, PBR, ROE, 신고가 순으로 골라 봤다(조합 200개 × 규칙 4가지). 한국은 신고가 순이 연 0.56%p, 시가총액 큰 순이 0.30%p 높았고, 미국은 어느 순서도 0.2%p 넘게 나아지지 않았다. 이 기능은 사이트에 올렸다.</p>
<div class="box"><p><b>실제 운용에 대한 의견</b></p><p>지금 상태로 1월 4일에 이 전략들에 큰돈을 맡기는 것은 권하지 않는다. 시작한다면 잃어도 괜찮은 작은 금액으로, 20종목 안팎에 나누고, 계좌가 최고점보다 25% 줄면 신규 매수를 멈추는 이미 정한 기준을 지키는 편이 낫다. 목적은 수익이 아니라 백테스트와 실제 체결의 차이를 재는 것이다.</p><p>전략에 절반, 현금에 절반을 두면 낙폭 기준을 지키는지도 계산할 예정이다. 결과를 본 뒤 떠올린 방법이라 위 검증과는 따로 표시한다.</p></div>
{F(5)}</section>

<section class="pg"><h2>검증을 마친 것과 아직 모르는 것</h2>
<div class="scroll"><table class="ck"><thead><tr><th>항목</th><th>내용</th><th>상태</th></tr></thead><tbody>
<tr><td>한국 배당 반영</td><td>지수와 전략 양쪽에 반영. 지수를 이길 가능성이 있는 전략을 모두 다시 쟀고, 멀리 뒤처진 전략은 3,280개를 뽑아 뒤집힌 것이 0개임을 확인</td><td><span class="st">마침</span></td></tr>
<tr><td>운용 규칙 12가지</td><td>두 시장, 팩터 1~2개 조합 전부</td><td><span class="st">마침</span></td></tr>
<tr><td>미국 2010년 확장·재무 오류</td><td>연구용 자료에서 고침. 규칙 12가지 시험은 고친 자료로 실행. 사이트의 미국 숫자는 아직 이전 자료</td><td><span class="st h">일부</span></td></tr>
<tr><td>한국 규칙 12가지 + 배당</td><td>끝나면 같은 기준으로 후보를 다시 고름</td><td><span class="st h">측정 중</span></td></tr>
<tr><td>사이트의 한국 숫자</td><td>저장된 전략 전부를 배당 포함으로 다시 재고 있음. 끝날 때까지 사이트는 배당 제외 숫자</td><td><span class="st h">측정 중</span></td></tr>
<tr><td>팩터 3~6개 조합</td><td>옛 규칙에서 지수를 이긴 조합만 늘린 결과. 세 개가 모여야 좋아지는 조합은 놓쳤을 수 있음</td><td><span class="st n">모름</span></td></tr>
<tr><td>미국 상장폐지 영향</td><td>자료를 넣지 않기로 함. 미국 성적은 실제보다 좋게 나온 값</td><td><span class="st n">크기를 모름</span></td></tr>
<tr><td>시작 주·현금 이자</td><td>매수를 시작하는 주와 현금 이자에 따라 성적이 얼마나 달라지는지</td><td><span class="st n">아직 안 함</span></td></tr>
<tr><td>새 팩터</td><td>시가총액, 배당수익률, 미국 매출총이익, 업종 중립</td><td><span class="st n">아직 안 함</span></td></tr></tbody></table></div>
<h3>2판에서 고칠 내용</h3>
<div class="scroll"><table><thead><tr><th>위치</th><th>2판</th><th>바뀐 내용</th></tr></thead><tbody>
<tr><td>표지, 우수 전략</td><td>9,552개, 1.5%</td><td>6,340개, 1.0%</td></tr>
<tr><td>비교 지수(한국)</td><td>연 8.7%, 낙폭 −53.7%</td><td>연 10.5%, 낙폭 −52.9%</td></tr>
<tr><td>한국 1위</td><td>연 23.4%, 낙폭 −26.7%</td><td>같은 전략이 연 24.2%, −26.0%로 5위</td></tr>
<tr><td>배당에 대한 답변</td><td>배당을 빼면 전략이 유리하다</td><td>방향은 맞았으나 이유가 정확하지 않았다. 전략이 현금을 많이 들고 있어 생긴 차이다</td></tr>
<tr><td>운용 규칙</td><td>한 가지로 고정</td><td>팩터군마다 여러 규칙의 결과를 함께 실음</td></tr></tbody></table></div>
<h3>다음 순서</h3>
<ol class="steps"><li><b>1. 배당 측정 마무리</b>한국 후보가 여전히 0개인지 확인</li><li><b>2. 사이트 교체</b>한국 숫자와 직접 계산을 함께 배당 포함으로</li><li><b>3. 흔들림 시험</b>시작 주, 현금 이자, 절반 현금</li><li><b>4. 3판 리포트</b>새 팩터와 3팩터 전수 격자까지 반영</li></ol>
{F(6)}</section></body></html>'''
H=H.replace(' · 지수 아닌 종목의 5주선 위',' · 5주선 위');open('index.html','w',encoding='utf-8').write(H);print(len(H)//1024,'KB')
