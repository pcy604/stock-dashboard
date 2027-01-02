"""가로형 발표 카드. python report/cards/data.py N.json && python report/cards/cards.py N.json 화면폴더 나갈.html
글은 여기, 숫자는 data.py 가 사이트 성적에서 뽑은 것만 쓴다(직접 적지 않는다). 그림 굽기는 shot.js."""
import base64
import html
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R, B, INK, MUT, GRID, GRY = '#d0312d', '#2563c9', '#101828', '#5b6472', '#e3e7ed', '#9aa4b2'
MK = {'KR': '한국', 'US': '미국'}
IX = {'KR': '코스피', 'US': 'S&P 500'}
e = html.escape


def n1(v, s=False):
    t = f'{abs(v):.1f}'
    return ('−' if v < 0 and float(t) else '+' if s and float(t) else '') + t


def man(v):
    """1234567 → 123만"""
    k, r = divmod(round(v / 1e4), 10000)
    return (f'{k}억 ' if k else '') + (f'{r:,}만' if r else '')


def tidy(t):
    return re.sub(r'(PBR|PER|PSR) ([\d.~]+)$', r'\1 \2배', t).replace('정배열10-40', '10주선이 40주선 상회').replace('13주 양수', '13주 상승률 양수')


def conds(t):
    """'(A 또는 B) + C' → [A 또는 B, C]"""
    return [x[1:-1] if x.startswith('(') and x.endswith(')') and ' 또는 ' in x else x for x in tidy(t).split(' + ')]


def line(b, w=900, h=430):
    """자산 흐름(시작 100, 로그 눈금). 빨강 전략, 회색 지수."""
    L, T, X, Y = 74, 16, w - 190, h - 44
    lo = math.log(min(min(b['e']), min(b['i'])) * .94)
    hi = math.log(max(max(b['e']), max(b['i'])) * 1.06)
    y = lambda v: Y - (math.log(v) - lo) / (hi - lo) * (Y - T)
    x = lambda i: L + i / (len(b['e']) - 1) * (X - L)
    s = []
    for v in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000):
        if lo < math.log(v) < hi:
            s.append(f'<line x1="{L}" x2="{X}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{GRID}"/><text x="{L - 12}" y="{y(v) + 8:.1f}" text-anchor="end" class="ax">{v:,}</text>')
    yr = [(i, t[:4]) for i, t in enumerate(b['t']) if t[5:7] == '01']
    for i, t in yr[::2 if len(yr) < 15 else 4]:
        s.append(f'<text x="{x(i):.1f}" y="{h - 10}" text-anchor="middle" class="ax">{t}</text>')
    for k, c, o in (('i', GRY, 3), ('e', R, 4)):
        s.append(f'<polyline fill="none" stroke="{c}" stroke-width="{o}" stroke-linejoin="round" points="' + ' '.join(f'{x(i):.1f},{y(v):.1f}' for i, v in enumerate(b[k])) + '"/>')
    ye, yi = y(b['e'][-1]), y(b['i'][-1])
    if abs(ye - yi) < 62:
        ye, yi = (ye - 31, yi + 31) if ye < yi else (ye + 31, yi - 31)
    for v, c, yy, t in ((b['last'][0], R, ye, '전략'), (b['last'][1], MUT, yi, '지수')):
        s.append(f'<text x="{X + 14}" y="{yy:.1f}" class="lb" fill="{c}">{t}</text><text x="{X + 14}" y="{yy + 30:.1f}" class="lv" fill="{c}">{v:,}</text>')
    return f'<svg viewBox="0 0 {w} {h}">' + ''.join(s) + '</svg>'


def diverge(rows, w=900, rh=49):
    """평균 대비 %p 막대. 오른쪽 빨강, 왼쪽 파랑."""
    m = max(abs(r['x']) for r in rows)
    Z, S = 600, 190
    s = [f'<line x1="{Z}" x2="{Z}" y1="0" y2="{rh * len(rows)}" stroke="{GRY}"/>']
    for i, r in enumerate(rows):
        y, v = i * rh, r['x'] / m * S
        c = R if v > 0 else B
        s.append(f'<text x="0" y="{y + 34}" class="tx">{e(tidy(r["t"]))}</text><rect x="{Z if v > 0 else Z + v:.1f}" y="{y + 11}" width="{abs(v):.1f}" height="30" rx="3" fill="{c}"/>'
                 f'<text x="{Z + v + (10 if v > 0 else -10):.1f}" y="{y + 35}" text-anchor="{"start" if v > 0 else "end"}" class="bv" fill="{c}">{n1(r["x"], 1)}</text>')
    return f'<svg viewBox="0 0 {w} {rh * len(rows)}">' + ''.join(s) + '</svg>'


