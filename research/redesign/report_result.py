import json,math,re
d=json.load(open('d.json'));css=re.search(r'<style>.*?</style>',open('../prop/index.html',encoding='utf-8').read(),re.S).group(0).replace('</style>','''.lab{font-size:12px;fill:#5a616b}.val{font-size:12.5px;fill:#14161a;font-weight:650}.hy td{text-align:center;padding:5px 2px;font-variant-numeric:tabular-nums}.hy th{padding:5px 2px;text-align:center}.hy td:first-child,.hy th:first-child{text-align:left;white-space:nowrap;padding-right:8px}.hy{font-size:11.5px;min-width:640px}.neg{color:#b42318;font-weight:650}.pick td{background:var(--pale);font-weight:650}.dec2 td:first-child{width:30%;font-weight:650}.pg table+p,.scroll+p:not(.note){margin-top:12px}.fun div b{color:var(--ink)!important}.fun div:first-child b{color:var(--b)!important}</style>''')
n=5;F=lambda i:f'<footer><span>Stock Studian 퀀트 리서치 · 결과보고서</span><span>{i} / {n}</span></footer>'
def tb(h,rows,cls='',num=(),pick=-1):
    c=lambda i:' class="n"' if i in num else ''
    return f'<div class="scroll"><table class="{cls}"><thead><tr>'+''.join(f'<th{c(i)}>{x}</th>' for i,x in enumerate(h))+'</tr></thead><tbody>'+''.join(('<tr class="pick">' if j==pick else '<tr>')+''.join(f'<td{c(i)}>{x}</td>' for i,x in enumerate(r))+'</tr>' for j,r in enumerate(rows))+'</tbody></table></div>'
mi=lambda x,p=0:(f'{x:.{p}f}'.replace('-','−') if round(x,p) else f'{0:.{p}f}')
C=dict(s='#0b8f6c',m25='#2453c8',k='#d9480f')
def line():
    W,H,L,R,T,B=764,262,46,128,12,26;out='';N=len(d['d']);X=lambda i:L+(W-L-R)*i/(N-1);Y=lambda v:T+(H-T-B)*(1-(math.log10(v)-math.log10(.7))/(math.log10(170)-math.log10(.7)))
    for v in(1,3,10,30,100):out+=f'<line class="grid" x1="{L}" x2="{W-R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/><text class="lab" x="{L-7}" y="{Y(v)+4:.1f}" text-anchor="end">{v}배</text>'
    for y in range(2012,2027,2):
        i=next(i for i,x in enumerate(d['d']) if x[:4]==str(y));out+=f'<text class="lab" x="{X(i):.1f}" y="{H-7}" text-anchor="middle">{y}</text>'
    for k,nm in(('s','소형주 전략'),('m25','제안 계좌'),('k','KODEX 200')):
        v=1;p=[];
        for i,r in enumerate(d[k]):
            v*=1+r
            if i%2==0 or i==N-1:p.append(f'{X(i):.1f},{Y(v):.1f}')
        out+=f'<polyline points="{" ".join(p)}" fill="none" stroke="{C[k]}" stroke-width="{2.8 if k=="m25" else 2}" stroke-linejoin="round"/><circle cx="{X(N-1):.1f}" cy="{Y(v):.1f}" r="4" fill="{C[k]}"/><text class="val" x="{W-R+10}" y="{Y(v)+4:.1f}">{nm} {v:.1f}배</text>'
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="2012년부터 1을 넣었을 때 소형주 전략, 제안 계좌, KODEX 200의 자산 변화">{out}</svg>'
def bars():
    P=[('2005~2016년',40.6,8.6),('2017~2026년',11.9,13.9),('2022~2026년',-3.1,17.0)];W,H=764,176;z=118;s=2.35;o=f'<line x1="20" x2="744" y1="{z}" y2="{z}" stroke="#9aa1ab"/>'
    for i,(a,x,y) in enumerate(P):
        cx=140+i*242
        for k,(v,c,nm) in enumerate(((x,C['s'],'소형주 전략 중간값'),(y,C['k'],'지수'))):
            h=abs(v)*s;X=cx-52+k*54;o+=f'<rect x="{X}" y="{z-h if v>0 else z}" width="50" height="{h:.1f}" fill="{c}" rx="2"/><text class="val" x="{X+25}" y="{z-h-5 if v>0 else z+h+14:.1f}" text-anchor="middle">{mi(v,1)}%</text>'
        o+=f'<text class="lab" x="{cx}" y="{H-14}" text-anchor="middle">{a}</text>'
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="기간별 소형주 전략 중간 수익률과 지수">{o}</svg>'
st=d['st'];g=lambda k:[mi(st[k][0],1)+'%',mi(st[k][1])+'%',mi(st[k][2],1)+'%']
def hy():
    ys=range(2012,2027);nm=dict(s='소형주 전략',k='KODEX 200',u='S&amp;P 500',m25='제안 계좌');f=lambda v:f'<td class="neg">{mi(v)}</td>' if round(v)<0 else f'<td>{mi(v)}</td>'
    return '<div class="scroll"><table class="hy"><thead><tr><th>수익률(%)</th>'+''.join(f"<th>{str(y)[2:]}년</th>" for y in ys)+'</tr></thead><tbody>'+''.join(('<tr class="pick">' if k=='m25' else '<tr>')+f'<td>{nm[k]}</td>'+''.join(f(d['yr'][k][str(y)]) for y in ys)+'</tr>' for k in nm)+'</tbody></table></div>'
