# -*- coding: utf-8 -*-
"""종목 리포트 그리기 — report_model.build() 결과를 1쪽 요약 + 세부 섹션으로. 화면과 PDF 가 같은 HTML 을 쓴다.
page1(rep) · section(rep, key) · document(rep, font_css) — 계산은 하지 않는다(숫자는 전부 report_model)."""
from __future__ import annotations

import html
import math
from datetime import date

import report_model as M

VERSION = '2026-12-23b'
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
    for k in c['big'][::-1]:
        xs.append(min(X((od(k['start']) + od(k['end'])) / 2), nx))
        nx = xs[-1] - 22
    for k, x in zip(c['big'], xs[::-1]):                                     # 번호는 구간 끝에. 붙으면 위로 비켜 놓는다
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
        return top + f"<p class='rp-src'>{e(foot)}{'A가 0점인 이유는 4쪽 표에. ' if c['a_note'] and c['A'] == 0 else ''}</p>".replace('4쪽 표', '가격 수준 섹션')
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
<div class='rp-full'><h3>이익과 배수에 따라 주가는 얼마가 되나</h3>{_grid(rep)}</div></div>
<div class='rp-side'><h3>1년 주가 (1년 전 = 100)</h3>{legend([(n, c) for n, c, _ in rb])}<div class='rp-fig'>{line(rb, W=300, H=165, fs=11.5, pad_r=44)}</div>
<h3>주요 수치</h3><table><tbody>{''.join(f'<tr><td>{e(a)}</td><td>{e(b)}</td></tr>' for a, b in rep['stats'])}</tbody></table><h3>CANSLIM 점수</h3>{_can(rep)}</div></div>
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
    ph, hit = _photo(rep)
    seg = [(str(x.get('사업부문')), M.num(x.get('매출비중(%)'))) for x in rep['segs'] if M.num(x.get('매출비중(%)')) is not None]
    seg = sorted(seg, key=lambda x: -x[1])[:6]
    title = f"매출의 {seg[0][1]:.0f}%가 {seg[0][0]}에서 나온다" if seg and len(seg) > 1 else rep['one'].split('. ')[0].rstrip('.') if rep['one'] else '사업 설명을 한글로 정리하지 못했다' if raw_en else '사업 설명 자료를 구하지 못했다'
    b = f"<p class='rp-tx' style='margin-top:0!important'>{e(rep['one'])}</p>" if rep['one'] and title not in rep['one'][:len(title) + 2] else ''
    if len(seg) > 1:
        b += "<h3 style='margin-top:14px'>사업별 매출 비중</h3>" + ''.join(
            f"<div style='display:grid;grid-template-columns:minmax(110px,30%) 1fr 48px;gap:10px;align-items:center;padding:3px 0'><span>{e(n)}</span><span style='background:#EEF1F6;height:12px;border-radius:0 4px 4px 0'><span style='display:block;width:{max(1, min(100, v)):.1f}%;height:12px;background:{BLUE};border-radius:0 4px 4px 0'></span></span><b style='text-align:right'>{v:.0f}%</b></div>" for n, v in seg)
        b += f"<p class='rp-src'>{e(rep['seg_meta'].get('src') or '')}</p>"
    if ph:
        b += f"<div style='max-width:420px;margin-top:16px'><h3>주요 제품</h3>{ph}</div>"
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


