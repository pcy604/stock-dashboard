# -*- coding: utf-8 -*-
"""🗺️ 제품·산업 지도 — 종목 화면의 섹션 (2026-12-23 차니: "제품 모양 · 밸류체인 역할 · 진짜 병목").

자료 data/industry/*.json(사람이 공시를 읽고 씀 · 전부 출처 링크) + results/industry/*.json(tools/industry_map.py 가 계산한 숫자·등급).
여기서는 그리기만 한다. 지도에 없는 종목은 비우지 않고 없다고 적는다. 투자 권유 문구는 쓰지 않는다."""
import base64
import json
import os

import pandas as pd
import streamlit as st

VERSION = '2026-12-23a'
ROOT = os.path.dirname(os.path.abspath(__file__))
STALE_DAYS = 180
GRADE = {'red': ('🔴 병목', '#DC2626'), 'filings': ('🟡 후보 · 공시만', '#B45309'), 'numbers': ('🟡 후보 · 숫자만', '#B45309'),
         'none': ('⚪ 아님', '#64748B'), 'unknown': ('⚪ 근거 부족', '#64748B'), 'todo': ('준비 중', '#94A3B8')}
CSS = """<style>.im{font-size:13px;color:var(--ink-2);line-height:1.55}
.im-3{display:grid;gap:8px;grid-template-columns:1.25fr 1fr 1fr;margin:4px 0 10px}
.im-c{border:1px solid var(--line);border-radius:10px;background:var(--surface);padding:11px 13px;min-width:0}
.im-c h4{margin:0 0 5px;padding:0;font-size:12px;font-weight:600;color:var(--ink-3)}
.im-c .v{font-size:17px;font-weight:750;color:var(--ink);line-height:1.35;margin-bottom:4px}
.im-c figure{margin:0 0 8px}.im-c img{width:100%;height:210px;object-fit:cover;object-position:50% 25%;border-radius:7px;display:block}
.im-c figcaption,.im .q small{font-size:11px;color:var(--ink-3);line-height:1.4;margin-top:3px}
.im a{color:#2453C8;text-decoration:none}.im a:hover{text-decoration:underline}
.im-m{display:grid;gap:8px;grid-template-columns:repeat(6,minmax(0,1fr))}
.im-m>div>h5{margin:0 0 5px;padding:0;font-size:11px;font-weight:600;color:var(--ink-3);text-align:center}
.im-s{border:1px solid var(--line);border-radius:9px;background:var(--surface);padding:8px 9px;margin-bottom:7px;font-size:12px;line-height:1.5}
.im-s b.t{display:block;font-size:13.5px;color:var(--ink)}.im-s.me{border:2px solid #2453C8;background:#EFF4FF}
.im-s.todo{border-style:dashed;color:var(--ink-3);background:transparent}.im-s.todo b.t{color:var(--ink-3);font-weight:600}
.im-s .g{font-weight:700;font-size:11.5px}.im-s .co{margin-top:4px}.im-s .co a{color:var(--ink-2)}.im-s .co a.on{color:#2453C8;font-weight:750}
.im .q{border-left:3px solid var(--line);padding:2px 0 2px 10px;margin:0 0 9px}.im .q b{color:var(--ink)}.im .q.old{opacity:.55}
.im .q i{display:block;font-style:normal;color:var(--ink-3);font-size:12px}
@media(max-width:760px){.im-3{grid-template-columns:1fr}.im-m{grid-template-columns:repeat(2,minmax(0,1fr))}.im-c img{height:190px}}</style>"""


@st.cache_data(ttl=3600, show_spinner=False)
def load() -> list[tuple]:
    """[(자료, 계산 결과)] — 산업마다 하나."""
    d, out = os.path.join(ROOT, 'data/industry'), []
    for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        with open(os.path.join(d, fn), encoding='utf-8') as f:
            D = json.load(f)
        with open(os.path.join(ROOT, 'results/industry', fn), encoding='utf-8') as f:
            out.append((D, json.load(f)))
    return out


def find(sym: str, maps: list):
    for D, R in maps:
        for c in D['companies']:
            if c['sym'] == sym:
                return D, R, c
    return None


def stale(date: str, today=None) -> bool:
    return (pd.Timestamp(today or pd.Timestamp.today()).normalize() - pd.Timestamp(date)).days > STALE_DAYS


