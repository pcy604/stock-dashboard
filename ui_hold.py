# -*- coding: utf-8 -*-
"""보유 기간별 수익률 — 팩터 구간 × 보유 기간 색 지도(2026-12-28 차니).

팩터마다 기간별 Best·Worst 구간을 대표로 보여 주고, 누르면 모든 구간을 편다(처음에는 양 끝 구간이었으나 한국은 Best 176칸 중 129칸이 양 끝이 아니었다).
수익률 ↔ MDD(보유하는 동안 고점 대비 가장 많이 떨어진 폭의 평균), 동일가중 ↔ 시총 비중, 평균 ↔ 중앙값을 바꿔 볼 수 있다(처음은 수익률 · 동일가중 · 평균, 2026-12-28 차니).
기본은 실제 수익률 그대로. '지수를 이긴 칸만 강조'는 원하는 사람만 켜는 선택 사항이다.
누를 때마다 서버를 다시 돌리지 않도록 강조·펼치기·칸 비교는 브라우저 안에서 끝낸다.
색은 연구실 다른 그림과 같다(한국 + 빨강 / − 파랑 · 미국 + 초록 / − 빨강, ui_exhaustive.COL · NEG). 글자의 부호는 빼고 색으로만 구분한다.
"""
from __future__ import annotations

import json
import os

import streamlit as st

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'research', 'hold_map.json')
SPAN = {1: '1주', 2: '2주', 4: '1개월', 8: '2개월', 13: '3개월', 26: '6개월', 52: '1년', 104: '2년'}
COST = {'KR': 1.0, 'US': .6}                                  # 한 번 사고팔 때(%) — 측정에 쓴 편도 0.5% · 0.3%
INDEX = {'KR': ('코스피', '를'), 'US': ('S&P 500', '을')}
ABOUT = {'KR': '한국은 전체 종목(상장폐지 포함), 2004년부터이며 ROE와 부채비율은 2016년부터입니다.',
         'US': '미국은 시가총액 30억 달러 이상, 2010년부터이며 상장폐지 종목이 빠져 있어 실제보다 높게 나올 수 있습니다.'}

GROUP = {'밸류에이션': ('per', 'psr', 'pbr'), '펀더멘털': ('rev_yoy', 'op_yoy', 'ni_yoy', 'rev_qoq', 'opm', 'roe', 'oi_g', 'debt'), '기술적 지표': ()}     # 앞의 둘에 없으면 기술적 지표


@st.cache_data(ttl=3600, show_spinner=False, max_entries=1)
def _load(mtime: float) -> dict:
    with open(PATH, encoding='utf-8') as f:
        return json.load(f)


def _gap(a: str, b: str) -> str:
    """잇달아 빠진 구간의 이름 — '60~65' … '95~100' → '60~100'."""
    if a == b or '~' not in a:
        return a if a == b else f'{a} · {b}'
    lo = a.split('~')[0]
    return f'{lo} 이상' if b.endswith('이상') else f"{lo}~{b.split('~')[-1]}"


def group(f: str) -> str:
    return next((g for g, x in GROUP.items() if f in x), '기술적 지표')


def rows(EX, mk: str, m: dict) -> list:
    """[팩터, 구간, 종류(0 측정 · 2 종목이 적어 뺀 구간), 동일가중 수익률, 같은 주의 지수, 시총 비중 수익률, 같은 순서로 MDD 셋, 그리고 중앙값으로 다시 여섯]. 묶음(밸류에이션 → 펀더멘털 → 기술적 지표) 순서."""
    out = []
    for f, got in sorted(m['f'].items(), key=lambda x: list(GROUP).index(group(x[0]))):
        lab = [str(v) for v in EX._band_labels(f, plan={'KR': 'p3', 'US': 'p4'}[mk]).values()]
        few, nm = [], EX._fname(f)
        for j in range(len(lab) + 1):
            if j < len(lab) and str(j) not in got:
                few.append(j)
                continue
            if few:
                out.append([nm, _gap(lab[few[0]], lab[few[-1]]), 2])
                few = []
            if j < len(lab):
                out.append([nm, lab[j], 0, *got[str(j)]])
    return out


