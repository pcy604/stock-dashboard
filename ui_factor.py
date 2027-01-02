"""연구실 맨 위 — 팩터와 수익률의 관계(2027-01-01 차니 "저 안을 수익률로 표현하고 재현성과 반복성", "각 팩터의 특정 구간에 대해 평가해야 더 올바른 평가").

팩터마다 전체 종목 평균을 가장 크게 웃돈 구간 하나를 골라 보유 기간별 수익률, 반복성(평균을 웃돈 해), 재현성(평균을 웃돈 시총 구간·시장)을 나란히 보인다.
줄을 누르면 구간별·연도별·집단별 막대가 펼쳐지고, 구간 막대를 누르면 그 구간이 아래 전략 성과의 조건으로 들어간다. 자료는 research/lab_rules/corr.py 가 매주 다시 만든다.
"""
from __future__ import annotations

import streamlit as st

HOLD = (4, 13, 26, 52)
GROUP = {'1000 3000': '0.1~0.3조', '3000 6000': '0.3~0.6조', '6000 10000': '0.6~1조', '10000 100000': '1~10조', '100000 1e12': '10조 초과', 'KOSPI': '코스피', 'KOSDAQ': '코스닥',
         '3 10': '3~10억 달러', '10 30': '10~30억 달러', '30 100': '30~100억 달러', '100 1e12': '100억 달러 초과'}


def wins(v: list) -> list:
    """[평균을 웃돈 수, 잰 수]"""
    v = [x for x in v if x is not None]
    return [sum(x > 0 for x in v), len(v)]


def pick(rows: list, k: int, ok: bool, fs) -> tuple:
    """팩터마다 평균을 가장 크게 웃돈 구간 하나(k = 보유 기간 차례)를 큰 순서로. 8년을 채우지 못한 구간은 뺀다. ok = 기준 통과 구간만 — 하나도 없으면 모든 구간으로 넓힌다."""
    L = sorted((x for x in rows if x['f'] in fs and (x['n'] or 0) >= 5 and (x['x'][k] or 0) > 0 and wins(x['w'][k])[1] >= 8), key=lambda x: -x['x'][k])
    P = [x for x in L if x['ok']] if ok else []
    o = {}
    for x in P or L:
        o.setdefault(x['f'], x)
    return list(o.values()), bool(P)


def payload(U, F, d: dict, mkts: list, h: int, ok: bool, pk: list, g: str | None, on: list) -> dict:
    k = HOLD.index(h)
    out = []
    for m in mkts:
        D = d[m]
        fs = pk or (F.GROUPS[g] if g else [x for x in F.NM if x != 'rs'])
        R = [x for x in D['rows'] if x['f'] in F.NM and x['x'][k] is not None and (x['n'] or 0) >= 5]
        if len(pk) == 1:                                      # 하나를 고르면 그 팩터의 모든 구간을 낮은 쪽부터
            L, passed = [x for x in R if x['f'] == pk[0]], False
        elif pk:                                              # 둘 이상이면 고른 팩터를 빠짐없이 — 평균보다 못했어도 가장 나은 구간 하나씩
            L, passed = sorted((max(v, key=lambda x: x['x'][k]) for f in pk if (v := [x for x in R if x['f'] == f])), key=lambda x: -x['x'][k]), False
        else:
            L, passed = pick(R, k, ok, fs)
        B = {}
        for x in R:
            if any(x['f'] == y['f'] for y in L):
                B.setdefault(x['f'], []).append(x)
        out.append(dict(m=m, name=U._mn(m), span=f"{D['start'][:7]}~{D['end'][:7]}", col=[U.COL[m], U.NEG[m]], avg=D['avg'], years=[str(y)[2:] for y in D['years']], groups=[GROUP[q] for q in D['groups']],
                        names={q: F.NM[q][0] for q in B}, cat=[q for q in B if q in ('sector', 'board', 'ma', '신호')], passed=passed, want=ok and not pk,
                        bins={q: [dict(b=x['b'], t=F._bin_txt(q, x['b']).replace('순위 ', ''), a=x['a'], x=x['x'], s=x['s'][k], n=round(x['n']), ok=x['ok'], w=x['w'][k], g=x['g'][k]) for x in v] for q, v in B.items()},
                        list=[[x['f'], B[x['f']].index(x)] for x in L]))
    return dict(m=out, k=k, hold=list(HOLD), on=on, one=len(pk) == 1)


