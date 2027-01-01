# -*- coding: utf-8 -*-
"""연구실 백테스트 결과 — '빈자리마다 채우기' 방식(2027-01-01 차니 "지금 연구실 UI에서 크게 안 바꿔도 될 듯").

매주 빈자리만 조건에 맞는 종목으로 채우고, 종목마다 따로 판다(RS 는 조건·순서·매도 어디에도 쓰지 않는다).
성적은 미리 잰 값을 읽기만 한다. 만드는 곳 = claude/lab-rules-run 의 research/lab_rules/tri/site.py(1·2개), fin3.py(3개 상위).
  · 1·2개 조합: quant-panel 릴리스의 lab_fill_<시장>_<구간>_v1.zip (낱개 성적 전부) — 처음 열 때 한 번 받는다
  · 3개 조합: data/research/fill_top3_<시장>.npz (기준마다 상위를 모은 676개 × 담는 방법 90가지)
그래프 모양·색은 ui_exhaustive 와 같다(U = 그 모듈).
"""
from __future__ import annotations

import json
import os
import threading

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
VER = 'v2'
STORE = os.path.join(ROOT, 'results', 'lab_fill')
URL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_fill_{}_{}_' + VER + '.zip'
TOP3 = os.path.join(ROOT, 'data', 'research', 'fill_top3_{}.npz')
REL = os.path.join(ROOT, 'data', 'research', 'factor_relation.json')
_LOCK = threading.Lock()
BAD = -32768                                                 # 매도 30건·평균 5종목·8년을 채우지 못해 성적으로 세지 않은 칸

BANDS = {'KR': {'all': '1,000억 이상 전체', 'b0': '500억 이하', 'b1': '500억~1,000억', 'b2': '1,000억~3,000억', 'b3': '3,000억~6,000억', 'b4': '6,000억~1조', 'b5': '1조~10조', 'b6': '10조 초과'},
         'US': {'all': '3억 달러 이상 전체', 'b0': '3억 달러 이하', 'b1': '3억~10억 달러', 'b2': '10억~30억 달러', 'b3': '30억~100억 달러', 'b4': '100억 달러 초과'}}
#   팩터 이름과 단위(0 = 시장 안 순위). research/lab_rules/corr_report.py 의 NM 과 같다
NM = {'per': ('PER', '배'), 'pbr': ('PBR', '배'), 'psr': ('PSR', '배'), 'dy': ('배당수익률', ''), 'size': ('시가총액', 0),
      'rev_yoy': ('매출 증가율(전년)', 0), 'op_yoy': ('영업이익 증가율(전년)', 0), 'ni_yoy': ('순이익 증가율(전년)', 0), 'rev_qoq': ('매출 증가율(전 분기)', 0), 'op_qoq': ('영업이익 증가율(전 분기)', 0),
      'opm': ('영업이익률', '%'), 'npm': ('순이익률', ''), 'gpm': ('매출총이익률', ''), 'opm_chg': ('영업이익률 변화', 0), 'opsd': ('이익률 흔들림', 0), 'roe': ('ROE', '%'), 'roa': ('ROA', 0), 'gpa': ('총자산 대비 매출총이익', 0),
      'oi_g': ('이익 개선폭', 0), 'debt': ('부채비율', 0), 'cr': ('유동비율', 0), 'ato': ('자산회전율', 0), 'ag': ('자산 증가율', 0), 'streak': ('연속 흑자', ''), 'er': ('실적 발표 반응', 0),
      'dps_g': ('주당배당금 증가율', ''), 'iss': ('주식 수 증가율', ''), 'cb': ('전환사채 비율', ''),
      'ma_gap:5': ('5주선 대비 괴리', 0), 'ma_gap:20': ('20주선 대비 괴리', 0), 'ma_x:10-40': ('10주선과 40주선 간격', 0), 'dist_hi:52': ('52주 고점 근접도', 0), 'ret4': ('4주 상승률', 0), 'ret:13': ('13주 상승률', 0),
      'mom12_1': ('12개월 상승률(최근 1개월 제외)', 0), 'maxw13': ('13주 중 최대 주간 상승률', 0), 'rsi:14': ('RSI', ''), 'macd_hist': ('MACD', 0), 'vol:26': ('변동성(26주)', 0), 'beta52': ('베타', 0),
      'vol_x:4': ('거래량 증가 배수', 0), 'turn4': ('회전율(4주)', 0), 'illiq': ('비유동성', 0),
      'frg4': ('외국인 순매수(4주)', 0), 'frg13': ('외국인 순매수(13주)', 0), 'ins4': ('기관 순매수(4주)', 0), 'ins13': ('기관 순매수(13주)', 0), 'short': ('공매도 잔고 비율', ''), 'short_chg': ('공매도 변화', 0), 'insd': ('내부자 매매', ''),
      '신호': ('신호', ''), 'ma': ('이동평균선', ''), 'sector': ('업종', ''), 'board': ('상장 시장', '')}
GROUPS = {'밸류에이션': ('per', 'pbr', 'psr', 'dy', 'size'),
          '펀더멘털': ('rev_yoy', 'op_yoy', 'ni_yoy', 'rev_qoq', 'op_qoq', 'opm', 'npm', 'gpm', 'opm_chg', 'opsd', 'roe', 'roa', 'gpa', 'oi_g', 'debt', 'cr', 'ato', 'ag', 'streak', 'er', 'dps_g', 'iss', 'cb'),
          '기술적 지표': ('ma_gap:5', 'ma_gap:20', 'ma_x:10-40', 'dist_hi:52', 'ret4', 'ret:13', 'mom12_1', 'maxw13', 'rsi:14', 'macd_hist', 'vol:26', 'beta52', 'vol_x:4', 'turn4', 'illiq'),
          '수급': ('frg4', 'frg13', 'ins4', 'ins13', 'short', 'short_chg', 'insd'), '그 밖': ('신호', 'ma', 'sector', 'board')}
ACT = {1: '새로 사지 않음', 2: '절반만 삼', 3: '전부 현금'}
ORDER = {0: '시총 큰 순', 1: '시총 작은 순'}
COUNT = {1: 5, 2: 10, 3: 20, 4: 30, 5: 50}
SELL = {(7, 1): '고점 대비 -10%', (7, 2): '고점 대비 -15%', (7, 3): '고점 대비 -20%', (7, 4): '고점 대비 -25%', (7, 5): '고점 대비 -30%', (9, 1): '4주 보유', (9, 3): '13주 보유', (9, 4): '26주 보유', (9, 5): '52주 보유'}
COST = {'KR': '0.5%', 'US': '0.3%'}