HTML = '''<div class="card"><div class="bar"><div class="seg" role="group" aria-label="시장"></div><div class="seg" role="group" aria-label="표시할 값"><button data-d="0">수익률</button><button data-d="1">MDD</button></div><div class="seg wt" role="group" aria-label="비중"><button data-w="0">동일가중</button><button data-w="1">시총 비중</button></div><div class="seg" role="group" aria-label="대푯값"><button data-a="0">평균</button><button data-a="1">중앙값</button></div>
<label><input type="checkbox" role="switch" class="beat"><span class="bt"></span></label>
<span class="key"><span class="up"><i></i>+</span><i class="dn"></i>−</span></div>
<div class="say" role="status"></div>
<div class="two"><div class="scroll"><table class="map"><thead></thead><tbody></tbody></table></div></div></div>'''

CSS = '''
:host{display:block;color:#111827;font-family:inherit}.card{background:#fff;border-radius:12px;padding:10px 14px 14px}*{box-sizing:border-box;min-width:0}
.bar{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}
.seg{display:flex;width:max-content;border:1px solid #d1d5db;border-radius:8px;overflow:hidden}.seg:empty{display:none}
.seg button{font:600 14px/1 inherit;font-family:inherit;min-height:36px;padding:0 14px;border:0;background:none;color:#4b5563;cursor:pointer}.seg button[aria-pressed=true]{background:#2453c8;color:#fff}
label{display:flex;gap:8px;align-items:center;min-height:40px;cursor:pointer;font-weight:600;font-size:14px}
input{appearance:none;width:40px;height:24px;border-radius:12px;background:#8b94a1;margin:0;position:relative;cursor:pointer;flex:none}
input::after{content:"";position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;background:#fff}input:checked{background:#2453c8}input:checked::after{left:19px}
:focus-visible{outline:3px solid #2453c8;outline-offset:1px}
.key{font-weight:700;font-size:14px}.key i{display:inline-block;width:18px;height:12px;border-radius:3px;margin:0 5px 0 0;vertical-align:-1px}.key .up{margin-right:12px}.key .up[hidden]{display:none}
.say{margin:4px 0 8px;padding:7px 12px;border-radius:8px;background:#f3f4f6;font-size:14px;line-height:1.45;font-variant-numeric:tabular-nums}
.two{display:flex;gap:28px;align-items:flex-start}.scroll{flex:0 1 658px;overflow-x:auto}
table{border-collapse:separate;font-variant-numeric:tabular-nums}.map{table-layout:fixed;border-spacing:1px;width:658px}
th{font-weight:600;color:#4b5563;font-size:12.5px;padding:0;text-align:center;white-space:nowrap}
.f,.b{position:sticky;z-index:1;background:#fff;text-align:left}.f{left:0;width:114px;vertical-align:top;padding-right:6px;white-space:normal;word-break:keep-all;color:#111827;font-size:13px;line-height:1.25}.b{left:114px;width:132px;font-size:12.5px;font-weight:500}
.f>*{display:block;padding:4px 0}.fx{all:unset;display:block;cursor:pointer;padding:4px 0}.fx em{font-style:normal;color:#2453c8;font-size:12px;white-space:nowrap}
td{padding:0}.map td button{all:unset;box-sizing:border-box;display:block;width:100%;height:25px;line-height:25px;text-align:center;border-radius:3px;cursor:pointer;font-size:12.5px;font-weight:600}
.map td button.off{background:#f3f4f6!important;color:#6b7280!important;font-weight:450}.map td button.sel{box-shadow:inset 0 0 0 2px #111827}
.map button:focus-visible{outline:3px solid #2453c8;outline-offset:0}
.few{font-size:12px;color:#4b5563;background:#f3f4f6;border-radius:3px;height:25px;padding:0 8px}.gap td{height:2px}.g th{text-align:left;padding:12px 0 4px;border-bottom:2px solid #111827}.g span{position:sticky;left:0;font-size:14px;font-weight:700;color:#111827}
.bw .b b{display:inline-block;width:37px;color:#111827}.bw .b i{font-style:normal;color:#6b7280;font-size:11.5px}.w>*{padding-bottom:7px}
@media(max-width:600px){.card{padding:8px 10px 12px}.map{width:510px}.f{width:74px;font-size:12px}.b{left:74px;width:116px;font-size:12px}.bw .b b{width:34px}.map td button{height:28px;line-height:28px;font-size:12px}}
'''