def s_earn(rep):
    kr, qs = rep['kr'], rep['quarters']
    if not qs:
        return _wrap('earn', '분기 실적 자료를 구하지 못했다', '')
    p = next((x for x in rep['points'] if x['k'] == '실적'), None)
    f = lambda v: won(v, kr)
    ok_, op_ = rep['proof']
    pr = lambda xs: ''.join(f"<div class='rp-sd'><b>{e(x['t'])}</b><p>{e(x['d'])}</p></div>" for x in xs) or "<p style='color:#5B6678'>해당하는 숫자가 없다.</p>"
    b = f"<div class='rp-2' style='margin-top:0'><div><h3>숫자가 따라오고 있는 것</h3>{pr(ok_)}</div><div><h3>아직 안 풀린 숫자</h3>{pr(op_)}</div></div><div class='rp-2'>"
    b += f"<div class='rp-fig'><h3>분기 매출과 영업이익</h3>{legend([('매출', '#93B4F5'), ('영업이익', BLUE)], True)}{bars([x['lab'] for x in qs], [('매출', '#93B4F5', [x['rev'] for x in qs]), ('영업이익', BLUE, [x['op'] for x in qs])], f, W=480)}</div>"
    om = [(x['lab'], x['opm']) for x in qs]
    ok = [v for _, v in om if v is not None]
    b += f"<div class='rp-fig'><h3>영업이익률(%)</h3>{line([('영업이익률', BLUE, om)], W=480, H=230, unit='%', xfmt=lambda d: d, zero=min(ok) < 0) if len(ok) > 1 else ''}</div></div>"
    q0 = lambda i: " class='only-pc'" if i < len(qs) - 4 else ''      # 폰에서는 최근 4개 분기만
    b += "<div class='rp-scroll' style='margin-top:12px'><table><thead><tr><th>분기</th>" + ''.join(f"<th{q0(i)}>{x['lab']}</th>" for i, x in enumerate(qs)) + '</tr></thead><tbody>'
    b += '<tr><td>매출</td>' + ''.join(f"<td{q0(i)}>{f(x['rev'])}</td>" for i, x in enumerate(qs)) + '</tr><tr><td>1년 전 대비</td>' + ''.join(f"<td{q0(i)}>{pct(x['rev_yoy'])}</td>" for i, x in enumerate(qs)) + '</tr>'
    b += '<tr><td>영업이익</td>' + ''.join(f"<td{q0(i)}>{f(x['op'])}</td>" for i, x in enumerate(qs)) + '</tr><tr><td>영업이익률</td>' + ''.join(f"<td{q0(i)}>{pct(x['opm'], 1, False)}</td>" for i, x in enumerate(qs)) + '</tr></tbody></table></div>'
    b += f"<p class='rp-src'>{e(rep['q_src'])}</p>{_money(rep)}<h3 style='margin-top:18px'>연간 실적과 전망</h3>{_annual(rep)}"
    o = next((x for x in rep['points'] if x['k'] == '전망'), None)
    b += f"<p class='rp-tx'><b>{e(o['t'])}.</b> {e(o['d'])}</p>" if o else "<p class='rp-tx'>이 종목은 내년까지의 증권사 전망치가 없다. 앞으로의 이익은 공시가 나올 때마다 직접 확인해야 한다.</p>"
    b += f"<p class='rp-tx'>{e(rep['ni_gap'])}</p>" if rep['ni_gap'] else ''
    b += _est(rep)
    return _wrap('earn', (p['t'] if p else '최근 분기 실적'), b)


def _rank(rep):
    """업종 안 순위 — 값이 있는 지표만."""
    nm = {'매출YoY(%)': ('매출 증가율', '%', '높은 순'), '영업익YoY(%)': ('영업이익 증가율', '%', '높은 순'), 'RS': ('주가 힘(RS)', '', '높은 순'), 'PER(배)': ('PER', '배', '낮은 순'), '52주고점대비(%)': ('52주 최고가 대비', '%', '높은 순')}
    x = [(nm[r['지표']], r) for r in rep['peer_rows'] if r['지표'] in nm and r.get('순위')]
    if not x or max(r['비교수'] for _, r in x) < 4:
        return ''
    f = lambda v, u: '-' if v is None else f"{v:,.1f}{u}" if u == '배' else f"{v:+,.0f}{u}" if u else f'{v:,.0f}'
    return (f"<h3 style='margin-top:18px'>{e(rep['peer_label'] or '업종')} 안에서 몇 등인가</h3><table><thead><tr><th>지표</th><th>이 회사</th><th>업종 중간값</th><th>순위</th></tr></thead><tbody>"
            + ''.join(f"<tr><td>{n} <span style='color:#5B6678'>({o})</span></td><td>{f(r['값'], u)}</td><td>{f(r['업종중앙'], u)}</td><td><b>{r['순위']}</b> / {r['비교수']}</td></tr>" for (n, u, o), r in x) + "</tbody></table><p class='rp-src'>지표마다 값이 없는 회사는 빼서 전체 수가 다르다.</p>")


