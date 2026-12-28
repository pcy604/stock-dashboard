# -*- coding: utf-8 -*-
"""보유 기간별 수익률 — 팩터 구간 × 보유 기간 색 지도(2026-12-28 차니).

기본은 실제 수익률 그대로. '지수를 이긴 칸만 강조'는 원하는 사람만 켜는 선택 사항이다.
누를 때마다 서버를 다시 돌리지 않도록 강조·펼치기·칸 비교는 브라우저 안에서 끝낸다.
색은 연구실 다른 그림과 같다(+ 파랑 / − 주황). 글자의 부호는 빼고 색으로만 구분한다.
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


def rows(EX, mk: str, m: dict) -> list:
    """[팩터, 구간, 종류(1 양 끝 · 0 사이 · 2 종목이 적어 뺀 구간), 수익률, 같은 주의 지수]."""
    out = []
    for f, got in m['f'].items():
        lab = [str(v) for v in EX._band_labels(f, plan={'KR': 'p3', 'US': 'p4'}[mk]).values()]
        have = [j for j in range(len(lab)) if str(j) in got]
        real = [j for j in have if lab[j] not in ('적자', '자본잠식')] or have
        few, nm = [], EX._fname(f)
        for j in range(len(lab) + 1):
            if j < len(lab) and str(j) not in got:
                few.append(j)
                continue
            if few:
                out.append([nm, _gap(lab[few[0]], lab[few[-1]]), 2])
                few = []
            if j < len(lab):
                out.append([nm, lab[j], int(j in (real[0], real[-1])), *got[str(j)]])
    return out


HTML = '''<div class="card"><div class="bar"><div class="seg" role="group" aria-label="시장"></div>
<label><input type="checkbox" role="switch" class="beat">지수를 이긴 칸만 강조</label></div>
<div class="say" role="status"></div>
<div class="key"><span><i style="background:#4f86e0"></i>+</span><span><i style="background:#e08a3c"></i>−</span></div>
<div class="scroll"><table><thead></thead><tbody></tbody></table></div></div>'''

CSS = '''
:host{display:block;color:#111827;font-family:inherit}.card{background:#fff;border-radius:12px;padding:12px 14px}*{box-sizing:border-box;min-width:0}
.bar{display:flex;flex-wrap:wrap;gap:4px 20px;align-items:center}
.seg{display:flex;border:1px solid #d1d5db;border-radius:8px;overflow:hidden}.seg:empty{display:none}
.seg button{font:600 15px/1 inherit;font-family:inherit;min-height:44px;padding:0 18px;border:0;background:none;color:#4b5563;cursor:pointer}.seg button[aria-pressed=true]{background:#2453c8;color:#fff}
label{display:flex;gap:9px;align-items:center;min-height:44px;cursor:pointer;font-weight:600;font-size:15px}
input{appearance:none;width:44px;height:26px;border-radius:13px;background:#8b94a1;margin:0;position:relative;cursor:pointer;flex:none}
input::after{content:"";position:absolute;left:3px;top:3px;width:20px;height:20px;border-radius:50%;background:#fff}input:checked{background:#2453c8}input:checked::after{left:21px}
:focus-visible{outline:3px solid #2453c8;outline-offset:2px}
.say{margin:6px 0 10px;padding:11px 14px;border-radius:8px;background:#f3f4f6;font-size:15px;line-height:1.5;font-variant-numeric:tabular-nums}
.key{display:flex;gap:16px;font-weight:700;margin:0 0 4px}.key i{display:inline-block;width:24px;height:14px;border-radius:3px;margin-right:7px;vertical-align:-1px}
.scroll{overflow-x:auto;padding-bottom:4px}table{table-layout:fixed;border-collapse:separate;border-spacing:2px;width:100%;max-width:980px;min-width:560px}
th{font-size:14px;font-weight:600;color:#4b5563;padding:4px 0;text-align:center;white-space:nowrap}
.name{text-align:left;padding-right:8px;font-size:14px;line-height:1.3;background:#fff;width:190px;position:sticky;left:0;z-index:1;white-space:normal;word-break:keep-all;overflow-wrap:anywhere}
.name b{display:block;font-size:15px;color:#111827}.name span{font-weight:500}
.fx{all:unset;display:block;cursor:pointer;padding:5px 0 4px}.fx em{font-style:normal;font-size:13px;font-weight:600;color:#2453c8;text-decoration:underline;text-underline-offset:3px}.fx:focus-visible{outline:3px solid #2453c8}
td{padding:0}td button{all:unset;box-sizing:border-box;display:block;width:100%;height:36px;line-height:36px;text-align:center;border-radius:4px;cursor:pointer;font-size:15px;font-weight:620;font-variant-numeric:tabular-nums}
td button.off{background:#f3f4f6!important;color:#6b7280!important;font-weight:450}td button.sel{box-shadow:inset 0 0 0 2px #111827}td button:focus-visible{outline:3px solid #2453c8;outline-offset:1px}
.few{font-size:13px;color:#4b5563;background:#f3f4f6;border-radius:4px;height:32px;padding:0 12px}tr.gap td{height:8px}
@media(max-width:600px){.card{padding:10px}.name{width:112px}.name b{font-size:14px}table{min-width:530px}}
'''

JS = r'''
export default function({data,parentElement:R}){
 const D=data.m,P=data.span,$=q=>R.querySelector(q),S=R._hold||(R._hold={m:0,beat:false,open:new Set(),sel:null});
 if(S.m>=D.length)S.m=0;
 const hex=(v,mx)=>{const x=Math.max(-1,Math.min(1,v/mx)),a=x<0?[190,88,10]:[28,84,190],k=.1+Math.abs(x)**.9*.78,c=a.map(y=>Math.round(248+(y-248)*k));return[`rgb(${c})`,k>.6?'#fff':'#111827']};
 const f=v=>(v<0?'−':'')+Math.abs(v).toFixed(1)+'%',esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 function draw(){
  const M=D[S.m],ix=esc(M.ix),rows=M.rows.filter(r=>r[2]===1||S.open.has(r[0])),cnt=n=>M.rows.filter(r=>r[0]===n&&r[2]<2).length,real=M.rows.filter(r=>r[2]<2),win=(r,i)=>r[3][i]!=null&&r[3][i]>r[4][i];
  const mx=P.map((_,i)=>{const a=real.map(r=>Math.abs(r[3][i]??0)).sort((x,y)=>x-y);return a[Math.floor(a.length*.97)]||1});
  const cell=(v,i,off,id,t)=>{if(v==null)return'<td></td>';const[b,k]=hex(v,mx[i]);return`<td><button ${id} class="${off?'off':''}" style="background:${b};color:${k}" aria-label="${t} ${P[i]} ${f(v)}">${Math.abs(v).toFixed(1)}</button></td>`};
  $('thead').innerHTML='<tr><th class="name"></th>'+P.map(p=>`<th>${p}</th>`).join('')+'</tr>';
  let h='';[['전 종목 평균',M.avg],[ix,M.idx]].forEach(([n,a])=>{h+=`<tr><th class="name" scope="row"><b>${n}</b></th>${a.map((v,i)=>cell(v,i,false,'',n)).join('')}</tr>`});h+='<tr class="gap"><td colspan="9"></td></tr>';
  let n=0,w=0,net=0,prev='';
  rows.forEach((r,q)=>{const a=esc(r[0]),l=esc(r[1]),o=S.open.has(r[0]);
   h+=`<tr><th class="name" scope="row">${r[0]===prev?'':cnt(r[0])>2?`<button class="fx" data-f="${a}" aria-expanded="${o}"><b>${a}</b><em>${o?'접기':cnt(r[0])+'개 구간 펼치기'}</em></button>`:`<b>${a}</b>`}<span>${l}</span></th>`;prev=r[0];
   if(r[2]===2){h+=`<td colspan="8" class="few">해당 종목이 평균 ${data.few}개 미만이라 표시하지 않습니다.</td></tr>`;return}
   for(let i=0;i<P.length;i++){const v=r[3][i],x=win(r,i);if(v!=null){n++;w+=x;net+=v-M.cost>r[4][i]}h+=cell(v,i,S.beat&&!x,`data-q="${q}" data-i="${i}"`,a+' '+l)}h+='</tr>'});
  $('tbody').innerHTML=h;$('.beat').checked=S.beat;
  $('.seg').innerHTML=D.length>1?D.map((m,i)=>`<button data-m="${i}" aria-pressed="${i===S.m}">${m.name}</button>`).join(''):'';
  const s=S.sel&&rows[S.sel[0]],i=S.sel&&S.sel[1];
  $('.say').textContent=s&&s[2]<2&&s[3][i]!=null?`${s[0]} ${s[1]}, ${P[i]} 보유: 평균 ${f(s[3][i])} · 같은 기간 ${M.ix} ${f(s[4][i])} · 지수 ${win(s,i)?'상회':'하회'}`
   :S.beat?`${M.ix}${M.jo} 이긴 칸 ${n}개 중 ${w}개 · 매매 비용까지 빼면 ${net}개`:'가장 낮은 구간과 높은 구간만 표시했습니다. 팩터를 누르면 사이 구간이 펼쳐지고, 칸을 누르면 지수와 비교됩니다.';
  if(s)$(`[data-q="${S.sel[0]}"][data-i="${i}"]`)?.classList.add('sel');
 }
 const click=e=>{const t=e.target.closest('button');if(!t)return;const d=t.dataset;let back;
  if(d.m!=null){S.m=+d.m;S.sel=null;back=`[data-m="${d.m}"]`}
  else if(d.f!=null){S.open.has(d.f)?S.open.delete(d.f):S.open.add(d.f);S.sel=null;back=`[data-f="${CSS.escape(d.f)}"]`}
  else if(d.q!=null){const s=[+d.q,+d.i];S.sel=S.sel&&S.sel+''===s+''?null:s;back=`[data-q="${d.q}"][data-i="${d.i}"]`}
  else return;draw();$(back)?.focus({preventScroll:true})};
 const flip=e=>{if(!e.target.matches('.beat'))return;S.beat=e.target.checked;S.sel=null;draw()};
 R.addEventListener('click',click);R.addEventListener('change',flip);draw();
 return()=>{R.removeEventListener('click',click);R.removeEventListener('change',flip)};
}
'''


def payload(EX, mkts: list, d: dict) -> dict:
    M = [dict(name=EX.MK[m], ix=INDEX[m][0], jo=INDEX[m][1], cost=COST[m], avg=d[m]['avg'], idx=d[m]['idx'], rows=rows(EX, m, d[m])) for m in mkts if m in d]
    return dict(m=M, span=[SPAN[w] for w in d['weeks']], few=d['few'])


def render(EX, mkts: list, tsrc):
    if not os.path.exists(PATH):
        st.info('보유 기간별 수익률 자료가 없습니다.')
        return
    d = _load(os.path.getmtime(PATH))
    ms = [m for m in mkts if m in d]
    st.markdown('**보유 기간별 수익률(%)** — 구간에 드는 종목을 주 첫 거래일 시가에 전부 매수하고 해당 기간 뒤에 매도했을 때의 평균입니다.')
    st.components.v2.component('hold_map', html=HTML, css=CSS, js=JS)(data=payload(EX, ms, d), key='exh_hold_' + '_'.join(ms))
    st.caption('종목마다 같은 금액으로 매주 매수한 결과의 평균이며 배당을 포함합니다. 지수는 같은 주끼리 비교했습니다. 표의 수익률은 매매 비용을 빼기 전이며, 한 번 사고팔 때 비용은 '
               + ' · '.join(f'{EX.MK[m]} {COST[m]}%' for m in ms) + '로 계산했습니다. ' + ' '.join(ABOUT[m] for m in ms)
               + ' 위에서 고른 기간과 최소 매도 건수는 이 표에 적용되지 않습니다. 과거 성적이며 앞으로의 수익을 뜻하지 않습니다.')
    tsrc('보유 기간별 수익률 측정', asof=d['asof'])
