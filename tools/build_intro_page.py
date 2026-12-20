"""정적 소개 페이지(site/index.html) 생성 — 2026-12-21. 숫자는 results/v19_bt.json, 선은 실제 코스피 주봉.
실행: python tools/build_intro_page.py site/index.html"""
import json, sys
import pandas as pd
_s = pd.read_parquet('data/research/macro_long_px.parquet')['KOSPI'].dropna()
_s = _s[_s.index >= '2017-06-01'].resample('W-FRI').last().dropna()
d = {'from': str(_s.index[0].date()), 'to': str(_s.index[-1].date()), 'y': (_s / _s.iloc[0]).round(4).tolist()}
bt=json.load(open('results/v19_bt.json'))
SITE='https://stock-dashboard-dmfvhcig7brge7utl7et5r.streamlit.app/'
html=r'''<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>STOCK DASHBOARD — 규칙으로 고르는 주도주</title>
<meta name="description" content="한국·미국 주도주를 하나의 공개 규칙으로 고르고, 실전 성과와 한계를 그대로 보여 주는 대시보드.">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>
:root{--bg:#0b0f17;--panel:#111827;--line:#1f2937;--ink:#e5e7eb;--mute:#8b95a5;--up:#22c55e;--dn:#ef4444;--acc:#60a5fa}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font-family:"Pretendard Variable",Pretendard,system-ui,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased}
.num{font-variant-numeric:tabular-nums;font-feature-settings:"tnum"}
a{color:inherit}
.wrap{max-width:1040px;margin:0 auto;padding:0 20px}
nav{position:sticky;top:0;z-index:5;backdrop-filter:blur(10px);background:rgba(11,15,23,.75);border-bottom:1px solid var(--line)}
nav .wrap{display:flex;align-items:center;justify-content:space-between;height:56px}
.logo{font-weight:800;letter-spacing:.04em;font-size:15px}
.logo i{font-style:normal;color:var(--up)}
.cta{display:inline-flex;align-items:center;gap:8px;background:var(--ink);color:var(--bg);font-weight:700;font-size:14px;padding:10px 16px;border-radius:10px;text-decoration:none;transition:transform .2s ease,box-shadow .2s ease}
.cta:hover{transform:translateY(-1px);box-shadow:0 6px 24px rgba(96,165,250,.25)}
.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
header{padding:72px 0 40px;position:relative;overflow:hidden}
.eyebrow{color:var(--acc);font-size:13px;font-weight:600;letter-spacing:.08em}
h1{font-size:clamp(32px,6vw,56px);line-height:1.15;font-weight:800;letter-spacing:-.02em;margin:14px 0 18px;word-break:keep-all}
h1 em{font-style:normal;background:linear-gradient(90deg,var(--up),var(--acc));-webkit-background-clip:text;background-clip:text;color:transparent}
.lead{color:var(--mute);font-size:clamp(15px,2.2vw,18px);max-width:620px;word-break:keep-all}
.btns{display:flex;gap:10px;flex-wrap:wrap;margin-top:28px}
.hero-chart{margin-top:44px;border:1px solid var(--line);border-radius:16px;background:linear-gradient(180deg,#0f1623,#0b0f17);padding:18px 18px 10px}
.hero-chart .cap{display:flex;justify-content:space-between;color:var(--mute);font-size:12px;margin-bottom:8px;gap:12px;flex-wrap:wrap}
svg{display:block;width:100%;height:auto}
#kline{stroke:var(--acc);stroke-width:1.6;fill:none;stroke-dasharray:var(--len);stroke-dashoffset:var(--len);animation:draw 2.4s cubic-bezier(.4,0,.2,1) .2s forwards}
#karea{fill:url(#g);opacity:0;animation:fade 1s ease 2s forwards}
@keyframes draw{to{stroke-dashoffset:0}}@keyframes fade{to{opacity:1}}
section{padding:56px 0;border-top:1px solid var(--line)}
h2{font-size:clamp(22px,3.6vw,30px);font-weight:800;letter-spacing:-.01em;margin-bottom:10px;word-break:keep-all}
.sub{color:var(--mute);margin-bottom:28px;word-break:keep-all}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;transition:border-color .25s ease,transform .25s ease}
.card:hover{border-color:#334155;transform:translateY(-2px)}
.card .k{color:var(--mute);font-size:12px}
.card .v{font-size:32px;font-weight:800;margin-top:4px;letter-spacing:-.02em}
.card .s{color:var(--mute);font-size:13px;margin-top:6px}
.up{color:var(--up)}.dn{color:var(--dn)}
.rule{display:grid;gap:10px;counter-reset:r}
.rule li{list-style:none;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px 14px 52px;position:relative;word-break:keep-all}
.rule li::before{counter-increment:r;content:counter(r);position:absolute;left:16px;top:14px;width:24px;height:24px;border-radius:7px;background:#1e293b;color:var(--acc);font-size:13px;font-weight:700;display:grid;place-items:center}
.rule b{color:var(--ink)}
.rule span{color:var(--mute);display:block;font-size:14px}
.tabs{display:flex;flex-wrap:wrap;gap:8px}
.tab{border:1px solid var(--line);border-radius:999px;padding:8px 14px;font-size:14px;color:var(--ink);background:var(--panel)}
.honest{background:linear-gradient(180deg,rgba(239,68,68,.06),transparent);border:1px solid rgba(239,68,68,.25);border-radius:14px;padding:20px}
.honest p{color:var(--mute);word-break:keep-all}.honest p+p{margin-top:8px}
footer{border-top:1px solid var(--line);padding:28px 0 48px;color:var(--mute);font-size:12px}
.reveal{opacity:0;transform:translateY(14px);transition:opacity .7s ease,transform .7s ease}
.reveal.in{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}#kline{stroke-dashoffset:0}#karea{opacity:1}.reveal{opacity:1;transform:none}}
@media (max-width:640px){header{padding:48px 0 28px}.card .v{font-size:28px}nav .ghost{display:none}}
</style></head><body>
<nav><div class="wrap"><div class="logo">STOCK<i>·</i>DASHBOARD</div>
<div class="btns" style="margin:0"><a class="cta ghost" href="#rule">규칙 보기</a><a class="cta" href="__SITE__">대시보드 열기 →</a></div></div></nav>
<header><div class="wrap">
<div class="eyebrow reveal">한국 · 미국 주도주 · 공개 규칙</div>
<h1 class="reveal">수익은 시장보다 크게,<br><em>낙폭은 시장보다 작게.</em></h1>
<p class="lead reveal">종목을 감으로 고르지 않습니다. 이익이 늘고 주가가 강한 종목을 하나의 공개 규칙으로 고르고, 실전 계좌의 성과와 규칙의 한계를 그대로 보여 줍니다.</p>
<div class="btns reveal"><a class="cta" href="__SITE__">무료로 대시보드 열기 →</a><a class="cta ghost" href="#honest">한계부터 보기</a></div>
<div class="hero-chart reveal"><div class="cap"><span>코스피 주봉 · __FROM__ = 1.0</span><span class="num">__TO__ 종가 기준 · 출처 KRX(네이버 금융)</span></div>
<svg viewBox="0 0 1000 260" preserveAspectRatio="none" aria-label="코스피 주봉 추이"><defs><linearGradient id="g" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#60a5fa" stop-opacity=".25"/><stop offset="1" stop-color="#60a5fa" stop-opacity="0"/></linearGradient></defs>
<path id="karea"/><path id="kline"/></svg></div>
</div></header>

<section><div class="wrap">
<h2 class="reveal">규칙의 과거 성적</h2>
<p class="sub reveal">한국 · __BS__ ~ __BE__ · 상장폐지 포함 · 수정주가 · 매매비용 0.3% · 측정 __RUN__. 2026-12 데이터 보강 후 재측정 중입니다.</p>
<div class="grid">
<div class="card reveal"><div class="k">연수익(CAGR) · 규칙</div><div class="v num up" data-count="__CAGR__">+__CAGR__%</div><div class="s">같은 기간 코스피 <span class="num">__BMC__%</span></div></div>
<div class="card reveal"><div class="k">최대 낙폭(MDD) · 규칙</div><div class="v num dn" data-count="__MDD__">__MDD__%</div><div class="s">같은 기간 코스피 <span class="num">__BMM__%</span></div></div>
<div class="card reveal"><div class="k">매도 횟수</div><div class="v num" data-count="__SELLS__" data-int="1">__SELLS__</div><div class="s">승률 <span class="num">__WIN__%</span> — 대부분 작게 지고, 소수가 크게 번다</div></div>
</div></div></section>

<section id="rule"><div class="wrap">
<h2 class="reveal">규칙은 한 장입니다</h2>
<p class="sub reveal">실전 규칙 v1.9. 매주 토요일 계획표가 자동으로 나옵니다.</p>
<ol class="rule">
<li class="reveal"><b>시장 먼저</b><span>지수가 5주선 위일 때만 새로 산다. 아래면 쉰다.</span></li>
<li class="reveal"><b>이익이 돌아선 회사</b><span>이번 분기 영업흑자 + 전년 같은 분기 적자 → 흑자 전환.</span></li>
<li class="reveal"><b>주가가 강한 회사</b><span>RS 80 이상(3·6·9·12개월 수익률의 시장 내 백분위), 주가가 5주선 위.</span></li>
<li class="reveal"><b>정해진 비중, 정해진 손절</b><span>최대 10종 · 보유 중 고점 대비 −20% 손절 · 이기는 종목만 단계적으로 불린다.</span></li>
</ol></div></section>

<section><div class="wrap">
<h2 class="reveal">화면 구성</h2>
<p class="sub reveal">톱다운 순서 — 시장 → 왜 → 무엇을 → 이게 맞나 → 내 계좌 → 연구.</p>
<div class="tabs reveal"><span class="tab">🏠 종합</span><span class="tab">🌍 매크로</span><span class="tab">🧭 종목 발굴</span><span class="tab">🔍 종목 분석</span><span class="tab">🛡️ 내 포트폴리오</span><span class="tab">🔬 연구실</span></div>
</div></section>

<section id="honest"><div class="wrap">
<h2 class="reveal">먼저 말해 두는 한계</h2>
<div class="honest reveal">
<p><b style="color:var(--ink)">과거 성적은 미래를 보장하지 않습니다.</b> 위 숫자는 백테스트이며 데이터가 보강될 때마다 다시 잽니다. 바뀐 숫자와 이유는 화면에 그대로 남깁니다.</p>
<p>연구실의 전수 탐색은 규칙 조합 수천 개를 기계적으로 돌린 기록입니다. 조합 대부분은 지수에 집니다 — 그 결과도 지우지 않고 공개합니다.</p>
<p>이 사이트는 매수·매도를 권유하지 않습니다. 규칙과 그 규칙이 낸 결과를 사실로 보여 줄 뿐입니다.</p>
</div></div></section>

<section><div class="wrap" style="text-align:center">
<h2 class="reveal">지금 이번 주 계획을 확인하세요</h2>
<p class="sub reveal">로그인 없이 볼 수 있습니다.</p>
<a class="cta reveal" href="__SITE__">대시보드 열기 →</a></div></section>
<footer><div class="wrap">© 2026 STOCK DASHBOARD · 데이터: KRX·DART·SEC EDGAR·네이버 금융 · 투자 판단의 책임은 본인에게 있습니다.</div></footer>
<script>
(function(){
const Y=__Y__,W=1000,H=260,P=12;const mn=Math.min(...Y),mx=Math.max(...Y);
const x=i=>i/(Y.length-1)*W,y=v=>H-P-(v-mn)/(mx-mn)*(H-2*P);
let d='M'+Y.map((v,i)=>x(i).toFixed(1)+','+y(v).toFixed(1)).join('L');
const L=document.getElementById('kline');L.setAttribute('d',d);
document.getElementById('karea').setAttribute('d',d+'L'+W+','+H+'L0,'+H+'Z');
try{L.style.setProperty('--len',L.getTotalLength())}catch(e){}
const io=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;e.target.classList.add('in');
 e.target.querySelectorAll('[data-count]').forEach(n=>{if(n.dataset.done)return;n.dataset.done=1;const t=+n.dataset.count,int=n.dataset.int,t0=performance.now(),D=1200;
  const step=now=>{const k=Math.min(1,(now-t0)/D),e2=1-Math.pow(1-k,3),v=t*e2;n.textContent=int?Math.round(v).toLocaleString('ko-KR'):(v>0?'+':'')+v.toFixed(2)+'%';if(k<1)requestAnimationFrame(step)};
  if(matchMedia('(prefers-reduced-motion: reduce)').matches){n.textContent=int?t.toLocaleString('ko-KR'):(t>0?'+':'')+t.toFixed(2)+'%'}else requestAnimationFrame(step)});
 io.unobserve(e.target)}),{threshold:.15});
document.querySelectorAll('.reveal').forEach((el,i)=>{el.style.transitionDelay=(i%4)*60+'ms';io.observe(el)});
})();
</script></body></html>'''
rep={'__SITE__':SITE,'__FROM__':d['from'],'__TO__':d['to'],'__Y__':json.dumps(d['y']),'__BS__':bt['start'],'__BE__':bt['end'],'__RUN__':bt['run'],
 '__CAGR__':str(bt['CAGR']),'__MDD__':str(bt['MDD']),'__BMC__':f"{bt['BM_CAGR']:.2f}",'__BMM__':f"{bt['BM_MDD']:.2f}",'__SELLS__':str(bt['sells']),'__WIN__':f"{bt['win']:.1f}"}
for k,v in rep.items(): html=html.replace(k,v)
assert '__' not in html.replace('__init__','') , [l for l in html.split('\n') if '__' in l][:3]
open(sys.argv[1],'w').write(html); print(len(html))