JS = r'''
export default function({data,parentElement:R}){
 const D=data.m,P=data.span,$=q=>R.querySelector(q),S=R._hold||(R._hold={m:0,w:0,d:0,a:0,beat:false,open:new Set(data.open||[]),sel:null});
 if(S.m>=D.length)S.m=0;
 const hex=(v,mx)=>{const x=Math.max(-1,Math.min(1,S.d?-Math.max(0,(-v-mx[0])/(mx[1]-mx[0]||1)):v/mx[1])),a=D[S.m].hue[x<0||S.d?1:0],k=.1+Math.abs(x)**.9*.78,c=a.map(y=>Math.round(250+(y-250)*k));return[`rgb(${c})`,lum(c)<.2?'#fff':'#111827']};      // 부호 색 — 한국 +빨강 −파랑 · 미국 +초록 −빨강
 const lum=c=>c.reduce((s,v,i)=>{v/=255;return s+[.2126,.7152,.0722][i]*(v<=.03928?v/12.92:((v+.055)/1.055)**2.4)},0);
 const f=v=>(v<0?'−':'')+Math.abs(v).toFixed(1)+'%',esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 const key=r=>r[0]+'|'+r[1],win=(r,i)=>r[3][i]!=null&&r[3][i]>r[4][i];
 function draw(){
  const M0=D[S.m],dd=!!S.d,M={...M0,avg:M0.avg[S.a][S.d][S.w],idx:M0.idx[S.a][S.d],rows:M0.rows.map(r=>r[2]===2?r:[r[0],r[1],r[2],r[3+6*S.a+3*S.d+2*S.w],r[4+6*S.a+3*S.d]])},ix=esc(M.ix),real=M.rows.filter(r=>r[2]<2),names=[...new Set(M.rows.map(r=>r[0]))],cnt=n=>real.filter(r=>r[0]===n).length,
   pick=(L,d)=>P.map((_,i)=>L.filter(r=>r[3][i]!=null).reduce((a,b)=>!a||d*(b[3][i]-a[3][i])>0?b:a,null));
  const mx=P.map((_,i)=>{const a=real.map(r=>Math.abs(r[3][i]??0)).sort((x,y)=>x-y);return[a[Math.floor(a.length*.03)]||0,a[Math.floor(a.length*.97)]||1]});      // MDD 는 모두 − 라서 가장 덜 떨어진 칸이 가장 옅도록 [작은 값, 큰 값] 사이로 편다
  const main=B=>{const c={};B.forEach(r=>{if(r)c[r[1]]=(c[r[1]]||0)+1});const k=Object.keys(c).sort((x,y)=>c[y]-c[x]);return esc(k[0]||'')+(k.length>1?` <i>외 ${k.length-1}</i>`:'')};      // 여덟 기간에서 가장 자주 나온 구간 · 외 n = 다른 구간이 나온 가짓수
  const cell=(v,i,off,id,t,sub='')=>{if(v==null)return'<td></td>';const[b,k]=hex(v,mx[i]);return`<td><button ${id} ${sub?`title="${sub}"`:""} class="${off?'off':''}" style="background:${b};color:${k}" aria-label="${t} ${sub} ${P[i]} ${f(v)}">${Math.abs(v).toFixed(1)}</button></td>`};
  $('.map thead').innerHTML='<tr><th class="f"></th><th class="b"></th>'+P.map(p=>`<th>${p}</th>`).join('')+'</tr>';
  let h='';[['전 종목',M.avg],[ix,M.idx]].forEach(([n,a])=>{h+=`<tr><th class="f" colspan="2" scope="row"><span>${n}</span></th>${a.map((v,i)=>cell(v,i,false,'',n)).join('')}</tr>`});h+='<tr class="gap"><td colspan="10"></td></tr>';
  let n=0,w=0,net=0,G='';
  names.forEach(nm=>{const a=esc(nm),o=S.open.has(nm),L=real.filter(r=>r[0]===nm),all=o?M.rows.filter(r=>r[0]===nm):[];
   if(M.group[nm]!==G){G=M.group[nm];h+=`<tr class="g"><th colspan="10" scope="colgroup"><span>${esc(G)}</span></th></tr>`}
   [['Best',pick(L,1)],['Worst',pick(L,-1)]].forEach(([t,B],k)=>{h+=`<tr class="bw${k?' w':''}">`+(k?'':`<th class="f" scope="rowgroup" rowspan="${2+all.length}"><button class="fx" data-f="${a}" aria-expanded="${o}">${a} <em>${o?'접기 ▴':cnt(nm)+'개 ▾'}</em></button></th>`)+`<th class="b" scope="row"><b>${t}</b> ${main(B)}</th>`;
    B.forEach((r,i)=>{if(!r){h+='<td></td>';return}const x=win(r,i);n++;w+=x;net+=r[3][i]-M.cost>r[4][i];h+=cell(r[3][i],i,S.beat&&!x,`data-k="${esc(key(r))}" data-t="${t}" data-i="${i}"`,a+' '+t,esc(r[1]))});h+='</tr>'});
   all.forEach(r=>{const l=esc(r[1]);h+=`<tr><th class="b" scope="row">${l}</th>`;
    if(r[2]===2){h+=`<td colspan="8" class="few">해당 종목이 평균 ${data.few}개 미만이라 표시하지 않습니다.</td></tr>`;return}
    P.forEach((_,i)=>{h+=cell(r[3][i],i,S.beat&&!win(r,i),`data-k="${esc(key(r))}" data-t="" data-i="${i}"`,a+' '+l)});h+='</tr>'})});
  $('.map tbody').innerHTML=h;$('.beat').checked=S.beat;R.querySelectorAll('[data-w]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.w===S.w));R.querySelectorAll('[data-d]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.d===S.d));R.querySelectorAll('[data-a]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.a===S.a));$('.up').hidden=dd;[['.up i',0],['.dn',1]].forEach(([q,k])=>{$(q).style.background=`rgb(${M0.hue[k]})`});$('.bt').textContent=dd?'지수보다 덜 떨어진 칸만 강조':'지수를 이긴 칸만 강조';
  $('.bar .seg').innerHTML=D.length>1?D.map((m,i)=>`<button data-m="${i}" aria-pressed="${i===S.m}">${m.name}</button>`).join(''):'';
  const i=S.sel&&S.sel[1],s=S.sel&&real.find(r=>key(r)===S.sel[0]);
  $('.say').textContent=s&&s[3][i]!=null?`${s[0]} ${s[1]}, ${P[i]} 보유: ${S.a?'중앙값':'평균'} ${dd?'MDD ':''}${f(s[3][i])} · 같은 기간 ${M.ix} ${f(s[4][i])} · ${dd?(win(s,i)?'지수보다 덜 떨어짐':'지수보다 더 떨어짐'):'지수 '+(win(s,i)?'상회':'하회')}`
   :S.beat&&dd?`${M.ix}보다 덜 떨어진 Best·Worst 칸 ${n}개 중 ${w}개`:S.beat?`${M.ix}${M.jo} 이긴 Best·Worst 칸 ${n}개 중 ${w}개 · 매매 비용까지 빼면 ${net}개`:(S.a?'중앙값은 매주 매수한 결과를 줄 세웠을 때 가운데 값입니다. ':'')+(dd?`MDD는 보유하는 동안 고점에서 가장 많이 떨어진 폭의 ${S.a?'중앙값':'평균'}입니다. 가장 덜 떨어진 구간이 Best, 가장 많이 떨어진 구간이 Worst입니다. `:'팩터마다 그 기간의 수익률이 가장 높은 구간(Best)과 가장 낮은 구간(Worst)입니다. ')+'\'외\'는 기간에 따라 다른 구간이 나온다는 뜻이며, 칸을 누르면 그 구간이 표시됩니다.';
  if(s)$(`[data-k="${CSS.escape(S.sel[0])}"][data-t="${S.sel[2]}"][data-i="${i}"]`)?.classList.add('sel');
 }
 const click=e=>{const t=e.target.closest('button');if(!t)return;const d=t.dataset;let back;
  if(d.a!=null){S.a=+d.a;S.sel=null;back=`[data-a="${d.a}"]`}
  else if(d.d!=null){S.d=+d.d;S.sel=null;back=`[data-d="${d.d}"]`}
  else if(d.w!=null){S.w=+d.w;S.sel=null;back=`[data-w="${d.w}"]`}
  else if(d.m!=null){S.m=+d.m;S.sel=null;back=`[data-m="${d.m}"]`}
  else if(d.f!=null){S.open.has(d.f)?S.open.delete(d.f):S.open.add(d.f);back=`[data-f="${CSS.escape(d.f)}"]`}
  else if(d.k!=null){const s=[d.k,+d.i,d.t];S.sel=S.sel&&S.sel+''===s+''?null:s;back=`[data-k="${CSS.escape(d.k)}"][data-t="${d.t}"][data-i="${d.i}"]`}
  else return;draw();$(back)?.focus({preventScroll:true})};
 const flip=e=>{if(!e.target.matches('.beat'))return;S.beat=e.target.checked;S.sel=null;draw()};
 R.addEventListener('click',click);R.addEventListener('change',flip);draw();
 return()=>{R.removeEventListener('click',click);R.removeEventListener('change',flip)};
}
'''