def s_val(rep):
    p, kr, k = next((x for x in rep['points'] if x['k'] == '가격'), None), rep['kr'], rep['hist_kind'] or next(iter(rep['bands']), None)
    ax = next((a for a in rep['axes'] if a['l'] == '가격 수준'), None)
    b = f"<p class='rp-tx' style='margin-top:0!important'>{e(p['d'])}</p>" if p else ''
    b += f"<h3 style='margin-top:14px'>이익과 배수에 따라 주가는 얼마가 되나</h3>{_grid(rep, True)}"
    if k and rep['bands'].get(k):
        x, n = rep['bands'][k], M._MUL[k]
        b += f"<div class='rp-fig' style='margin-top:18px'><h3>참고: 과거에 받던 {n} (지난 {x['n'] // 12}년 {x['n'] % 12}개월)</h3>{wide([(n, BLUE, x['series'])], unit='배', refs=[(l + ' ' + format(float(x['pct'][q]), '.1f'), float(x['pct'][q])) for l, q in (('상위25%', '75'), ('중간', '50'), ('하위25%', '25'))], ends=False, pad_r=96)}</div>"
        b += f"<p class='rp-tx'>지금 {n}은 <b>{x['now']:.1f}배</b>로, 기록한 기간의 {x['rank']:.0f}%보다 비싸다. 회사가 커지고 성장 속도가 달라지면 예전 배수로 돌아간다는 보장이 없어 가격 계산에는 쓰지 않았다.</p>"
    b += _rank(rep)
    ps = rep['peers']
    if len(ps) > 1:
        cap = lambda v: '-' if v is None else f"{v / (1e8 if kr else 1e9):,.0f}"
        r = lambda v, d=0, sg=True: '-' if v is None else f"{v:{'+' if sg else ''},.{d}f}"
        b += (f"<h3 style='margin-top:18px'>같은 무리와 비교 ({e(rep['peer_label'] or '업종')}, 시총 큰 순)</h3><div class='rp-scroll'><table><thead><tr><th>종목</th><th>시총({'억원' if kr else '$B'})</th><th>PER(배)</th><th>매출 증가율(%)</th><th>영업이익 증가율(%)</th><th>RS</th></tr></thead><tbody>"
              + ''.join(f"<tr class='{'me' if x['sym'] == rep['sym'] else ''}'><td>{e(x['name'])}</td><td>{cap(x.get('mcap'))}</td><td>{r(x['PER(배)'], 1, False)}</td><td>{r(x['매출YoY(%)'])}</td><td>{r(x['영업익YoY(%)'])}</td><td>{r(x['RS'], 0, False)}</td></tr>" for x in ps)
              + "</tbody></table></div><p class='rp-src'>증가율은 최근 분기, 1년 전 대비. RS는 시장 안에서 주가 힘의 순위(100이 가장 강함).</p>")
    b += f"<h3 style='margin-top:18px'>CANSLIM 점수</h3>{_can(rep, True)}"
    return _wrap('val', p['t'] if p else f"가격 수준은 {ax['v']}" if ax else '지금 가격은 어느 수준인가', b)


