# -*- coding: utf-8 -*-
"""전략의 성적을 언제부터 셀까 — **고른 팩터의 자료가 있는 첫 해부터, 같은 기간의 지수와** 견준다(2026-12-26).

왜: 한국 ROE·부채비율은 2016년부터, 미국 상대강도(RS, 순위에 쓴다)는 2015년부터 값이 있다. 전에는 그 앞의 해를 '한 주도 안 산 현금' 으로 치고
    그 해 지수가 오른 만큼 전략이 진 것으로 셌다(미국은 모든 전략이 2014년에 매매 0건이었다).
기준 = 그 값이 있는 종목이 매매 대상의 10%(그해 평균)를 넘고 그 뒤로 줄곧 넘은 첫 해. 결과가 아니라 자료로 정한다.
    적자·자본잠식 '표시' 는 드문 것이 정상이라 표시가 처음 나오는 해로 본다. 주가표를 새로 만들면 다시 잰다. 확인: tests/test_lab_start.py
"""
import numpy as np

BASE = {'KR': 2004, 'US': 2015}
#   'pbr:0' = 자본잠식 표시 · 'per:0'(미국) = 적자 표시 — 같은 팩터의 다른 구간보다 늦게 시작한다
LATE = {'KR': {'roe': 2016, 'debt': 2016, 'pbr:0': 2016, 'ni_yoy': 2009, 'per': 2005, 'psr': 2005, 'opm': 2005}, 'US': {'pbr:0': 2018, 'per:0': 2018}}
COLS = ('r', 'hi', 'lo', 'dd', 'n')


def year(market: str, parts) -> int:
    """parts = ['per:3', 'roe:pct>=0.8', 'rs', …] (구간이 붙어도, 팩터 이름만이어도 된다)"""
    y, L = BASE[market], LATE[market]
    for x in parts:
        f = x.split(':pct')[0] if ':pct' in x else x.rpartition(':')[0] if x.rpartition(':')[2].isdigit() else x
        y = max(y, L.get(x, 0), L.get(f, 0))
    return y


def of_uid(uid: str) -> int:
    p = uid.split('|')
    b = p[-1].split('~')[0]
    return BASE[p[2]] if b == 'base' else year(p[2], b.split('+'))


def cut(Y, A: dict, meta: dict, y0, a: int = None, b: int = None) -> tuple:
    """줄마다 max(a, y0)~b 의 (CAGR, MDD, 매도, 지수 CAGR, 지수 MDD). 그 구간에 한 해도 없으면 빈칸. Y = exhaustive_years 모듈."""
    ys, y0 = meta['years'], np.asarray(y0)
    a, b = max(a or ys[0], ys[0]), min(b or ys[-1], ys[-1])
    out = np.full((5, len(y0)), np.nan)
    for s in np.unique(np.maximum(y0, a)):
        if s > b:
            continue
        i = np.flatnonzero(np.maximum(y0, a) == s)
        c, d, n = Y.period({k: v[i] for k, v in A.items()}, ys, s, b, Y.span_days(meta, s, b))
        out[:, i] = np.vstack([c, d, n, *(np.full(len(i), x) for x in index(Y, meta, s, b))])
    return tuple(out)


def index(Y, meta: dict, a: int, b: int = None) -> tuple:
    """a~b 의 지수 (CAGR, MDD)"""
    ys = meta['years']
    a, b = max(a, ys[0]), min(b or ys[-1], ys[-1])
    if a > b:
        return np.nan, np.nan
    bb = {k: np.array([[meta['bench'][str(v)][j] for v in ys]]) for j, k in enumerate(COLS[:4])}
    c, d, _ = Y.period(dict(bb, n=np.zeros((1, len(ys)), int)), ys, a, b, Y.span_days(meta, a, b))
    return float(c[0]), float(d[0])
