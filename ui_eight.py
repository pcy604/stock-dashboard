# -*- coding: utf-8 -*-
"""종목 리포트 첫 쪽 — 8칸 한 장. 계산은 report_eight, 여기서는 그리기만 한다."""
from __future__ import annotations

import base64
import os
import re

import report_eight as E
import report_model as M
import ui_report as U

e, ROOT = U.e, os.path.dirname(os.path.abspath(__file__))

CSS = """<style>
.r8 h1{margin:4px 0 4px!important}.r8 .rp-sub{margin:0 0 14px!important}
.r8-c{padding:12px 18px 14px 0;display:flex;flex-direction:column;min-width:0}.r8-c+.r8-c{border-left:1px solid var(--line);padding-left:18px}.r8-c:last-child{padding-right:0}
.r8-k{font-size:13.5px;font-weight:700;display:flex;align-items:center;gap:7px}.r8-k i{font-style:normal;width:20px;height:20px;border-radius:50%;background:var(--ink);color:#fff;font-size:12px;line-height:20px;text-align:center;flex:none}
.r8-n{font-size:33px;font-weight:800;line-height:1.2;letter-spacing:-.03em;color:var(--blue);margin-top:5px}.r8-n.na{font-size:22px;color:var(--ink3);letter-spacing:0;line-height:1.8}
.r8-u{font-size:12.5px;color:var(--ink3);line-height:1.4;min-height:1.4em}.r8-t{font-size:14.5px;line-height:1.5;margin:6px 0 10px!important}.r8-f{margin-top:auto}.r8-f small{display:block;font-size:12px;color:var(--ink3);margin-bottom:2px}
.r8-e{border-top:2px solid var(--ink);padding-top:8px;font-size:15px;font-weight:700}.r8-e span{font-weight:400;font-size:13px;color:var(--ink3);margin-left:8px}
.r8-g{display:grid}.r8-g.nt{border-top:2px solid var(--ink)}.r8-e+.r8-g .r8-c{padding-top:8px}
.r8-pos{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.05fr);gap:18px}.r8-pos figure{margin:0}.r8-pos img{width:100%;aspect-ratio:10/7;object-fit:cover;display:block;border-radius:4px}.r8-pos figcaption{font-size:11.5px;color:var(--ink3);line-height:1.45;margin-top:4px}
.r8-gb{font-size:13.5px;line-height:1.5;margin:0 0 7px!important}.r8-gb b{display:block;font-size:12.5px}
.r8-chk{background:var(--soft);border-radius:6px;padding:10px 14px;font-size:14px;line-height:1.55;margin-top:12px}.r8-chk p+p{margin-top:5px}
@media screen and (max-width:760px){.r8-g{grid-template-columns:minmax(0,1fr)!important}.r8-pos{grid-template-columns:minmax(0,1fr)}.r8-c:nth-child(n){padding:12px 0 14px;border-left:0}.r8-c+.r8-c{border-top:1px solid var(--line)}.r8-t,.r8-gb{font-size:15px}.r8-u{font-size:13px;min-height:0}.r8-f{max-width:340px}.r8-e{margin-top:4px}}
@media print{.r8 h1{font-size:23px!important;margin:3px 0!important}.r8 .rp-sub{font-size:12.5px;margin:0 0 9px!important}.r8 .rp-hd{padding-top:7px}.r8-c{padding:7px 13px 8px 0}.r8-c+.r8-c{padding-left:13px}.r8-e+.r8-g .r8-c{padding-top:5px}.r8-k{font-size:11.6px}.r8-k i{width:16px;height:16px;line-height:16px;font-size:10px}
 .r8-n{font-size:26px;margin-top:3px}.r8-n.na{font-size:18px}.r8-u{font-size:10.4px}.r8-t{font-size:11.8px;margin:4px 0 6px!important}.r8-gb{font-size:11.2px;margin-bottom:5px!important}.r8-gb b{font-size:10.6px}.r8-f small,.r8-pos figcaption{font-size:9.6px}.r8-e{font-size:12.6px;padding-top:5px}.r8-e span{font-size:10.6px}.r8-pos{gap:13px}.r8-chk{font-size:11.4px;padding:6px 11px;margin-top:5px}.r8-chk p+p{margin-top:2px}.r8-f svg{width:86%;margin:0 auto}.r8 .rp-foot{padding-top:5px;font-size:9.8px}}
</style>"""