def payload(EX, mkts: list, d: dict, only: str = '') -> dict:
    d = dict(d, **{m: dict(d[m], f={only: d[m]['f'][only]}) for m in mkts if m in d and only in d[m]['f']})
    M = [dict(name=EX.MK[m], hue=[[int(c[m][i:i + 2], 16) for i in (1, 3, 5)] for c in (EX.COL, EX.NEG)], ix=INDEX[m][0], jo=INDEX[m][1], cost=COST[m], group={EX._fname(f): group(f) for f in d[m]['f']}, avg=[[[d[m]['avg'], d[m]['avg_w']], [d[m]['mdd'], d[m]['mdd_w']]], [d[m]['med'][:2], d[m]['med'][2:]]], idx=[[d[m]['idx'], d[m]['idx_mdd']], d[m]['idx_med']], rows=rows(EX, m, d[m])) for m in mkts if m in d]
    return dict(m=M, span=[SPAN[w] for w in d['weeks']], few=d['few'], open=[EX._fname(only)] if only else [])


def render(EX, mkts: list, tsrc, only: str = ''):
    """only = 팩터 하나만, 모든 구간을 펼쳐서."""
    if not os.path.exists(PATH):
        st.info('보유 기간별 수익률 자료가 없습니다.')
        return
    d = _load(os.path.getmtime(PATH))
    ms = [m for m in mkts if m in d and (not only or only in d[m]['f'])]
    if not ms:
        st.info('이 팩터는 보유 기간별로 측정한 자료가 없습니다.')
        return
    st.markdown('**보유 기간별 수익률·MDD(%)** — 구간에 드는 종목을 주 첫 거래일 시가에 전부 매수하고 해당 기간 뒤에 매도한 결과입니다. 매주 매수한 결과들의 평균이나 중앙값으로 볼 수 있습니다.')
    st.components.v2.component('hold_map', html=HTML, css=CSS, js=JS)(data=payload(EX, ms, d, only), key='exh_hold_' + '_'.join(ms + [only] * bool(only)))
    st.caption('배당을 포함합니다. 동일가중은 종목마다 같은 금액, 시총 비중은 매수 시점의 시가총액에 비례한 금액입니다. 시총 비중은 구간에서 가장 큰 종목 하나가 보통 한국 26%, 미국 19%를 차지합니다. 지수는 같은 주끼리 비교했습니다. MDD는 매주 첫 거래일 시가로 재어 주중에 더 떨어진 폭은 빠져 있고, 가장 심했던 한 번이 아니라 매주 매수한 결과의 평균 또는 중앙값입니다. 1주의 MDD 중앙값이 0인 구간은 절반이 넘는 주에 떨어지지 않았다는 뜻입니다. 표의 수익률은 매매 비용을 빼기 전이며, 한 번 사고팔 때 비용은 '
               + ' · '.join(f'{EX.MK[m]} {COST[m]}%' for m in ms) + '로 계산했습니다. ' + ' '.join(ABOUT[m] for m in ms)
               + ' 위에서 고른 기간과 최소 매도 건수는 이 표에 적용되지 않습니다. 과거 성적이며 앞으로의 수익을 뜻하지 않습니다.')
    tsrc('보유 기간별 수익률 측정', asof=d['asof'])