CSS = '''
:host{display:block;color:#1b2333;font-family:inherit;container-type:inline-size}*{box-sizing:border-box;min-width:0}
.g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.g.one{grid-template-columns:minmax(0,1fr)}
.card{background:#fff;border-radius:12px;padding:12px}.t{margin-bottom:5px;color:#4b5568;font-size:13px}.t b{color:#1b2333;font-size:14.5px;margin-right:5px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th{font-weight:500;color:#5f6878;font-size:12px;text-align:left;padding:3px;white-space:nowrap}
td{padding:0 3px;height:28px;font-size:13px;border-top:1px solid #eef0f4;white-space:nowrap}.n{text-align:right}.g1 th{padding-bottom:0;color:#3a4560;font-weight:600}.g1 small{font-weight:400;color:#5f6878;margin-left:4px;font-size:11.5px}
th.s div{display:flex;justify-content:space-between;width:92px}.st{display:flex;gap:1px;width:92px;height:17px}.st i{flex:1;border-radius:2px}.st i.me{outline:1.5px solid #1b2333;z-index:1;position:relative}
.n small{display:inline-block;width:33px;text-align:right;font-size:11px}.n b{font-weight:650}.av td{color:#5f6878;background:#f7f8fb}.av .n span{padding-right:33px}
.r{cursor:pointer}.r:hover td{background:#f5f7fc}.on td,.on:hover td{background:#e9eefb}.nm{all:unset;cursor:pointer;display:block;overflow:hidden;text-overflow:ellipsis}.nm em{font-style:normal;color:#5f6878;margin-right:5px}.nm b{font-weight:650}
:focus-visible{outline:3px solid #2453c8!important;outline-offset:1px}.f{margin-top:7px;font-size:12px;color:#5f6878;display:flex;justify-content:space-between;gap:10px}.f button{all:unset;cursor:pointer;color:#2453c8;white-space:nowrap;font-weight:600}
.d{grid-column:1/-1;order:9}.x{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1.6fr) minmax(0,1.05fr);gap:22px}.x.many{grid-template-columns:minmax(0,1.45fr) minmax(0,1.5fr) minmax(0,.95fr)}.x h4{margin:0 0 6px;font-size:13px}.x h4 small{font-weight:400;color:#5f6878;margin-left:4px;font-size:12px}
.sc{overflow-x:auto;scrollbar-width:thin}.bs{display:flex;width:100%;padding:0 9px}.b{all:unset;flex:1 0 var(--w);width:var(--w);text-align:center;font-size:11px;font-weight:600;font-variant-numeric:tabular-nums}button.b{cursor:pointer}button.b:hover .p s{filter:brightness(.9)}.p{position:relative}
.p s{position:absolute;width:min(62%,20px);left:50%;transform:translateX(-50%);text-decoration:none}.p span{position:absolute;left:-8px;right:-8px;white-space:nowrap}.b label{display:block;font-weight:400;font-size:11px;line-height:1.2;color:#4b5568;padding-top:3px;word-break:keep-all;overflow-wrap:anywhere;cursor:inherit}.b.y{font-size:10px}.b.me label{font-weight:700;color:#1b2333}.b.use .p s{outline:2px solid #1b2333}
.none{font-size:13px;color:#4b5568;padding:8px 0}
@container(max-width:1290px){.g:not(.one) td{font-size:12px;padding:0 2px}.g:not(.one) .n small{width:30px;font-size:10.5px}.g:not(.one) .av .n span{padding-right:30px}.g:not(.one) .st,.g:not(.one) th.s div{width:62px}}
@container(max-width:1120px){.g:not(.one) .st,.g:not(.one) .s{display:none}}
@container(max-width:960px){.g{grid-template-columns:minmax(0,1fr)!important}.g:not(.one) .st{display:flex}.g:not(.one) .s{display:table-cell}.d.a0{order:1}.card.c1{order:2}.x,.x.many{grid-template-columns:minmax(0,1fr);gap:16px}}
@container(max-width:620px){.card{padding:10px}table{table-layout:fixed}.o,.s,.g .s.s,.g1{display:none!important}td{height:34px}.cn{width:46%}.nm{white-space:normal;line-height:1.25;padding:3px 0}.f{display:block}.f button{display:block;padding:8px 0 0}.b.y{flex-basis:30px;width:30px}}
'''