FMT = {'pct': lambda v, kr: M.pct(v), 'won': M.won, 'x': lambda v, kr: f'{v:.0f}배'}


def _fig(f, kr, W=250, H=92):
    """작은 막대 — 막대마다 값을 적는다. 강조 한 칸만 파랑, 전망은 빗금."""
    if not f or f.get('t') != 'bar' or len([v for v in f['v'] if v is not None]) < 2:
        return ''
    v, n, est = f['v'], len(f['v']), f.get('est') or 0
    ok = [x for x in v if x is not None]
    lo, hi = min(0, min(ok)), max(0, max(ok))
    T, B = 17, H - 19 - (15 if lo < 0 else 0)
    if lo < 0:                                                # 음수 막대가 이름표를 덮지 않게 자리를 남긴다
        lo = min(lo, -(hi - lo) * .06)
    Y = lambda x: B - (B - T) * (x - lo) / ((hi - lo) or 1)
    slot, hl = W / n, f.get('hl', n - 1)
    bw, g = min(44, slot * .56), ''
    fs = 12.5 if n < 5 else 11.5
    for i, x in enumerate(v):
        cx = slot * (i + .5)
        g += f"<text x='{cx:.1f}' y='{H - 4}' font-size='{fs}' fill='#5B6678' text-anchor='middle'>{e(f['lab'][i])}</text>"
        if x is None:
            g += f"<text x='{cx:.1f}' y='{Y(0) - 5:.1f}' font-size='{fs}' fill='#5B6678' text-anchor='middle'>-</text>"
            continue
        a, b = sorted((Y(0), Y(x)))
        h, r = max(b - a, 1.5), min(3, max(b - a, 0) / 2)
        col = U.BLUE if i == hl else '#A9B4C6'
        soft = i >= n - est
        d = f"M{cx - bw / 2:.1f},{b:.1f}V{a + r:.1f}q0,-{r:.1f} {r:.1f},-{r:.1f}h{bw - 2 * r:.1f}q{r:.1f},0 {r:.1f},{r:.1f}V{b:.1f}z" if x >= 0 else f"M{cx - bw / 2:.1f},{a:.1f}h{bw:.1f}v{h:.1f}h-{bw:.1f}z"
        g += f"<path d='{d}' fill='{col}'" + (f" fill-opacity='.22' stroke='{col}' stroke-width='1.3' stroke-dasharray='4 3'" if soft else '') + f"><title>{e(f['lab'][i])}: {e(FMT[f['f']](x, kr))}</title></path>"
        ty = a - 5 if x >= 0 else b + 13
        g += f"<text x='{cx:.1f}' y='{ty:.1f}' font-size='{fs}' font-weight='{700 if i == hl else 500}' fill='#0F172A' text-anchor='middle'>{e(FMT[f['f']](x, kr))}</text>"
    g += f"<line x1='0' x2='{W}' y1='{Y(0):.1f}' y2='{Y(0):.1f}' stroke='#B6BECB'/>"
    cap = f.get('cap') or ''
    return (f"<small>{e(cap)}</small>" if cap else '') + f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='{e(cap + ' ' + ', '.join(f'{a} {FMT[f[chr(102)]](z, kr)}' for a, z in zip(f['lab'], v) if z is not None))}'>{g}</svg>"


