# -*- coding: utf-8 -*-
"""종목 리포트 그리기 — 1쪽은 꼭지 여섯 개의 결론, 2~5쪽은 한 쪽에 한 주제(A4 한 장에서 끝난다). 화면·PDF·SNS 카드가 같은 조각을 쓴다.
document(rep, font_css) · cards(rep, font_css, 높이) — 계산은 하지 않는다(숫자와 결론 문장은 전부 report_model)."""
from __future__ import annotations

import re
import html
import math
from datetime import date

import report_model as M

VERSION = '2026-12-23d'
PAGES = {2: '무엇으로 돈을 버나', 3: '잘 벌고 있고, 가격은 어떤가', 4: '주가는 왜 움직였고, 누가 사고 있나', 5: '어떤 주식이고, 무엇을 지켜봐야 하나'}
BLUE, GRAY, UP, DOWN, WARN = '#2453C8', '#8A94A6', '#15803D', '#B42318', '#B45309'
e = lambda s: html.escape(str(s))
won, px, pct = M.won, M.px, M.pct

CSS = """<style>
.rp{--ink:#0F172A;--ink2:#334155;--ink3:#5B6678;--line:#D9DEE6;--soft:#F5F7FA;--blue:#2453C8;color:var(--ink);background:#fff;font-size:14px;line-height:1.6;
 max-width:1040px;margin:0 auto;padding:26px 34px 30px;box-sizing:border-box;word-break:keep-all;overflow-wrap:anywhere;font-family:Pretendard,'Apple SD Gothic Neo','Malgun Gothic',sans-serif}
.rp *{box-sizing:border-box}.rp p{margin:0}.rp a{color:var(--blue)}.rp svg{display:block;width:100%;height:auto}.rp svg text{font-family:inherit}
.rp-top{display:flex;justify-content:space-between;gap:12px;font-size:12px;color:var(--ink3);border-bottom:2px solid var(--ink);padding-bottom:7px}
.rp-top b{color:var(--ink)}
.rp-hd{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;padding:15px 0 3px}
.rp-nm{font-size:19px;font-weight:700}.rp-nm small{font-size:13px;font-weight:500;color:var(--ink3);margin-left:7px}
.rp-px{font-size:19px;font-weight:700}.rp-px small{font-size:13px;font-weight:500;color:var(--ink3);margin-left:7px}
.rp h1{font-size:29px;line-height:1.28;font-weight:800;letter-spacing:-.02em;margin:3px 0 15px;padding:0;text-wrap:balance}
.rp-ax{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.rp-ax>div{padding:9px 14px}.rp-ax>div+div{border-left:1px solid var(--line)}.rp-ax>div:first-child{padding-left:0}
.rp-ax .l{font-size:12.5px;color:var(--ink3)}.rp-ax .v{font-size:18px;font-weight:700;line-height:1.35}.rp-ax .d{font-size:12.5px;color:var(--ink2);line-height:1.45}
.rp-dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:1px}
.rp-g{display:grid;grid-template-columns:minmax(0,1fr) 284px;gap:30px;margin-top:17px}
.rp h3{font-size:14px;font-weight:700;margin:0 0 8px;padding:0 0 5px;border-bottom:1px solid var(--line)}
.rp-pt{margin-bottom:12px}.rp-pt b{font-size:16px;line-height:1.4;display:block}.rp-pt p,.rp-sd p{color:var(--ink2)}
.rp-2{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:17px}
.rp-sd{margin-bottom:9px;line-height:1.5}.rp-sd b{display:block}.rp-sd p{font-size:13px}
.rp-side{min-width:0}.rp-side h3{margin-top:15px}.rp .rp-side td:first-child{white-space:normal}.rp-side h3:first-child{margin-top:0}
.rp table{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums;margin:0}
.rp td,.rp th{padding:5px 0 5px 8px;border:0;border-bottom:1px solid #EAEDF2;text-align:right;font-weight:400;white-space:nowrap}
.rp td:first-child,.rp th:first-child{text-align:left;padding-left:0;color:var(--ink2);white-space:nowrap}.rp thead th{color:var(--ink3);font-size:12.5px;border-bottom:1px solid var(--ink3)}
.rp .tx td{text-align:left!important;white-space:normal!important}.rp .tx td:first-child{width:110px}
.rp .est{background:var(--soft)}.rp .me td{font-weight:700;color:var(--ink)}
.rp-full{margin-top:18px}.rp-src{font-size:12px;color:var(--ink3);margin-top:6px!important;line-height:1.5}
.rp-bk{display:grid;grid-template-columns:1fr 1fr;gap:0 24px}.rp-bk>div{display:flex;gap:8px;padding:5px 0;border-bottom:1px solid #EAEDF2;font-size:13px}
.rp-bk .s{flex:0 0 42px;font-weight:700}.rp-bk .n{flex:1}.rp-bk .x{color:var(--ink3);text-align:right;max-width:62%}
.rp-toc{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:18px;padding-top:9px;border-top:2px solid var(--ink);font-size:13px}.rp-toc a{text-decoration:none}
.rp-sec{border-top:2px solid var(--ink);margin-top:36px;padding-top:9px;scroll-margin-top:70px}
.rp-sec>.k{font-size:12.5px;color:var(--ink3)}.rp h2{font-size:22px;line-height:1.35;font-weight:800;letter-spacing:-.01em;margin:1px 0 12px;padding:0;text-wrap:balance}
.rp-tx{color:var(--ink2);max-width:46em;margin:11px 0 0!important}.rp-tx b{color:var(--ink)}
.rp-ph img{width:100%;max-height:170px;object-fit:cover;border-radius:4px;display:block}.rp-ph{margin:0}.rp-ph figcaption{font-size:11.5px;color:var(--ink3);margin-top:4px;line-height:1.4}
.rp-3{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border-top:1px solid var(--line);margin-top:12px}.rp-3>div{padding:9px 14px}.rp-3>div:first-child{padding-left:0}.rp-3>div+div{border-left:1px solid var(--line)}
.rp-q{font-size:13px;padding:7px 0;border-bottom:1px solid #EAEDF2}.rp-q i{display:block;font-style:normal;color:var(--ink3);font-size:12px;line-height:1.5}
.rp-lg{display:flex;gap:14px;font-size:12px;color:var(--ink2);margin-bottom:3px}.rp-lg i{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:5px;vertical-align:3px}.rp-lg i.b{height:9px;width:9px;vertical-align:0}
.rp-gr td b{white-space:nowrap}.rp-gr td,.rp-gr th{text-align:center!important;padding:6px 4px!important;white-space:normal!important}.rp-gr td:first-child,.rp-gr th:first-child{text-align:left!important;width:27%}.rp-gr td small,.rp-gr th small{display:block;color:var(--ink3);font-weight:400;font-size:12px}.rp-gr .now{background:#E8EEFB}
.rp-sc{display:grid;grid-template-columns:22px 1fr 52px;gap:8px;align-items:center;font-size:13px;padding:2px 0}.rp-sc i{display:block;height:9px;background:#EEF1F6;border-radius:0 4px 4px 0}.rp-sc i i{background:var(--blue)}.rp-sc b{text-align:right}
.rp-ev{display:grid;grid-template-columns:28px 1fr;gap:10px;padding:10px 0;border-bottom:1px solid #EAEDF2}.rp-ev .no{width:22px;height:22px;border-radius:50%;background:var(--ink);color:#fff;font-size:12.5px;font-weight:700;text-align:center;line-height:22px}
.rp-ev p{color:var(--ink2);font-size:13px}.rp-ev ul{margin:3px 0 0;padding-left:16px;font-size:13px;color:var(--ink2)}.rp-ev li{margin:1px 0}
.rp .only-ph{display:none}
@media screen and (max-width:760px){.rp .only-ph{display:block}.rp .only-pc{display:none}.rp-bk .x{max-width:52%}.rp{padding:16px 15px 24px;font-size:15px}.rp .rp-gr td b{font-size:13px}.rp .rp-gr td:first-child{font-size:12.5px;width:23%}.rp h1{font-size:24px}.rp-g,.rp-2,.rp-bk{grid-template-columns:minmax(0,1fr)}.rp-ax,.rp-3{grid-template-columns:minmax(0,1fr)}
 .rp-ax>div,.rp-3>div{padding:8px 0}.rp-ax>div+div,.rp-3>div+div{border-left:0;border-top:1px solid var(--line)}.rp-sd p,.rp-bk>div,.rp table{font-size:14px}.rp-scroll{overflow-x:auto}.rp-top{flex-wrap:wrap}}
@media print{@page{size:A4;margin:11mm 12mm}.rp{max-width:none;padding:0;font-size:11.4px;line-height:1.5}.rp h1{font-size:22px;margin-bottom:9px}.rp-hd{padding-top:9px}.rp-nm,.rp-px{font-size:15px}.rp-g{grid-template-columns:minmax(0,1fr) 205px;gap:20px;margin-top:11px}
 .rp-ax .v{font-size:14px}.rp-ax .l,.rp-ax .d,.rp-top,.rp-lg,.rp-sec>.k{font-size:10.2px}.rp-ax>div{padding:5px 10px}.rp h3{font-size:11.8px;margin-bottom:5px;padding-bottom:3px}.rp-pt{margin-bottom:6px}.rp-pt b{font-size:12.8px}.rp-2{margin-top:9px;gap:18px}.rp-sd{margin-bottom:5px}
 .rp-sd p,.rp table,.rp-bk>div,.rp-toc,.rp-q,.rp-sc,.rp-ev p,.rp-ev ul{font-size:10.6px}.rp-gr td,.rp-gr th{padding:3px 3px!important}.rp-gr td small,.rp-gr th small{font-size:9.4px}.rp-ev{padding:5px 0;break-inside:avoid}.rp td,.rp th{padding:2.6px 0 2.6px 6px}.rp thead th{font-size:10.2px}.rp-full{margin-top:10px}.rp-src,.rp-q i,.rp-ph figcaption{font-size:9.4px;margin-top:3px!important}.rp-ph img{max-height:none}.rp-ph{max-width:62%}.rp-3 div{font-size:10.6px!important}.rp-side h3{margin-top:9px}.rp-bk>div{padding:2.6px 0}
 .rp-toc{display:none}.rp-p1{break-after:page}.rp-sec{margin-top:20px}.rp-sec>.k{break-after:avoid}.rp table{break-inside:avoid}.rp h2{font-size:16.5px;margin-bottom:8px;break-after:avoid}.rp h3{break-after:avoid}.rp-fig,.rp tr,.rp-q,.rp-3,.rp-ph{break-inside:avoid}.rp-tx{margin-top:7px!important}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
</style>"""