win=sum(d['yr']['m25'][y]>d['yr']['k'][y] for y in d['yr']['k'])
key='<div class="key"><span><i style="display:inline-block;width:11px;height:11px;background:#0b8f6c;margin-right:5px"></i>소형주 전략 중간값</span><span><i style="display:inline-block;width:11px;height:11px;background:#d9480f;margin-right:5px"></i>같은 기간 지수</span></div>'
H=f'''<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>1월 실전 포트폴리오 결과보고서</title><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css">{css}</head><body>
<section class="pg cover"><header><p>Stock Studian 퀀트 리서치 · 결과보고서 · 2026-12-27 작성 · 자료는 2026-12-11까지</p><h1>소형주 전략, 한국 지수, 미국 지수, 현금에 25%씩 나눈다</h1><p>지수를 이긴 것은 한국 소형주 전략이었다. 다만 최근 5년은 지수에 뒤져, 전부 걸지 않고 4분의 1만 맡긴다.</p></header>
<div class="fun"><div><b>{g('m25')[0]}</b><span>제안 계좌의 연수익률<br>2012년부터, 배당 포함</span></div><div><b>{g('m25')[1]}</b><span>제안 계좌의 최대 낙폭<br>중단 기준은 −25%</span></div><div><b>{g('m25')[2]}</b><span>2022년 이후 연수익률<br>앞으로는 이 숫자에 가깝게 본다</span></div><div><b>{g('k')[0]}</b><span>KODEX 200 연수익률<br>최대 낙폭 {g('k')[1]}</span></div></div>
<h2>1월 4일에 시작할 구성</h2>
{tb(('담을 것','비중','역할','2012년~ 연수익률','2022년~ 연수익률'),[('한국 소형주 전략','25%','지수보다 더 벌기',g('s')[0],g('s')[2]),('KODEX 200','25%','한국 대형주 상승 따라가기',g('k')[0],g('k')[2]),('S&amp;P 500 ETF(환헤지 없음)','25%','한국이 나쁠 때 버티기',g('u')[0],g('u')[2]),('현금','25%','낙폭 줄이기','0%로 계산','0%로 계산')],'',(1,3,4))}
<h3>2012년에 1을 넣었다면</h3>{line()}
<p class="note">세로축은 같은 간격이 같은 비율을 뜻한다. 소형주 전략의 큰 숫자는 대부분 2021년까지 벌었고, 돈이 커지면 이 수익률로 살 수 있는 종목이 부족하다. 실제 계좌 성적이 아니라 과거 자료로 계산한 값이다.</p>{F(1)}</section>
<section class="pg air"><h2>지수를 못 이긴 이유: 소형주를 시험에서 빼 두었다</h2><p>앞선 재설계 시험은 시가총액 1,000억 원 이상만 살폈다. 그 결과로 “이기는 전략이 없다”고 결론 낸 것은 잘못이었다. 범위를 시가총액 하위 20%까지 넓히자 답이 달라졌다.</p>
{tb(('시험','시험한 수','지수와 비교한 결과'),[('기존 매매 규칙, 한국','431,914개','코스피보다 더 벌고 덜 잃은 전략 1.1%'),('기존 매매 규칙, 미국','197,630개','S&amp;P 500보다 더 벌고 덜 잃은 전략 0.9%'),('조건을 무작위로, 한국 1,000억 원 이상','46,806개','미리 골랐을 때 연 7.2%, KODEX 200은 10.1%'),('조건을 무작위로, 미국 30억 달러 이상','63,653개','미리 골랐을 때 연 5.2%, S&amp;P 500은 12.8%'),('한국 소형주까지','50,752개','미리 골랐을 때 <b>연 38.7%</b>, KODEX 200은 10.1%')],'',(1,))}
<p class="note">‘미리 골랐을 때’는 해마다 그 전 자료만 보고 상위 20개 전략을 골라 다음 1년을 이어 붙인 성적이다. 한국은 2012년, 미국은 2015년부터다. 기존 매매 규칙의 비율은 지난 뒤에 센 것이다.</p>
<h3>다른 사이트에서 연 30%가 쉽게 나오는 이유</h3><p>소형주를 넣고 2005~2016년을 포함하면 우리 계산에서도 흔하다. 그 기간에는 하위 20% 소형주 전략의 76%가 연 30%를 넘었다. 2022년 이후에는 하나도 없었다.</p>{key}{bars()}
<p class="note">시가총액 하위 20%, 비용 한쪽 0.5%, 다음 주 시가 체결. 지수는 2005~2016년은 코스피(배당 포함), 이후는 KODEX 200이다. 다른 사이트의 실제 계산식을 확인한 것은 아니며, 비용 없이 바로 사는 조건으로 바꿔도 결과의 모양은 같았다.</p>
<h3>미국은 아직 못 찾았다</h3><p>미국에서는 지수를 꾸준히 이길 전략을 미리 골라내지 못했다. 상장폐지 종목이 빠진 자료라 숫자는 실제보다 좋게 나온 쪽에 가깝다. 그래서 미국은 지수 ETF로 담는다.</p>{F(2)}</section>
<section class="pg air"><h2>소형주 전략: 작으면서 신고가에 가까운 종목</h2>
{tb(('항목','지금 규칙'),[('살 수 있는 종목','보통주 가운데 시가총액 하위 20%(2026년 약 361억 원 이하), 최근 4주 평균 주간 거래대금 1억 원 이상'),('고르는 기준','시가총액이 작은 순위와 52주 고점에 가까운 순위를 평균 낸다'),('담는 수','20종목. 종목 하나가 전체 계좌의 약 1.25%'),('바꾸는 때','4주마다 점검해 순위가 60위 밖으로 밀리면 바꾼다. 본문 숫자는 돈을 넷으로 나눠 매주 4분의 1씩 점검한 평균이다'),('다시 정하는 때','해마다 1월, 그때까지의 자료로 기준을 새로 고른다')],'dec2')}
<p class="note">예전 해에는 낮은 변동성이나 실적 기준이 함께 뽑혔다. 2022년부터는 위의 두 기준이 계속 1등이었다.</p>
<h3>숫자가 진짜인지 확인한 것</h3>
{tb(('확인','결과'),[('거래소 공식 등락률과 비교','다섯 해의 연평균 차이가 0.7%p 이내'),('같은 소형주에서 아무거나 20종목','연 7.0%, 낙폭 −56%. 고르는 기준이 실제로 효과가 있었다'),('상·하한가 매매 불가, 거래 재개 상승분 삭제, 비용 1%','연 38.7%가 35.4%로 줄어듦'),('시작하는 주를 네 가지로 바꾸기','소형주 전략 연 34.9~43.5%, 제안 계좌 연 15.8~17.9%'),('한 주 상승을 30%까지만 인정','연 10.0%. 수익의 대부분이 소수의 급등 종목에서 나왔다')],'dec2')}
<h3>약해지고 있다</h3>
{tb(('기간','소형주 전략(상위 20개 평균)','KODEX 200'),[('2012~2016년','77.2%','2.9%'),('2017~2026년','22.6%','13.9%'),('2022~2026년','5.8%','17.0%')],'',(1,2))}
<p class="note">15년 중 11년은 지수를 이겼지만 최근 5년은 졌다. 효과가 사라지는 중인지, 대형주가 유난히 강했던 기간이라 그런지는 아직 구분할 수 없다. 실제로 살 1등 전략 하나만 보면 같은 순서로 88.0%, 19.5%, 7.2%이고, 최대 낙폭은 −39%였다.</p>{F(3)}</section>
<section class="pg air"><h2>왜 25%씩인가: 중단 기준을 지키며 KODEX 200보다 나았다</h2>
{tb(('구성','연수익률','최대 낙폭','2022년~ 연수익률'),[('제안: 네 가지에 25%씩',*g('m25')),('소형주 35, KODEX 35, 현금 30','17.7%','−24%','9.9%'),('지수 35씩, 현금 30(소형주 없음)',*g('idx')),('현금 없이 셋으로 나누기',*g('no')),('KODEX 200만',*g('k')),('S&amp;P 500만(원화)',*g('u'))],'',(1,2,3),0)}
<p>25%씩은 가장 좋은 숫자를 골라낸 비중이 아니다. 어느 쪽이 앞설지 모르기 때문에 똑같이 나눴다. 현금을 빼면 더 벌었지만 낙폭이 −31%로 중단 기준을 넘는다.</p><p><b>S&amp;P 500만 샀어도 연 15.3%로 제안과 큰 차이가 없었다.</b> 최근 5년은 오히려 앞섰다. 그래도 나누는 이유는 낙폭이 −28%로 중단 기준을 넘고, 미국 한 곳과 환율에 전부 기대게 되기 때문이다.</p>
<h3>해마다의 성적</h3>{hy()}
<p class="note">제안 계좌는 15년 중 {win}년 KODEX 200을 앞섰다. 12주마다 비중을 맞추고, 현금 이자와 세금은 넣지 않았다. 미국은 원화로 바꾼 값이다. 2026년은 12월 11일까지다.</p>
<h3>굴리는 방법</h3><ol class="flow"><li><i>1</i><b>매달 넣는 돈</b><span>25%에 가장 못 미치는 쪽에 넣는다. 파는 일이 줄어 비용이 덜 든다.</span></li><li><i>2</i><b>4주마다</b><span>소형주 20종목을 점검해 바꾼다. 거래정지 종목은 풀릴 때까지 팔 수 없다.</span></li><li><i>3</i><b>12주마다</b><span>네 가지를 다시 25%씩으로 맞춘다.</span></li><li><i>4</i><b>계좌가 최고점보다 25% 줄면</b><span>새로 사는 것을 멈추고 전략을 다시 검토한다. 과거 최대 낙폭과 차이가 2%p뿐이라 실제로 닿을 수 있다.</span></li></ol>{F(4)}</section>
<section class="pg air"><h2>아직 모르는 것과 위험</h2>
{tb(('위험','내용과 대응'),[('소형주 효과가 끝났을 수 있다','최근 5년 연 7.2%로 KODEX 200의 17.0%에 뒤졌다. 25%로 제한하고 해마다 다시 판단한다'),('결과를 본 뒤 범위를 넓혔다','1,000억 원 이상의 결과가 나쁜 것을 보고 소형주를 추가했다. 그만큼 좋게 나온 우연이 섞였을 수 있다. 진짜 시험은 1월부터의 성적이다'),('사고팔기 어렵다','2024년에 고른 종목의 하루 거래대금은 중간값이 약 7천만 원이었다. 계좌가 커지면 이 방식이 통하지 않는다'),('상장폐지','계산에는 정리매매 손실을 넣었다. 관리종목은 아직 걸러내지 않아, 거르면 성적이 달라질 수 있다'),('상장 유지 기준 강화','시가총액이 작은 회사에 불리할 수 있다. 현재 기준과 시행 시기는 아직 확인하지 않았다')],'dec2')}
<h3>여기까지 온 과정</h3><ol class="flow"><li><i>1</i><b>기존 규칙으로 전수 시험</b><span>한국과 미국 약 63만 개. 지수를 이긴 전략은 1% 안팎이었다.</span></li><li><i>2</i><b>배당 반영</b><span>코스피가 연 8.7%에서 10.5%로 높아지며 이긴 비율이 더 줄었다.</span></li><li><i>3</i><b>처음부터 재설계</b><span>한국 연 13.8%가 나왔으나, 범위를 넓히자 7.2~9.5%로 떨어져 채택하지 않았다.</span></li><li><i>4</i><b>소형주 추가</b><span>빠져 있던 범위를 넣어 연 38.7%를 확인하고 조건을 까다롭게 바꿔 다시 검사했다.</span></li><li><i>5</i><b>네 가지로 배분</b><span>최근의 약세와 −25% 중단 기준을 반영해 25%씩 나눴다.</span></li></ol>
<h3>다음에 할 일</h3>
{tb(('할 일','내용'),[('차니님이 정할 것','25%씩 나누는 구성으로 확정할지'),('확정하면 바로','관리종목을 걸러낸 조건으로 다시 계산하고, 소형주 20종목 후보를 보여준다'),('1월 4일 전','주문 프로그램의 종목당 상한과 교체 주기를 이 규칙에 맞춘다. 주문 스위치는 차니님이 직접 켠다'),('서비스로 키울 때','종목 추천을 팔기보다 “소형주를 빼면, 비용을 넣으면, 최근 5년만 보면”을 바로 비교해 주는 검증 도구가 맞다. 거래대금이 작은 종목은 여러 사람이 따라 사면 성적이 무너진다')],'dec2')}
<p class="note">이 보고서는 과거 자료를 분석한 내부 검토용이며 수익을 보장하지 않는다.</p>{F(5)}</section></body></html>'''
open('index.html','w',encoding='utf-8').write(H);print(win,{k:st[k] for k in st})