def bars(rows, mx, w=640, rh=58, lab=330, unit='%', hi=None):
    s = []
    for i, (t, v) in enumerate(rows):
        y, W = i * rh, v / mx * (w - lab - 110)
        s.append(f'<text x="0" y="{y + 37}" class="tx">{e(t)}</text><rect x="{lab}" y="{y + 13}" width="{max(W, 2):.1f}" height="32" rx="3" fill="{R if hi and t in hi else GRY}"/><text x="{lab + W + 10:.1f}" y="{y + 38}" class="bv" fill="{INK}">{v:.1f}{unit}</text>')
    return f'<svg viewBox="0 0 {w} {rh * len(rows)}">' + ''.join(s) + '</svg>'


def build(d, shots):
    K, U = d['KR'], d['US']
    end = max(K['rules']['end'], U['rules']['end'])
    day = re.sub(r'(\d+)-0?(\d+)-0?(\d+)', r'\1년 \2월 \3일', end)
    tot = {m: d[m]['rules']['n'] + sum(v['n'] for k, v in d[m]['rules']['k'].items() if int(k) == 1) + d['tested'][m] for m in ('KR', 'US')}
    k_ = lambda m, k: d[m]['rules']['k'].get(k) or d[m]['rules']['k'][int(k)]
    C = []

    def card(sec, title, body, src=''):
        C.append(f'<section><header><span class="sec">{e(sec)}</span><h2>{title}</h2></header><div class="body">{body}</div><footer><span>{src}</span><span class="pg">{len(C) + 1}</span></footer></section>')

    C.append(f'<section class="cover"><div class="cv"><p class="org">STOCK STUDIAN · 퀀트 리서치</p><h1>한국·미국 주식<br>팩터 전략의 대규모 검증</h1><p class="cs">조건 조합 {man(tot["KR"] + tot["US"])} 개의 과거 성과 측정 결과와 활용 방법</p></div><div class="cst">' + ''.join(f'<div><strong>{a}</strong><span>{b}</span></div>' for a, b in ((man(tot['KR']), '한국 조건 조합, 2004년 8월부터'), (man(tot['US']), '미국 조건 조합, 2014년 3월부터'), ('1~4개', '조합당 결합한 조건 수'))) + '</div>'
             f'<ol class="toc">' + ''.join(f'<li>{x}</li>' for x in ('개발 목적 및 배경', '핵심 결론', '접근 방법 및 기획', '연구 결과', '주요 전략 설명', '연구실 주요 기능 및 사용 방법', '2027년 계획 및 맺음말')) + f'</ol><p class="cd">자료 기준일 {day}</p></section>')

    card('1 개발 목적 및 배경', '지표의 실효성을 직접 측정하는 검증 체계 구축',
         '<div class="two lg"><div><h3>배경</h3><ul><li>PER·ROE·이동평균선 등은 널리 쓰이나, 어느 구간에서 얼마나 유효했는지를 같은 기준으로 비교한 자료는 찾기 어려움</li><li>좋은 사례만 보면 판단이 왜곡되므로, 성과가 나쁜 조합까지 모두 측정할 필요가 있음</li></ul></div>'
         '<div><h3>목적</h3><ul><li>팩터와 이후 수익률의 관계를 시장·기간·보유 기간별로 확인함</li><li>수익률은 지수보다 높고 낙폭은 지수보다 얕은 전략을 찾음</li><li>누구나 결과를 조회하고 매매 내역까지 확인하는 화면으로 공개함</li></ul></div></div>'
         '<div class="steps">' + ''.join(f'<div><b>{a}</b><strong>{b}</strong><span>{c}</span></div>' for a, b, c in (('2026년 5월', '개발 시작', '종목 선별기, 자료 수집'), ('2026년 6월', '웹 공개', '백테스트 계산기 도입'), ('2026년 12월', '대규모 측정', '조건 1~4개 조합'), ('2027년 1월', '실제 운용 시작', '조건 5~6개로 확대'))) + '</div>',
         '그림 1. 개발 경과 · 출처: 프로젝트 개발 기록')

    a, b = K['best'][1], U['best'][1]
    kp = lambda num, t, s: f'<div class="kpi"><strong>{num}</strong><h3>{t}</h3><p>{s}</p></div>'
    card('2 핵심 결론', '지수를 상회한 조합은 소수이며, 시장 신호 결합 시 낙폭이 크게 축소됨',
         '<div class="grid4">'
         + kp(f'{k_("KR", "2")["win"]:.1f}%<i>한국</i> {k_("US", "2")["win"]:.1f}%<i>미국</i>', '지수보다 우수한 비율', '조건 2개 조합 가운데 수익률과 낙폭이 모두 지수보다 우수한 전략의 비율')
         + kp(f'{d["rel"]["KR"]["ok"]}<i>/ {d["rel"]["KR"]["n"]} 한국</i> {d["rel"]["US"]["ok"]}<i>/ {d["rel"]["US"]["n"]} 미국</i>', '일관된 관계를 보인 팩터 구간', '보유 기간·최근 성과·연도별 방향이 일치한 구간의 수. 한국에 집중됨')
         + kp(f'{n1(k_("KR", "4")["sig"]["없음"]["mdd"])} → {n1(k_("KR", "4")["sig"]["있음"]["mdd"])}%', '시장 신호 결합 시 낙폭', f'한국 조건 4개 상위 조합의 최대 낙폭 중앙값. 미국은 {n1(k_("US", "4")["sig"]["없음"]["mdd"])}%에서 {n1(k_("US", "4")["sig"]["있음"]["mdd"])}%')
         + kp(f'연 {n1(a["c"])}%<i>한국</i> {n1(b["c"])}%<i>미국</i>', '수익÷낙폭 1위 전략', f'최대 낙폭은 한국 {n1(a["d"])}%, 미국 {n1(b["d"])}%. 같은 기간 지수는 {IX["KR"]} 연 {n1(a["b"][0])}%(낙폭 {n1(a["b"][1])}%), {IX["US"]} 연 {n1(b["b"][0])}%(낙폭 {n1(b["b"][1])}%)')
         + '</div>',
         f'수시 편입 방식, 거래 비용 차감 후, 낙폭은 주간 종가 기준 · 자료: {end} · 과거 성과이며 미래 수익을 보장하지 않음')

    row = lambda *x: '<tr>' + ''.join(f'<td>{c}</td>' for c in x) + '</tr>'
    card('3 접근 방법 및 기획', '조건을 미리 정하지 않고 가능한 범위를 넓게 측정',
         '<table class="t"><thead><tr><th>구분</th><th>한국</th><th>미국</th></tr></thead><tbody>'
         + row('측정 기간', f'2004년 8월 ~ {end[:4]}년 {int(end[5:7])}월', f'2014년 3월 ~ {end[:4]}년 {int(end[5:7])}월')
         + row('대상 종목', '코스피·코스닥, 상장폐지 종목 포함<br>시가총액 1,000억 원 이상', '현재 상장 종목, 상장폐지 종목 제외<br>시가총액 3억 달러 이상')
         + row('비교 지수', '코스피(배당 포함)', 'S&amp;P 500(배당 포함)') + row('거래 비용', '편도 0.5%', '편도 0.3%')
         + row('측정한 조건 조합', f'{man(tot["KR"])} 개', f'{man(tot["US"])} 개')
         + '</tbody></table><div class="two gap"><div><h3>조건의 범위</h3><p>밸류에이션·펀더멘털·기술적 지표·수급과 시장 신호(금리, 물가, 고용, 환율, 원자재)를 1개부터 4개까지 결합함</p></div><div><h3>조합 방식</h3><p>조건 1~2개는 정의한 구간의 모든 조합을 측정함. 3~4개는 앞 단계에서 매매 규칙을 바꿔도 지수를 상회한 조합에 조건을 하나씩 더함</p></div></div>',
         '표 1. 측정 대상과 범위 · 한국 일부 팩터는 2016~2017년부터 측정')

    fl = ('주말 판정', '주봉 종가로 조건 충족 여부를 확인'), ('다음 주 시가 매수', '빈자리만 채우고 종목별 같은 금액 배분'), ('매도', '고점 대비 하락률 또는 보유 기간 도달 시 전량 매도'), ('성과 집계', '비용·배당 반영, 같은 기간 지수와 비교')
    card('3 접근 방법 및 기획', '실제 주문 순서를 그대로 따른 계산과 이중 검산',
         '<div class="flow">' + ''.join(f'<div><b>{i}</b><strong>{x}</strong><span>{y}</span></div>' for i, (x, y) in enumerate(fl, 1)) + '</div>'
         '<div class="two gap md"><div><h3>왜곡 방지</h3><ul><li>판정 시점까지 공개된 실적과 가격만 사용함</li><li>종목 수·편입 순서·매도 기준을 고정하지 않고 바꿔 가며 측정함</li><li>거래정지 종목은 매도하지 못하는 것으로 처리함</li></ul></div>'
         '<div><h3>검산</h3><ul><li>서로 따로 만든 계산기 두 개의 결과를 대조함. 무작위 전략 한국 80개, 미국 80개가 모두 일치함</li><li>조건 3~4개는 시작 시점 12개의 중앙값을 수익률로 표시함</li><li>매주 새 자료로 다시 측정하고, 검사를 통과해야 화면에 반영됨</li></ul></div></div>',
         '그림 2. 수시 편입 방식의 계산 순서')

    rel = d['rel']['KR']
    card('4 연구 결과', '한국: 고배당·저PBR은 상회, 고회전율·고변동성은 하회',
         f'<div class="wide"><div><h3>매수 13주 뒤 수익률, 전체 종목 평균 대비(%p)</h3>{diverge(rel["rows"] + rel["low"][::-1])}</div><div class="side"><div class="big"><strong>{rel["ok"]}개</strong><span>한국 {rel["n"]}개 구간 중<br>일관된 관계를 보인 구간</span></div><div class="big"><strong>{d["rel"]["US"]["ok"]}개</strong><span>미국 {d["rel"]["US"]["n"]}개 구간 중<br>같은 기준을 충족한 구간</span></div><p>미국은 팩터 하나만으로는 수익률 차이가 뚜렷하지 않음</p></div></div>',
         f'그림 3. 팩터 구간별 수익률 차이 · 한국 {rel["start"][:7]}~{rel["end"][:7]}, 비용 차감 전, 전체 평균 {rel["avg"]:.1f}% · 기준을 충족한 구간 중 팩터별 대표 구간')

    #   제목과 해석이 숫자와 어긋나면 굽지 않는다 — 성적이 바뀐 주에 틀린 글이 나가지 않게
    def must(ok, t):
        if not ok:
            raise SystemExit('문장 재검토 필요: ' + t)
    must({'dy', 'pbr'} <= {r['f'] for r in rel['rows']} and {'turn4', 'vol:26'} <= {r['f'] for r in rel['low']}, '고배당·저PBR 상회, 고회전율·고변동성 하회')
    must(all(x['ok'] for x in rel['rows']) and d['rel']['US']['ok'] < 10, '한국 대표 구간은 모두 기준 충족, 미국은 드묾')
    must(all(k_(m, '2')['win'] < 10 for m in MK), '지수를 상회한 조합은 소수')
    g = {(m, k): k_(m, k)['sig'] for m in MK for k in ('2', '3', '4')}
    must(all(g[m, '2']['있음']['cagr'] < g[m, '2']['없음']['cagr'] and abs(g[m, '2']['있음']['mdd']) < abs(g[m, '2']['없음']['mdd']) for m in MK), '전체 조합에서는 수익률과 낙폭이 함께 낮아짐')
    must(all(abs(g[m, k]['있음']['cagr'] - g[m, k]['없음']['cagr']) < 2 and abs(g[m, k]['있음']['mdd']) < abs(g[m, k]['없음']['mdd']) / 2 for m in MK for k in ('3', '4')), '상위 조합은 수익률 차이가 작고 낙폭이 절반 이하')
    w2 = {m: k_(m, '2')['way'] for m in ('KR', 'US')}
    nm = lambda x: x.replace(' · 20종목 · ', ', ').replace(' -', ' −')
    top = lambda m: max(w2[m], key=lambda z: z['win'])
    must(all(top(m)['w'].startswith('시총 큰 순') and '-30%' in top(m)['w'] for m in w2), '두 시장 모두 시총 큰 순·고점 대비 -30%가 최고')
    must(top('KR')['cagr'] < K['rules']['ix'][0] and top('US')['cagr'] < U['rules']['ix'][0], '규칙별 수익률 중앙값은 지수 하회')
    must(d['KR']['turn'][2]['c'] > d['KR']['best'][2]['c'] and d['US']['turn'][2]['c'] > d['US']['best'][2]['c'] and all(d[m]['turn'][2]['d'] < d[m]['best'][2]['d'] for m in MK), '정기 교체 1위는 수시 편입 1위보다 수익률이 높고 낙폭이 깊음')
    ch = lambda m: bars([(nm(z['w']), z['win']) for z in sorted(w2[m], key=lambda z: -z['win'])], max(z['win'] for z in w2[m]), w=680, rh=52, lab=365, hi=[nm(top(m)['w'])])
    card('4 연구 결과', '같은 조건에서도 매매 규칙에 따라 지수 상회 비율이 크게 달라짐',
         f'<div class="two"><div><h3>한국 · 전체 {k_("KR", "2")["win"]:.1f}%</h3>{ch("KR")}</div><div><h3>미국 · 전체 {k_("US", "2")["win"]:.1f}%</h3>{ch("US")}</div></div>'
         f'<p class="note">두 시장 모두 <b>시가총액이 큰 종목부터 편입하고 고점 대비 −30%에서 매도</b>하는 규칙의 비율이 가장 높음. 수익률 중앙값은 한국 연 {n1(top("KR")["cagr"])}%, 미국 연 {n1(top("US")["cagr"])}%로 지수({n1(K["rules"]["ix"][0])}%, {n1(U["rules"]["ix"][0])}%)를 하회하므로 조건 선별이 전제임</p>',
         f'그림 4. 매매 규칙별 지수 대비 우수 비율 · 조건 2개 조합 전체(한국 {K["rules"]["n"]:,}개, 미국 {U["rules"]["n"]:,}개), 20종목, 수익률과 낙폭이 모두 지수보다 우수한 비율')

    sg = lambda m, k: k_(m, k)['sig']
    tr = lambda m, k: f'<tr><td>{MK[m]}</td><td>조건 {k}개{" 전체" if k == "2" else " 상위 조합"}</td>' + ''.join(f'<td class="n">{n1(sg(m, k)[q]["cagr"])}%</td><td class="n dn">{n1(sg(m, k)[q]["mdd"])}%</td>' for q in ('없음', '있음')) + '</tr>'
    card('4 연구 결과', '시장 신호는 수익률을 높이기보다 낙폭을 줄이는 역할',
         '<table class="t num"><thead><tr><th rowspan="2">시장</th><th rowspan="2">측정 대상</th><th colspan="2" class="c">시장 신호 미포함</th><th colspan="2" class="c">시장 신호 포함</th></tr><tr><th class="n">연 수익률</th><th class="n">최대 낙폭</th><th class="n">연 수익률</th><th class="n">최대 낙폭</th></tr></thead><tbody>'
         + ''.join(tr(m, k) for m in ('KR', 'US') for k in ('2', '3', '4')) + '</tbody></table>'
         '<div class="two gap"><div><h3>시장 신호의 정의</h3><p>금리·고용·물가·통화량·원자재가 일정 기간 평균을 넘거나 밑돌 때 신규 매수를 중단하거나 전량 현금화하는 규칙</p></div><div><h3>해석</h3><p>전체 조합에서는 수익률이 함께 낮아짐. 지수를 상회한 조합을 이어서 결합한 3~4개에서는 수익률 차이가 작고 낙폭이 절반 이하로 줄어듦</p></div></div>',
         '표 2. 시장 신호 포함 여부별 중앙값 · 수시 편입 방식, 비용 차감 후')

    def strat(m, b, no):
        cs = ''.join(f'<li>{e(c)}</li>' for c in conds(b['name']))
        r = b['way'].split(' · ')
        hd = ('연 수익률', 'c', 0), ('최대 낙폭', 'd', 1), ('최근 5년 연 수익률', 'c5', 2), ('최근 3년 연 수익률', 'c3', 3)
        card('5 주요 전략 설명', f'{MK[m]} {b["tag"]}: 연 {n1(b["c"])}%, 최대 낙폭 {n1(b["d"])}%',
             f'<div class="st"><div><h3>매수 조건</h3><ol class="cond">{cs}</ol><h3>매매 규칙</h3><ul><li>{e(r[0]).replace("시총", "시가총액")}으로 최대 {e(r[1])} 편입</li><li>종목별 같은 금액, 빈자리만 매수</li><li>{e(r[2] + ("에서 전량 매도" if "고점" in r[2] else " 후 전량 매도")).replace(" -", " −")}</li></ul></div>'
             f'<div><h3>자산 추이 (시작 100, 로그 눈금)</h3>{line(b, 900, 330)}<div class="chips"><span>매도 <b>{b["n"]:,}건</b></span><span>평균 투자 비중 <b>{b["inv"]:.0f}%</b></span><span>평균 보유 <b>{b["hold"]:.0f}종목</b></span></div></div></div>'
             f'<table class="t big4"><thead><tr><th></th>' + ''.join(f'<th class="n">{h[0]}</th>' for h in hd) + '</tr></thead><tbody><tr><td>전략</td>' + ''.join(f'<td class="n"><b{" class=dn" if b[h[1]] < 0 else ""}>{n1(b[h[1]])}%</b></td>' for h in hd) + f'</tr><tr><td>{IX[m]}</td>' + ''.join(f'<td class="n">{n1(b["b"][h[2]])}%</td>' for h in hd) + '</tr></tbody></table>',
             f'그림 {no}. {b["start"][:4]}년 이후 · 수시 편입, 비용 차감 후' + (' · 성과는 시작 시점 12개의 중앙값, 그래프는 첫 시작 시점' if b['k'] >= 3 else '') + ' · 순위는 시장 내 백분위(0~10%가 가장 낮음)')
    no = 5
    for m in ('KR', 'US'):
        for b in d[m]['best'][1:]:
            strat(m, b, no)
            no += 1

    def tr2(m, b):
        return f'<tr><td>{MK[m]}</td><td>{b["tag"].replace("수익÷낙폭", "수익÷낙폭")}</td><td class="l">{"<br>".join(e(c) for c in conds(b["name"]))}</td><td class="l">{e(b["way"]).replace(" · ", "<br>")}</td><td class="n"><b>{n1(b["c"])}%</b></td><td class="n">{n1(b["d"])}%</td><td class="n">{b["hold"]:.0f}</td></tr>'
    card('5 주요 전략 설명', f'정기 교체 방식 수익률 1위: 한국 연 {n1(K["turn"][2]["c"])}%, 미국 연 {n1(U["turn"][2]["c"])}%',
         '<table class="t mid"><thead><tr><th>시장</th><th>순위 기준</th><th>매수 조건</th><th>매매 규칙</th><th class="n">연 수익률</th><th class="n">최대 낙폭</th><th class="n">평균 종목</th></tr></thead><tbody>' + ''.join(tr2(m, b) for m in ('KR', 'US') for b in d[m]['turn'][1:]) + '</tbody></table>',
         f'표 3. 정기 교체 방식 상위 전략 · 한국 {K["turn"][1]["start"][:4]}년, 미국 {U["turn"][1]["start"][:4]}년 이후, 비용 차감 후 · 정해진 주기마다 조건 충족 종목으로 전부 교체 · 같은 기간 지수 연 {n1(K["turn"][1]["b"][0])}%, {n1(U["turn"][1]["b"][0])}%')

    def img2(f, y0, y1):
        from io import BytesIO
        from PIL import Image
        q, o = Image.open(os.path.join(shots, f'n_{f}.png')).convert('RGB'), BytesIO()
        q.crop((0, y0, q.width, min(y1, q.height))).save(o, 'PNG')
        return '<div class="shot"><img src="data:image/png;base64,' + base64.b64encode(o.getvalue()).decode() + '"></div>'
    card('6 연구실 주요 기능 및 사용 방법', '연구실 탭의 구성과 이용 순서',
         '<div class="menu">' + ''.join(f'<div><b>{t}</b><p>{s}</p></div>' for t, s in (('백테스트 결과', f'미리 측정한 전략을 조건별로 조회함. 팩터별 수익률, 전략 분포, 상위 전략, 매매 내역 제공'), ('직접 돌리기', '조건과 매매 규칙을 직접 정해 새로 계산함'), ('종목 심층 분석', '개별 종목의 실적·가치·수급과 과거 낙폭·회복 기간 확인'))) + '</div>'
         '<div class="flow five">' + ''.join(f'<div><b>{i}</b><strong>{x}</strong><span>{y}</span></div>' for i, (x, y) in enumerate((('시장 선택', '한국·미국, 시가총액 구간'), ('팩터 확인', '구간별 이후 수익률'), ('조건 설정', '팩터·신호·규칙·성과 기준'), ('전략 비교', '분포도와 상위 전략 표'), ('상세 확인', '자산 추이·낙폭·매매 내역')), 1)) + '</div>'
         '<p class="url">stockstudian.streamlit.app <span>접속 후 상단 메뉴의 ‘연구실’ 선택 · 로그인 없이 이용 가능</span></p>', '그림 9. 연구실 화면 구성')
    how = lambda *x: '<div class="how3">' + ''.join(f'<div><b>{t}</b><p>{u}</p></div>' for t, u in x) + '</div>'
    card('6 연구실 주요 기능 및 사용 방법', '1~2단계: 팩터별 수익률을 확인하고 구간을 선택',
         f'<div class="us"><div><ol class="how"><li><b>시장과 시가총액 구간 선택</b>화면 상단에서 지정함</li><li><b>팩터 선택</b>표의 행을 선택하면 구간별·연도별·시가총액별 결과가 아래에 표시됨</li><li><b>구간을 조건으로 추가</b>구간별 막대를 선택하면 전략 조회 조건에 추가됨</li></ol><p class="read"><b>읽는 법</b> 반복성 ‘18/22’는 22년 중 18년에서 전체 종목 평균을 상회했다는 뜻임. 빨강은 평균 상회, 파랑은 평균 하회</p></div>{img2("rel", 0, 1440)}</div>', '그림 10. 팩터와 수익률의 관계 화면')
    card('6 연구실 주요 기능 및 사용 방법', '3단계: 팩터·시장 신호·매매 규칙·성과 기준을 결합',
         how(('팩터·시장 신호 선택', '항목을 체크하면 세부 구간이 나타남. 여러 개를 결합할 수 있음'), ('매매 규칙 선택', '수시 편입과 정기 교체 중 하나를 고르고 종목 수·매도 규칙을 지정함'), ('성과 기준 입력', '최소 연 수익률, 낙폭 한도를 넣으면 해당 전략만 남음'))
         + f'<div class="duo">{img2("cond", 0, 930)}{img2("cond", 930, 1950)}</div><p class="read"><b>활용 예</b> 배당수익률 5% 이상, 낙폭 한도 20%, 최소 매도 50건으로 좁힌 뒤 상위 전략을 비교함</p>', '그림 11. 조건 설정 화면')
    card('6 연구실 주요 기능 및 사용 방법', '4~5단계: 전략을 비교하고 매매 내역까지 확인',
         how(('분포도 확인', '가로는 연 수익률, 세로는 최대 낙폭. 붉은 점이 지수보다 우수한 전략'), ('상위 전략 정렬', '수익÷낙폭, 수익률, 낙폭 순으로 바꿔 비교함'), ('전략 선택', '점이나 표의 행을 선택하면 자산 추이, 낙폭·회복 기간, 모든 매매 내역이 표시됨'))
         + f'<div class="duo">{img2("perf", 0, 1168)}{img2("chart", 0, 1293)}</div>', '그림 12. 전략 성과 분포(왼쪽)와 선택한 전략의 자산 추이(오른쪽)')

    card('7 2027년 계획 및 맺음말', '측정 범위 확대와 실제 운용 성과의 비교',
         '<table class="t"><thead><tr><th>시기</th><th>과제</th><th>완료 기준</th></tr></thead><tbody>'
         + row('1월', '조건 5~6개 조합 측정', '같은 기준으로 측정해 화면에 반영') + row('1월', '과거 시점별 선정 성과 확인', '매년 그때까지의 자료만으로 고른 전략의 다음 해 성과 산출') + row('1월', '실제 운용 시작', '주문 수량과 체결 내역이 계획과 일치')
         + row('상반기', '백테스트와 실제 성과 비교', '3개월 이상 기록으로 체결 가격과 수익률 차이 확인') + row('상반기', '해외 이용 확대', '영어 화면과 한국 주식 연구의 영문 자료 정비')
         + '</tbody></table><div class="end"><p>본 연구는 특정 종목의 추천이 아니라, 조건과 결과를 누구나 다시 확인할 수 있는 검증 체계를 목표로 함. 수록한 전략은 전체 기간의 성과로 선정한 결과이며, 과거 시점별 선정 성과는 후속 측정으로 확인할 예정임.</p></div>',
         '과거 자료로 계산한 연구 결과이며 매수·매도를 권유하지 않음. 과거 성과는 미래 수익을 보장하지 않음')
    return C