JS = r'''
export default function({data,parentElement:R,setTriggerValue}){
 const D=data.m,K=data.k,S=R._rel||(R._rel={all:new Set()}),id=D.map(m=>m.m+m.list.map(x=>x.join()).join()).join()+K;
 let root=R.querySelector('.g');if(!root){root=document.createElement('div');R.appendChild(root)}root.className='g'+(D.length<2?' one':'');
 if(S.id!==id){S.id=id;const i=D.findIndex(m=>m.list.length);S.open=i<0?null:[i,...(data.one?[D[i].list[0][0],D[i].list.map(x=>x[1]).sort((a,b)=>D[i].bins[D[i].list[0][0]][b].x[K]-D[i].bins[D[i].list[0][0]][a].x[K])[0]]:D[i].list[0])]}
 const esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),ab=v=>(Math.round(Math.abs(v)*10+1e-6)/10).toFixed(1),sg=v=>v==null?'-':ab(v)==='0.0'?'0.0':(v<0?'-':'+')+ab(v),num=v=>v==null?'-':(v<0?'-':'')+ab(v);
 const rgba=(c,a)=>c+Math.round(a*255).toString(16).padStart(2,'0'),win=v=>{v=v.filter(x=>x!=null);return[v.filter(x=>x>0).length,v.length]},wt=v=>{const[a,b]=win(v);return b?a+'/'+b:'-'};
 const chart=(m,L,w,cls='')=>{const tx=v=>L.length>15&&Math.abs(v)>=9.95?(v<0?'-':'+')+Math.round(Math.abs(v)):sg(v),V=L.map(x=>x.v),M=Math.max(0,...V),N=-Math.min(0,...V),u=64/((M+N)||1);return`<div class="sc"><div class="bs">`+L.map(x=>{const c=D[m].col[x.v<0?1:0],p=Math.round(Math.abs(x.v)*u),T=x.k?'button':'div';
   return`<${T} class="b ${cls} ${x.me?'me':''} ${x.use?'use':''}" style="--w:${w}px" ${x.k?`data-use="${esc(x.k)}" aria-pressed="${!!x.use}" title="${esc(x.h)}"`:''}><div class="p" style="height:${Math.round(M*u)+17}px">${x.v>=0?`<s style="bottom:0;height:${p}px;background:${c}"></s><span style="bottom:${p+1}px">${tx(x.v)}</span>`:''}</div><div class="p" style="height:${Math.round(N*u)+(N?17:0)}px">${x.v<0?`<s style="top:0;height:${p}px;background:${c}"></s><span style="top:${p+1}px">${tx(x.v)}</span>`:''}</div><label>${esc(x.t).replace('~','~<wbr>')}</label></${T}>`}).join('')+'</div></div>'};
 function card(m,i){
  const H=data.hold,o=k=>k===K?'':' o',all=S.all.has(m.m)||data.one,L=all?m.list:m.list.slice(0,8),mx=m.m==='KR'?3.2:2,sc=[1,2,4,8][K]/2;
  let h=`<div class="card c${i}"><div class="t"><b>${m.name}</b>${m.span} · 매수 후 평균 수익률 · 비용 차감 전</div>`;
  if(!L.length)return h+`<div class="none">전체 종목 평균을 웃돈 구간이 없습니다.</div></div>`;
  h+=`<table><thead><tr class="g1"><th class="cn"></th><th class="s"></th><th colspan="4">보유 기간별 수익률(%)<small>작은 숫자는 평균 대비(%p)</small></th><th>반복성</th><th>재현성</th></tr><tr><th class="cn">팩터 · 구간</th><th class="s"><div><span>낮음</span><span>높음</span></div></th>`+H.map((x,k)=>`<th class="n${o(k)}">${x}주</th>`).join('')+`<th>이긴 해</th><th>이긴 집단</th></tr></thead><tbody>`;
  h+=`<tr class="av"><td>전체 종목 평균</td><td class="s"></td>`+m.avg.map((v,k)=>`<td class="n${o(k)}"><span>${num(v)}</span></td>`).join('')+'<td></td><td></td></tr>';
  L.forEach(([f,j])=>{const B=m.bins[f],b=B[j],on=S.open&&S.open[0]===i&&S.open[1]===f&&S.open[2]===j;
   h+=`<tr class="r${on?' on':''}" data-r="${i}|${esc(f)}|${j}"><td class="cn"><button class="nm" aria-expanded="${!!on}"><em>${on?'▾':'▸'}</em>${esc(m.names[f])} <b>${esc(b.t)}</b></button></td><td class="s"><div class="st">${B.map((x,q)=>`<i class="${q===j?'me':''}" style="background:${rgba(m.col[x.x[K]<0?1:0],Math.min(1,Math.abs(x.x[K])/(mx*sc))*.9+.07)}"></i>`).join('')}</div></td>`
    +H.map((_,k)=>`<td class="n${o(k)}"><b>${num(b.a[k])}</b><small style="color:${m.col[b.x[k]<0?1:0]}">${sg(b.x[k])}</small></td>`).join('')+`<td>${wt(b.w)}</td><td>${wt(b.g)}</td></tr>`});
  return h+`</tbody></table><div class="f"><span>테두리는 표시 구간 · 이긴 해·집단은 ${H[K]}주 평균 상회 기준${m.want?(m.passed?' · 기준 통과 구간':' · 기준을 통과한 유리한 구간 없음, 모든 구간 표시'):''}</span>${!data.one&&m.list.length>8?`<button data-all="${m.m}">${all?'상위 8개만 보기':`팩터 ${m.list.length}개 전체 보기`}</button>`:''}</div></div>`}
 function detail(){
  if(!S.open)return'';const[i,f,j]=S.open,m=D[i],B=m.bins[f],b=B[j],y=win(b.w),g=win(b.g),miss=m.groups.filter((_,q)=>b.g[q]==null),h=data.hold[K];
  return`<div class="card d a${i}"><div class="t"><b>${m.name} · ${esc(m.names[f])} ${esc(b.t)}</b>매수 후 ${h}주 · ${m.span} · 비용 차감 전 · 주당 평균 ${b.n.toLocaleString()}종목</div><div class="x${B.length>12?' many':''}">`
   +`<div><h4>구간별 수익률(%)<small>같은 기간 전체 종목 평균 ${num(b.s)}%</small></h4>${chart(i,B.map((x,q)=>({v:x.a[K],t:(q=>B.length>12&&q?q[1]+'~':x.t.replace(/(\d)[%배]/,'$1'))(x.t.match(/^(-?[\d.]+)~/)),me:q===j,k:m.m+'|'+f+'|'+x.b,use:data.on.includes(f+'|'+x.b),h:`전체 종목 평균 대비 ${sg(x.x[K])}%p · 이긴 해 ${wt(x.w)} · 주당 평균 ${x.n}종목 · 기준 ${x.ok?'통과':'미통과'}`})),B.length>12?24:34)}</div>`
   +`<div><h4>반복성 ${y[1]}년 중 ${y[0]}년<small>연도별 평균 대비(%p)</small></h4>${chart(i,b.w.map((v,q)=>({v,t:m.years[q]})).filter(x=>x.v!=null),19,'y')}</div>`
   +`<div><h4>재현성 ${g[1]?`${g[1]}개 집단 중 ${g[0]}개`:'-'}<small>집단별 평균 대비(%p)</small></h4>${g[1]?chart(i,b.g.map((v,q)=>({v,t:m.groups[q]})).filter(x=>x.v!=null),40):''}${miss.length?`<div class="f">종목 부족: ${miss.join(', ')}</div>`:''}</div></div></div>`}
 const draw=()=>{root.innerHTML=D.map(card).join('')+detail()};
 const click=e=>{const t=e.target,a=t.closest('[data-all]'),u=t.closest('[data-use]'),r=t.closest('[data-r]');
  if(u){setTriggerValue('use',u.dataset.use);return}
  if(a){const k=a.dataset.all;S.all.has(k)?S.all.delete(k):S.all.add(k);draw();return}
  if(r){const[i,f,j]=r.dataset.r.split('|'),s=[+i,f,+j];S.open=S.open&&S.open.join('|')===s.join('|')?null:s;draw();root.querySelector(`[data-r="${CSS.escape(r.dataset.r)}"] .nm`)?.focus({preventScroll:true})}};
 root.onclick=click;draw();      // 다시 그릴 때마다 이 함수가 새로 불린다 — 덧붙이면 한 번 눌러도 여러 번 처리된다
}
'''


