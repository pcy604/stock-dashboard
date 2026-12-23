# -*- coding: utf-8 -*-
"""종목 리포트 그리기 — report_model.build() 결과를 1쪽 요약 + 세부 섹션으로. 화면과 PDF 가 같은 HTML 을 쓴다.
page1(rep) · section(rep, key) · document(rep, font_css) — 계산은 하지 않는다(숫자는 전부 report_model)."""
from __future__ import annotations

import html
import math
from datetime import date

import report_model as M

VERSION = '2026-12-23a'
SECTIONS = [('biz', '사업·제품·산업 위치'), ('earn', '실적과 전망'), ('val', '가격 수준'), ('px', '주가와 수급'), ('risk', '위험과 확인할 것'), ('src', '출처·용어·이용 안내')]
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
.rp-side h3{margin-top:15px}.rp-side h3:first-child{margin-top:0}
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
.rp .only-ph{display:none}
@media screen and (max-width:760px){.rp .only-ph{display:block}.rp .only-pc{display:none}.rp-bk .x{max-width:52%}.rp{padding:16px 15px 24px;font-size:15px}.rp h1{font-size:24px}.rp-g,.rp-2,.rp-bk{grid-template-columns:minmax(0,1fr)}.rp-ax,.rp-3{grid-template-columns:minmax(0,1fr)}
 .rp-ax>div,.rp-3>div{padding:8px 0}.rp-ax>div+div,.rp-3>div+div{border-left:0;border-top:1px solid var(--line)}.rp-sd p,.rp-bk>div,.rp table{font-size:14px}.rp-scroll{overflow-x:auto}.rp-top{flex-wrap:wrap}}