# ── 자료 ────────────────────────────────────────────────────────────
def fetch(m: str, band: str) -> str | None:
    """한 시장·구간의 성적을 받아 둔다(서버를 새로 띄운 뒤 한 번). 다 받은 뒤에만 제자리에 놓는다."""
    d = os.path.join(STORE, f'{m}_{band}_{VER}')
    if os.path.isdir(d):
        return d
    with _LOCK:
        if os.path.isdir(d):
            return d
        import shutil
        import tempfile
        import urllib.request
        import zipfile
        os.makedirs(STORE, exist_ok=True)
        t = tempfile.mkdtemp(dir=STORE, prefix='.part_')
        try:
            z = os.path.join(t, 'z')
            with urllib.request.urlopen(URL.format(m, band), timeout=90) as r, open(z, 'wb') as f:
                shutil.copyfileobj(r, f, 1 << 20)
            with zipfile.ZipFile(z) as q:
                for n in q.namelist():
                    if os.path.basename(n) == n:
                        q.extract(n, t)
            os.remove(z)
            os.rename(t, d)
            return d
        except Exception:
            shutil.rmtree(t, ignore_errors=True)
            return None


def _bin_txt(f: str, b: str) -> str:
    u = NM[f][1]
    b = b.replace('하위 10%', '0~10%').replace('상위 10%', '90~100%')
    if u == 0:
        return '순위 ' + b
    if u and '~' in b or u and b.split(' ')[0].replace('.', '').isdigit():
        return b.replace(' 이상', f'{u} 이상').replace(' 미만', f'{u} 미만') if ' ' in b else b + u
    return b


def _months(a: int) -> str:
    x = [i + 1 for i in range(12) if a >> i & 1]
    return f'{x[0]}~{x[-1]}월' if len(x) > 1 else f'{x[0]}월'


def item_text(meta: dict, i: int) -> str:
    k, a, b = meta['it'][i]
    if k == 'C':
        f, _, t = meta['R'][a]
        if f not in NM:                                      # 상대강도 번호 — 측정에 쓰지 않아 이름만 비운다
            return ''
        return f'{NM[f][0]} {_bin_txt(f, t)}' if f not in ('신호', 'ma') else t
    if k == 'S':
        n = meta['nS']
        return f"{meta['st'][a % n][int(a >= n)]}일 때 {ACT[b]}"
    if k == 'R' and a < 10:                                  # 매도 방식(6~9)은 담는 방법에서 정한다
        return ''
    if k == 'R':
        return {10: lambda: f'판 종목 {(0, 2, 4, 8, 13)[b]}주 동안 다시 사지 않음', 11: lambda: '오르면 더 삼(+{}·{}%)'.format(*((5, 10), (10, 20), (20, 40))[b - 1]),
                12: lambda: f'한 종목 {(100, 5, 10, 15, 20, 30)[b]}%까지'}[a]()
    return f'{_months(a)}에는 사지 않고 현금'