def neck_side(D: dict, R: dict, c: dict, today=None) -> tuple[str, str]:
    """(한 줄 결론, 설명) — 이 회사가 병목 쪽인지, 막힌 쪽인지. 근거가 없으면 '확인 안 됨'."""
    nm = {s['id']: s['name'] for s in D['stages']}
    red = [k for k, v in R['stages'].items() if v['grade'] == 'red']
    g = R['stages'][c['stage']]['grade']
    if g == 'red':
        return f'병목 쪽 — {nm[c["stage"]]}', '물건이 모자란 단계의 회사다. 사 가는 회사들이 공시에 공급 부족을 적었다.'
    said = [e for e in D['evidence'] if e['co'] == c['sym'] and e['side'] == 'buyer' and e['stage'] in red and not stale(e['date'], today)]
    if said:
        return f'막힌 쪽 — {nm[said[0]["stage"]]} 부족', said[0]['ko']
    if red:
        return '확인 안 됨', f"지금 병목은 {'·'.join(nm[k] for k in red)} 단계지만, 이 회사가 막혔다고 적은 공시는 찾지 못했다."
    return '뚜렷한 병목 없음', '숫자와 공시가 함께 가리키는 단계가 없다.'


def _n(v, suf='%', sign=False) -> str:
    return '-' if v is None else f'{v:+,.0f}{suf}' if sign else f'{v:,.0f}{suf}'


def _photo(home, c: dict) -> str:
    p = c.get('photo')
    f = os.path.join(ROOT, 'static/products', p['file']) if p else ''
    if not p or not os.path.exists(f):
        return ''
    with open(f, 'rb') as h:
        b = base64.b64encode(h.read()).decode()
    return (f"<figure><img src='data:image/jpeg;base64,{b}' alt='{home._e(p['title'])}'><figcaption>{home._e(p['title'])} · 사진(크기 줄임) "
            f"<a href='{home._e(p['page'])}' target='_blank' rel='noopener'>{home._e(p['artist'])}</a> · {home._e(p['license'])}, 위키미디어</figcaption></figure>")


def _quote(home, who: str, x: dict, judged=False) -> str:
    old = judged and stale(x['date'])          # '오래됨'은 병목 판정에 쓰는 근거에만
    return (f"<div class='q{' old' if old else ''}'><b>{home._e(who)}</b> {home._e(x['ko'])}<i>“{home._e(x['quote'])}”</i>"
            f"<small><a href='{home._e(x['url'])}' target='_blank' rel='noopener'>{home._e(x['form'])} 원문</a> · {x['date']}"
            f"{' · 오래됨(판정에서 제외)' if old else ''}</small></div>")


def _link(home, sym: str, name: str, on=False) -> str:
    return f"<a class='{'on' if on else ''}' href='{home.LINK_BASE}?sym={home._e(sym)}' target='_blank' rel='noopener'>{home._e(name)}</a>"


def map_html(home, D: dict, R: dict, me: str) -> str:
    cols = []
    for i, cn in enumerate(D['columns'], 1):
        box = ''
        for s in (s for s in D['stages'] if s['col'] == i):
            v, cs = R['stages'][s['id']], [c for c in D['companies'] if c['stage'] == s['id']]
            lab, col = GRADE[v['grade']]
            on = any(c['sym'] == me for c in cs)
            num = f"<div>매출 {_n(v['rev_yoy'], sign=True)} · 이익률 {_n(v['opm'])}</div>" if s['ready'] else ''
            box += (f"<div class='im-s{' me' if on else ''}{'' if s['ready'] else ' todo'}'><b class='t'>{home._e(s['name'])}</b>"
                    f"<span class='g' style='color:{col}'>{lab}</span>{num}<div class='co'>"
                    + ' · '.join(_link(home, c['sym'], c['name'], c['sym'] == me) for c in cs) + '</div></div>')
        cols.append(f"<div><h5>{i}. {home._e(cn)}</h5>{box}</div>")
    return f"<div class='im-m'>{''.join(cols)}</div>"


