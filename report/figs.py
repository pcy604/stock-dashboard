"""리포트 그림(SVG). 함수 이름 = 글의 {fig 이름}. N = numbers.json"""
import json, math, os
H = os.path.dirname(os.path.abspath(__file__)); A, B, C, G = '#0b8f6c', '#2453c8', '#d9480f', '#8a919c'
V = lambda N, k: N[k]['v']
mi = lambda x, p=1: (f'{x:.{p}f}' if round(x, p) else f'{0:.{p}f}').replace('-', '−')
UN = [('KR_0', '한국 대형', '1,000억 원 이상'), ('KR_1', '한국 소형', '1,000억 원 미만'), ('US_0', '미국 대형', '30억 달러 이상'), ('US_1', '미국 중소형', '3억~30억 달러'), ('US_2', '미국 초소형', '3억 달러 미만')]


def _svg(w, h, body, label):
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{label}">{body}</svg>'


def _bars(groups, names, colors, label, w=764, h=236, unit='%'):
    """groups = [(제목, 부제, [값…])]"""
    vals = [v for g in groups for v in g[2]]; hi, lo = max(max(vals), 0), min(min(vals), 0); T, Bm = 40, 40; s = (h - T - Bm - (16 if lo < 0 else 0)) / ((hi - lo) or 1); z = T + hi * s; gw = (w - 10) / len(groups); n = len(names); bw = min(40, (gw - 24) / n - 3); o = ''
    x = 6
    for nm, c in zip(names, colors):
        o += f'<rect x="{x}" y="4" width="11" height="11" rx="2" fill="{c}"/><text class="lab" x="{x + 16}" y="14">{nm}</text>'; x += 34 + len(nm) * 11
    o += f'<line x1="4" x2="{w - 4}" y1="{z:.1f}" y2="{z:.1f}" stroke="#9aa1ab"/>'
    for i, (a, b, vs) in enumerate(groups):
        cx = 5 + gw * (i + .5); x0 = cx - (bw * n + 3 * (n - 1)) / 2
        for j, v in enumerate(vs):
            hh = max(abs(v) * s, .8); xx = x0 + j * (bw + 3); y = z - hh if v >= 0 else z
            o += f'<rect x="{xx:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{hh:.1f}" rx="2" fill="{colors[j]}"/><text class="v" x="{xx + bw / 2:.1f}" y="{(z - hh - 5) if v >= 0 else (z + hh + 13):.1f}" text-anchor="middle">{mi(v)}</text>'
        o += f'<text class="v" x="{cx:.1f}" y="{h - 20}" text-anchor="middle">{a}</text><text class="lab" x="{cx:.1f}" y="{h - 4}" text-anchor="middle">{b}</text>'
    return _svg(w, h, o, label)


def wf(N):
    return _bars([(a, b, [V(N, f'rules_{k}.wf.전체.cagr'), V(N, f'rules_{k}.wf.전체.k')]) for k, a, b in UN], ['과거 자료만으로 고른 상위 20개 전략', '지수'], [A, C], '범위별로 과거 자료만으로 고른 전략과 지수의 연수익률')


def pure(N):
    return _bars([(a, b, [V(N, f'rules_{k}.기본 규칙.med'), V(N, f'rules_{k}.pure.med'), V(N, f'rules_{k}.ix.0')]) for k, a, b in UN], ['기본 규칙', '규칙 없이 조건만', '지수'], [B, A, C], '범위별 기본 규칙과 규칙 없는 성적의 중간값, 지수')


def period(N):
    return _bars([(t, '', [V(N, f'hid.그대로.{k}'), V(N, f'hid.kodex.{k}')]) for t, k in (('2012~2016년', 'a'), ('2017~2026년', 'b'), ('2022~2026년', 'c'))], ['한국 소형주 전략', 'KODEX 200'], [A, C], '기간별 한국 소형주 전략과 KODEX 200의 연수익률', h=214)


def curve(N):
    d = json.load(open(os.path.join(H, 'series.json'))); W, Hh, L, R, T, Bm = 764, 270, 46, 150, 12, 26; n = len(d['d']); o = ''
    X = lambda i: L + (W - L - R) * i / (n - 1); Y = lambda v: T + (Hh - T - Bm) * (1 - (math.log10(v) - math.log10(.7)) / (math.log10(170) - math.log10(.7)))
    for v in (1, 3, 10, 30, 100):
        o += f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e2e5e9"/><text class="lab" x="{L - 7}" y="{Y(v) + 4:.1f}" text-anchor="end">{v}배</text>'
    for y in range(2012, 2027, 2):
        i = next(i for i, x in enumerate(d['d']) if x[:4] == str(y)); o += f'<text class="lab" x="{X(i):.1f}" y="{Hh - 7}" text-anchor="middle">{y}</text>'
    for k, nm, c in (('s', '소형주 전략', A), ('m25', '네 자산 25%씩', B), ('k', 'KODEX 200', C)):
        p = ' '.join(f'{X(i):.1f},{Y(v):.1f}' for i, v in enumerate(d[k])); e = d[k][-1]
        o += f'<polyline points="{p}" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round"/><circle cx="{X(n - 1):.1f}" cy="{Y(e):.1f}" r="4" fill="{c}"/><text class="v" x="{W - R + 10}" y="{Y(e) + 4:.1f}">{nm} {e:.0f}배</text>'
    return _svg(W, Hh, o, '2012년에 1을 넣었을 때의 자산 변화')