@st.cache_resource(ttl=3600, show_spinner=False, max_entries=6)
def load(m: str, band: str) -> dict | None:
    """낱개 성적. 배열은 디스크에 둔 채로 필요한 칸만 읽는다(mmap)."""
    d = fetch(m, band)
    if not d:
        return None
    meta = json.load(open(f'{d}/meta.json', encoding='utf-8'))
    z = {k: np.load(f'{d}/{k}.npy', mmap_mode='r') for k in ('p', 'c', 'd', 'c5', 'c3', 'n', 's', 'u')}
    o = {k: np.load(f'{d}/one_{k}.npy') for k in ('p', 'c', 'd', 'c5', 'c3', 'n', 's', 'u')}
    two = np.flatnonzero(z['p'][:, 1] >= 0)                   # 하나짜리는 방법 90가지로 잰 표(one)를 쓴다
    src = [dict(k=1, P=o['p'].reshape(-1, 1), orr=np.zeros(len(o['p']), bool), W=meta['w90'], row=None, **{q: o[q] for q in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')}),
           dict(k=2, P=np.asarray(z['p'][:, :2]), orr=np.asarray(z['p'][:, 2]) > 0, W=meta['w8'], row=two, **{q: z[q] for q in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')})]
    if band == 'all' and os.path.exists(TOP3.format(m)):
        t = np.load(TOP3.format(m))
        if str(t['it']) == json.dumps(meta['it']):           # 조건 번호가 같은 판일 때만 붙인다
            src.append(dict(k=3, P=t['P'][:, [0, 1, 3]], orr=t['P'][:, 2] > 0, W=meta['w90'], row=None, **{q: t[q] for q in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')}))
    L = max(int(k) for k in meta['ix']) + 1
    ix = np.full((L, 4), np.nan)
    for k, v in meta['ix'].items():
        ix[int(k)] = v[:4]
    return dict(meta=meta, src=src, ix=ix, start={int(k): v[4] for k, v in meta['ix'].items()}, text=[item_text(meta, i) if i >= 0 else '' for i in range(len(meta['it']))])


def name(L: dict, k: int, row: int) -> str:
    S = next(s for s in L['src'] if s['k'] == k)
    p = [L['text'][i] for i in S['P'][row]]
    if k == 1:
        return p[0]
    a = p[0] + (' 또는 ' if S['orr'][row] else ' + ') + p[1]
    return a if k == 2 else (f'({a})' if S['orr'][row] else a) + ' + ' + p[2]


def way(w) -> str:
    return f'{ORDER[w[0]]} · {COUNT[w[1]]}종목 · {SELL[(w[2], w[3])]}'


@st.cache_data(ttl=3600, show_spinner=False, max_entries=24)
def collect(m: str, band: str, conds: tuple, logic: str, orders: tuple, counts: tuple, sells: tuple, nf: int, rec: tuple, xr: tuple | None, lim: tuple = (None, None, 0), ver: str = VER) -> dict:
    """고른 조건에 맞는 전략의 개수, 그림에 찍을 점, 목록. conds = 조건 번호 묶음들.

    점은 화면에서 겹치는 자리마다 하나만 남긴다(80만 개 × 8가지를 다 보내지 않는다). 개수는 전부 센 값이다.
    """
    L = load(m, band)
    nit, out = len(L['meta']['it']), dict(n=0, win=0, by={}, pts=[], best=[])
    look = []
    for c in conds:
        t = np.zeros(nit + 1, bool)
        t[list(c)] = True
        t[-1] = False                                        # -1 = 빈 자리
        look.append(t)
    x0, x1 = xr or (-12., 40.)
    nx, ny = 260, 187
    front = np.full(101, -1e9)
    fid = [None] * 101
    cand = {k: [] for k in ('ret', 'mdd', 'eff', 'r5', 'r3', 'all')}
    grid = {0: {}, 1: {}}
    allc = []
    for S in L['src']:
        if nf and S['k'] != nf:
            continue
        keep = np.ones(len(S['P']), bool)
        if S['row'] is not None:
            keep[:] = False
            keep[S['row']] = True
        if look:
            hit = [np.logical_or.reduce([t[S['P'][:, j]] for j in range(S['P'].shape[1])]) for t in look]
            keep &= (np.logical_and if logic == 'AND' else np.logical_or).reduce(hit)
        rows = np.flatnonzero(keep)
        if not len(rows):
            continue
        for j, w in enumerate(S['W']):
            if (orders and w[0] not in orders) or (counts and w[1] not in counts) or (sells and (w[2], w[3]) not in sells):
                continue
            c = np.asarray(S['c'][:, j])[rows]
            ok = c != BAD
            u = np.asarray(S['u'][:, j])[rows]               # 지수와 견준 결과(반올림 전 값): 1 수익률 2 낙폭 4 최근 5년 8 최근 3년
            for key, q in (('c5', 4), ('c3', 8)):
                if key in rec:
                    ok &= u & q > 0
            if lim[0] is not None:
                ok &= c >= lim[0] * 10
            if lim[1] is not None:
                ok &= np.asarray(S['d'][:, j])[rows] <= -lim[1] * 10
            if lim[2]:
                ok &= np.asarray(S['n'][:, j])[rows] >= lim[2]
            r = rows[ok]
            if not len(r):
                continue
            c, d, u = c[ok] / 10., np.asarray(S['d'][:, j])[r] / 10., u[ok]
            win = u & 3 == 3
            out['n'] += len(r)
            out['win'] += int(win.sum())
            g = out['by'].setdefault(S['k'], [0, 0])
            g[0] += len(r)
            g[1] += int(win.sum())
            allc.append(np.histogram(c, np.arange(-100, 200.5, .5))[0])
            hx = np.round((c - x0) / (x1 - x0) * nx).astype(int)
            for v in (0, 1):
                q = np.flatnonzero((win == bool(v)) & (hx >= 0) & (hx <= nx))
                _, i = np.unique(hx[q] * 1000 + np.round(d[q] / 103 * ny).astype(int), return_index=True)
                for h, a in zip((hx[q] * 1000 + np.round(d[q] / 103 * ny).astype(int))[i], q[i]):
                    grid[v].setdefault(int(h), (float(c[a]), -float(d[a]), S['k'], int(r[a]), j, bool(v)))
            lv_ = np.floor(d).astype(int)
            for lv in np.unique(lv_):                          # 낙폭(1% 단위)마다 가장 많이 번 것 → 최상위
                q = np.flatnonzero(lv_ == lv)
                a = q[c[q].argmax()]
                if c[a] > front[lv]:
                    front[lv], fid[lv] = c[a], (float(c[a]), -float(d[a]), S['k'], int(r[a]), j, bool(win[a]))
            for key, v in (('ret', c), ('mdd', np.where(u & 1 > 0, -d + c / 1000, -1e9)), ('eff', np.where(win, c / np.maximum(d, 1), -1e9)),
                           ('r5', np.asarray(S['c5'][:, j])[r] / 10.), ('r3', np.asarray(S['c3'][:, j])[r] / 10.), ('all', np.where(u == 15, c / np.maximum(d, 1), -1e9))):
                q = np.argpartition(-v, min(60, len(v) - 1))[:60]
                cand[key] += [(float(v[a]), (float(c[a]), -float(d[a]), S['k'], int(r[a]), j, bool(win[a]))) for a in q if v[a] > -1e8]
    best, f = -1e9, []
    for lv in range(101):
        if fid[lv] is not None and front[lv] > best:
            best = front[lv]
            f.append(fid[lv])
    out['pts'] = list(grid[0].values()) + list(grid[1].values())
    out['best'] = f
    for k, v in cand.items():
        seen, o = set(), []
        for _, a in sorted(v, key=lambda t: -t[0]):
            if (key := a[:2] + (detail(L, a)['n'],)) in seen:          # 성적이 완전히 같은 줄은 한 번만
                continue
            seen.add(key)
            o.append(a)
            if len(o) == 30:
                break
        out[k] = o
    if allc:
        h = np.cumsum(np.sum(allc, 0))
        out['med'] = float(np.arange(-100, 200, .5)[np.searchsorted(h, h[-1] / 2)] + .25)
        out['q'] = float(np.arange(-100, 200, .5)[np.searchsorted(h, h[-1] * .002)])
    return out


def detail(L: dict, a: tuple) -> dict:
    S = next(s for s in L['src'] if s['k'] == a[2])
    s = int(S['s'][a[3]])
    w = S['W'][a[4]]
    b = L['ix'][s]
    return dict(k=a[2], c=a[0], d=a[1], c5=float(S['c5'][a[3], a[4]]) / 10, c3=float(S['c3'][a[3], a[4]]) / 10, n=int(S['n'][a[3], a[4]]), w=w, b=b, start=L['start'][s])


# ── 맨 위: 팩터와 이후 수익률의 관계 ─────────────────────────────────
@st.cache_data(ttl=3600, show_spinner=False, max_entries=1)
def _rel(mt: float) -> dict:
    return json.load(open(REL, encoding='utf-8'))


HOLD = {4: 0, 13: 1, 26: 2, 52: 3}


def rel_pick(rows: list, h: int, ok: bool, group: str | None, n: int, sign: int) -> list:
    """시장 평균보다 높았던(+1)·낮았던(-1) 구간을 차이가 큰 순서로. 팩터마다 차이가 가장 큰 구간 하나."""
    o = {}
    for x in sorted((x for x in rows if x['x'][HOLD[h]] is not None and x['x'][HOLD[h]] * sign > 0 and x['f'] in NM and (x['ok'] or not ok)
                     and (x['n'] or 0) >= 5 and (not group or x['f'] in GROUPS[group])), key=lambda x: -abs(x['x'][HOLD[h]])):
        o.setdefault(x['f'], x)
    return list(o.values())[:n]


def _use(key: str):
    """막대를 누르면 그 구간을 아래 조건 조합에 넣는다(다시 누르면 뺀다)."""
    S = st.session_state
    p = ((S.get(key) or {}).get('selection') or {}).get('points') or []
    cd = next((q.get('customdata') for q in p if q.get('customdata')), None)
    cd = cd[0] if isinstance(cd, (list, tuple)) else cd
    if not isinstance(cd, str) or '|' not in cd:
        return
    m, f, b = cd.split('|')
    now = list(S.get(f'fillb|{f}') or [])
    now = [x for x in now if x != b] if b in now else now + [b]
    S[f'fillb|{f}'], S[f'fillv|{f}'] = now, bool(now)
    S['rel_last'] = (m, f, b, b in now)
    S['rel_n'] = S.get('rel_n', 0) + 1                       # 그림 열쇠를 바꿔 같은 막대를 다시 누를 수 있게 한다


def _rel_bars(U, X: list, m: str, h: int, lim: float, key: str, by_bin: bool = False):
    k = HOLD[h]
    X = X[::-1]
    on = lambda x: x['b'] in (st.session_state.get(f"fillb|{x['f']}") or [])
    v = [x['x'][k] for x in X]
    fig = go.Figure(go.Bar(
        x=v if by_bin else [abs(a) for a in v], orientation='h', customdata=[f"{m}|{x['f']}|{x['b']}" for x in X],
        y=[_bin_txt(x['f'], x['b']).replace('순위 ', '') if by_bin else f"{NM[x['f']][0].split('(최근')[0]} <b>{_bin_txt(x['f'], x['b']).replace('순위 ', '')}</b>" for x in X],
        marker=dict(color=[U.COL[m] if a > 0 else U.NEG[m] for a in v], opacity=[1 if on(x) or not by_bin and not any(on(y) for y in X) or by_bin and x['ok'] else .5 for x in X],
                    line=dict(width=[2 if on(x) else 0 for x in X], color='#111827')),
        hovertext=[f"{NM[x['f']][0]} {_bin_txt(x['f'], x['b'])}<br>" + ' · '.join(f'{q}주 {x["x"][w]:+.1f}%p' for q, w in HOLD.items() if x['x'][w] is not None) + f"<br>같은 방향이던 해 {x['y'][0]}/{x['y'][1]} · 주당 평균 {x['n'] or 0:,.0f}종목<br>네 기준 {'모두 통과' if x['ok'] else '미통과'}" for x in X], hoverinfo='text'))
    fig.update_layout(height=max(150, 31 * len(X) + 20), margin=dict(l=8, r=8, t=8, b=8), xaxis=dict(visible=False, range=[-lim if by_bin and min(v) < 0 else 0, lim if not by_bin or max(v) > 0 else 0]),
                      yaxis=dict(automargin=True, tickfont=dict(size=12), type='category'), showlegend=False, clickmode='event+select')
    for i, a in enumerate(v):                                # 숫자는 막대의 text 로 달면 누르기가 안 먹는다(streamlit 1.67 실측) — 주석으로 그린다
        q = a if by_bin else abs(a)
        fig.add_annotation(x=q, y=i, text=f'{a:+.1f}', showarrow=False, xanchor='left' if q >= 0 else 'right', xshift=5 if q >= 0 else -5, font=dict(size=12, color='#374151'))
    key = f"{key}_{st.session_state.get('rel_n', 0)}"
    st.plotly_chart(fig, use_container_width=True, key=key, on_select=lambda: _use(key), selection_mode='points', config={'displayModeBar': False})


def relation(U, tsrc):
    """팩터 구간별 이후 수익률(2027-01-01 차니 "제일 상단에 정리", "이것저것 눌러볼 수 있음 좋겠어"). 매수·매도 규칙을 섞지 않고 조건만 본 값이다."""
    if not os.path.exists(REL):
        return
    d = _rel(os.path.getmtime(REL))
    st.markdown('### 팩터와 이후 수익률')
    bar = st.container(horizontal=True, vertical_alignment='bottom', gap='medium')
    m = bar.segmented_control('시장', ['KR', 'US'], default='KR', format_func=U.MK.get, key='rel_m', width='content') or 'KR'
    h = bar.segmented_control('보유 기간', list(HOLD), default=13, format_func=lambda x: f'{x}주', key='rel_h', width='content') or 13
    R = d[m]['rows']
    S = st.session_state
    fs = [f for g in GROUPS.values() for f in g if any(x['f'] == f for x in R)]
    f = bar.selectbox('팩터', ['', *fs], format_func=lambda x: NM[x][0] if x else '전체', key='rel_f', width=230)
    g = None
    if not f:
        g = bar.selectbox('분류', ['', *GROUPS], format_func=lambda x: x or '전체', key='rel_g', width=150) or None
    sc = '모든 구간' if f else bar.segmented_control('범위', ['기준을 모두 넘은 구간', '모든 구간'], default='기준을 모두 넘은 구간' if m == 'KR' else '모든 구간', key=f'rel_ok_{m}', width='content') or '모든 구간'
    ok = sc != '모든 구간'
    if f:
        X = [x for x in R if x['f'] == f and x['x'][HOLD[h]] is not None and (x['n'] or 0) >= 5]
        if X:
            st.markdown(f"**{U._mn(m)} {NM[f][0]}** — 구간별 {h}주 뒤 수익률, 시장 평균과의 차이(%p). 연한 막대는 네 기준 중 하나 이상을 넘지 못한 구간입니다.")
            _rel_bars(U, X, m, h, max(abs(x['x'][HOLD[h]]) for x in X) * 1.3, f'rel_one_{m}_{h}_{f}', True)
    else:
        A, B = rel_pick(R, h, ok, g, 8, 1), rel_pick(R, h, ok, g, 8, -1)
        if not A and not B:
            st.info('고른 범위에는 기준을 모두 넘은 구간이 없습니다. 「모든 구간」으로 바꾸면 나머지를 볼 수 있습니다.')
        lim = max([abs(x['x'][HOLD[h]]) for x in A + B] or [1]) * 1.2
        for box, X, t in zip(st.columns(2, gap='small'), (A, B), ('시장 평균보다 높았던 구간', '시장 평균보다 낮았던 구간')):
            with box:
                st.markdown(f'**{U._mn(m)}** — {h}주 뒤, {t} (%p)')
                if X:
                    _rel_bars(U, X, m, h, lim, f'rel_{m}_{h}_{g}_{ok}_{t[-7:-3]}')
                else:
                    st.caption('해당하는 구간이 없습니다.')
    if last := st.session_state.get('rel_last'):
        _, a, b, added = last
        st.markdown(f"**{NM[a][0]} {_bin_txt(a, b)}** — 아래 산점도의 조건에 {'넣었습니다' if added else '서 뺐습니다'}.".replace('조건에 서', '조건에서').replace('~', '\\~'))
    k = d[m]
    st.caption(f"막대를 누르면 그 조건이 아래 산점도와 목록에 적용되고, 다시 누르면 빠집니다. 조건에 맞는 종목을 매주 같은 금액으로 담았을 때의 수익률이 그 주 시장 평균과 얼마나 달랐는지의 평균이며, 매매 비용은 빼지 않았습니다. 기준은 네 가지입니다: 4·13·26·52주의 방향이 모두 같음, "
               f"통계 기준 통과, 최근 5년과 3년도 같은 방향, 절반이 넘는 해에서 같은 방향. 구간 {k['n']}개 중 {k['ok']}개가 네 기준을 모두 넘었습니다. 팩터를 고르지 않으면 팩터마다 차이가 가장 큰 구간 하나만 표시합니다. "
               f"{'시가총액 1,000억 원' if m == 'KR' else '시가총액 3억 달러'} 이상, {k['start'][:4]}년부터 {k['end'][:4]}년까지이며 주당 평균 5종목 미만인 구간은 뺐습니다.")


# ── 조건 고르기 ─────────────────────────────────────────────────────
def _clear():
    for k in [k for k in st.session_state if str(k).startswith(('fillv|', 'fillb|', 'fillr|'))]:
        st.session_state[k] = False if k.startswith('fillv|') else []


def _pick(U, Ls: dict) -> tuple:
    """조건 조합. 돌려주는 것 = ({시장: 조건 번호 묶음}, 묶는 방법, 순서, 종목 수, 매도, 조건 문장)."""
    metas = {m: L['meta'] for m, L in Ls.items()}
    have = {}
    for m, M in metas.items():
        for f, _, b in M['R']:
            if f in NM and b not in have.setdefault(f, []):
                have[f].append(b)
    states = list(dict.fromkeys(t for M in metas.values() for s in M['st'] for t in s))
    ck = lambda f: f'fillv|{f}'
    S = st.session_state
    fs = [f for g in GROUPS.values() for f in g if f in have and S.get(ck(f))]
    with st.expander('**조건 조합** — 팩터 · 시장 신호 · 매수·매도 규칙을 함께 고릅니다', expanded=False, key='fill_combo'):
        for g, ks in GROUPS.items():
            a, b = st.columns([1, 9], gap='small')
            a.markdown(f'**{g}**')
            with b.container(horizontal=True, gap='small', key=f'exh_flow_fill_{list(GROUPS).index(g)}'):
                for f in ks:
                    if f in have:
                        st.checkbox(NM[f][0], key=ck(f), width='content')
        bins = {}
        if fs:
            c = st.columns(2, gap='medium')
            for i, f in enumerate(fs):
                with c[i % 2]:
                    bins[f] = st.pills(NM[f][0], have[f], selection_mode='multi', key=f'fillb|{f}', format_func=lambda b, _f=f: _bin_txt(_f, b).replace('순위 ', '')) or []
        st.divider()
        a, b = st.columns([3, 2], gap='medium')
        sg = a.multiselect('시장 신호', states, key='fillr|sig', placeholder='고르지 않으면 전체')
        act = b.pills('신호가 켜졌을 때', list(ACT), selection_mode='multi', format_func=ACT.get, key='fillr|act') or []
        a, b = st.columns([3, 2], gap='medium')
        sell = a.pills('매도 규칙', list(SELL), selection_mode='multi', format_func=SELL.get, key='fillr|sell') or []
        with b:
            od = st.pills('담는 순서', list(ORDER), selection_mode='multi', format_func=ORDER.get, key='fillr|ord') or []
            cn = st.pills('종목 수', list(COUNT), selection_mode='multi', format_func=lambda x: f'{COUNT[x]}종목', key='fillr|cnt') or []
        nc = len(fs) + bool(sg or act)
        logic = 'AND'
        with st.container(horizontal=True, vertical_alignment='center'):
            if nc > 1:
                logic = {'모두 포함': 'AND', '하나라도 포함': 'OR'}[st.segmented_control('묶는 방법', ['모두 포함', '하나라도 포함'], default='모두 포함', key='fill_logic', label_visibility='collapsed', width='content') or '모두 포함']
            if nc or sell or od or cn:
                st.button('전체 해제', key='fill_clear', type='tertiary', on_click=_clear)
        st.caption('고른 것을 쓴 전략만 그래프와 목록에 남습니다. 구간을 고르지 않으면 그 팩터의 모든 구간입니다. %로 적힌 구간은 시장 안 순위(0~10% = 값이 낮은 쪽)이고, 배수와 배당 등은 실제 값입니다. '
                   '조건 2개 조합은 20종목으로, 매도는 고점 대비 -20%·-30%와 26주·52주 보유로 측정했습니다. 종목 수 5~50과 나머지 매도 규칙은 조건 1개와 3개 조합에서 볼 수 있습니다.')
    conds = {}
    for m, M in metas.items():
        o, idx = [], {(t[0], t[1], t[2]): i for i, t in enumerate(M['it'])}
        for f in fs:
            o.append(tuple(i for i, t in enumerate(M['it']) if t[0] == 'C' and M['R'][t[1]][0] == f and (not bins.get(f) or M['R'][t[1]][2] in bins[f])))
        if sg or act:
            q = [j + M['nS'] * h for j, s in enumerate(M['st']) for h in (0, 1) if not sg or s[h] in sg]
            o.append(tuple(i for j in q for a in (act or ACT) if (i := idx.get(('S', j, a))) is not None))
        conds[m] = tuple(o)
    txt = [f'**{NM[f][0]}**' + (' ' + '/'.join(_bin_txt(f, b).replace('순위 ', '') for b in bins[f]) if bins.get(f) else '') for f in fs]
    if sg or act:
        txt.append('**시장 신호**' + (' ' + '/'.join(sg) if sg else '') + (' → ' + '/'.join(ACT[a] for a in act) if act else ''))
    txt = [(' + ' if logic == 'AND' else ' 또는 ').join(txt)] if txt else []
    txt += [f'**{t}** ' + '/'.join(x) for t, x in (('매도 규칙', [SELL[x] for x in sell]), ('담는 순서', [ORDER[x] for x in od]), ('종목 수', [f'{COUNT[x]}' for x in cn])) if x]
    return conds, logic, tuple(od), tuple(cn), tuple(sell), ' · '.join(txt).replace('~', '\\~')


# ── 화면 ────────────────────────────────────────────────────────────
def _headline(U, Ls: dict, bands: dict, tsrc):
    X = {m: collect(m, bands[m], (), 'AND', (), (), (), 0, (), None) for m in Ls}
    n, w = sum(x['n'] for x in X.values()), sum(x['win'] for x in X.values())
    st.markdown(f'### 전략 {n:,}개를 측정해 지수보다 많이 벌고 덜 잃은 {w:,}개를 찾았습니다')
    st.markdown('매주 **빈자리만** 그 주에 조건을 만족하는 종목으로 채우고, 산 종목은 매도 규칙에 걸릴 때까지 보유하는 방식입니다. 상대강도(RS)는 조건·담는 순서·매도 어디에도 쓰지 않았습니다.')
    rows = []
    for m, L in Ls.items():
        b = L['ix'][0]
        rows.append((U._mn(m), BANDS[m][bands[m]], f"{L['start'][0][:7]} – {L['meta']['end'][:7]}", f'{b[0]:.1f}% / {b[1]:.1f}%', f"{X[m].get('med', float('nan')):.1f}%", f"{X[m]['n']:,}개", f"<b>{X[m]['win']:,}개</b> ({X[m]['win'] / max(1, X[m]['n']) * 100:.1f}%)"))
    head = ('시장', '시가총액', '측정 기간', '지수 수익률 / 낙폭', '전략 중앙값', '측정한 전략', '지수보다 우수한 전략')
    td = lambda v, i, tag: (f"<{tag} style='padding:9px 12px;text-align:{'left' if i < 3 else 'right'};white-space:nowrap;" + ("font-weight:600;color:#6B7280;font-size:12px;border-bottom:1px solid #CBD5E1" if tag == 'th' else "border-bottom:1px solid #EEF1F5") + f"'>{v}</{tag}>")
    st.html("<div style='overflow-x:auto;background:#fff;border-radius:12px;padding:4px 8px'><table style='width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums'>"
            f"<tr>{''.join(td(h, i, 'th') for i, h in enumerate(head))}</tr>" + ''.join(f"<tr>{''.join(td(v, i, 'td') for i, v in enumerate(r))}</tr>" for r in rows) + '</table></div>')
    st.caption('전략 하나 = 조건 1개에서 3개 × 담는 순서 × 종목 수 × 매도 규칙입니다. 조건 1개와 2개는 전부 측정한 값이고, 조건 3개는 한국 5,736,007개, 미국 35,296,537개를 측정한 뒤 여섯 기준의 상위를 모은 676개씩만 실었습니다(시가총액 전체를 볼 때). '
               '매도 30건, 평균 5종목, 8년을 채우지 못한 것은 세지 않았습니다. '.replace('~', '\\~') + f"비용은 한 번 사거나 팔 때 한국 {COST['KR']}, 미국 {COST['US']}입니다. 미국은 상장폐지 종목이 빠져 있어 실제보다 높게 나올 수 있습니다. "
               '늦게 시작하는 자료를 쓴 전략은 그때부터 계산해 같은 기간의 지수와 비교합니다. 과거 성적이며 앞으로의 수익을 보장하지 않습니다.')
    tsrc('빈자리마다 채우기 방식 측정', asof=next(iter(Ls.values()))['meta']['end'])


def _hover(L: dict, a: tuple) -> str:
    x = detail(L, a)
    return f"{name(L, a[2], a[3])}<br>{way(x['w'])}<br>CAGR {x['c']:.1f}% · MDD {x['d']:.1f}% · 최근 5년 {x['c5']:.1f}%<br>{x['start'][:4]}년부터 · 같은 기간 지수 {x['b'][0]:.1f}% / {x['b'][1]:.0f}%"


def _card(U, L: dict, m: str, a: tuple, at: str = 'dot'):
    x = detail(L, a)
    b = x['b']
    st.markdown(f"**{U._mn(m)} · {name(L, a[2], a[3])}**".replace('~', '\\~') + f"  \n{way(x['w'])} · {x['start']}부터")
    tb = pd.DataFrame([{'구분': '이 전략', 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근 5년 CAGR(%)': x['c5'], '최근 3년 CAGR(%)': x['c3'], '매도(건)': x['n']},
                       {'구분': '지수', 'CAGR(%)': round(b[0], 1), 'MDD(%)': round(b[1], 1), '최근 5년 CAGR(%)': round(b[2], 1), '최근 3년 CAGR(%)': round(b[3], 1), '매도(건)': None}])
    st.dataframe(tb, hide_index=True, key=f'fill_card_{at}_{m}', src='빈자리마다 채우기 방식 측정', asof=L['meta']['end'])


def _row(ev, keep: list):
    at = list(getattr(getattr(ev, 'selection', None), 'rows', None) or [])
    return keep[at[0]] if at and at[0] < len(keep) else None


def _best(U, Ls: dict, X: dict):
    """고른 범위에서 1위인 전략 — 아무것도 고르지 않으면 전체에서의 1위."""
    rows, keep = [], []
    for m, L in Ls.items():
        for t, k in (('수익÷낙폭', 'all'), ('수익률', 'ret'), ('낙폭', 'mdd')):
            if X[m][k]:
                a = X[m][k][0]
                x = detail(L, a)
                keep.append((m, a))
                rows.append({'시장': m, '1위 기준': t, 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근5년(%)': x['c5'], '최근3년(%)': x['c3'], '조건': name(L, a[2], a[3]), '사고파는 방법': way(x['w']), '매도(건)': x['n'],
                             '지수 CAGR(%)': round(x['b'][0], 1), '지수 MDD(%)': round(x['b'][1], 1)})
    if not rows:
        return
    st.markdown('#### 고른 범위의 1위 전략')
    ev = st.dataframe(pd.DataFrame(rows), hide_index=True, key='fill_best', on_select='rerun', selection_mode='single-row', src='빈자리마다 채우기 방식 측정', asof=next(iter(Ls.values()))['meta']['end'],
                 column_config={'조건': st.column_config.Column('조건', width=420), '사고파는 방법': st.column_config.Column('사고파는 방법', width=270)})
    if k := _row(ev, keep):
        _card(U, Ls[k[0]], k[0], k[1], 'best')
    st.caption('줄을 누르면 전체 조건과 성적이 펼쳐집니다. 수익÷낙폭 1위는 전체 기간, 최근 5년, 최근 3년 수익률과 낙폭이 모두 지수보다 나은 전략에서 뽑고, 낙폭 1위는 수익률이 지수보다 높은 전략에서 뽑습니다. 조건을 바꾸면 이 표도 함께 바뀝니다. 과거 성적이며 앞으로의 수익을 보장하지 않습니다.')


TOPS = {'🏅 최상위 전략': 'best', '수익률 높은 순': 'ret', '낙폭 얕은 순': 'mdd', '수익÷낙폭 높은 순': 'eff', '최근 5년 수익률 순': 'r5', '최근 3년 수익률 순': 'r3'}


def _table(U, Ls: dict, X: dict, tsrc):
    st.markdown('#### 상위 전략 30개')
    kind = st.segmented_control('줄 세우는 기준', list(TOPS), default='수익÷낙폭 높은 순', key='fill_top', label_visibility='collapsed') or '수익÷낙폭 높은 순'
    per = 30 // max(1, sum(bool(X[m][TOPS[kind]]) for m in Ls))
    rows, keep = [], []
    for m, L in Ls.items():
        v = X[m][TOPS[kind]]
        v = sorted(v, key=lambda a: -a[0]) if kind.startswith('🏅') else v
        for a in v[:per]:
            x = detail(L, a)
            keep.append((m, a))
            rows.append({'시장': m, 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '조건 수': x['k'], '조건': name(L, a[2], a[3]), '담는 순서': ORDER[x['w'][0]], '종목 수': COUNT[x['w'][1]], '매도 규칙': SELL[(x['w'][2], x['w'][3])],
                         '최근5년(%)': x['c5'], '최근3년(%)': x['c3'], '지수 CAGR(%)': round(x['b'][0], 1), '지수 MDD(%)': round(x['b'][1], 1), '매도(건)': x['n'], '측정 시작': x['start'][:4] + '년'})
    if not rows:
        return
    df = pd.DataFrame(rows)
    tsrc('빈자리마다 채우기 방식 측정 · 상위 30개 · 단위 %/건', asof=next(iter(Ls.values()))['meta']['end'])
    W = {'조건': 420, '매도 규칙': 130, '담는 순서': 100}
    ev = st.dataframe(df, hide_index=True, on_select='rerun', selection_mode='single-row', height=min(640, 60 + 30 * len(df)), key=f'fill_tab_{TOPS[kind]}',
                 column_config={c: st.column_config.NumberColumn(c, format='%.1f', width=78) if c.endswith('(%)') else st.column_config.Column(c, width=W.get(c, 70)) for c in df.columns})
    if k := _row(ev, keep):
        _card(U, Ls[k[0]], k[0], k[1], 'top')
    st.caption('낙폭 얕은 순은 지수보다 수익률이 높은 전략만, 수익÷낙폭은 지수보다 많이 벌고 덜 잃은 전략만 줄 세웁니다. 조건 1개와 2개의 성적은 첫 매수 주 하나로 잰 값입니다. 조건 3개는 첫 매수 주를 12가지로 바꾼 수익률의 중앙값과 가장 깊은 낙폭입니다.')


def render(U, tsrc, market: str | None = None):
    bar = st.container(horizontal=True, vertical_alignment='bottom', gap='medium')
    opt = ['전체', U.MK['KR'], U.MK['US']]
    dv = U.MK.get(market, '전체')
    msel = bar.segmented_control('시장', opt, default=dv, key='fill_mkt', width='content') or '전체'
    mkts = ['KR', 'US'] if msel == '전체' else [m for m in U.MK if U.MK[m] == msel]
    bands = {m: 'all' for m in mkts}
    for m in mkts:
        bands[m] = bar.selectbox(f'시가총액 구간 — {U._mn(m)}'.replace('🇰🇷 ', '').replace('🇺🇸 ', ''), list(BANDS[m]), format_func=BANDS[m].get, key=f'fill_band_{m}', width=230) or 'all'
    rec = bar.pills('최근에도 지수보다 높은 것만', ['c5', 'c3'], selection_mode='multi', format_func={'c5': '최근 5년', 'c3': '최근 3년'}.get, key='fill_rec') or []
    with bar.popover('성적으로 거르기'):
        lo_ = st.slider('연 수익률 (% 이상)', -20, 40, -20, key='fill_cmin')
        dd_ = st.slider('최대 낙폭 (% 보다 얕게)', -100, -5, -100, key='fill_dmax')
        ns_ = st.select_slider('매도 건수 (건 이상)', [30, 50, 100, 200, 300, 500, 1000], key='fill_nmin')
    lim = (lo_ if lo_ > -20 else None, dd_ if dd_ > -100 else None, ns_ if ns_ > 30 else 0)
    Ls = {}
    with st.spinner('성적을 불러오는 중입니다'):
        for m in mkts:
            L = load(m, bands[m])
            if L is None:
                load.clear()
                st.warning(f'{U._mn(m)} {BANDS[m][bands[m]]} 성적을 불러오지 못했습니다. 잠시 뒤 다시 열면 됩니다.')
            else:
                Ls[m] = L
    if not Ls:
        return
    mkts = list(Ls)
    _headline(U, Ls, bands, tsrc)
    conds, logic, od, cn, sell, txt = _pick(U, Ls)
    st.markdown('#### 수익과 낙폭')
    nf = st.segmented_control('전략에 쓴 조건 개수', ['전체', '1개', '2개', '3개'], default='전체', key='fill_nf', width='content') or '전체'
    nfi = 0 if nf == '전체' else int(nf[0])
    xr = (-12., 40.)
    with st.spinner('고른 전략을 모으는 중입니다'):
        X = {m: collect(m, bands[m], conds[m], logic, od, cn, sell, nfi, tuple(rec), xr, lim) for m in mkts}
    n = sum(x['n'] for x in X.values())
    txt = ' · '.join(x for x in (txt, f'**조건 {nf}**' if nfi else '', f"**{'·'.join({'c5': '최근 5년', 'c3': '최근 3년'}[r] for r in rec)}도 지수보다 높음**" if rec else '',
                                  f'**연 수익률 {lim[0]}% 이상**' if lim[0] is not None else '', f'**낙폭 {lim[1]}%보다 얕음**' if lim[1] is not None else '', f'**매도 {lim[2]}건 이상**' if lim[2] else '') if x)
    st.markdown((f'{txt} · ' if txt else '') + f'전략 {n:,}개 · 점 하나가 전략 하나이며, 색칠한 영역이 지수보다 많이 벌고 덜 잃은 자리입니다.')
    if not n:
        st.info('고른 것을 모두 만족하는 측정값이 없습니다. 조건 2개 조합은 20종목, 고점 대비 -20%·-30%와 26주·52주 보유로 측정했고, 조건 3개 조합은 상위만 실었습니다.')
        return
    _best(U, Ls, X)
    sel = bool(any(conds.values()) or od or cn or sell or nfi or rec or any(lim))
    pts = [a for x in X.values() for a in x['pts'] + x['best']]
    bms = {m: Ls[m]['ix'][0] for m in mkts}
    hi = min(xr[1], max([a[0] for a in pts] + [b[0] for b in bms.values()]) + 2)
    lo = max(xr[0], min(-2., min(x.get('q', 0) for x in X.values())) - 1)
    ylo = max(-103., np.floor(min([a[1] for a in pts if a[0] >= lo] + [b[1] for b in bms.values()]) / 10) * 10 - 3)
    evs = []
    for box, m in zip(st.columns(len(mkts), gap='small'), mkts):
        L, x, b = Ls[m], X[m], bms[m]
        fig = go.Figure()
        fig.add_shape(type='rect', x0=b[0], x1=hi, y0=b[1], y1=2, fillcolor=U.COL[m], opacity=.07, line_width=0, layer='below')
        for v, nm, mk in ((False, f"그 외 {x['n'] - x['win']:,}개", dict(size=4, color=U._SHADE[m][1][1] if sel else '#A3ABB8', opacity=.7 if sel else .45)), (True, f"지수보다 우수 {x['win']:,}개", dict(size=6, color=U.COL[m], opacity=.75))):
            q = [a for a in x['pts'] if a[5] == v]
            if q:
                fig.add_trace(go.Scattergl(x=[a[0] for a in q], y=[a[1] for a in q], mode='markers', name=nm, marker=mk, customdata=['|'.join(map(str, a)) for a in q], text=[_hover(L, a) for a in q], hovertemplate='%{text}<extra></extra>'))
        if x['best']:
            f = sorted(x['best'])
            fig.add_trace(go.Scattergl(x=[a[0] for a in f], y=[a[1] for a in f], mode='markers', name=f'최상위 {len(f):,}개', marker=dict(size=8, color='#F59E0B', line=dict(width=1, color='#FFFFFF')), customdata=['|'.join(map(str, a)) for a in f],
                                       text=[_hover(L, a) for a in f], hovertemplate='%{text}<extra></extra>'))
        fig.add_trace(go.Scattergl(x=[b[0]], y=[b[1]], mode='markers', showlegend=False, hovertemplate=f'{U._mn(m)} 지수<br>CAGR %{{x:.1f}}% · MDD %{{y:.1f}}%<extra></extra>', marker=dict(size=13, color='#111827', symbol='diamond', line=dict(width=2, color='#FFFFFF'))))
        fig.add_annotation(x=b[0], y=b[1], text=f'지수 {b[0]:.1f} / {b[1]:.0f}%', showarrow=False, xanchor='left', xshift=10, yshift=-14, bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827'))
        fig.update_layout(height=430, margin=dict(l=8, r=8, t=8, b=8), legend=dict(orientation='h', yanchor='top', y=-0.16, x=0, itemsizing='constant'),
                          xaxis=dict(title='연 수익률 (%)', range=[lo, hi], zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1), yaxis=dict(title='최대 낙폭 (%)', range=[ylo, 3]))
        with box:
            st.markdown(f"**{U._mn(m)}** — " + (f"지수보다 우수한 전략 **{x['win']:,}개** ({x['win'] / x['n'] * 100:.1f}%)" if x['n'] else '해당하는 전략이 없습니다'))
            evs.append(st.plotly_chart(U._axfit(fig), use_container_width=True, on_select='rerun', selection_mode='points', key=f'fill_scatter_{m}'))
    out = sum(1 for x in X.values() for a in x['best'] if a[0] > hi)
    st.caption('오른쪽 위일수록 많이 벌고 덜 잃은 전략 · 주황 = 최상위(더 많이 벌면서 덜 잃은 전략이 없음) · 점을 누르면 자세한 성적 · 겹치는 점은 하나만 그리고 개수는 모두 센 값입니다. 자료가 늦게 시작한 전략은 같은 기간의 지수와 비교하므로 색칠한 영역과 조금 다를 수 있습니다.'
               + (f' 그림 오른쪽 밖 최상위 {out}개는 목록에 있습니다.' if out else ''))
    for e, m in zip(evs, mkts):
        p = (getattr(getattr(e, 'selection', None), 'points', None) or [])
        cd = next((q.get('customdata') for q in p if q.get('customdata')), None)
        cd = cd[0] if isinstance(cd, (list, tuple)) else cd
        if isinstance(cd, str) and cd.count('|') == 5:
            c, d, k, r, j, w = cd.split('|')
            _card(U, Ls[m], m, (float(c), float(d), int(k), int(r), int(j), w == 'True'))
    _table(U, Ls, X, tsrc)