def _cycle(rep):
    c, kr = rep['cycle'], rep['kr']
    if not c:
        return ''
    st, lv = c['st'], c['st']['live']
    yr = int(c['legs'][-1]['end'][:4]) - int(rep['px_l'][0][0][:4])
    b = f"<div class='rp-fig'><h3>크게 오르고 내린 구간 (지난 {yr}년)</h3>{legend([('하락 구간', '#EBCFCB'), ('상승 구간', '#CBE3D2')], True)}<div class='only-pc'>{cyc_chart(rep)}</div><div class='only-ph'>{cyc_chart(rep, 360, 270)}</div></div>"
    dd = lambda v: '-' if v is None else f"{v:,.0f}일" if v < 60 else f"{v / 21:,.0f}개월"
    now = lambda k: f"<b>{pct(lv['ret'])}</b>, {dd(lv['days'])}째" if lv and lv['dir'] == k else '-'
    b += ("<div class='rp-scroll'><table style='margin-top:8px'><thead><tr><th></th><th>횟수</th><th>중간값</th><th>가장 컸을 때</th><th>걸린 기간</th><th>원래 가격 회복</th><th>지금</th></tr></thead><tbody>"
          + ''.join(f"<tr><td>{n}</td><td>{st[k]['n']}번</td><td>{pct(st[k]['med'])}</td><td>{pct(st[k]['max'])}</td><td>{dd(st[k]['days'])}</td><td>{dd(st[k]['recover']) if k == 'down' else '-'}</td><td>{now(k)}</td></tr>" for n, k in (('하락', 'down'), ('상승', 'up'))) + '</tbody></table></div>')
    few = min(st['down']['n'], st['up']['n']) < 5
    left = st['down']['n'] - st['down']['recover_n']
    b += (f"<p class='rp-src'>최고가에서 30% 넘게 빠지면 하락, 최저가에서 30% 넘게 오르면 상승으로 끊었다. 기간은 거래일 기준(중간값), 세로 눈금은 비율. 회복은 떨어지기 전 가격을 되찾은 {st['down']['recover_n']}번의 중간값{f'이고 {left}번은 아직 못 찾았다' if left else ''}. "
          f"{'횟수가 적어 중간값은 참고만 한다. ' if few else ''}과거만큼 움직였다고 끝난 것은 아니다.</p>")
    if c['back'] <= -10:
        b += f"<p class='rp-tx'>지금은 최저점에서 30% 넘게 반등했다가 다시 {abs(c['back']):.0f}% 밀린 상태다. 30% 넘게 빠져야 새 하락으로 세므로 표에는 아직 상승으로 남아 있다. 역대 최고가와 비교하면 <b>{pct(c['off'])}</b>다.</p>"
    cards = ''
    for g in c['big']:
        w = g['w'] or {}
        fx = [x for x in ('' if g['still'] else f"이익 {pct(g['e'])}" if g['e'] is not None else '이익은 적자가 낀 구간' if g['loss'] else '', f"매출 {pct(g['r'])}" if g['r'] is not None and not g['still'] else '', f"{rep['ix_name'].split(' ')[0]} {pct(g['index'])}" if g.get('index') is not None else '') if x]
        ev = ''.join(f"<li>{e(x['d'])} {e(x['t'])} <a href='{e(x['u'])}' target='_blank' rel='noopener'>{e(x['src'])}</a></li>" for x in w.get('events') or [])
        wk = f"가장 크게 움직인 주: {g['weeks'][0][0]} 끝난 주 {pct(g['weeks'][0][1])}. " if g.get('weeks') else ''
        cards += (f"<div class='rp-ev'><span class='no'>{g['no']}</span><div><b>{g['start'][:7].replace('-', '.')} ~ {'지금' if g['live'] else g['end'][:7].replace('-', '.')} <span style='color:{DOWN if g['dir'] == 'down' else UP}'>{pct(g['ret'])}</span></b>"
                  f"<p>{e(w.get('say') or g['say'])}. {'그동안 ' + ', '.join(fx) + '. ' if fx else ''}{wk}</p>{f'<ul>{ev}</ul>' if ev else '<p>뚜렷한 계기를 출처와 함께 확인하지 못했다.</p>'}</div></div>")
    return b + f"<h3 style='margin-top:16px'>그때 무슨 일이 있었나 (차트의 번호)</h3>{cards}<p class='rp-src'>같은 기간에 있었던 일이며, 그 일 때문에 움직였다는 증명은 아니다. 이익과 매출은 그 날짜에 이미 공시된 최근 1년 합계로 비교했다.</p>"


def _flows(rep):
    kr, b = rep['kr'], ''
    fo, sh, iv = rep['krx'].get('foreign') or [], rep['krx'].get('short') or [], rep['inv'] or {}
    if fo or sh:
        b += "<h3 style='margin-top:18px'>외국인과 공매도</h3><div class='rp-2' style='margin-top:0'>"
        if len(fo) > 1:
            b += f"<div class='rp-fig'><p class='rp-src'>외국인이 가진 비율(%), {fo[0][1]:.1f}% → {fo[-1][1]:.1f}%</p>{line([('외국인 지분율', BLUE, fo)], W=480, H=180, unit='%')}</div>"
        if len(sh) > 1:
            b += f"<div class='rp-fig'><p class='rp-src'>공매도 잔고(전체 주식 대비 %), 지금 {sh[-1][1]:.2f}%, 1년 최고 {max(v for _, v in sh):.2f}%</p>{line([('공매도 잔고', GRAY, sh)], W=480, H=180, unit='%', zero=True)}</div>"
        b += '</div>'
        if iv.get('frgn') is not None:
            t = lambda n, v: f"{n} {abs(v):,.0f}억원 {'순매수' if v >= 0 else '순매도'}"
            b += f"<p class='rp-tx'>최근 {iv['n']}거래일: {t('외국인', iv['frgn'])}, {t('기관', iv['inst'])}.</p>"
        b += f"<p class='rp-src'>한국거래소({e((fo or sh)[-1][0])}까지){', 순매매는 네이버(주식수 × 종가 어림)' if iv else ''}.</p>"
    g = rep['insider']
    if g and (g['buy'] or g['sell']):
        w = lambda v: won(v, kr) if v else '없음'
        pl = f" 판 금액의 {g['plan'] / g['sell'] * 100:.0f}%는 미리 짜 둔 계획(10b5-1)에 따른 매도다." if not kr and g['sell'] else ''
        b += (f"<h3 style='margin-top:18px'>회사 안 사람들은 사고 있나 (최근 1년)</h3><p class='rp-tx' style='margin-top:0!important'>{'늘린 금액' if kr else '시장에서 산 금액'} <b>{w(g['buy'])}</b>({g['buyers']}명), {'줄인 금액' if kr else '시장에서 판 금액'} <b>{w(g['sell'])}</b>({g['sellers']}명).{pl}</p>"
              f"<p class='rp-src'>{'DART 임원·주요주주 보고. 주식 보상·증여도 섞여 있고, 금액은 주식수 × 보고일 종가로 어림한 값이다' if kr else 'SEC Form 4 최근 30건 안에서 센 값. 주식 보상으로 받은 것은 뺐다'}.</p>")
    elif g is not None and not (g['buy'] or g['sell']):
        b += f"<p class='rp-tx'>최근 1년 동안 확인한 내부자 보고 {g['n']}건 중 시장에서 사고판 것은 없다.</p>"
    return b