@media print{@page{size:A4;margin:11mm 12mm}.rp{max-width:none;padding:0;font-size:11.4px;line-height:1.5}.rp h1{font-size:22px;margin-bottom:9px}.rp-hd{padding-top:9px}.rp-nm,.rp-px{font-size:15px}.rp-g{grid-template-columns:minmax(0,1fr) 205px;gap:20px;margin-top:11px}
 .rp-ax .v{font-size:14px}.rp-ax .l,.rp-ax .d,.rp-top,.rp-lg,.rp-sec>.k{font-size:10.2px}.rp-ax>div{padding:5px 10px}.rp h3{font-size:11.8px;margin-bottom:5px;padding-bottom:3px}.rp-pt{margin-bottom:6px}.rp-pt b{font-size:12.8px}.rp-2{margin-top:9px;gap:18px}.rp-sd{margin-bottom:5px}
 .rp-sd p,.rp table,.rp-bk>div,.rp-toc,.rp-q{font-size:10.6px}.rp td,.rp th{padding:2.6px 0 2.6px 6px}.rp thead th{font-size:10.2px}.rp-full{margin-top:10px}.rp-src,.rp-q i,.rp-ph figcaption{font-size:9.4px;margin-top:3px!important}.rp-ph img{max-height:88px}.rp-side h3{margin-top:9px}.rp-bk>div{padding:2.6px 0}
 .rp-toc{display:none}.rp-p1{break-after:page}.rp-sec{margin-top:20px}.rp-sec>.k{break-after:avoid}.rp table{break-inside:avoid}.rp h2{font-size:16.5px;margin-bottom:8px;break-after:avoid}.rp h3{break-after:avoid}.rp-fig,.rp tr,.rp-q,.rp-3,.rp-ph{break-inside:avoid}.rp-tx{margin-top:7px!important}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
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


def scen_scale(rep, W=640):
    """나쁨·보통·좋음 + 현재가 + 증권사 평균을 한 눈금에."""
    s, p, kr = rep['scen'], rep['price'], rep['kr']
    c = M.num(rep['cons'].get('base'))
    vs = [r['price'] for r in s['rows']] + [p] + ([c] if c else [])
    lo, hi = min(vs), max(vs)
    m = (hi - lo) * .09 or hi * .1
    lo, hi = lo - m, hi + m
    X = lambda v: 60 + (W - 120) * (v - lo) / (hi - lo)
    a, b = X(s['rows'][0]['price']), X(s['rows'][2]['price'])
    g = f"<line x1='50' x2='{W - 50}' y1='52' y2='52' stroke='#D9DEE6' stroke-width='2'/><rect x='{a:.1f}' y='47' width='{max(2, b - a):.1f}' height='10' rx='4' fill='#BFD0F5'/>"
    xs, last = [], -1e9
    for r in s['rows']:                                    # 겹치면 오른쪽으로 민다(안내선으로 이음)
        x = max(X(r['price']), last + min(128, (W - 120) / 2.05))
        xs.append(x)
        last = x
    over = max(0, xs[-1] - (W - 60))
    xs = [x - over for x in xs]
    for r, x in zip(s['rows'], xs):
        x0 = X(r['price'])
        g += (f"<circle cx='{x0:.1f}' cy='52' r='6' fill='{BLUE}' stroke='#fff' stroke-width='2'/><line x1='{x0:.1f}' y1='60' x2='{x:.1f}' y2='72' stroke='#8A94A6'/>"
              f"<text x='{x:.1f}' y='87' font-size='14' text-anchor='middle' fill='#334155'>{r['k']} <tspan font-weight='700' fill='#0F172A'>{px(r['price'], kr)}</tspan></text>"
              f"<text x='{x:.1f}' y='105' font-size='13' text-anchor='middle' fill='#5B6678'>현재가 대비 {pct(r['up'])}</text>")
    tops = [[X(p), f"현재 {px(p, kr)}", '#0F172A', 700]] + ([[X(c), f"증권사 평균 {px(c, kr)}", '#5B6678', 400]] if c else [])
    tops.sort()
    wd = [sum(13 if '가' <= ch <= '힣' else 8 for ch in t[1]) for t in tops]        # 글자 폭 어림 — 겹치거나 밖으로 나가지 않게 자리를 잡는다
    lf = [min(max(2, t[0] - w / 2), W - w - 2) for t, w in zip(tops, wd)]
    if len(lf) == 2 and lf[1] < lf[0] + wd[0] + 12:
        lf[1] = min(lf[0] + wd[0] + 12, W - wd[1] - 2)
        lf[0] = max(2, min(lf[0], lf[1] - wd[0] - 12))
    for (x, t, col, w), x1, ww in zip(tops, lf, wd):
        g += f"<line x1='{x:.1f}' x2='{x:.1f}' y1='28' y2='60' stroke='{col}' stroke-width='2'/><text x='{x1 + ww / 2:.1f}' y='18' font-size='14' font-weight='{w}' text-anchor='middle' fill='{col}'>{t}</text>"
    return f"<svg viewBox='0 0 {W} 112' role='img' aria-label='시나리오 가격'>{g}</svg>"


# ── 조각 ──────────────────────────────────────────────────────────────────
def _scen_table(rep):
    s, kr = rep['scen'], rep['kr']
    f = lambda v: px(v, kr)
    return ("<div class='rp-scroll'><table><thead><tr><th>경우</th><th>" + e(s['base']) + "</th><th>× " + s['mult'] + "</th><th>= 1년 뒤 가격</th><th>현재가 대비</th></tr></thead><tbody>"
            + ''.join(f"<tr><td>{r['k']}</td><td>{f(r['base'])} <span class='only-pc' style='color:#5B6678'>({r['base_src']})</span></td><td>{r['mult']:.1f}배 <span class='only-pc' style='color:#5B6678'>({r['mult_src']})</span></td><td><b>{f(r['price'])}</b></td><td>{pct(r['up'])}</td></tr>" for r in s['rows']) + '</tbody></table></div>')


def _scen(rep, full=False):
    s = rep['scen']
    if not s['ok']:
        return f"<p class='rp-tx' style='margin-top:0!important'><b>계산 불가.</b> {e(s['why'])}. 억지로 만든 숫자는 적지 않는다.</p>"
    n = M.num(rep['cons'].get('n'))
    side = {'up': '세 경우가 모두 현재가보다 높다. 싸다는 신호가 아니라, 시장이 예전만큼 높은 배수를 주지 않게 됐다는 뜻일 수 있다. 나쁨보다 더 떨어질 수 있다.',
            'down': '세 경우가 모두 현재가보다 낮다. 지금 배수가 자기 과거보다 높다는 뜻이고, 회사가 달라졌다면 이 계산이 맞지 않을 수 있다.'}.get(s['oneside'])
    warn = f"<p class='rp-tx' style='margin:4px 0 0!important'><b>주의.</b> {side}</p>" if side else ''
    src = (f"가정에 따른 계산값이며 맞을지는 검증하지 않았다. {e(s['why'])}. 배수는 지난 {round(s['months'] / 12)}년 자기 기록."
           + (f" 1년 동안 {'늘어날 자본' if s['kind'] == 'pb' else '늘어날 매출'}은 넣지 않아, 빠르게 크는 회사는 낮게 나온다." if s['kind'] != 'pe' else ' 성장이 느려지면 과거 배수를 못 받을 수 있다.')
           + (' 분기 자본이 없는 때는 직전 연말 자본으로 채웠다.' if s['kind'] == 'pb' and any(x is None for x in rep['eq_q']) else '')
           + ('' if s['has_fwd'] or s['kind'] != 'pe' else ' 증권사 전망이 없어 지금 이익으로만 계산했다.') + (f" 증권사 평균은 {n:.0f}명의 목표주가 평균(참고)." if n and rep['cons'].get('base') else ''))
    return f"<div class='rp-fig'><div class='only-pc' style='max-width:760px'>{scen_scale(rep)}</div><div class='only-ph'>{scen_scale(rep, 376)}</div></div>{_scen_table(rep) if full else ''}{warn}<p class='rp-src'>{src}</p>"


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


def page1(rep):
    kr, nt = rep['kr'], rep['note']
    ax = ''.join(f"<div><div class='l'>{a['l']}</div><div class='v'><span class='rp-dot' style='background:{TONE[a['tone']]}'></span>{e(a['v'])}</div><div class='d'>{e(a['d'])}</div></div>" for a in rep['axes'])
    pts = ''.join(f"<div class='rp-pt'><b>{e(p['t'])}</b><p>{e(p['d'])}</p></div>" for p in rep['points']) or "<p>숫자로 말할 수 있는 포인트가 없다.</p>"
    sd = lambda xs: ''.join(f"<div class='rp-sd'><b>{e(x['t'])}</b><p>{e(x['d'])}</p></div>" for x in xs) or "<p style='color:#5B6678'>기준을 넘은 숫자가 없다.</p>"
    rb, (ph, _) = rebased(rep), _photo(rep)
    old = f" · {nt['quarter_end']} 분기 기준 글(새 실적 반영 전)" if rep['note_old'] else ''
    return f"""<section class='rp-p1' id='rp-1'>{_top(rep)}
<div class='rp-hd'><div class='rp-nm'>{e(rep['name'])}<small>{e(rep['sym'])} · 시총 {won(rep['mcap'], kr)}</small></div><div class='rp-px'>{px(rep['price'], kr)}<small>전일 대비 {pct(rep['chg'], 1)}</small></div></div>
<h1>{e(rep['head'])}</h1><div class='rp-ax'>{ax}</div>
<div class='rp-g'><div><h3>핵심 포인트</h3>{pts}
<div class='rp-2'><div><h3>좋게 보는 이유</h3>{sd(rep['bull'])}</div><div><h3>나쁘게 보는 이유</h3>{sd(rep['bear'])}</div></div>
<div class='rp-full'><h3>시나리오 가격 (1년 뒤)</h3>{_scen(rep)}</div></div>
<div class='rp-side'><h3>1년 주가 (1년 전 = 100)</h3>{legend([(n, c) for n, c, _ in rb])}<div class='rp-fig'>{line(rb, W=300, H=165, fs=11.5, pad_r=44)}</div>
<h3>주요 수치</h3><table><tbody>{''.join(f'<tr><td>{e(a)}</td><td>{e(b)}</td></tr>' for a, b in rep['stats'])}</tbody></table>{f"<h3>주요 제품</h3>{ph}" if ph else ''}</div></div>
<div class='rp-2'><div><h3>실적과 전망</h3>{_annual(rep)}</div>
<div><h3>이러면 틀린 것</h3>{_breaks(rep['breaks']).replace("class='rp-bk'", "class='rp-bk' style='grid-template-columns:1fr'") if rep['breaks'] else "<p class='rp-tx'>점검 자료가 없다.</p>"}</div></div>
<p class='rp-src'>{f"글은 {nt['written']} 작성{old}, 출처는 마지막 섹션." if nt else '글은 숫자에서 규칙으로 만든 문장이다.'} 투자 권유가 아니다.</p>
<nav class='rp-toc'>{''.join(f"<a href='#rp-{k}'>{i}. {t}</a>" for i, (k, t) in enumerate(SECTIONS, 2))}</nav></section>"""


def _wrap(k, title, body):
    i = [x[0] for x in SECTIONS].index(k)
    return f"<section class='rp-sec' id='rp-{k}'><div class='k'>{i + 2}. {SECTIONS[i][1]}</div><h2>{e(title)}</h2>{body}</section>"


def s_biz(rep):
    raw_en = '(영문 원문' in rep['one'][:12]
    rep = dict(rep, one='') if raw_en else rep
    _, hit = _photo(rep)
    seg = [(str(x.get('사업부문')), M.num(x.get('매출비중(%)'))) for x in rep['segs'] if M.num(x.get('매출비중(%)')) is not None]
    seg = sorted(seg, key=lambda x: -x[1])[:6]
    title = f"매출의 {seg[0][1]:.0f}%가 {seg[0][0]}에서 나온다" if seg and len(seg) > 1 else rep['one'].split('. ')[0].rstrip('.') if rep['one'] else '사업 설명을 한글로 정리하지 못했다' if raw_en else '사업 설명 자료를 구하지 못했다'
    b = f"<p class='rp-tx' style='margin-top:0!important'>{e(rep['one'])}</p>" if rep['one'] and title not in rep['one'][:len(title) + 2] else ''
    if len(seg) > 1:
        b += "<h3 style='margin-top:14px'>사업별 매출 비중</h3>" + ''.join(
            f"<div style='display:grid;grid-template-columns:minmax(110px,30%) 1fr 48px;gap:10px;align-items:center;padding:3px 0'><span>{e(n)}</span><span style='background:#EEF1F6;height:12px;border-radius:0 4px 4px 0'><span style='display:block;width:{max(1, min(100, v)):.1f}%;height:12px;background:{BLUE};border-radius:0 4px 4px 0'></span></span><b style='text-align:right'>{v:.0f}%</b></div>" for n, v in seg)
        b += f"<p class='rp-src'>{e(rep['seg_meta'].get('src') or '')}</p>"
    if hit:
        import ui_home as H
        import ui_industry as I
        D, R, c = hit
        nm = {x['sym']: x['name'] for x in D['companies']}
        me = next(s for s in D['stages'] if s['id'] == c['stage'])
        side, why = I.neck_side(D, R, c)
        say = lambda k, o: ', '.join(dict.fromkeys(f"{nm.get(x[o], x[o])}({x['what']})" for x in D['links'] if x[k] == c['sym'])) or '공시에 적힌 이름 없음'
        b += (f"<h3 style='margin-top:18px'>{e(D['name'])} 산업에서 어디에 있나</h3><div><p><b>{e(c['product'])}</b></p><p style='color:var(--ink2)'>{e(c['desc'])}</p>"
              f"<table class='tx' style='margin-top:8px'><tbody><tr><td>단계</td><td style='white-space:normal'>{e(me['name'])}</td></tr><tr><td>사 오는 곳</td><td style='white-space:normal'>{e(say('buyer', 'seller'))}</td></tr><tr><td>파는 곳</td><td style='white-space:normal'>{e(say('seller', 'buyer'))}</td></tr>"
              f"<tr><td>병목</td><td style='white-space:normal'><b>{e(side)}</b></td></tr></tbody></table><p class='rp-tx'>{e(why)}</p></div>"
              f"{H.CSS}{I.CSS}<div class='hm im rp-fig' style='margin-top:12px'>{I.map_html(H, D, R, c['sym'])}</div><p class='rp-src'>매출 = 최근 분기, 1년 전 대비. 이익률 = 최근 4분기. 숫자는 단계 중앙값, {R['asof']} 계산. 병목은 물건이 모자란 곳이라는 뜻이지 오를 종목이라는 뜻이 아니다.</p>")
    else:
        b += "<p class='rp-tx'>산업 지도에는 아직 없는 종목이다. 지금은 AI 데이터센터의 메모리·GPU·서버 회사만 있다.</p>"
    return _wrap('biz', title, b)


def s_earn(rep):
    kr, qs = rep['kr'], rep['quarters']
    if not qs:
        return _wrap('earn', '분기 실적 자료를 구하지 못했다', '')
    p = next((x for x in rep['points'] if x['k'] == '실적'), None)
    f = lambda v: won(v, kr)
    b = "<div class='rp-2' style='margin-top:0'>"
    b += f"<div class='rp-fig'><h3>분기 매출과 영업이익</h3>{legend([('매출', '#93B4F5'), ('영업이익', BLUE)], True)}{bars([x['lab'] for x in qs], [('매출', '#93B4F5', [x['rev'] for x in qs]), ('영업이익', BLUE, [x['op'] for x in qs])], f, W=480)}</div>"
    om = [(x['lab'], x['opm']) for x in qs]
    ok = [v for _, v in om if v is not None]
    b += f"<div class='rp-fig'><h3>영업이익률(%)</h3>{line([('영업이익률', BLUE, om)], W=480, H=230, unit='%', xfmt=lambda d: d, zero=min(ok) < 0) if len(ok) > 1 else ''}</div></div>"
    q0 = lambda i: " class='only-pc'" if i < len(qs) - 4 else ''      # 폰에서는 최근 4개 분기만
    b += "<div class='rp-scroll' style='margin-top:12px'><table><thead><tr><th>분기</th>" + ''.join(f"<th{q0(i)}>{x['lab']}</th>" for i, x in enumerate(qs)) + '</tr></thead><tbody>'
    b += '<tr><td>매출</td>' + ''.join(f"<td{q0(i)}>{f(x['rev'])}</td>" for i, x in enumerate(qs)) + '</tr><tr><td>1년 전 대비</td>' + ''.join(f"<td{q0(i)}>{pct(x['rev_yoy'])}</td>" for i, x in enumerate(qs)) + '</tr>'
    b += '<tr><td>영업이익</td>' + ''.join(f"<td{q0(i)}>{f(x['op'])}</td>" for i, x in enumerate(qs)) + '</tr><tr><td>영업이익률</td>' + ''.join(f"<td{q0(i)}>{pct(x['opm'], 1, False)}</td>" for i, x in enumerate(qs)) + '</tr></tbody></table></div>'
    b += f"<p class='rp-src'>{e(rep['q_src'])}</p><h3 style='margin-top:18px'>연간 실적과 전망</h3>{_annual(rep)}"
    o = next((x for x in rep['points'] if x['k'] == '전망'), None)
    b += f"<p class='rp-tx'><b>{e(o['t'])}.</b> {e(o['d'])}</p>" if o else "<p class='rp-tx'>이 종목은 내년까지의 증권사 전망치가 없다. 앞으로의 이익은 공시가 나올 때마다 직접 확인해야 한다.</p>"
    b += f"<p class='rp-tx'>{e(rep['ni_gap'])}</p>" if rep['ni_gap'] else ''
    return _wrap('earn', (p['t'] if p else '최근 분기 실적'), b)


def s_val(rep):
    p, s, kr = next((x for x in rep['points'] if x['k'] == '가격'), None), rep['scen'], rep['kr']
    k = s.get('kind') if s.get('kind') in rep['bands'] else next(iter(rep['bands']), None)
    b = ''
    if k:
        x = rep['bands'][k]
        n = M._MUL[k]
        b += f"<div class='rp-fig'><h3>{n} 추이 (지난 {x['n'] // 12}년 {x['n'] % 12}개월)</h3>{wide([(n, BLUE, x['series'])], unit='배', refs=[(l + ' ' + format(float(x['pct'][q]), '.1f'), float(x['pct'][q])) for l, q in (('상위25%', '75'), ('중간', '50'), ('하위25%', '25'))], ends=False, pad_r=96)}</div>"
        b += f"<p class='rp-tx'>지금 {n}은 <b>{x['now']:.1f}배</b>로, 기록한 기간의 {x['rank']:.0f}%보다 비싸다. 공시가 나온 뒤에 알 수 있던 실적만 써서 계산했다.</p>"
    b += f"<h3 style='margin-top:18px'>시나리오 가격은 이렇게 계산했다</h3>{_scen(rep, True)}"
    ps = rep['peers']
    if len(ps) > 1:
        cap = lambda v: '-' if v is None else f"{v / (1e8 if kr else 1e9):,.0f}"
        r = lambda v, d=0, sg=True: '-' if v is None else f"{v:{'+' if sg else ''},.{d}f}"
        b += (f"<h3 style='margin-top:18px'>같은 무리와 비교 ({e(rep['peer_label'] or '업종')}, 시총 큰 순)</h3><div class='rp-scroll'><table><thead><tr><th>종목</th><th>시총({'억원' if kr else '$B'})</th><th>PER(배)</th><th>매출 증가율(%)</th><th>영업이익 증가율(%)</th><th>RS</th></tr></thead><tbody>"
              + ''.join(f"<tr class='{'me' if x['sym'] == rep['sym'] else ''}'><td>{e(x['name'])}</td><td>{cap(x.get('mcap'))}</td><td>{r(x['PER(배)'], 1, False)}</td><td>{r(x['매출YoY(%)'])}</td><td>{r(x['영업익YoY(%)'])}</td><td>{r(x['RS'], 0, False)}</td></tr>" for x in ps)
              + "</tbody></table></div><p class='rp-src'>증가율은 최근 분기, 1년 전 대비. RS는 시장 안에서 주가 힘의 순위(100이 가장 강함).</p>")
    return _wrap('val', p['t'] if p else ('시나리오 가격을 계산할 만큼 기록이 쌓이지 않았다' if not s['ok'] else '지금 가격은 어느 수준인가'), b)


def s_px(rep):
    a, i = rep['r1']
    dd = (rep['price'] / rep['hi52'] - 1) * 100
    t = (f"1년 동안 {pct(a)}, 지금은 52주 최고가" + (' 근처다' if dd > -5 else f"보다 {abs(dd):.0f}% 낮다")) if a is not None else '주가 흐름'
    s = rep['px_w']
    d = 1e4 if rep['kr'] and s and s[-1][1] >= 1e5 else 1
    b = f"<div class='rp-fig'><h3>주가, 지난 {len(s) // 52}년 ({'만원' if d > 1 else '원' if rep['kr'] else '달러'}, 주 단위)</h3>{wide([(rep['name'], BLUE, [(x, v / d) for x, v in s])], H=250, refs=[('200일 평균', rep['ma200'] / d)] if rep['ma200'] else [], pad_r=86)}</div>"
    if i is not None and a is not None:
        b += f"<p class='rp-tx'>같은 1년 동안 {e(rep['ix_name'])}는 {pct(i)}였다. 지수보다 {abs(a - i):,.0f}%p {'더 올랐다' if a >= i else '뒤처졌다'}.</p>"
    if rep['flow']:
        b += "<div class='rp-3'>" + ''.join(f"<div><div style='font-size:12.5px;color:var(--ink3)'>{e(c['label'])}</div><b>{e(c['value'])}</b><div style='font-size:12.5px;color:var(--ink2)'>{e(c['sub'])}</div></div>" for c in rep['flow'][:3]) + '</div>'
    return _wrap('px', t, b)


def s_risk(rep):
    rs, bk, nt = rep['risks'], rep['breaks'], rep['note'] or {}
    n = sum(r['state'] == 'warn' for r in rs + bk)
    b = f"<h3>이러면 틀린 것</h3>{_breaks(bk)}<h3 style='margin-top:16px'>종목 자체의 위험</h3>{_breaks(rs)}"
    nx = dict(rep['stats']).get('다음 실적 발표')
    b += f"<p class='rp-tx'>다음 실적 발표: <b>{e(nx)}</b></p>"
    if nt.get('watch'):
        b += "<h3 style='margin-top:16px'>다음에 확인할 것</h3>" + ''.join(f"<div class='rp-q'><b>{e(x['t'])}</b> {e(x['d'])}</div>" for x in nt['watch'])
    return _wrap('risk', f"점검한 {len(rs + bk)}가지 중 {n}가지에 해당한다" if rs + bk else '위험 점검 자료가 없다', b)


GLOSS = [('PER', '주가가 1년 이익의 몇 배인가. 낮을수록 이익에 비해 싸다.'), ('PBR', '주가가 회사 자본의 몇 배인가. 이익이 크게 출렁이는 회사에 쓴다.'), ('PSR', '주가가 1년 매출의 몇 배인가. 적자 회사에 쓴다.'),
         ('PEG', 'PER을 이익 성장률로 나눈 값. 1보다 낮으면 성장에 비해 싼 편이다.'), ('RS', '시장 전체 종목 중 주가 힘의 순위. 100에 가까울수록 강하다.'), ('영업이익률', '매출 100원에서 영업으로 남긴 돈.')]


def s_src(rep):
    nt, b = rep['note'], ''
    if nt:
        b += "<h3>글의 근거 (공시 원문)</h3>" + (f"<p class='rp-tx' style='margin:0 0 6px!important'>{e(nt['basis'])}</p>" if nt.get('basis') else '')
        for x in nt['bull'] + nt['bear'] + nt.get('watch', []):
            s = nt['sources'][x['src']]
            b += f"<div class='rp-q'><b>{e(x['t'])}</b> <a href='{e(s['url'])}' target='_blank' rel='noopener'>{e(s['form'])}</a> · {s['date']}<i>“{e(x['quote'])}”</i></div>"
    miss = [n for n, bad in (('증권사 전망치', not rep['outlook']), ('증권사 목표주가', not rep['cons'].get('base')), ('사업별 매출', len(rep['segs']) < 2), ('시나리오 가격', not rep['scen']['ok']), ('1년 전과 비교할 주가', rep['r1'][0] is None)) if bad]
    ck = [r for r in rep['checks'] if r['state'] == 'warn']
    b += "<h3 style='margin-top:16px'>숫자의 출처</h3><table class='tx'><tbody>" + ''.join(f"<tr><td>{a}</td><td style='white-space:normal'>{e(c)}</td></tr>" for a, c in (
        ('실적', rep['q_src']), ('주가', rep['date_lab']), ('전망·목표주가', '야후 파이낸스' + (', FnGuide·네이버' if rep['kr'] else '') + ' 집계(증권사 평균)'),
        ('구하지 못한 것', ', '.join(miss) or '없음'), ('숫자 점검', ', '.join(f"{r['name']}: {r['detail']}" for r in ck) or '이상 없음'))) + '</tbody></table>'
    b += "<h3 style='margin-top:16px'>용어</h3><div class='rp-2' style='margin-top:0;gap:0 24px'>" + ''.join(f"<div class='rp-q'><b>{a}</b> {c}</div>" for a, c in GLOSS) + '</div>'
    b += "<p class='rp-tx'>이 리포트는 공개된 자료를 정리한 것으로 투자 권유가 아니다. 시나리오 가격은 가정에 따른 계산값이며 미래를 보장하지 않는다. 투자 판단과 책임은 본인에게 있다.</p>"
    return _wrap('src', '이 숫자와 글은 어디서 왔나', b)


def body(rep):
    return "<article class='rp'>" + page1(rep) + s_biz(rep) + s_earn(rep) + s_val(rep) + s_px(rep) + s_risk(rep) + s_src(rep) + '</article>'


def document(rep, font=''):
    return (f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(rep['name'])} 종목 리포트 {rep['date']}</title>"
            f"<style>{font}body{{margin:0;background:#E9EDF2}}@media print{{body{{background:#fff}}}}</style>{CSS}</head><body>{body(rep)}</body></html>")