def _draw_psk():
    """직접 그린 공정 그림 — ① 찌꺼기 제거(디스컴) ② 납을 녹여 붙이기(리플로우). 회사 그림을 옮긴 것이 아니다."""
    def chip(x, y, w=108, h=20, c='#334155', t=''):
        return f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='3' fill='{c}'/>" + (f"<text x='{x + w / 2}' y='{y + 14.5}' font-size='12' fill='#fff' text-anchor='middle'>{t}</text>" if t else '')
    g = "<rect width='340' height='226' rx='4' fill='#F5F7FA'/>"
    g += "<text x='14' y='22' font-size='13' font-weight='700' fill='#0F172A'>디스컴: 붙이기 전 찌꺼기 제거</text><text x='14' y='131' font-size='13' font-weight='700' fill='#0F172A'>리플로우: 납을 녹여 칩을 연결</text>"
    ar = lambda y: f"<path d='M160,{y}h16m-6,-5l6,5l-6,5' fill='none' stroke='#5B6678' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/>"
    g += ar(66) + ar(177)
    for x, dirty in ((30, 1), (200, 0)):
        g += chip(x, 72, t='칩')
        for k in range(4):
            g += f"<rect x='{x + 2 + k * 29}' y='46' width='17' height='26' fill='#A9B4C6'/>"
        if dirty:
            for k in range(3):
                g += ''.join(f"<circle cx='{x + 22.5 + k * 29 + dx}' cy='{69 - dy}' r='2.1' fill='#B45309'/>" for dx, dy in ((0, 0), (4, 2), (6.5, 0), (2.5, 5)))
        g += f"<text x='{x + 54}' y='107' font-size='12' fill='#5B6678' text-anchor='middle'>{'찌꺼기가 남음' if dirty else '깨끗해짐'}</text>"
    for x, join in ((30, 0), (200, 1)):
        g += chip(x, 144 if not join else 150, t='칩') + chip(x, 188, t='기판')
        for k in range(4):
            cx = x + 12 + k * 28
            g += (f"<rect x='{cx - 6}' y='164' width='12' height='7' fill='#A9B4C6'/><ellipse cx='{cx}' cy='183' rx='7' ry='5' fill='#2453C8'/>" if not join else f"<path d='M{cx - 6},170q-5,9 0,18h12q5,-9 0,-18z' fill='#2453C8'/>")
        g += f"<text x='{x + 54}' y='221' font-size='12' fill='#5B6678' text-anchor='middle'>{'떨어져 있음' if not join else '납이 녹아 붙음'}</text>"
    return f"<svg viewBox='0 0 340 226' role='img' aria-label='디스컴은 칩의 찌꺼기를 없애고, 리플로우는 납을 녹여 칩과 기판을 잇는다'>{g}</svg>"


def _photo(p):
    if not p:
        return ''
    if p.get('draw') == 'psk':
        x = _draw_psk()
    else:
        f = os.path.join(ROOT, 'static/products', p['file'])
        if not os.path.exists(f):
            return ''
        with open(f, 'rb') as h:
            x = f"<img alt='{e(p['alt'])}' src='data:image/jpeg;base64,{base64.b64encode(h.read()).decode()}'>"
    return f"<figure>{x}<figcaption>{e(p['cap'])}. {U._a(p['url'], p['credit'])}</figcaption></figure>"


def _cell(c, kr):
    head = f"<div class='r8-k'><i>{c['no']}</i>{e(c['t'])}</div>"
    txt = f"<div class='r8-n{' na' if c['na'] else ''}'>{e(c['big'])}</div><div class='r8-u'>{'' if c['na'] else e(c['u'])}</div><p class='r8-t'>{e(c['line'])}</p>"
    gb = ''.join(f"<p class='r8-gb'><b style='color:{col}'>{e(E.W(k))}</b>{e(c[k])}</p>" for k, col in (('good', U.UP), ('bad', U.DOWN)) if c.get(k))
    ph = _photo(c.get('photo'))
    body = f"<div class='r8-pos'><div>{txt}{gb}</div>{ph}</div>" if ph else txt + gb + f"<div class='r8-f'>{_fig(c['fig'], kr)}</div>"
    return f"<div class='r8-c'>{head}{body}</div>"


def _rows(x, kr):
    h = ''
    for r in x['rows']:
        cs = [x['cells'][k] for k in r['cells']]
        if r['title']:
            h += f"<div class='r8-e'>{e(r['title'])}<span>{e(r['note'])}</span></div>"
        h += f"<div class='r8-g{'' if r['title'] else ' nt'}' style='grid-template-columns:{' '.join(f'minmax(0,{c["width"]}fr)' for c in cs)}'>{''.join(_cell(c, kr) for c in cs)}</div>"
    return h


def _tail(rep, x):
    src = {}
    for k in x['cells'].values():
        for n, u in k['src']:
            src.setdefault(u, n)
    links = ' · '.join(U._a(u, n) for u, n in src.items())
    nx = rep.get('next_earn')
    chk = f"<p><b>{e(E.W('check_title'))}</b> {e(nx) + '. ' if nx and nx != '-' else ''}{e(x['check'])}</p>" if x['check'] else ''
    chk += f"<p><b>{e(E.W('also_title'))}</b> {e(x['also'])}</p>" if x.get('also') else ''
    return (f"<div class='r8-chk'>{chk}</div>" if chk else '') + f"<p class='rp-foot'>{e(x['foot'])}{f' 설명 글 작성 {e(x["w"])}.' if x.get('w') else ''}{f' 출처: {links}' if links else ''}{{base}}</p>"