def render(sym: str, home, maps: list | None = None) -> None:
    hit = find(sym, maps if maps is not None else load())
    st.markdown("<div class='mo-axis' id='ax-map' style='scroll-margin-top:70px'>🗺️ 제품·산업 지도</div>", unsafe_allow_html=True)
    if not hit:
        st.caption('이 종목은 아직 지도에 없습니다. 지금은 AI 데이터센터의 메모리·GPU·서버 단계만 있습니다.')
        return
    D, R, c = hit
    names = {x['sym']: x['name'] for x in D['companies']}
    stg = {s['id']: s for s in D['stages']}
    me, v = stg[c['stage']], R['companies'][c['sym']]
    buy = [x for x in D['links'] if x['buyer'] == sym]
    sell = [x for x in D['links'] if x['seller'] == sym]
    say = lambda xs, k: ' · '.join(dict.fromkeys(f"{names.get(x[k], x[k])}({x['what']})" for x in xs)) or '공시에 적힌 이름 없음'
    peers = ' · '.join(x['name'] for x in D['companies'] if x['stage'] == c['stage'] and x['sym'] != sym)
    side, why = neck_side(D, R, c)
    e = home._e
    home._html(home.CSS + CSS + f"""<div class='hm im'><div class='im-3'>
<div class='im-c'><h4>무엇을 만드나</h4>{_photo(home, c)}<div class='v'>{e(c['product'])}</div>{e(c['desc'])}
{f"<div style='margin-top:5px'><b>비중</b> {e(c['share'])}</div>" if c['share'] else ''}<div style='margin-top:5px'><a href='{e(c['product_url'])}' target='_blank' rel='noopener'>공식 제품 페이지</a></div></div>
<div class='im-c'><h4>{e(D['name'])}에서 어디에 있나</h4><div class='v'>{e(me['name'])}</div>{e(me['role'])}
<div style='margin-top:6px'><b>사 오는 곳</b> {e(say(buy, 'seller'))}</div><div><b>파는 곳</b> {e(say(sell, 'buyer'))}</div><div><b>같은 단계</b> {e(peers)}</div>
{f"<div style='margin-top:4px;color:var(--ink-3)'>{e(D['notes'][sym])}</div>" if sym in D['notes'] else ''}</div>
<div class='im-c'><h4>병목은 어디인가</h4><div class='v'>{e(side)}</div>{e(why)}
<div style='margin-top:6px'><b>이 회사</b> 매출 {_n(v['rev_yoy'], sign=True)} · 이익률 {_n(v['opm'])}{f" (지난 2년 평균 {_n(v['opm_avg'])})" if v['opm_avg'] is not None else ''}</div>
{f"<div style='color:var(--ink-3)'>{e(c['why'])}</div>" if c['why'] else ''}
<div style='margin-top:6px;color:var(--ink-3)'>병목은 물건이 모자란 곳이라는 뜻이지, 오를 종목이라는 뜻이 아니다. 투자 성과는 검증하지 않았다.</div></div></div>{map_html(home, D, R, sym)}</div>""")
    st.caption(f"매출 = 최근 분기, 1년 전 대비 · 이익률 = 최근 4분기 영업이익률 · 단계 숫자는 중앙값(여러 사업을 하는 회사는 제외) · 숫자 {R['asof']} 계산 · 공시 {D['checked']} 확인")
    reds = [k for k, x in R['stages'].items() if x['grade'] == 'red'] or [c['stage']]
    show = reds + ([c['stage']] if c['stage'] not in reds else [])
    with st.expander('공시 원문으로 확인하기', expanded=False):
        h = ''
        for k in show:
            x, ev = R['stages'][k], [z for z in D['evidence'] if z['stage'] == k]
            if x['grade'] == 'todo':
                continue
            nums = ('숫자를 계산할 회사가 3곳이 안 됨' if x['grow'] is None else
                    f"매출 증가율 {_n(x['rev_yoy'], sign=True)} (지도 전체 {_n(R['all_rev_yoy'], sign=True)}) {'✅' if x['grow'] else '❌'} · 이익률이 지난 2년보다 높은 회사 {x['up']}/{x['n_margin']} {'✅' if x['margin_up'] else '❌'}")
            h += f"<div class='hm-sec'><b>{e(stg[k]['name'])} {GRADE[x['grade']][0]}</b></div><div style='margin-bottom:8px'>{nums} · 부족하다고 적은 회사 {x['shortage']['n']}곳</div>"
            h += ''.join(_quote(home, names.get(z['co'], z['co']), z, True) for z in ev) or '<div>공급 부족을 적은 공시를 찾지 못함</div>'
            rl = [z for z in D['relief'] if z['stage'] == k]
            if rl:
                h += '<div style="margin:10px 0 6px"><b>언제 풀리나</b></div>' + ''.join(_quote(home, '', z, True) for z in rl)
        lk = {(z['url'], z['quote']): z for z in buy + sell}
        h += "<div class='hm-sec'><b>제품과 거래 관계의 출처</b></div>" + _quote(home, c['product'], c['src'])
        h += ''.join(_quote(home, f"{names.get(z['seller'], z['seller'])} → {names.get(z['buyer'], z['buyer'])}", z) for z in lk.values())
        if c.get('filed'):
            h += _quote(home, '숫자 보충', dict(c['filed'], ko=c['filed']['why'] + '. ' + c['filed']['ko']))
        home._html(home.CSS + CSS + f"<div class='hm im'>{h}</div>")
        st.caption('등급 규칙: 🔴 = 숫자 두 개(매출 증가율이 지도 전체보다 높음 · 이익률이 자기 지난 2년보다 높은 회사가 과반)와 공급 부족을 적은 공시 2곳 이상(사 가는 회사 1곳 이상)이 모두 맞을 때. '
                   '한쪽만 맞으면 🟡. 180일이 지난 공시는 판정에서 뺀다.')