def s_px(rep):
    a, i = rep['r1']
    dd = (rep['price'] / rep['hi52'] - 1) * 100
    t = (f"1년 동안 {pct(a)}, 지금은 52주 최고가" + (' 근처다' if dd > -5 else f"보다 {abs(dd):.0f}% 낮다")) if a is not None else '주가 흐름'
    b = _cycle(rep)
    if i is not None and a is not None:
        b += f"<p class='rp-tx'>같은 1년 동안 {e(rep['ix_name'])}는 {pct(i)}였다. 지수보다 {abs(a - i):,.0f}%p {'더 올랐다' if a >= i else '뒤처졌다'}.</p>"
    if rep['flow']:
        b += "<div class='rp-3'>" + ''.join(f"<div><div style='font-size:12.5px;color:var(--ink3)'>{e(c['label'])}</div><b>{e(c['value'])}</b><div style='font-size:12.5px;color:var(--ink2)'>{e(c['sub'])}</div></div>" for c in rep['flow'][:3]) + '</div>'
    return _wrap('px', t, b + _flows(rep))


def s_risk(rep):
    rs, bk, nt = rep['risks'], rep['breaks'], rep['note'] or {}
    n = sum(r['state'] == 'warn' for r in rs + bk)
    b = f"<h3>이러면 틀린 것</h3>{_breaks(bk)}<h3 style='margin-top:16px'>종목 자체의 위험</h3>{_breaks(rs)}"
    d = rep['dil'] or {}
    if d.get('n_active') and not d.get('pot_pct') and d.get('eb_pct'):
        b += f"<h3 style='margin-top:16px'>앞으로 풀릴 수 있는 주식</h3><p class='rp-tx' style='margin-top:0!important'>교환사채가 모두 바뀌면 회사가 가진 주식 <b>{d['eb_pct']:.1f}%</b>가 시장에 나올 수 있다. 새 주식을 찍는 것은 아니라 전체 주식 수는 그대로다.</p><p class='rp-src'>DART 발행 공시 {d['n_active']}건 기준. 이미 바꾼 물량은 빼지 못했다.</p>"
    elif d.get('pot_pct'):
        b += (f"<h3 style='margin-top:16px'>앞으로 늘어날 수 있는 주식</h3><p class='rp-tx' style='margin-top:0!important'>전환사채 등이 모두 주식으로 바뀌면 지금 주식의 <b>{d['pot_pct']:.1f}%</b>, 주가가 내려 전환가격이 가장 낮아지면 최대 <b>{d['max_pct']:.1f}%</b>가 늘어난다. "
              f"지금 주가에서 바꾸면 이익인 물량은 {d['itm_pct']:.1f}%다.</p><p class='rp-src'>DART 발행 공시 {d['n_active']}건. 이미 바꾸거나 갚은 물량을 빼지 못해 실제보다 많을 수 있다.</p>")
    nx = dict(rep['stats']).get('다음 실적 발표')
    b += f"<p class='rp-tx'>다음 실적 발표: <b>{e(nx)}</b></p>"
    if nt.get('watch'):
        b += "<h3 style='margin-top:16px'>다음에 확인할 것</h3>" + ''.join(f"<div class='rp-q'><b>{e(x['t'])}</b> {e(x['d'])}</div>" for x in nt['watch'])
    return _wrap('risk', f"점검한 {len(rs + bk)}가지 중 {n}가지에 해당한다" if rs + bk else '위험 점검 자료가 없다', b)