CSS += """<style>
.rp-pg{border-top:2px solid var(--ink);margin-top:38px;padding-top:8px;scroll-margin-top:70px}.rp-pg.p1{border:0;margin:0;padding:0}
.rp-qn{display:flex;justify-content:space-between;gap:12px;font-size:13px;color:var(--ink3)}.rp-qn b{color:var(--blue);font-weight:700}
.rp-an{display:grid;grid-template-columns:auto minmax(0,1fr);gap:18px;align-items:center;margin:8px 0 14px}.rp-an .n{font-size:44px;font-weight:800;line-height:1.05;letter-spacing:-.03em;color:var(--blue);white-space:nowrap}
.rp-an .n small{display:block;font-size:12.5px;font-weight:500;letter-spacing:0;color:var(--ink3);margin-top:4px;line-height:1.3}.rp-an h2{margin:0;border-left:1px solid var(--line);padding-left:18px}
.rp-half{border-top:1px solid var(--ink3);margin-top:18px;padding-top:4px}
.rp-v6{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--ink)}
.rp-v{padding:13px 18px 14px 0;border-bottom:1px solid var(--line);display:flex;flex-direction:column;color:inherit!important;text-decoration:none!important}.rp-v:not(:nth-child(3n+1)){padding-left:18px;border-left:1px solid var(--line)}
.rp-v .k{display:flex;justify-content:space-between;font-size:13px;font-weight:700}.rp-v .k i{font-style:normal;font-weight:400;color:var(--ink3)}
.rp-v .n{font-size:42px;font-weight:800;line-height:1.12;letter-spacing:-.03em;color:var(--blue);margin-top:4px}.rp-v .u{font-size:12.5px;color:var(--ink3)}.rp-v .t{font-size:14.5px;line-height:1.5;margin:7px 0 10px}.rp-v .bs{margin-top:auto}
.rp-pl{display:grid;grid-template-columns:66px 1fr 34px;gap:8px;align-items:center;font-size:12.5px;color:var(--ink2);line-height:1.7}.rp-pl .tr{position:relative;height:4px;border-radius:2px;background:#DDE3EC}.rp-pl .tr i{position:absolute;top:-4px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:var(--blue);border:2px solid #fff;box-shadow:0 0 0 1px var(--blue)}.rp-pl b{text-align:right;color:var(--ink)}
.rp-sub{font-size:16px;color:var(--ink2);margin:-8px 0 16px!important}
.rp-bb{display:grid;grid-template-columns:1fr 1fr;gap:26px;margin-top:16px}.rp-bb h3{border-bottom-width:2px}.rp-bb b{font-size:15.5px;line-height:1.4;display:block}.rp-bb p{color:var(--ink2);font-size:13.5px}
.rp-e3{display:grid;grid-template-columns:repeat(var(--n,3),minmax(0,1fr));gap:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);margin-top:12px}.rp-e3>div{padding:9px 14px}.rp-e3>div:first-child{padding-left:0}.rp-e3>div+div{border-left:1px solid var(--line)}.rp-e3 b{display:block;font-size:14px;line-height:1.4}.rp-e3 p{font-size:13px;color:var(--ink2);line-height:1.5}
.rp-eq{display:flex;align-items:baseline;justify-content:center;gap:14px;flex-wrap:wrap;padding:8px 0;font-size:13px;color:var(--ink3)}.rp-eq b{display:block;font-size:25px;line-height:1.15;color:var(--ink);letter-spacing:-.02em}.rp-eq span{text-align:center}.rp-eq i{font-style:normal;font-size:20px}
.rp-c2{display:grid;grid-template-columns:1fr 1fr;gap:0 24px}.rp-c2 .rp-ev{align-content:start}
.rp-tl{display:grid;gap:0;margin:16px 0 4px}.rp-tl>div{border-top:2px solid var(--blue);padding:14px 14px 0 0;position:relative}.rp-tl>div:before{content:'';position:absolute;top:-8px;left:0;width:10px;height:10px;border-radius:50%;background:var(--blue);border:2px solid #fff;box-shadow:0 0 0 1px var(--blue)}
.rp-tl .un{border-top-style:dashed;border-color:var(--ink3)}.rp-tl .un:before{background:#fff;box-shadow:0 0 0 1.5px var(--ink3)}.rp-tl .d{font-size:17px;font-weight:800;line-height:1.3}.rp-tl .t{font-weight:700;font-size:14px;line-height:1.4}.rp-tl p{font-size:13px;color:var(--ink2);line-height:1.5}
.rp-my td:first-child{width:30%;font-weight:600}.rp-lo td:nth-child(3),.rp-lo th:nth-child(3){text-align:left;white-space:normal}
.rp-ty{font-size:24px;font-weight:800;line-height:1.3}.rp ol.ck{margin:7px 0 0;padding-left:20px;font-size:13.5px}.rp ol.ck li{margin:2px 0}
.rp-foot{font-size:12px;color:var(--ink3);line-height:1.5;margin-top:12px!important}
.rp .only-pr{display:none}
.rp details{margin-top:14px;border:1px solid var(--line);border-radius:6px;padding:0 16px}.rp summary{cursor:pointer;padding:11px 0;font-weight:700;font-size:14px;color:var(--blue)}.rp details[open]{padding-bottom:16px}
@media screen and (max-width:760px){.rp-v6{grid-template-columns:repeat(2,minmax(0,1fr))}.rp-v:nth-child(n){padding:11px 12px 12px 0;border-left:0}.rp-v:nth-child(2n){padding:11px 0 12px 12px;border-left:1px solid var(--line)}.rp-v .n{font-size:35px}.rp-v .t{font-size:14px}.rp-pl{grid-template-columns:1fr auto}.rp-pl .tr{grid-column:1/3;grid-row:2;margin:3px 6px 9px}
 .rp-an{grid-template-columns:minmax(0,1fr);gap:4px}.rp-an h2{border:0;padding:0}.rp-an .n small{display:inline;margin-left:8px}.rp-bb,.rp-c2,.rp-e3{grid-template-columns:minmax(0,1fr)}.rp-bb{gap:14px}.rp-e3>div{padding:8px 0}.rp-e3>div+div{border-left:0;border-top:1px solid var(--line)}
 .rp-tl{grid-template-columns:minmax(0,1fr)!important;margin-left:5px}.rp-2 td:first-child{white-space:normal;word-break:break-word}.rp-2 table td,.rp-2 table th{padding-left:5px}.rp-2 table td:first-child{padding-left:0}.rp-tl>div{border-top:0;border-left:2px solid var(--blue);padding:0 0 16px 18px}.rp-tl .un{border-left-style:dashed}.rp-tl>div:before{top:5px;left:-8px}.rp h2{font-size:20px}}
@media print{.rp-pg,.rp-pg.p1{zoom:1.1;height:248mm;overflow:hidden;margin:0;padding:0;border:0;display:flex;flex-direction:column;break-after:page}.rp .only-pr{display:block}.rp .no-pr{display:none}.rp-tx{font-size:12px;margin-top:5px!important}.rp-pg:last-child{break-after:auto}.rp details{display:none}.rp-qn,.rp-foot{font-size:10.4px}.rp-foot{margin-top:auto!important;padding-top:8px;border-top:1px solid var(--line)}
 .rp-pg>.rp-qn{border-bottom:2px solid var(--ink);padding-bottom:5px}.rp h1{font-size:30px;margin:8px 0 12px;line-height:1.25}.rp-sub{font-size:14px;margin:-4px 0 16px!important}.rp-nm,.rp-px{font-size:17px}
 .rp-v6{grid-template-columns:repeat(2,minmax(0,1fr))}.rp-v:nth-child(n){padding:11px 20px 13px 0;border-left:0}.rp-v:nth-child(2n){padding:11px 0 13px 20px;border-left:1px solid var(--line)}.rp-v .n{font-size:46px}.rp-v .t{font-size:14px;margin:7px 0 13px}.rp-v .u,.rp-v .k,.rp-pl{font-size:11.6px}
 .rp-bb{margin-top:15px}.rp-bb b{font-size:14px}.rp-bb p{font-size:12px}.rp-bb h3{font-size:12px}
 .rp-an{margin:10px 0 12px;gap:16px}.rp-an .n{font-size:38px}.rp-an .n small{font-size:10.6px}.rp h2{font-size:18.5px;margin:0}.rp-an h2{padding-left:16px}.rp-half{margin-top:14px;padding-top:0}
 .rp-e3{margin-top:9px}.rp-e3>div{padding:7px 11px}.rp-e3 b{font-size:12px}.rp-e3 p,.rp-ev p,.rp-ev ul,.rp-tl p,.rp ol.ck,.rp table{font-size:11.2px}.rp-eq{font-size:11px;padding:5px 0}.rp-eq b{font-size:20px}.rp-tl .d{font-size:14px}.rp-tl .t{font-size:12px}.rp-ty{font-size:19px}
 .rp-src{font-size:10px}.rp td,.rp th{padding:3.6px 0 3.6px 7px}.rp h3{font-size:12.4px;margin-bottom:6px}.rp-gr td,.rp-gr th{padding:4px 3px!important}.rp-gr td small,.rp-gr th small{font-size:10px}.rp-ev{padding:7px 0}.rp-lg{font-size:10.8px}.rp-ph{max-width:none}.rp-ph img{max-height:98px}}
</style>"""

TONE = {'good': UP, 'mid': WARN, 'bad': DOWN, 'na': GRAY}


# ── 그림(SVG) ─────────────────────────────────────────────────────────────
def _nice(lo, hi, n=4):
    span = (hi - lo) or abs(hi) or 1
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw)
    a = math.ceil(lo / step - 1e-9)
    return [k * step for k in range(a, int(math.floor(hi / step + 1e-9)) + 1)]


def _lab(v):
    if 0 < abs(v) < 1:
        return f'{v:.2f}'
    return f"{v:,.0f}" if abs(v) >= 10 or v == int(v) else f"{v:,.1f}"