def page(rep: dict, x: dict) -> str:
    """리포트 첫 쪽(PDF·파일). rep = report_eight.brief, x = report_eight.eight."""
    kr = rep['kr']
    return f"""{CSS}<section class='rp-pg p1 r8' id='rp-1'><div class='rp-top'><span><b>STOCK STUDIAN</b> 종목 리포트</span><span>{e(rep['sector'])} · {rep['date_lab']}</span></div>
<div class='rp-hd'><div class='rp-nm'>{e(rep['name'])}<small>{e(rep['sym'])} · 시총 {M.won(x['cap'] or rep['mcap'], kr)}</small></div><div class='rp-px'>{M.px(rep['price'], kr)}<small>전일 대비 {M.pct(rep['chg'], 1)}</small></div></div>
<h1>{e(x['head'])}</h1>{f"<p class='rp-sub'>{e(x['sub'])}</p>" if x['sub'] else ''}{_rows(x, kr)}{_tail(rep, x).replace('{base}', '')}</section>"""


def document(rep, x, font=''):
    return (f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(rep['name'])} 종목 리포트 {rep['date']}</title>"
            f"<style>{font}body{{margin:0;background:#E9EDF2}}@media print{{body{{background:#fff}}}}</style>{U.CSS}</head><body><article class='rp'>{page(rep, x)}</article></body></html>")


_SVG = re.compile(r"(?s)<svg ([^>]*?aria-label='([^']*)'[^>]*)>(.*?)</svg>")


def _img(h: str) -> str:
    """st.html 은 <svg> 를 오류 없이 지운다 — 그림 파일(data URI)로 바꾼다. 읽어 주는 글(alt)은 그대로 옮긴다."""
    def f(m):
        s = f"<svg xmlns='http://www.w3.org/2000/svg' font-family='Pretendard,Apple SD Gothic Neo,Malgun Gothic,Noto Sans KR,sans-serif' {m[1]}>{m[3]}</svg>"
        return f"<img class='sv' alt='{m[2]}' src='data:image/svg+xml;base64,{base64.b64encode(s.encode()).decode()}'>"
    return _SVG.sub(f, h)


def app_html(rep: dict, x: dict) -> str:
    """종목 분석 화면에 끼우는 조각 — 이름·가격은 화면 머리에 이미 있어 뺀다. 인쇄용 규칙은 앱 전체에 걸리므로 떼어 낸다."""
    css = re.sub(r'(?s)@media print\{.*?(?=</style>)', '', U.CSS + CSS) + "<style>.rp.in{max-width:none;margin:0;padding:0;background:none}.rp.in .rp-sub{margin:0 0 10px!important}.rp.in img.sv{display:block;width:100%;height:auto;aspect-ratio:auto;border-radius:0}.r8-h{font-size:21px;font-weight:800;line-height:1.35;letter-spacing:-.01em}</style>"
    b = x['base']
    d = f" · 1년 비교 주가: {b['since']} {M.px(b['p0'], rep['kr'])} → {rep['date']} {M.px(rep['price'], rep['kr'])}." if b.get('p0') else ''
    return css + _img(f"<article class='rp in r8'><div class='r8-h'>{e(x['head'])}</div>{f"<p class='rp-sub'>{e(x['sub'])}</p>" if x['sub'] else ''}{_rows(x, rep['kr'])}{_tail(rep, x).replace('{base}', e(d))}</article>")


def render(raw: dict, cm=None):
    """종목 분석 화면에 그린다. 설정에서 show 를 끄면 아무것도 그리지 않는다."""
    import streamlit as st
    C = E.cfg()
    if not C['show']:
        return
    w = E.load(raw, cm)
    rep = E.brief(raw, w)
    x = E.eight(raw, w, rep['one'])
    with st.expander(C['title'], expanded=bool(C['open'])):
        st.html(app_html(rep, x))
        bad = [f"{k}: {c['fail']}" for k, c in x['cells'].items() if c.get('fail')]
        if bad:
            st.caption('`8칸 일부 실패: ' + ' · '.join(bad) + '`')