CSS = """@font-face{font-family:Pretendard;src:url(data:font/woff2;base64,%s) format("woff2");font-weight:45 920}
@page{size:1600px 900px;margin:0}*{box-sizing:border-box;margin:0;padding:0}body{font:27px/1.5 Pretendard,sans-serif;color:#101828;word-break:keep-all;background:#fff;font-variant-numeric:tabular-nums}
section{width:1600px;height:900px;padding:44px 64px 30px;display:flex;flex-direction:column;position:relative;overflow:hidden;break-after:page;background:#fff}
header{border-bottom:3px solid #101828;padding-bottom:16px;margin-bottom:26px}.sec{display:block;font-size:24px;font-weight:650;color:#b3261e;margin-bottom:2px}h2{font-size:43px;line-height:1.25;font-weight:760;letter-spacing:-.025em}h3{font-size:27px;font-weight:700;margin-bottom:10px}
.body{flex:1;min-height:0;display:flex;flex-direction:column;justify-content:space-between}footer{display:flex;justify-content:space-between;gap:30px;font-size:20px;color:#5b6472;border-top:1px solid #d5dae1;padding-top:12px;margin-top:20px;line-height:1.35}.pg{font-weight:700}
.cover{background:#0f1b33;color:#fff;padding:80px 84px}.cover .org{font-size:25px;font-weight:650;color:#aebbd3;margin-bottom:30px}.cover h1{font-size:82px;line-height:1.2;font-weight:780;letter-spacing:-.03em}.cover .cs{font-size:32px;color:#d5dcea;margin-top:24px}.cst{display:flex;gap:80px;margin-top:56px}.cst strong{display:block;font-size:50px;font-weight:760;letter-spacing:-.02em}.cst span{font-size:25px;color:#aebbd3}.toc{list-style:none;counter-reset:a;display:grid;grid-template-columns:repeat(4,auto);gap:14px 44px;margin-top:auto;padding-top:28px;border-top:1px solid #3b4b6c;font-size:26px;justify-content:space-between}.toc li{counter-increment:a}.toc li:before{content:counter(a);font-weight:750;color:#ff8a80;margin-right:12px}.cd{margin-top:30px;color:#aebbd3;font-size:24px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:56px}.gap{margin-top:22px}ul{list-style:none}ul li{padding-left:24px;position:relative;margin-bottom:10px}ul li:before{content:"";position:absolute;left:2px;top:17px;width:8px;height:8px;background:#b3261e}
.steps,.flow{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}.flow.five{grid-template-columns:repeat(5,1fr);gap:16px}.steps>div,.flow>div{background:#f2f5f9;padding:22px 24px;border-radius:8px}.steps b{color:#b3261e;font-size:24px}.steps strong,.flow strong{display:block;font-size:31px;margin:4px 0;letter-spacing:-.02em}.steps span,.flow span{font-size:24px;color:#454e5c;line-height:1.4;display:block}.flow b{display:inline-block;width:42px;height:42px;line-height:42px;border-radius:50%%;background:#0f1b33;color:#fff;text-align:center;font-size:24px}.flow strong{margin-top:12px}.five strong{font-size:28px}
.grid4{display:grid;grid-template-columns:1fr 1fr;gap:24px;height:100%%}.kpi{background:#f2f5f9;border-radius:8px;padding:28px 34px;display:flex;flex-direction:column;justify-content:center}.kpi strong{font-size:58px;line-height:1.15;color:#b3261e;letter-spacing:-.03em;font-weight:780;white-space:nowrap}.kpi i{font-style:normal;font-size:25px;color:#454e5c;font-weight:600;letter-spacing:0;margin:0 18px 0 8px}.kpi h3{font-size:30px;margin:10px 0 4px}.kpi p{font-size:25px;color:#454e5c;line-height:1.42}
.t{border-collapse:collapse;width:100%%}.t th{text-align:left;font-size:25px;background:#0f1b33;color:#fff;padding:11px 18px;font-weight:650}.t td{border-bottom:1px solid #d5dae1;padding:11px 18px;line-height:1.38}.t td:first-child{font-weight:650}.t .n{text-align:right;white-space:nowrap}.t .c{text-align:center;border-bottom:1px solid #4a5a7d}.num td{padding:6px 18px}.num th{padding:7px 18px}.dn{color:#1d55b5;font-weight:650}.sm td,.sm th{padding:7px 14px;font-size:25px}.mid td{font-size:24px;padding:14px 14px}.mid th{font-size:23px;padding:11px 14px}.mid td:first-child,.mid td:nth-child(2){white-space:nowrap}.mid b{color:#b3261e;font-size:30px}
.wide{display:grid;grid-template-columns:1020px 1fr;gap:50px}.side{display:flex;flex-direction:column;gap:20px}.big{background:#f2f5f9;border-radius:8px;padding:20px 26px}.big strong{display:block;font-size:54px;color:#b3261e;line-height:1.1}.big span{font-size:25px;color:#454e5c}.side p{font-size:26px}
svg{display:block;width:100%%;height:auto;font-family:inherit}.ax{font-size:22px;fill:#5b6472}.lb{font-size:24px;font-weight:650}.lv{font-size:28px;font-weight:760}.tx{font-size:26px;fill:#101828}.bv{font-size:26px;font-weight:700}.note{background:#f2f5f9;border-radius:8px;padding:18px 26px;margin-top:14px;font-size:26px}
.st{display:grid;grid-template-columns:600px 1fr;gap:46px}.st ul li{margin-bottom:4px}.big4 th:first-child{width:210px}.big4 td,.big4 th{padding:8px 20px}.big4 td{font-size:29px}.big4 b{color:#b3261e}.big4 b.dn{color:#1d55b5}.lg{font-size:31px}.lg h3{font-size:33px;margin-bottom:16px}.lg li{margin-bottom:16px;padding-left:28px}.lg li:before{top:20px}.md{font-size:29px}.md li{margin-bottom:14px}.how3{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}.how3 div{background:#f2f5f9;border-radius:8px;padding:16px 22px}.how3 b{font-size:28px}.how3 p{font-size:24px;color:#454e5c;line-height:1.4}.duo{display:grid;grid-template-columns:1fr 1fr;gap:24px;align-items:start;margin-top:18px}.cond{list-style:none;counter-reset:c;margin-bottom:16px}.cond li{counter-increment:c;padding:7px 0 7px 42px;position:relative;border-bottom:1px solid #e3e7ed;line-height:1.35}.cond li:before{content:counter(c);position:absolute;left:4px;font-weight:760;color:#b3261e}.st p{margin-bottom:14px;line-height:1.42}.chips{display:flex;gap:14px;margin-top:14px}.chips span{background:#f2f5f9;border-radius:8px;padding:10px 20px;font-size:25px;color:#454e5c;flex:1;text-align:center;white-space:nowrap}.chips b{color:#101828}
.menu{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}.menu>div{border:2px solid #0f1b33;border-radius:8px;padding:20px 26px}.menu b{font-size:31px}.menu p{font-size:25px;color:#454e5c;line-height:1.42;margin-top:4px}.url{font-size:34px;font-weight:750;background:#0f1b33;color:#fff;border-radius:8px;padding:16px 28px}.url span{font-size:25px;font-weight:500;color:#cdd6e6;margin-left:16px}
.us{display:grid;grid-template-columns:520px 1fr;gap:40px}.how{padding-left:0;list-style:none}.how li{padding:0 0 18px;font-size:26px;color:#454e5c;line-height:1.42}.how b{display:block;color:#101828;font-size:29px}.read{background:#f2f5f9;border-radius:8px;padding:16px 20px;font-size:25px;line-height:1.45}.shot{border:1px solid #c3cad4;border-radius:8px;overflow:hidden;background:#eef1f6}.shot img{width:100%%;display:block}.pair{display:flex;flex-direction:column;gap:14px}.end{background:#0f1b33;color:#fff;border-radius:8px;padding:20px 28px;margin-top:16px;font-size:27px}"""

if __name__ == '__main__':
    C = build(json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2])
    F = base64.b64encode(open(os.path.join(ROOT, 'static/fonts/PretendardVariable.woff2'), 'rb').read()).decode()
    open(sys.argv[3], 'w', encoding='utf-8').write(f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>한국·미국 주식 팩터 전략의 대규모 검증</title><style>{CSS % F}</style>{"".join(C)}</html>')
    print(len(C), '장')