GLOSS = [('PER', '주가가 1년 이익의 몇 배인가. 낮을수록 이익에 비해 싸다.'), ('PBR', '주가가 회사 자본의 몇 배인가. 이익이 크게 출렁이는 회사에 쓴다.'), ('PSR', '주가가 1년 매출의 몇 배인가. 적자 회사에 쓴다.'),
         ('PEG', 'PER을 이익 성장률로 나눈 값. 1보다 낮으면 성장에 비해 싼 편이다.'), ('RS', '시장 전체 종목 중 주가 힘의 순위. 100에 가까울수록 강하다.'), ('영업이익률', '매출 100원에서 영업으로 남긴 돈.'), ('CANSLIM', '이익이 빨리 크는 주도주를 찾는 채점 방식. C는 최근 분기, A는 몇 년 동안, N은 새로운 성장거리.')]


def s_src(rep):
    nt, b = rep['note'], ''
    if nt:
        b += "<h3>글의 근거 (공시 원문)</h3>" + (f"<p class='rp-tx' style='margin:0 0 6px!important'>{e(nt['basis'])}</p>" if nt.get('basis') else '')
        for x in nt['bull'] + nt['bear'] + nt.get('watch', []):
            s = nt['sources'][x['src']]
            b += f"<div class='rp-q'><b>{e(x['t'])}</b> <a href='{e(s['url'])}' target='_blank' rel='noopener'>{e(s['form'])}</a> · {s['date']}<i>“{e(x['quote'])}”</i></div>"
    miss = [n for n, bad in (('증권사 전망치', not rep['outlook']), ('증권사 목표주가', not rep['cons'].get('base')), ('사업별 매출', len(rep['segs']) < 2), ('이익·배수 가격표', not rep['grid']['ok']), ('비슷한 덩치 회사 비교', not (rep['grid'].get('size') or {}).get('med')), ('남는 현금', not rep['cash']), ('1년 전과 비교할 주가', rep['r1'][0] is None)) if bad]
    ck = [r for r in rep['checks'] if r['state'] == 'warn']
    b += "<h3 style='margin-top:16px'>숫자의 출처</h3><table class='tx'><tbody>" + ''.join(f"<tr><td>{a}</td><td style='white-space:normal'>{e(c)}</td></tr>" for a, c in (
        ('실적', rep['q_src']), ('주가', rep['date_lab']), ('전망·목표주가', '야후 파이낸스' + (', FnGuide·네이버' if rep['kr'] else '') + ' 집계(증권사 평균)'),
        ('구하지 못한 것', ', '.join(miss) or '없음'), ('숫자 점검', ', '.join(f"{r['name']}: {r['detail']}" for r in ck) or '이상 없음'))) + '</tbody></table>'
    lk = [(n, rep['links'].get(k)) for n, k in (('회사 홈페이지', 'website'), ('SEC 사업보고서', 'edgar_url'), ('SEC 내부자 보고', 'form4_url'), ('DART 공시 목록', 'dart_url')) if rep['links'].get(k)]
    b += "<h3 style='margin-top:16px'>원문 바로가기</h3><p>" + ' · '.join(f"<a href='{e(u)}' target='_blank' rel='noopener'>{n}</a>" for n, u in lk) + '</p>' if lk else ''
    b += "<h3 style='margin-top:16px'>용어</h3><div class='rp-2' style='margin-top:0;gap:0 24px'>" + ''.join(f"<div class='rp-q'><b>{a}</b> {c}</div>" for a, c in GLOSS) + '</div>'
    b += "<p class='rp-tx'>이 리포트는 공개된 자료를 정리한 것으로 투자 권유가 아니다. 가격표는 가정에 따른 계산값이며 미래를 보장하지 않는다. 투자 판단과 책임은 본인에게 있다.</p>"
    return _wrap('src', '이 숫자와 글은 어디서 왔나', b)


def body(rep):
    return "<article class='rp'>" + page1(rep) + s_biz(rep) + s_earn(rep) + s_val(rep) + s_px(rep) + s_risk(rep) + s_src(rep) + '</article>'


def document(rep, font=''):
    return (f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(rep['name'])} 종목 리포트 {rep['date']}</title>"
            f"<style>{font}body{{margin:0;background:#E9EDF2}}@media print{{body{{background:#fff}}}}</style>{CSS}</head><body>{body(rep)}</body></html>")