def _use():
    """구간 막대를 누르면 그 구간을 아래 조건 조합에 넣는다(다시 누르면 뺀다)."""
    S = st.session_state
    v = getattr(S.get('rel_tbl'), 'use', None)
    if not isinstance(v, str) or v.count('|') != 2:
        return
    m, f, b = v.split('|')
    now = list(S.get(f'fillb|{f}') or [])
    now = [x for x in now if x != b] if b in now else now + [b]
    fs = [x for x in S.get('fill_fs') or [] if x != f]
    S[f'fillb|{f}'], S['fill_fs'] = now, [*fs, f] if now else fs
    S['rel_last'] = (m, f, b, b in now)


def render(U, F, d: dict, B: dict):
    st.markdown('### 팩터와 수익률의 관계')
    on = [f'{k[6:]}|{b}' for k, v in st.session_state.items() if isinstance(k, str) and k.startswith('fillb|') and k[6:] in B['fs'] for b in v or []]
    st.components.v2.component('factor_rel', html='<div class="g"></div>', css=CSS, js=JS)(
        data=payload(U, F, d, B['mkts'], B['h'], B['sc'] == '기준 통과 구간', B['fs'], B['g'], on), key='rel_tbl', on_use_change=_use)
    if last := st.session_state.pop('rel_last', None):
        _, a, b, added = last
        st.markdown(f"**{F.NM[a][0]} {F._bin_txt(a, b)}** 조건 {'적용' if added else '해제'}".replace('~', '\\~'))