def line(series, W=560, H=210, unit='', refs=(), fs=12, xfmt=None, ends=True, pad_r=62, zero=False):
    """series = [(이름, 색, [(날짜, 값)])] · refs = [(이름, 값)] 점선. 축은 하나."""
    vals = [v for _, _, s in series for _, v in s if v is not None] + [v for _, v in refs]
    if len(vals) < 2:
        return ''
    lo, hi = min(vals), max(vals)
    if zero:
        lo, hi = min(lo, 0), max(hi, 0)
    m = (hi - lo) * .06 or 1
    lo, hi = lo - (0 if zero and lo == 0 else m), hi + m
    L, R, T, B = max(40, 12 + max(len(_lab(t)) for t in _nice(lo, hi)) * fs * .58), W - pad_r, 8, H - 22
    n = max(len(s) for _, _, s in series)
    lead = max((x[2] for x in series), key=len)
    try:                                                   # 날짜 축은 실제 간격대로 — 기록이 빈 구간이 붙어 보이지 않게
        o = [date.fromisoformat(d).toordinal() for d, _ in lead]
    except ValueError:
        o = list(range(n))
    X = lambda i, k: L + (R - L) * (o[i + n - k] - o[0]) / ((o[-1] - o[0]) or 1)
    Y = lambda v: B - (B - T) * (v - lo) / (hi - lo)
    g = ''.join(f"<line x1='{L}' x2='{R}' y1='{Y(t):.1f}' y2='{Y(t):.1f}' stroke='#E6EAF0'/><text x='{L - 6}' y='{Y(t) + 4:.1f}' font-size='{fs}' fill='#5B6678' text-anchor='end'>{_lab(t)}</text>" for t in _nice(lo, hi))
    for nm, v in refs:
        g += f"<line x1='{L}' x2='{R}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' stroke='#5B6678' stroke-width='1.2' stroke-dasharray='6 4'/><text x='{R + 5}' y='{Y(v) + 4:.1f}' font-size='{fs}' fill='#5B6678'>{e(nm)}</text>"
    endy = []
    for nm, col, s in series:
        pts = [(X(i, len(s)), Y(v)) for i, (_, v) in enumerate(s) if v is not None]
        g += f"<polyline points='{' '.join(f'{a:.1f},{b:.1f}' for a, b in pts)}' fill='none' stroke='{col}' stroke-width='2' stroke-linejoin='round' stroke-linecap='round'/>"
        a, b = pts[-1]
        g += f"<circle cx='{a:.1f}' cy='{b:.1f}' r='4' fill='{col}' stroke='#fff' stroke-width='2'/>"
        endy.append([b, _lab([v for _, v in s if v is not None][-1]) + unit])
        step = max(1, len(s) // 60)
        g += ''.join(f"<circle cx='{X(i, len(s)):.1f}' cy='{Y(v):.1f}' r='7' fill='transparent'><title>{e(nm)} {e(d)}: {_lab(v)}{unit}</title></circle>" for i, (d, v) in enumerate(s) if v is not None and i % step == 0)
    if ends:
        endy.sort()
        for i in range(1, len(endy)):
            endy[i][0] = max(endy[i][0], endy[i - 1][0] + fs + 2)
        g += ''.join(f"<text x='{R + 8}' y='{y + 4:.1f}' font-size='{fs + 1}' font-weight='700' fill='#0F172A'>{t}</text>" for y, t in endy)
    s = lead
    mid = min(range(n), key=lambda i: abs(o[i] - (o[0] + o[-1]) / 2))
    xf = xfmt or (lambda d: f"{d[2:4]}.{d[5:7]}")
    for i in sorted({0, mid, n - 1}):
        g += f"<text x='{X(i, n):.1f}' y='{H - 5}' font-size='{fs}' fill='#5B6678' text-anchor='{'start' if i == 0 else 'end' if i == n - 1 else 'middle'}'>{e(xf(s[i][0]))}</text>"
    return f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='{e(', '.join(x[0] for x in series))} 추이'>{g}</svg>"


def wide(series, H=230, **k):
    """가로로 긴 선 그림 — 폰에서는 같은 자료를 좁은 판형으로 다시 그린다(줄이면 글자가 안 보인다)."""
    pc, ph = line(series, W=960, H=H, **k), line(series, W=360, H=210, **k)
    return f"<div class='only-pc'>{pc}</div><div class='only-ph'>{ph}</div>" if pc else ''


def bars(labs, groups, fmt, W=560, H=210, fs=12, est=()):
    """groups = [(이름, 색, 값들)] — 묶은 세로 막대. 마지막 칸에만 숫자."""
    vals = [v for _, _, vs in groups for v in vs if v is not None]
    if not vals:
        return ''
    lo, hi = min(0, min(vals)), max(0, max(vals))
    hi += (hi - lo) * .12
    lo -= (hi - lo) * .1 if lo < 0 else 0
    L, R, T, B = 4, W - 4, 6, H - 22
    Y = lambda v: B - (B - T) * (v - lo) / ((hi - lo) or 1)
    slot = (R - L) / len(labs)
    bw = min(24, slot * .74 / len(groups))
    g = ''
    for i, lb in enumerate(labs):
        x0 = L + slot * i + (slot - bw * len(groups) - 2 * (len(groups) - 1)) / 2
        for j, (nm, col, vs) in enumerate(groups):
            v = vs[i]
            if v is None:
                continue
            x, y0, y1 = x0 + j * (bw + 2), Y(0), Y(v)
            h, r = abs(y1 - y0), min(4, abs(y1 - y0))
            d = (f"M{x:.1f},{y0:.1f}V{y1 + r:.1f}q0,-{r} {r},-{r}h{bw - 2 * r:.1f}q{r},0 {r},{r}V{y0:.1f}z" if v >= 0 else
                 f"M{x:.1f},{y0:.1f}V{y1 - r:.1f}q0,{r} {r},{r}h{bw - 2 * r:.1f}q{r},0 {r},-{r}V{y0:.1f}z")
            g += f"<path d='{d}' fill='{col}'{' fill-opacity=.45' if i in est else ''}><title>{e(lb)} {e(nm)}: {e(fmt(v))}</title></path>"
        g += f"<text x='{L + slot * (i + .5):.1f}' y='{H - 5}' font-size='{fs}' fill='#5B6678' text-anchor='middle'>{e(lb)}</text>"
    g += f"<line x1='{L}' x2='{R}' y1='{Y(0):.1f}' y2='{Y(0):.1f}' stroke='#B6BECB'/>"
    return f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='{e(', '.join(x[0] for x in groups))}'>{g}</svg>"


def legend(items, box=False):
    return "<div class='rp-lg'>" + ''.join(f"<span><i class='{'b' if box else ''}' style='background:{c}'></i>{e(n)}</span>" for n, c in items) + '</div>'


def cyc_chart(rep, W=960, H=300, fs=12):
    """장기 주가(로그 눈금) + 하락·상승 구간 색 + 큰 구간 번호."""
    c, px_ = rep['cycle'], [x for x in rep['px_l'] if x[1] > 0]
    if not c or len(px_) < 10:
        return ''
    o = [date.fromisoformat(d).toordinal() for d, _ in px_]
    ys = [v for _, v in px_] + [g[k] for g in c['legs'] for k in ('p0', 'p1')]
    lo, hi = math.log10(min(ys)) - .03, math.log10(max(ys)) + .09
    L, R, T, B = 56 if W > 500 else 46, W - 8, 8, H - 22
    X = lambda d: L + (R - L) * (min(max(d, o[0]), o[-1]) - o[0]) / ((o[-1] - o[0]) or 1)
    Y = lambda v: B - (B - T) * (math.log10(v) - lo) / ((hi - lo) or 1)
    od = lambda t: date.fromisoformat(t).toordinal()
    g = ''.join(f"<rect x='{X(od(k['start'])):.1f}' y='{T}' width='{max(.6, X(od(k['end'])) - X(od(k['start']))):.1f}' height='{B - T}' fill='{DOWN if k['dir'] == 'down' else UP}' fill-opacity='{.13 if k.get('no') or k['live'] else .08}'><title>{k['start']} ~ {k['end']} {pct(k['ret'])}</title></rect>" for k in c['legs'])
    tk = [m * 10 ** n for n in range(math.floor(lo), math.ceil(hi) + 1) for m in ((1, 2, 5) if hi - lo < 1.6 else (1, 3) if hi - lo < 2.6 else (1,)) if lo <= math.log10(m * 10 ** n) <= hi]
    big = max(ys) >= 1e5
    lab = lambda v: (f"{v / 1e4:g}만" if v >= 1e4 else f'{v:,.0f}') if big else f'{v:,.0f}' if v >= 1 else f'{v:g}'
    g += ''.join(f"<line x1='{L}' x2='{R}' y1='{Y(t):.1f}' y2='{Y(t):.1f}' stroke='#DDE2EA'/><text x='{L - 6}' y='{Y(t) + 4:.1f}' font-size='{fs}' fill='#5B6678' text-anchor='end'>{lab(t)}</text>" for t in tk)
    g += f"<polyline points='{' '.join(f'{X(a):.1f},{Y(v):.1f}' for a, (_, v) in zip(o, px_))}' fill='none' stroke='{BLUE}' stroke-width='{1.8 if W > 500 else 1.4}' stroke-linejoin='round'/>"
    xs, nx = [], R - 11                                    # 오른쪽부터 자리를 잡아 겹치면 왼쪽으로 민다
    mk = [k for k in c['big'] if k.get('no')]
    for k in mk[::-1]:
        xs.append(min(X((od(k['start']) + od(k['end'])) / 2), nx))
        nx = xs[-1] - 22
    for k, x in zip(mk, xs[::-1]):                                     # 번호는 구간 끝에. 붙으면 위로 비켜 놓는다
        y = Y(k['p1'])
        y = max(T + 11, y - 16) if k['dir'] == 'up' else min(B - 11, y + 16)
        g += f"<circle cx='{x:.1f}' cy='{y:.1f}' r='9.5' fill='#0F172A' stroke='#fff' stroke-width='2'/><text x='{x:.1f}' y='{y + 4:.1f}' font-size='12' font-weight='700' fill='#fff' text-anchor='middle'>{k['no']}</text>"
    y0, y1 = int(px_[0][0][:4]), int(px_[-1][0][:4])
    st = max(1, round((y1 - y0) / (8 if W > 500 else 4)))
    for y in range(y0 + 1, y1 + 1, st):
        x = X(date(y, 1, 1).toordinal())
        g += f"<text x='{min(x, R - 14):.1f}' y='{H - 5}' font-size='{fs}' fill='#5B6678' text-anchor='middle'>{y}</text>"
    return f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='장기 주가와 상승·하락 구간'>{g}</svg>"


def waterfall(r, kr, W=480, H=225):
    """매출 → 매출총이익 → 영업이익 → 순이익. 차감은 회색 빨강, 남은 돈은 파랑."""
    rv, gp, op, ni = (M.num((r or {}).get(k)) for k in ('revenue', 'gross', 'op_income', 'net_income'))
    if not rv or gp is None or op is None:
        return ''
    st = [('매출', 0, rv, 'rev'), ('원가', rv, gp, 'cost'), ('매출총이익', 0, gp, 'sum'), ('판관·연구', gp, op, 'cost'), ('영업이익', 0, op, 'sum')]
    st += [('영업 밖·세금', op, ni, 'gain' if ni >= op else 'cost'), ('순이익', 0, ni, 'sum')] if ni is not None else []
    lo, hi = min(0, *(min(a, b) for _, a, b, _ in st)), max(max(a, b) for _, a, b, _ in st)
    T, B, w = 20, H - 24, W / len(st)
    Y = lambda v: B - (B - T) * (v - lo) / ((hi - lo) or 1)
    col = {'rev': '#93B4F5', 'cost': '#D6A5A0', 'gain': '#9CCBAA', 'sum': BLUE}
    g = f"<line x1='0' x2='{W}' y1='{Y(0):.1f}' y2='{Y(0):.1f}' stroke='#B6BECB'/>"
    for i, (n, a, b, k) in enumerate(st):
        y0, y1 = min(Y(a), Y(b)), max(Y(a), Y(b))
        v = b - a if k in ('cost', 'gain') else b
        g += (f"<rect x='{i * w + w * .16:.1f}' y='{y0:.1f}' width='{w * .68:.1f}' height='{max(1.5, y1 - y0):.1f}' rx='2' fill='{DOWN if k == 'sum' and b < 0 else col[k]}'><title>{n} {won(v, kr)}</title></rect>"
              f"<text x='{(i + .5) * w:.1f}' y='{y0 - 5:.1f}' font-size='12' font-weight='700' text-anchor='middle' fill='#0F172A'>{v / rv * 100:,.0f}%</text><text x='{(i + .5) * w:.1f}' y='{H - 6}' font-size='11.5' text-anchor='middle' fill='#5B6678'>{n}</text>")
    return f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='매출이 이익이 되는 흐름'>{g}</svg>"


# ── 조각 ──────────────────────────────────────────────────────────────────
def _grid(rep, full=False):
    s, kr = rep['grid'], rep['kr']
    if not s['ok']:
        return f"<p class='rp-tx' style='margin-top:0!important'><b>계산 불가.</b> {e(s['why'])}. 억지로 만든 숫자는 적지 않는다.</p>"
    vs = lambda v: f"<small>{pct((v / rep['price'] - 1) * 100)}</small>"
    h = ''.join(f"<th>{c['k']}<small>{s['mult']} {c['m']:.1f}배</small></th>" if c['m'] else f"<th>{c['k']}<small>-</small></th>" for c in s['cols'])
    b = ''.join(f"<tr><td>{x['k']}<small>{'주당 ' + px(x['base'], kr) if x['base'] else '전망 없음'}</small></td>" + ''.join(
        '<td>-</td>' if v is None else f"<td class='{'now' if (i, j) == (1, 1) else ''}'><b>{px(v, kr)}</b>{'<small>지금 주가</small>' if (i, j) == (1, 1) else vs(v)}</td>" for j, v in enumerate(x['cells'])) + '</tr>' for i, x in enumerate(s['rows']))
    c, z = rep['cons'], s['size']
    t = [M.num(c.get(k)) for k in ('bear', 'base', 'bull')]
    cons = (f"<p class='rp-tx' style='margin-top:7px!important'>증권사 목표주가: 최저 <b>{px(t[0], kr)}</b>, 평균 <b>{px(t[1], kr)}</b>, 최고 <b>{px(t[2], kr)}</b>{f' ({c["n"]:.0f}명)' if c.get('n') else ''}</p>" if t[1] else "<p class='rp-tx' style='margin-top:7px!important'>증권사 목표주가가 없다.</p>")
    sz = f"매출 배수는 업종마다 달라 덩치가 비슷한 회사와는 가격으로 견주지 않는다(참고로 {z['n']}곳 중간값은 {z['med']:.1f}배)" if s['kind'] == 'ps' and z['med'] else (f"비슷한 덩치 = 같은 시장에서 시총이 절반~2배인 {z['n']}곳" + (f"({', '.join(z['names'])})" if z['n'] <= 8 and full else '') if z['med'] else f"비슷한 덩치 회사가 {z['n']}곳뿐이라 그 칸은 비웠다(5곳부터 계산)")
    more = (f" 앞으로 시장이 어떤 배수를 줄지는 알 수 없어, 회사의 옛 배수로 가격을 정하지 않는다. {e(s['why'])}했다. '절반'과 '30% 낮게'는 견주어 보려고 정한 값이다." if full else '')
    return f"<div class='rp-fig'><table class='rp-gr'><thead><tr><th></th>{h}</tr></thead><tbody>{b}</tbody></table></div>{cons}<p class='rp-src'>어느 칸이 맞다는 예측이 아니라, 가정마다 주가가 얼마가 되는지 보여 주는 표다. {sz}.{more}</p>"


def _can(rep, full=False):
    c = rep['canslim']
    if not c:
        return "<p class='rp-tx'>실적 기록이 부족해 점수를 낼 수 없다.</p>"
    b = lambda k, v, mx: f"<div class='rp-sc'><span>{k}</span><i><i style='width:{max(0, min(100, (v or 0) / mx * 100)):.0f}%'></i></i><b>{'-' if v is None else v}<span style='color:#5B6678;font-weight:400'>/{mx}</span></b></div>"
    top = f"<div style='font-size:13px;color:var(--ink2)'><b style='font-size:18px;color:var(--ink)'>{c['total']}점</b> C+A+N 합계</div>" + b('C', c['C'], 25) + b('A', c['A'], 25) + b('N', c['N'], 41)
    say = [x for x in (c['c_note'] and 'C: ' + c['c_note'], c['a_note'] and 'A: ' + c['a_note']) if x]
    miss = 5 - c['known']
    foot = (f"N 5개 항목 중 {miss}개는 확인하지 못해 0점으로 셌다. " if miss else '')
    if not full:
        return top + f"<p class='rp-src'>{e(foot)}{'A가 0점인 이유는 화면의 더 보기에. ' if c['a_note'] and c['A'] == 0 else ''}</p>"
    kr = rep['kr']
    row = lambda k, w, p, src=None: f"<tr><td>{k}</td><td>{e(w)}{f' <a href="{e(src)}" target="_blank" rel="noopener">원문</a>' if src else ''}</td><td style='text-align:right!important'><b>{p}</b></td></tr>"
    pt = lambda v: '확인 못 함' if v is None else f'{v}점'
    g = lambda v: '-' if v is None else f'{v:+,.0f}%'
    t = "<table class='tx rp-ct'><thead><tr><th>항목</th><th style='text-align:left'>근거</th><th>점수</th></tr></thead><tbody>"
    t += row('C 최근 분기', f"영업이익 {won(c['op'][0], kr)} → {won(c['op'][1], kr)}, 1년 전 대비 {g(c['c_g']) if not c['turn'] else '흑자 전환'}", pt(c['C']))
    t += row('A 3개 연도', ' → '.join(won(v, kr) for v in c['ops']) + (f", 연평균 {g(c['a_g'])}" if c['a_g'] else ''), pt(c['A']))
    t += ''.join(row('N ' + x['k'], x['why'], pt(x['pt']), x['src']) for x in c['rows']) + '</tbody></table>'
    return (top + "<div style='height:8px'></div>" + t + ''.join(f"<p class='rp-tx'>{e(x)}.</p>" for x in say) + "<div style='height:10px'></div>" + _breaks(rep['letters']).replace('>해당<', '>미달<').replace('>정상<', '>충족<')
            + f"<p class='rp-src'>{e(foot)}C = 분기 영업이익 증가율 − 5, A = 3개 연도 연평균 증가율 − 5, 각각 0~25점. 체슬리투자자문이 공개한 채점 방식을 따라 계산했고, 그 회사가 매긴 점수가 아니다. 점수가 높은 종목이 그 뒤에 더 올랐는지는 검증하지 않았다.</p>")


def _annual(rep):
    a, kr = rep['annual'], rep['kr']
    if not a['cols']:
        return "<p class='rp-tx'>연간 실적 자료가 없다.</p>"
    big = max([abs(v) for v in a['rows']['매출'] if v is not None] or [0])
    u, d = (('조원', 1e12) if big >= 1e12 else ('억원', 1e8)) if kr else ('억달러', 1e8)
    f = lambda v: '-' if v is None else f"{v / d:,.1f}" if u == '조원' or big < 1e10 and not kr else f"{v / d:,.0f}"
    cl = lambda i: " class='est'" if i in a['est'] else ''
    h = ''.join(f"<th{cl(i)}>{e(c)}</th>" for i, c in enumerate(a['cols']))
    b = ''.join(f"<tr><td>{k}</td>" + ''.join(f"<td{cl(i)}>{f(v)}</td>" for i, v in enumerate(vs)) + '</tr>' for k, vs in a['rows'].items())
    b += '<tr><td>영업이익률(%)</td>' + ''.join(f"<td{cl(i)}>{'-' if v is None else f'{v:.1f}'}</td>" for i, v in enumerate(a['opm'])) + '</tr>'
    return (f"<div class='rp-scroll'><table><thead><tr><th>{u}</th>{h}</tr></thead><tbody>{b}</tbody></table></div>"
            f"<p class='rp-src'>{'회계연도 끝나는 달 기준. ' if not kr else ''}실적은 {'DART' if kr else 'SEC'} 공시, 전망(회색 칸)은 증권사 평균. '-'는 자료가 없는 칸이다.</p>")


def _breaks(rs):
    return "<div class='rp-bk'>" + ''.join(f"<div><span class='s' style='color:{ {'warn': DOWN, 'ok': UP}.get(r['state'], GRAY)}'>{ {'warn': '해당', 'ok': '정상'}.get(r['state'], '모름')}</span>"
                                          f"<span class='n'>{e(r['name'])}</span><span class='x'>{e(r.get('detail') or '')}</span></div>" for r in rs) + '</div>'


def _photo(rep, U=None):
    try:
        import ui_home as H
        import ui_industry as I
        hit = I.find(rep['sym'], I.load())
        return (I._photo(H, hit[2]).replace("<figure>", "<figure class='rp-ph'>") if hit else ''), hit
    except Exception:
        return '', None


def rebased(rep):
    s, i = rep['px_w'][-53:], rep['ix_w'][-53:]
    rb = lambda x: [(d, v / x[0][1] * 100) for d, v in x]
    out = [(rep['name'], BLUE, rb(s))] if len(s) > 1 else []
    return out + ([(rep['ix_name'].split(' ')[0], GRAY, rb(i))] if len(i) == len(s) and len(i) > 1 else [])


def _top(rep):
    return f"<div class='rp-top'><span><b>STOCK STUDIAN</b> 종목 리포트</span><span>{e(rep['sector'])} · {rep['date_lab']}</span></div>"


def _pl(v):
    """시장을 100곳으로 줄였을 때의 자리. 왼쪽이 앞."""
    if v['place'] is None:
        return f"<div class='rp-pl'><span>{e(v['name'])}</span><span style='color:#5B6678'>{'적자라 없음' if v['k'] == 'cheap' and v['n'] else '자료 없음'}</span><b></b></div>"
    return f"<div class='rp-pl' title='{v['n']:,}곳과 비교'><span>{e(v['name'])}</span><span class='tr'><i style='left:{min(97, max(3, v['place']))}%'></i></span><b>{v['place']}등</b></div>"


def _spark(rep, W=260, H=44):
    """장기 주가 한 줄(비율 눈금) — 모양만 보여 주고 숫자는 4쪽에 있다."""
    p = [math.log(v) for _, v in rep['px_l'] if v > 0]
    if len(p) < 10:
        return ''
    lo, hi = min(p), max(p)
    X, Y = lambda i: 4 + (W - 10) * i / (len(p) - 1), lambda v: H - 5 - (H - 10) * (v - lo) / ((hi - lo) or 1)
    return (f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='장기 주가 모양'><polyline points='{' '.join(f'{X(i):.1f},{Y(v):.1f}' for i, v in enumerate(p))}' fill='none' stroke='#93B4F5' stroke-width='1.6' stroke-linejoin='round'/>"
            f"<circle cx='{X(len(p) - 1):.1f}' cy='{Y(p[-1]):.1f}' r='4' fill='{BLUE}' stroke='#fff' stroke-width='1.5'/></svg>")


def _v6(rep, tag='a'):
    """꼭지 여섯 개의 결론 — 문장은 본문 큰 글씨와 같은 값(rep['v'])이다."""
    return "<div class='rp-v6'>" + ''.join(
        f"<{tag} class='rp-v'{f' href=#rp-{v["page"]}' if tag == 'a' else ''}><span class='k'>{v['t']}<i>{v['page']}쪽</i></span><span class='n'>{e(v['big'])}</span><span class='u'>{e(v['sub'])}</span>"
        f"<span class='t'>{e(v['line'])}</span><span class='bs'>{''.join(_pl(b) for b in v['bars']) or (_spark(rep) if v['k'] == 'px' else '')}</span></{tag}>" for v in rep['v'].values()) + '</div>'


def _cmp(rep):
    n = [v['n'] for v in rep['ranks'].values() if v['n']]
    m = '한국' if rep['kr'] else '미국'
    return (f"등수는 {m} 상장사를 100곳으로 줄였을 때의 순서이고 1등이 가장 앞이다. 실제로는 항목마다 값이 있는 {min(n):,}~{max(n):,}곳과 비교했다. 상대 위치일 뿐 좋은 투자라는 뜻이 아니다." if n else '시장 안 등수를 낼 자료가 없다.')


def _bb(rep):
    f = lambda xs: f"<b>{e(xs[0]['t'])}</b><p>{e(xs[0]['d'])}</p>" if xs else '<p>기준을 넘은 숫자가 없다.</p>'
    return f"<div class='rp-bb'><div><h3>좋게 보면</h3>{f(rep['bull'])}</div><div><h3>나쁘게 보면</h3>{f(rep['bear'])}</div></div>"


def page1(rep):
    kr = rep['kr']
    sub = f"<p class='rp-sub'>{e(rep['sub'])}</p>" if rep['sub'] else ''
    old = f" 글은 {rep['note']['quarter_end']} 분기까지의 내용(새 실적 반영 전)이다." if rep['note_old'] else ''
    return f"""<section class='rp-pg p1' id='rp-1'>{_top(rep)}
<div class='rp-hd'><div class='rp-nm'>{e(rep['name'])}<small>{e(rep['sym'])} · 시총 {won(rep['mcap'], kr)}</small></div><div class='rp-px'>{px(rep['price'], kr)}<small>전일 대비 {pct(rep['chg'], 1)}</small></div></div>
<h1>{e(rep['head'])}</h1>{sub}{_v6(rep)}{_bb(rep)}<p class='rp-foot'>{_cmp(rep)}{e(old)} 투자 권유가 아니다.</p></section>"""


def _an(v):
    """본문 결론 — 1쪽과 같은 숫자, 같은 문장."""
    return f"<div class='rp-an'><div class='n'>{e(v['big'])}<small>{e(v['sub'])}</small></div><h2>{e(v['line'])}</h2></div>"


def _page(rep, n, body, foot, more=''):
    m = f"<details><summary>더 보기: {more[0]}</summary>{more[1]}</details>" if more and more[1] else ''
    return f"<section class='rp-pg' id='rp-{n}'><div class='rp-qn'><b>{PAGES[n]}</b><span>{e(rep['name'])} · {n} / 5</span></div>{body}<p class='rp-foot'>{foot}</p>{m}</section>"


def _e3(xs):
    return f"<div class='rp-e3' style='--n:{min(3, len(xs))}'>" + ''.join(f"<div><b>{e(x['t'])}</b><p>{e(x['d'])}</p></div>" for x in xs[:3]) + '</div>' if xs else ''


_a = lambda u, t: f"<a href='{e(u)}' target='_blank' rel='noopener'>{e(t)}</a>" if u else e(t or '')


# ── 2쪽: 회사 ─────────────────────────────────────────────────────────────
def _hbar(rows, fmt):
    mx = max(v for _, v, _ in rows)
    return ''.join(f"<div style='display:grid;grid-template-columns:minmax(96px,28%) 1fr 78px;gap:10px;align-items:center;padding:4px 0'><span>{e(n)}</span><span style='background:#EEF1F6;height:13px;border-radius:0 4px 4px 0'><span style='display:block;width:{max(1, v / mx * 100):.1f}%;height:13px;background:{BLUE if on else '#93B4F5'};border-radius:0 4px 4px 0'></span></span><b style='text-align:right;white-space:nowrap'>{fmt(v)}</b></div>" for n, v, on in rows)


def _segbar(rep):
    x = sorted(((str(r.get('사업부문')), M.num(r.get('매출비중(%)')), True) for r in rep['segs'] if M.num(r.get('매출비중(%)')) is not None), key=lambda r: -r[1])[:6]
    return '<h3>사업별 매출 비중(%)</h3>' + _hbar(x, lambda v: f'{v:.0f}') if len(x) > 1 else ''


def _capbar(rep):
    """지도도 사업별 매출도 없는 회사 — 같은 업종 안에서의 덩치."""
    x = [(M.short_name(p['name']), p['mcap'], p['sym'] == rep['sym']) for p in rep['peers'][:7] if p.get('mcap')]
    return f"<h3>{e(rep['peer_label'] or '같은 업종')} 안에서의 시총</h3>" + _hbar(sorted(x, key=lambda r: -r[1]), lambda v: won(v, rep['kr'])) if len(x) > 1 else ''


def _map(rep, hit):
    import ui_home as H
    import ui_industry as I
    D, R, c = hit
    side, why = I.neck_side(D, R, c)
    return (f"{H.CSS}{I.CSS}<h3>{e(D['name'])} 산업 지도에서의 자리</h3><div class='hm im rp-fig rp-map'>{I.map_html(H, D, R, c['sym'])}</div>"
            f"<p class='rp-src'>단계별 최근 분기 매출 증가율과 1년 이익률의 중앙값({R['asof']}). 병목은 물건이 모자란 단계라는 뜻이다. <b>{e(side)}.</b> {e(why)}</p>")


def _peers(rep, full=False):
    ps, kr = [p for p in rep['peers'] if p.get('mcap')][:8 if full else 5], rep['kr']
    if len(ps) < 2:
        return ''
    ps = [dict(p, **{'PER(배)': None}) if (p.get('PER(배)') or 9) < 1 else p for p in ps]     # 1배 미만은 자회사 이익 전부를 더한 지배회사 값이라 비교가 안 된다(다우데이타 0.6배)
    r = lambda v, d=0, sg=True: '-' if v is None else f"{v:{'+' if sg else ''},.{d}f}"
    return ("<table><thead><tr><th>회사</th><th>시총</th><th>매출 증가(%)</th><th>PER(배)</th><th>RS</th></tr></thead><tbody>"
            + ''.join(f"<tr class='{'me' if x['sym'] == rep['sym'] else ''}'><td>{e(M.short_name(x['name']))}</td><td>{won(x['mcap'], kr)}</td><td>{r(x['매출YoY(%)'])}</td><td>{r(x['PER(배)'], 1, False)}</td><td>{r(x['RS'], 0, False)}</td></tr>" for x in ps) + '</tbody></table>')


ROLE = [('chief executive', '최고경영자'), ('ceo', '최고경영자'), ('chief financial', '재무 책임자'), ('cfo', '재무 책임자'), ('chief operating', '운영 책임자'), ('chief technology', '기술 책임자'), ('general counsel', '법무 책임자'), ('operations', '운영 책임자'), ('sales', '영업 책임자'), ('scientist', '연구 책임자'), ('president', '사장'), ('대표이사', '대표이사')]


def _cust(rep):
    c = rep['plan'].get('cust')
    return f"<p style='margin-top:7px'><b>주요 고객</b> {e(c['t'])} {_a(c['u'], c['src'])}</p>" if c else ''


def _people(rep):
    p = rep['people']
    off = [(re.sub(r'^(Mr|Ms|Mrs|Dr)\.\s+', '', ' '.join(str(o['name']).split())), next((k for w, k in ROLE if w in str(o.get('title') or '').lower()), o.get('title') or '')) for o in (p.get('officers') or [])[:3]]
    row = ''.join(f"<tr><td>{e(n)}</td><td>{e(t)}</td></tr>" for n, t in off)
    row += ''.join(f"<tr><td>{e(h['name'])}</td><td>지분 <b>{h['pct']:.1f}%</b>{f' ({e(h["relate"])})' if h.get('relate') else ''}</td></tr>" for h in (p.get('holders') or [])[:3])
    row += f"<tr><td>{'최대주주 쪽 합계' if rep['kr'] else '임원·이사 전체'}</td><td>지분 <b>{p['group']:.1f}%</b></td></tr>" if p.get('group') is not None else ''
    why = f"<p class='rp-src'>{_a(p.get('url'), p['src'])}, {e(p['asof'])}.</p>" if p.get('src') and p.get('holders') else f"<p class='rp-src'>지분: {e(p.get('why') or '자료를 받지 못함')}.</p>"
    return f"<h3>누가 이끌고, 누가 가지고 있나</h3>{f'<table>{row}</table>' if row else ''}{why}"


def _market(rep):
    m = rep['plan'].get('market')
    if not m:
        return "<h3>시장은 얼마나 큰가</h3><p style='color:#5B6678'>출처를 확인한 시장 규모 자료가 없다. 조사 기관마다 차이가 커서 어림값을 적지 않았다.</p>"
    return f"<h3>시장은 얼마나 큰가</h3><b style='font-size:1.1em'>{e(m['t'])}</b><p style='color:var(--ink2)'>{e(m['d'])}</p><p class='rp-src'>{_a(m['u'], m['src'])}{', ' + _a(m['u2'], m['src2']) if m.get('u2') else ''}</p>"


def _bizfig(rep, hit):
    return _map(rep, hit) if hit else _segbar(rep) or _capbar(rep)


def s_biz(rep):
    ph, hit = _photo(rep)
    one = '' if '(영문 원문' in rep['one'][:12] or rep['one'].rstrip('.') == rep['v']['biz']['line'].rstrip('.') else rep['one']
    c = hit[2] if hit else None
    b = _an(rep['v']['biz']) + (f"<p class='rp-tx' style='margin:0 0 10px!important'>{e(one)}</p>" if one else '')
    b += f"<div class='rp-fig'>{_bizfig(rep, hit)}</div>"
    riv = ((rep['note'] or {}).get('canslim') or {})
    rv = f"<p class='rp-src'>공시에 적힌 경쟁사: {e(', '.join(riv['rivals']))} ({_a(riv['rivals_src'], '원문')}).</p>" if riv.get('rivals') else ''
    b += f"<div class='rp-2'><div><h3>같은 업종과 비교 ({e(rep['peer_label'] or '업종')})</h3>{_peers(rep) or '<p>비교할 회사가 없다.</p>'}{rv}</div><div>{_market(rep)}{_cust(rep)}</div></div>"
    b += f"<div class='rp-2'><div>{_people(rep)}</div><div>" + (f"<h3>대표 제품</h3>{ph}<p style='color:var(--ink2);margin-top:5px'>{e(c['product'])}</p>" if ph else _segbar(rep) if hit else '') + '</div></div>'
    more = _rank(rep) + (_segbar(rep) if hit and ph else '')
    return _page(rep, 2, b, f"사업별 매출은 {e(rep['seg_meta'].get('src_short') or '자료 없음')}. 매출 증가는 최근 분기, 1년 전 대비. RS는 주가 힘의 순위로 100이 가장 강하다.", ('업종 안 순위', more))


# ── 3쪽: 실적과 가격 ──────────────────────────────────────────────────────
def _qbars(rep, W=480, H=170):
    qs = rep['quarters']
    return legend([('매출', '#93B4F5'), ('영업이익', BLUE)], True) + bars([x['lab'] for x in qs], [('매출', '#93B4F5', [x['rev'] for x in qs]), ('영업이익', BLUE, [x['op'] for x in qs])], lambda v: won(v, rep['kr']), W=W, H=H) if qs else ''


def _eq(rep):
    s = rep['split']
    if not s:
        return ''
    p = lambda v: f"<b>{pct(v)}</b>"
    return f"<div class='rp-eq'><span>{p(s['px'])}1년 주가</span><i>=</i><span>{p(s['e'])}{s['lab']}</span><i>×</i><span>{p(s['m'])}시장이 주는 배수({s['mult']})</span></div>"


def _money(rep):
    """매출이 이익이 되는 흐름 + 남는 현금."""
    kr, w, c = rep['kr'], waterfall(rep['stm'], rep['kr']), rep['cash']
    a = f"<div class='rp-fig'><h3>매출 100원이 이익이 되기까지 ({e(str(rep['stm'].get('period')))} 분기)</h3>{w}</div>" if w else ''
    x = [r for r in rep['stm_a'] if M.num(r.get('op_cf')) is not None and M.num(r.get('capex')) is not None][:5][::-1]
    d = ''
    if len(x) > 1:
        d = (f"<div class='rp-fig'><h3>영업으로 번 현금과 설비투자 (연간)</h3>{legend([('영업으로 번 현금', '#93B4F5'), ('설비투자 뒤 남은 현금', BLUE)], True)}"
             + bars([str(r['period']).split('.')[0] for r in x], [('영업으로 번 현금', '#93B4F5', [r['op_cf'] for r in x]), ('설비투자 뒤 남은 현금', BLUE, [r['op_cf'] - abs(r['capex']) for r in x])], lambda v: won(v, kr), W=480, H=205) + '</div>')
    t = f"<p class='rp-tx'>{e(c['src'])} 기준 영업에서 {won(abs(c['op']), kr)}이 {'들어오고' if c['op'] >= 0 else '빠져나가고'} 설비에 {won(abs(c['capex']), kr)}을 써서 <b>{won(abs(c['free']), kr)}</b>이 {'남았다' if c['free'] >= 0 else '모자랐다'}.</p>" if c else ''
    return (f"<div class='rp-2'>{a}{d}</div>" if a and d else a + d) + t


def _est(rep):
    """실적 발표 성적 + 추정치가 움직인 방향."""
    kr, sp, tr, rv, b = rep['kr'], rep['surprise'], rep['eps_trend'], rep['eps_rev'] or {}, ''
    if sp:
        v = lambda x: '-' if x is None else px(x, kr)
        b += (f"<h3 style='margin-top:18px'>실적 발표가 예상보다 좋았나</h3><div class='rp-scroll'><table><thead><tr><th>분기</th><th>주당 이익</th><th>증권사 예상</th><th>차이(%)</th><th>매출 차이(%)</th></tr></thead><tbody>"
              + ''.join(f"<tr><td>{e(x['q'])}</td><td>{v(x['eps'])}</td><td>{v(x['est'])}</td><td><b>{'-' if x['gap'] is None else format(x['gap'], '+,.1f')}</b></td><td>{'-' if x['rev'] is None else format(x['rev'], '+,.1f')}</td></tr>" for x in sp['rows']) + '</tbody></table></div>')
    cols = [('90일 전', '90daysAgo'), ('30일 전', '30daysAgo'), ('7일 전', '7daysAgo'), ('지금', 'current')]
    rows = [(n, tr.get(k) or {}, rv.get(k) or {}) for n, k in (('올해', '0y'), ('내년', '+1y'))] if isinstance(tr, dict) else []
    rows = [x for x in rows if M.num(x[1].get('current')) is not None]
    if rows:
        n0 = lambda x: '-' if M.num(x) is None else f'{float(x):.0f}'
        b += ("<h3 style='margin-top:18px'>주당 이익 전망은 어떻게 바뀌었나</h3><div class='rp-scroll'><table><thead><tr><th></th>" + ''.join(f'<th>{n}</th>' for n, _ in cols) + "<th>올림 / 내림(30일)</th></tr></thead><tbody>"
              + ''.join(f"<tr><td>{n}</td>" + ''.join(f"<td>{px(t.get(k), kr)}</td>" for _, k in cols) + f"<td>{n0(u.get('upLast30days'))} / {n0(u.get('downLast30days'))}</td></tr>" for n, t, u in rows) + "</tbody></table></div><p class='rp-src'>증권사 평균, 야후 파이낸스 집계.</p>")
    return b


def _qtable(rep):
    kr, qs, f = rep['kr'], rep['quarters'], lambda v: won(v, rep['kr'])
    q0 = lambda i: " class='only-pc'" if i < len(qs) - 4 else ''      # 폰에서는 최근 4개 분기만
    row = lambda n, g: f"<tr><td>{n}</td>" + ''.join(f"<td{q0(i)}>{g(x)}</td>" for i, x in enumerate(qs)) + '</tr>'
    return ("<h3 style='margin-top:14px'>분기 실적</h3><div class='rp-scroll'><table><thead><tr><th>분기</th>" + ''.join(f"<th{q0(i)}>{x['lab']}</th>" for i, x in enumerate(qs)) + '</tr></thead><tbody>'
            + row('매출', lambda x: f(x['rev'])) + row('1년 전 대비', lambda x: pct(x['rev_yoy'])) + row('영업이익', lambda x: f(x['op'])) + row('영업이익률', lambda x: pct(x['opm'], 1, False)) + f"</tbody></table></div><p class='rp-src'>{e(rep['q_src'])}</p>") if qs else ''


def _rank(rep):
    """업종 안 순위 — 값이 있는 지표만."""
    nm = {'매출YoY(%)': ('매출 증가율', '%', '높은 순'), '영업익YoY(%)': ('영업이익 증가율', '%', '높은 순'), 'RS': ('주가 힘(RS)', '', '높은 순'), 'PER(배)': ('PER', '배', '낮은 순'), '52주고점대비(%)': ('52주 최고가 대비', '%', '높은 순')}
    x = [(nm[r['지표']], r) for r in rep['peer_rows'] if r['지표'] in nm and r.get('순위')]
    if not x or max(r['비교수'] for _, r in x) < 4:
        return ''
    f = lambda v, u: '-' if v is None else f"{v:,.1f}{u}" if u == '배' else f"{v:+,.0f}{u}" if u else f'{v:,.0f}'
    return (f"<h3 style='margin-top:18px'>{e(rep['peer_label'] or '업종')} 안에서 몇 등인가</h3><table><thead><tr><th>지표</th><th>이 회사</th><th>업종 중간값</th><th>순위</th></tr></thead><tbody>"
            + ''.join(f"<tr><td>{n} <span style='color:#5B6678'>({o})</span></td><td>{f(r['값'], u)}</td><td>{f(r['업종중앙'], u)}</td><td><b>{r['순위']}</b> / {r['비교수']}</td></tr>" for (n, u, o), r in x) + "</tbody></table><p class='rp-src'>지표마다 값이 없는 회사는 빼서 전체 수가 다르다.</p>")


def _band(rep):
    k = rep['hist_kind'] or next(iter(rep['bands']), None)
    if not k or not rep['bands'].get(k):
        return ''
    x, n = rep['bands'][k], M._MUL[k]
    return (f"<div class='rp-fig' style='margin-top:18px'><h3>참고: 과거에 받던 {n} (지난 {x['n'] // 12}년 {x['n'] % 12}개월)</h3>{wide([(n, BLUE, x['series'])], unit='배', refs=[(l + ' ' + format(float(x['pct'][q]), '.1f'), float(x['pct'][q])) for l, q in (('상위25%', '75'), ('중간', '50'), ('하위25%', '25'))], ends=False, pad_r=96)}</div>"
            f"<p class='rp-tx'>지금 {n}은 <b>{x['now']:.1f}배</b>로, 기록한 기간의 {x['rank']:.0f}%보다 비싸다. 회사가 커지고 성장 속도가 달라지면 예전 배수로 돌아간다는 보장이 없어 가격 계산에는 쓰지 않았다.</p>")


def _q3(rep):
    """직전 분기 · 최근 분기 · 1년 전 대비."""
    q, f = rep['quarters'], lambda v: won(v, rep['kr'])
    if len(q) < 5:
        return ''
    a, b, y = q[-2], q[-1], q[-5]
    yo = lambda k: '흑자 전환' if (y[k] or 0) < 0 < (b[k] or 0) else '적자' if (b[k] or 0) < 0 else pct((b[k] / y[k] - 1) * 100) if b[k] is not None and y[k] and y[k] > 0 else '-'
    dm = f"{b['opm'] - y['opm']:+,.0f}%p" if None not in (b['opm'], y['opm']) else '-'
    row = lambda n, *c: f"<tr><td>{n}</td>" + ''.join(f'<td>{x}</td>' for x in c) + '</tr>'
    return (f"<table style='margin-top:10px'><thead><tr><th></th><th>직전 분기({a['lab']})</th><th>최근 분기({b['lab']})</th><th>1년 전 대비</th></tr></thead><tbody>" + row('매출', f(a['rev']), f"<b>{f(b['rev'])}</b>", yo('rev')) + row('영업이익', f(a['op']), f"<b>{f(b['op'])}</b>", yo('op'))
            + row('영업이익률', pct(a['opm'], 1, False), f"<b>{pct(b['opm'], 1, False)}</b>", dm) + '</tbody></table>')


def _moat(rep):
    m, r = rep['plan'].get('moat'), rep['ret']
    x = [f"<b>이익은 어디서 나오나: {e(m['t'])}.</b> {e(m['d'])} {_a(m['u'], m['src'])}"] if m else []
    x += [f"<b>주주에게 돌려준 돈:</b> {e(r['t'])}. {_a(r['u'], r['src'])}"] if r else []
    return ''.join(f"<p class='rp-tx' style='margin-top:7px!important'>{t}</p>" for t in x)


def s_money(rep):
    v, ev = rep['v'], [x for x in rep['proof'][0] + rep['proof'][1] if x['t'] not in ('매출', '영업이익률') and x['t'] not in {y['t'] for y in (rep['note'] or {}).get('bull', []) + (rep['note'] or {}).get('bear', [])}]
    o = next((x for x in rep['points'] if x['k'] == '전망'), None)
    b = _an(v['earn']) + f"<div class='rp-2 rp-w' style='margin-top:0'><div class='rp-fig'><h3>분기 매출과 영업이익</h3>{_qbars(rep) or '<p>분기 실적 자료가 없다.</p>'}</div><div><h3>연간 실적과 전망</h3>{_annual(rep)}</div></div>{_q3(rep)}{_e3(ev)}{_moat(rep)}"
    b += f"<p class='rp-tx'><b>{e(o['t'])}.</b><span class='no-pr'> {e(o['d'])}</span></p>" if o else "<p class='rp-tx'>내년까지의 증권사 전망치가 없다.</p>"
    b += f"<div class='rp-half'>{_an(v['val'])}</div>{_eq(rep)}{_grid(rep)}"
    more = _qtable(rep) + _money(rep) + (f"<p class='rp-tx'>{e(rep['ni_gap'])}</p>" if rep['ni_gap'] else '') + _est(rep) + _band(rep)
    return _page(rep, 3, b, f"실적은 {'DART' if rep['kr'] else 'SEC'} 공시, 전망과 목표주가는 증권사 평균(야후 파이낸스{', FnGuide' if rep['kr'] else ''}). 1년 비교는 그때 이미 공시된 실적만 썼다.", ('분기 표, 현금흐름, 실적 발표 성적, 과거 배수', more))


# ── 4쪽: 주가와 수급 ──────────────────────────────────────────────────────
def _evcard(rep, g, full=True):
    w = g['w'] or {}
    fx = [x for x in ('' if g['still'] else f"이익 {pct(g['e'])}" if g['e'] is not None else '', f"매출 {pct(g['r'])}" if g['r'] is not None and not g['still'] else '', f"{rep['ix_name'].split(' ')[0]} {pct(g['index'])}" if g.get('index') is not None else '') if x]
    x = (w.get('events') or [])[-99 if full else -2:]
    ev = ''.join(f"<li>{e(i['d'])} {e(i['t'])} {_a(i['u'], i['src'])}</li>" for i in x)
    no = f"<span class='no'>{g['no']}</span>" if g['no'] else '<span></span>'
    return (f"<div class='rp-ev'>{no}<div><b>{g['start'][:7].replace('-', '.')} ~ {'지금' if g['live'] else g['end'][:7].replace('-', '.')} <span style='color:{DOWN if g['dir'] == 'down' else UP}'>{pct(g['ret'])}</span></b>"
            f"<p><b style='color:var(--ink)'>{e(w.get('say') or g['say'])}.</b>{' 그동안 ' + ', '.join(fx) + '.' if fx else ''}</p>{f'<ul>{ev}</ul>' if ev else '<p>뚜렷한 계기를 출처와 함께 확인하지 못했다.</p>'}</div></div>")


def _cycstat(rep):
    c = rep['cycle']
    st, lv = c['st'], c['st']['live']
    dd = lambda v: '-' if v is None else f"{v:,.0f}일" if v < 60 else f"{v / 21:,.0f}개월"
    now = lambda k: f"<b>{pct(lv['ret'])}</b>, {dd(lv['days'])}째" if lv and lv['dir'] == k else '-'
    left = st['down']['n'] - st['down']['recover_n']
    return ("<div class='rp-scroll'><table style='margin-top:8px'><thead><tr><th></th><th>횟수</th><th>중간값</th><th>가장 컸을 때</th><th>걸린 기간</th><th>원래 가격 회복</th><th>지금</th></tr></thead><tbody>"
            + ''.join(f"<tr><td>{n}</td><td>{st[k]['n']}번</td><td>{pct(st[k]['med'])}</td><td>{pct(st[k]['max'])}</td><td>{dd(st[k]['days'])}</td><td>{dd(st[k]['recover']) if k == 'down' else '-'}</td><td>{now(k)}</td></tr>" for n, k in (('하락', 'down'), ('상승', 'up')))
            + f"</tbody></table></div><p class='rp-src'>기간은 거래일 기준 중간값. 회복은 떨어지기 전 가격을 되찾은 {st['down']['recover_n']}번의 중간값{f'이고 {left}번은 아직 못 찾았다' if left else ''}. {'횟수가 적어 중간값은 참고만 한다. ' if min(st['down']['n'], st['up']['n']) < 5 else ''}과거만큼 움직였다고 끝난 것은 아니다.</p>")


def _rebfig(rep, W=480, H=165):
    rb = rebased(rep)
    return f"<h3>1년 주가 (1년 전 = 100){f', 주가 힘 {rep["ranks"]["rs"]["place"]}등' if rep['ranks']['rs']['place'] else ''}</h3>{legend([(n, c) for n, c, _ in rb])}{line(rb, W=W, H=H, pad_r=44)}" if rb else ''


def _forfig(rep, W=480, H=165):
    fo = rep['krx'].get('foreign') or []
    return f"<h3>외국인이 가진 비율(%)</h3>{legend([('외국인 지분율', BLUE)])}{line([('외국인 지분율', BLUE, fo)], W=W, H=H, unit='%')}" if len(fo) > 1 else ''


def _insider(rep):
    g, kr = rep['insider'], rep['kr']
    if not g:
        return "<p class='rp-src'>내부자 매매 자료가 없다.</p>"
    w = lambda v: won(v, kr) if v else '없음'
    pl = f" 판 금액의 {g['plan'] / g['sell'] * 100:.0f}%는 미리 짜 둔 계획에 따른 매도다." if not kr and g['sell'] else ''
    return (f"<table><tbody><tr><td>{'늘린 금액' if kr else '시장에서 산 금액'}</td><td><b>{w(g['buy'])}</b> ({g['buyers']}명)</td></tr><tr><td>{'줄인 금액' if kr else '시장에서 판 금액'}</td><td><b>{w(g['sell'])}</b> ({g['sellers']}명)</td></tr></tbody></table>"
            f"<p class='rp-src'>{'DART 보고. 주식 보상·증여도 섞여 있고 금액은 보고일 종가로 어림했다' if kr else 'SEC Form 4 최근 30건 안에서 센 값. 주식 보상으로 받은 것은 뺐다'}.{pl}</p>")


def s_px(rep):
    c, v, more = rep['cycle'], rep['v'], ''
    b = _an(v['px'])
    if c:
        b += (f"<div class='rp-fig'>{legend([('하락 구간', '#EBCFCB'), ('상승 구간', '#CBE3D2')], True)}<div class='only-pc'>{cyc_chart(rep, H=228)}</div><div class='only-ph'>{cyc_chart(rep, 360, 270)}</div></div>"
              f"<div class='rp-c2'>{''.join(_evcard(rep, g, False) for g in c['big'] if g['no'])}</div>")
        rest = [g for g in c['big'] if not g['no']]
        cut = [g for g in c['big'] if g['no'] and len((g['w'] or {}).get('events') or []) > 2]
        more = _cycstat(rep) + ("<h3 style='margin-top:14px'>다른 큰 구간과 나머지 사건</h3>" + ''.join(_evcard(rep, g) for g in rest + cut) if rest + cut else '')
        if c['back'] <= -10:
            more += f"<p class='rp-tx'>지금은 최저점에서 30% 넘게 반등했다가 다시 {abs(c['back']):.0f}% 밀린 상태다. 30% 넘게 빠져야 새 하락으로 세므로 아직 상승으로 표시했다.</p>"
    fo = _forfig(rep)
    ins = f"<h3{' style=margin-top:10px' if fo else ''}>회사 안 사람들의 매매</h3>{_insider(rep)}"
    b += f"<div class='rp-half'>{_an(v['flow'])}</div>{_e3(rep['signals'])}<div class='rp-2' style='margin-top:0'><div class='rp-fig'>{_rebfig(rep)}</div><div class='rp-fig'>{fo or ins}</div></div>"
    sh, iv = rep['krx'].get('short') or [], rep['inv'] or {}
    more += ins if fo else ''
    if len(sh) > 1:
        more += f"<div class='rp-fig'><h3 style='margin-top:14px'>공매도 잔고(전체 주식 대비 %)</h3>{wide([('공매도 잔고', GRAY, sh)], H=170, unit='%', zero=True)}</div>"
    if iv.get('frgn') is not None:
        t = lambda n, x: f"{n} {abs(x):,.0f}억원 {'순매수' if x >= 0 else '순매도'}"
        more += f"<p class='rp-tx'>최근 {iv['n']}거래일: {t('외국인', iv['frgn'])}, {t('기관', iv['inst'])}.</p>"
    src = f" 외국인 지분은 한국거래소 {e(rep['krx']['foreign'][-1][0])}까지." if fo else ''
    return _page(rep, 4, b, f"최고가에서 30% 넘게 빠지면 하락, 최저가에서 30% 넘게 오르면 상승으로 나눴다. 세로 눈금은 비율. 번호 옆 사건은 같은 기간에 있었던 일이고, 그 일 때문에 움직였다는 증명은 아니다.{src}", ('구간 통계, 다른 구간, 공매도·내부자' if rep['kr'] else '구간 통계, 다른 구간', more))


# ── 5쪽: 유형과 일정 ──────────────────────────────────────────────────────
def _timeline(rep, n=4):
    x = rep['sched'][:n]
    un = (rep['plan'].get('undated') or [])[:max(0, 4 - len(x))]
    c = ''.join(f"<div><div class='d'>{e(i['lab'])}</div><div class='t'>{e(i['t'])}</div><p>{e(i['x'])} {_a(i.get('u'), i.get('src'))}</p></div>" for i in x)
    c += ''.join(f"<div class='un'><div class='d'>날짜 미정</div><div class='t'>{e(i['t'])}</div><p>{e(i['x'])} {_a(i['u'], i['src'])}</p></div>" for i in un)
    return f"<div class='rp-tl' style='grid-template-columns:repeat({len(x) + len(un)},minmax(0,1fr))'>{c}</div>" if c else "<p>확인된 일정이 없다.</p>"


def _type(rep):
    t = rep['type']
    return (f"<div class='rp-ty'>{t['ko']}</div><p style='color:var(--ink2)'>{e(t['what'])}</p>" + (f"<p style='margin-top:4px'><b>근거</b> {e(t['why'])}. {e(t['also'])}</p>" if t['why'] else '')
            + ('<ol class=ck>' + ''.join(f'<li>{e(x)}</li>' for x in t['check']) + '</ol>' if t['check'] else ''))


def _myth(rep):
    """흔한 생각과 확인된 사실 — 사실에는 출처를 단다. '흔한 생각'은 우리가 정리한 것이다."""
    x = rep['plan'].get('myth') or []
    t = ("<table class='tx rp-my'><thead><tr><th>흔한 생각</th><th style='text-align:left'>확인된 사실</th></tr></thead><tbody>" + ''.join(f"<tr><td>{e(m['old'])}</td><td>{e(m['now'])}. {_a(m['u'], m['src'])}</td></tr>" for m in x[:2]) + '</tbody></table>') if x else ''
    p = f"<p style='margin-top:6px'><b>반대로 빠지기 쉬운 착각</b> {e(rep['trap'])}</p>" if rep['trap'] else ''
    return f"<h3 style='margin-top:14px'>많이 하는 오해</h3>{t}{p}" if t or p else ''


def _log(rep):
    r = lambda x: f"<tr><td>{e(x['d'])}</td><td>{px(x['px'], rep['kr'])}</td><td>{e(x['t'])}</td><td>{x['n']}개 중 {len(x['hit'])}개 해당</td></tr>"
    return "<h3 style='margin-top:14px'>업데이트 기록</h3><table class='rp-lo'><thead><tr><th>날짜</th><th>주가</th><th>달라진 것</th><th>이러면 틀린 것</th></tr></thead><tbody>" + ''.join(r(x) for x in rep['log'][-3:][::-1]) + '</tbody></table>'


def _risk3(rep):
    """핵심 위험 최대 3개 — 공시를 읽고 쓴 것 먼저, 모자라면 자동 점검에서 걸린 것."""
    x = [(b['t'], b['d']) for b in (rep['note'] or {}).get('bear', [])] + [(r['name'], r.get('detail') or '') for r in rep['risks'] if r['state'] == 'warn']
    return '<ol class=ck>' + ''.join(f'<li><b>{e(a)}.</b> {e(b)}</li>' for a, b in x[:3]) + '</ol>' if x else '<p>기준에 걸린 위험이 없다.</p>'


def _dil(rep):
    d = rep['dil'] or {}
    if d.get('n_active') and not d.get('pot_pct') and d.get('eb_pct'):
        return f"교환사채가 모두 바뀌면 회사가 가진 주식 {d['eb_pct']:.1f}%가 시장에 나올 수 있다. 새 주식을 찍는 것은 아니라 전체 주식 수는 그대로다"
    return f"전환사채 등이 모두 주식으로 바뀌면 {d['pot_pct']:.1f}%, 주가가 내려 전환가격이 가장 낮아지면 최대 {d['max_pct']:.1f}% 늘어난다. 이미 바꾸거나 갚은 물량은 빼지 못했다" if d.get('pot_pct') else ''


GLOSS = [('PER', '주가가 1년 이익의 몇 배인가. 낮을수록 이익에 비해 싸다.'), ('PBR', '주가가 회사 자본의 몇 배인가. 이익이 크게 출렁이는 회사에 쓴다.'), ('PSR', '주가가 1년 매출의 몇 배인가. 적자 회사에 쓴다.'),
         ('PEG', 'PER을 이익 성장률로 나눈 값. 1보다 낮으면 성장에 비해 싼 편이다.'), ('RS', '시장 전체 종목 중 주가 힘의 순위. 100에 가까울수록 강하다.'), ('영업이익률', '매출 100원에서 영업으로 남긴 돈.'), ('CANSLIM', '이익이 빨리 크는 주도주를 찾는 채점 방식. C는 최근 분기, A는 몇 년 동안, N은 새로운 성장거리.')]


def _source(rep):
    nt, b = rep['note'], ''
    if nt:
        b += "<h3 style='margin-top:14px'>글의 근거 (공시 원문)</h3>" + (f"<p class='rp-tx' style='margin:0 0 6px!important'>{e(nt['basis'])}</p>" if nt.get('basis') else '')
        for x in nt['bull'] + nt['bear'] + nt.get('watch', []):
            s = nt['sources'][x['src']]
            b += f"<div class='rp-q'><b>{e(x['t'])}</b> {_a(s['url'], s['form'])} · {s['date']}<i>“{e(x['quote'])}”</i></div>"
    miss = [n for n, bad in (('증권사 전망치', not rep['outlook']), ('증권사 목표주가', not rep['cons'].get('base')), ('사업별 매출', len(rep['segs']) < 2), ('이익·배수 가격표', not rep['grid']['ok']), ('비슷한 덩치 회사 비교', not (rep['grid'].get('size') or {}).get('med')), ('남는 현금', not rep['cash']), ('1년 전과 비교할 주가', rep['r1'][0] is None), ('시장 규모', not rep['plan'].get('market')), ('주주 구성', not rep['people'].get('holders'))) if bad]
    ck = [r for r in rep['checks'] if r['state'] == 'warn']
    b += "<h3 style='margin-top:16px'>숫자의 출처</h3><table class='tx'><tbody>" + ''.join(f"<tr><td>{a}</td><td>{e(c)}</td></tr>" for a, c in (
        ('실적', rep['q_src']), ('주가', rep['date_lab']), ('전망·목표주가', '야후 파이낸스' + (', FnGuide·네이버' if rep['kr'] else '') + ' 집계(증권사 평균)'),
        ('구하지 못한 것', ', '.join(miss) or '없음'), ('숫자 점검', ', '.join(f"{r['name']}: {r['detail']}" for r in ck) or '이상 없음'))) + '</tbody></table>'
    lk = [(n, rep['links'].get(k)) for n, k in (('회사 홈페이지', 'website'), ('SEC 사업보고서', 'edgar_url'), ('SEC 내부자 보고', 'form4_url'), ('DART 공시 목록', 'dart_url')) if rep['links'].get(k)]
    b += "<h3 style='margin-top:16px'>원문 바로가기</h3><p>" + ' · '.join(_a(u, n) for n, u in lk) + '</p>' if lk else ''
    return b + "<h3 style='margin-top:16px'>용어</h3><div class='rp-2' style='margin-top:0;gap:0 24px'>" + ''.join(f"<div class='rp-q'><b>{a}</b> {c}</div>" for a, c in GLOSS) + '</div>'


def s_watch(rep):
    bk = rep['breaks']
    b = _an(rep['v']['next']) + f"<h3>앞으로의 일정</h3>{_timeline(rep)}"
    b += f"<div class='rp-2'><div><h3>이 주식의 유형</h3>{_type(rep)}</div><div><h3>CANSLIM 점수</h3>{_can(rep)}</div></div>"
    b += _myth(rep)
    b += f"<div class='rp-2'><div><h3>이러면 틀린 것</h3>{_breaks(bk).replace("class='rp-bk'", "class='rp-bk' style='grid-template-columns:1fr'") if bk else '<p>점검 자료가 없다.</p>'}</div><div><h3>핵심 위험</h3>{_risk3(rep)}"
    b += (f"<p class='rp-src'>{e(_dil(rep))}.</p>" if _dil(rep) else '') + f'</div></div>{_log(rep)}'
    w = (rep['note'] or {}).get('watch') or []
    wt = "<h3 style='margin-top:14px'>다음 실적에서 확인할 것</h3>" + ''.join(f"<div class='rp-q'><b>{e(x['t'])}.</b> {e(x['d'])}</div>" for x in w) if w else ''
    more = f"{wt}<h3 style='margin-top:14px'>CANSLIM 항목별 근거</h3>{_can(rep, True)}<h3 style='margin-top:16px'>종목 자체의 위험 전체</h3>{_breaks(rep['risks'])}{_source(rep)}"
    return _page(rep, 5, b, f"주가는 {rep['date_lab']}. 이 리포트는 공개된 자료를 정리한 것으로 투자 권유가 아니다. 가격표는 가정에 따른 계산값이며 미래를 보장하지 않는다. 투자 판단과 책임은 본인에게 있다. 공시 원문과 용어 풀이는 화면의 '더 보기'에 있다.", ('CANSLIM 근거, 출처, 공시 원문, 용어', more))


def body(rep):
    return "<article class='rp'>" + page1(rep) + s_biz(rep) + s_money(rep) + s_px(rep) + s_watch(rep) + '</article>'


CARD_CSS = """<style>
body{margin:0;background:#fff}.rp.cd{width:540px;zoom:2;padding:22px 26px 16px;max-width:none;margin:0;display:flex;flex-direction:column;overflow:hidden}
.cd .rp-nm{font-size:17px}.cd .rp-hd{padding:9px 0 0}.cd h1{font-size:22px;line-height:1.3;margin:3px 0 7px}.cd .rp-px{font-size:16px}.cd .rp-v6{grid-template-columns:1fr 1fr}
.cd .rp-v:nth-child(n){padding:6px 12px 5px 0;border-left:0}.cd .rp-v:nth-child(2n){padding:6px 0 5px 14px;border-left:1px solid var(--line)}.cd .rp-v .n{font-size:30px;margin:0}.cd .rp-v .t{font-size:13px;line-height:1.38;margin:2px 0 4px}.cd .rp-v .k i{display:none}
.cd .rp-pl{grid-template-columns:62px 1fr 34px;line-height:1.6}.cd .rp-an{grid-template-columns:minmax(0,1fr);gap:5px;margin:9px 0 12px}.cd .rp-an .n{font-size:52px}.cd .rp-an .n small{display:inline;font-size:14px;margin-left:9px}.cd .rp-an h2{border:0;padding:0;font-size:20px;line-height:1.38}
.cd .rp-an.sm{margin:12px 0 4px}.cd .rp-an.sm .n{font-size:36px}.cd .rp-an.sm h2{font-size:16px}.cd .cf{margin-top:auto;padding-top:9px;font-size:11.5px;color:var(--ink3);display:flex;justify-content:space-between;gap:10px;border-top:1px solid var(--line)}
.cd .rp-tl{grid-template-columns:minmax(0,1fr)!important;margin:10px 0 0 5px}.cd .rp-tl>div{border-top:0;border-left:2px solid var(--blue);padding:0 0 10px 16px}.cd .rp-tl>div:before{top:6px;left:-8px}.cd .rp-tl .un{border-left-style:dashed}.cd .rp-tl a{display:none}.cd .rp-tl .d{font-size:15px}
.cd .ln{display:grid;grid-template-columns:26px 1fr auto;gap:7px;font-size:13.5px;line-height:1.4;padding:6px 0;border-bottom:1px solid #EAEDF2;align-items:start}.cd .ln .no{width:20px;height:20px;border-radius:50%;background:var(--ink);color:#fff;font-size:12px;font-weight:700;text-align:center;line-height:20px}
.cd.sq h1{font-size:21px;margin:2px 0 8px}.cd.sq .rp-v6{grid-template-columns:repeat(3,1fr)}.cd.sq .rp-v:nth-child(n){padding:7px 11px;border-left:1px solid var(--line)}.cd.sq .rp-v:nth-child(3n+1){padding-left:0;border-left:0}.cd.sq .rp-v:nth-child(3n){padding-right:0}.cd.sq .rp-v .t{display:none}.cd.sq .rp-v .u{margin-bottom:10px}
.cd.sq .rp-pl{grid-template-columns:1fr auto}.cd.sq .rp-pl .tr{grid-column:1/3;grid-row:2;margin:4px 6px 8px}.cd.sq .rp-an{margin:5px 0 8px}.cd.sq .rp-an .n{font-size:42px}.cd.sq .rp-an h2{font-size:18px}.cd.sq .rp-an.sm .n{font-size:28px}.cd.sq .rp-an.sm h2{font-size:14.5px}.cd.sq .rp-eq{display:none}.cd.sq .rp-tl>div{padding-bottom:7px}
</style>"""


def _card_figs(rep, sq):
    v, c, hit = rep['v'], rep['cycle'], _photo(rep)
    small = lambda x: _an(x).replace("class='rp-an'", "class='rp-an sm'")
    biz = _segbar(rep) or _capbar(rep)
    m = rep['plan'].get('market')
    biz += f"<h3 style='margin-top:12px'>시장은 얼마나 큰가</h3><b>{e(m['t'])}</b><p style='color:var(--ink2);font-size:13px'>{e(m['d'])}</p>" if m else ''
    ph = hit[0] if hit[0] and not sq else ''
    px_ = f"{legend([('하락 구간', '#EBCFCB'), ('상승 구간', '#CBE3D2')], True)}{cyc_chart(rep, 488, 150 if sq else 205)}" if c else _rebfig(rep, 488, 180)
    px_ += ''.join(f"<div class='ln'><span class='no'>{g['no']}</span><span>{e((g['w'] or {}).get('say') or g['say'])}</span><b style='color:{DOWN if g['dir'] == 'down' else UP}'>{pct(g['ret'])}</b></div>" for g in (c['big'] if c else []) if g['no'])
    t = rep['type']
    return {2: _an(v['biz']) + ph + f"<div style='margin-top:12px'>{biz}</div>",
            3: _an(v['earn']) + _qbars(rep, 488, 130 if sq else 185) + small(v['val']) + _eq(rep),
            4: _an(v['px']) + px_ + (small(v['flow']) if not sq else ''),
            5: _an(v['next']) + _timeline(rep, 3 if sq else 4) + (f"<h3 style='margin-top:8px'>이 주식의 유형</h3><b style='font-size:18px'>{t['ko']}</b><p style='color:var(--ink2);font-size:13px'>{e(t['what'])}{' 이익이 최고일 때 PER이 가장 낮아 싸 보일 수 있다.' if t['k'] == 'cyclical' else ''}</p>" if not sq else '')}


def cards(rep, font='', H=1350):
    """SNS 카드 5장(1080×H) — 리포트 각 쪽의 질문·결론·큰 그림만 다시 배치한다. 파일만 만들고 올리지는 않는다."""
    sq = H <= 1080
    wrap = lambda n, x: (f"<article class='rp cd{' sq' if sq else ''}' style='height:{H // 2}px'><div class='rp-qn' style='border-bottom:2px solid var(--ink);padding-bottom:6px'><b>{PAGES.get(n, 'STOCK STUDIAN 종목 리포트')}</b><span>{e(rep['name'])} · {n} / 5</span></div>"
                         f"{x}<div class='cf'><span>{'등수 = 상장사를 100곳으로 줄였을 때의 순서' if n == 1 else 'STOCK STUDIAN'} · {rep['date_lab']}</span><span>투자 권유가 아님</span></div></article>")
    kr, figs = rep['kr'], _card_figs(rep, sq)
    one = f"<div class='rp-hd'><div class='rp-nm'>{e(rep['name'])}<small>{e(rep['sym'])} · 시총 {won(rep['mcap'], kr)}</small></div><div class='rp-px'>{px(rep['price'], kr)}</div></div><h1>{e(rep['head'])}</h1>{_v6(rep, 'div')}"
    return f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><style>{font}</style>{CSS}{CARD_CSS}</head><body>{wrap(1, one)}{''.join(wrap(n, x) for n, x in figs.items())}</body></html>"


def document(rep, font=''):
    return (f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(rep['name'])} 종목 리포트 {rep['date']}</title>"
            f"<style>{font}body{{margin:0;background:#E9EDF2}}@media print{{body{{background:#fff}}}}</style>{CSS}</head><body>{body(rep)}</body></html>")
