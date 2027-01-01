# -*- coding: utf-8 -*-
"""연구실 백테스트 결과 — '빈자리마다 채우기' 방식(2027-01-01 차니 "지금 연구실 UI에서 크게 안 바꿔도 될 듯").

매주 빈자리만 조건에 맞는 종목으로 채우고, 종목마다 따로 판다(RS 는 조건·순서·매도 어디에도 쓰지 않는다).
성적은 미리 잰 값을 읽기만 한다. 만드는 곳 = claude/lab-rules-run 의 research/lab_rules/tri/site.py(1·2개), fin3.py(3개 상위).
  · 1·2개 조합: quant-panel 릴리스의 lab_fill_<시장>_<구간>_<판>.zip (낱개 성적 전부, 매주 토요일 lab-weekly 가 새로 잰다) — 처음 열 때 한 번 받는다
  · 3개 조합: data/research/fill_top3_<시장>.npz (기준마다 상위를 모은 한국 672개·미국 669개 × 담는 방법 90가지)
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
INFO = os.path.join(ROOT, 'data', 'research', 'lab_fill_info.json')        # 지금 걸린 판(시장별 이름·마지막 주). lab-weekly 가 매주 새 판을 올린 뒤 고친다
STORE = os.path.join(ROOT, 'results', 'lab_fill')
URL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_fill_{}_{}_{}.zip'
DEAL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_deal_{}_{}_{}.zip'      # 매매 내역을 다시 계산할 입력(0 = 시총 하한 이상, 1 = 시장 전체). 성적과 같은 판 이름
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
ACT = {1: '신규 매수 중단', 2: '투자 비중 50%', 3: '전량 현금화'}
ORDER = {0: '시총 큰 순', 1: '시총 작은 순'}
COUNT = {1: 5, 2: 10, 3: 20, 4: 30, 5: 50}
SELL = {(7, 1): '고점 대비 -10%', (7, 2): '고점 대비 -15%', (7, 3): '고점 대비 -20%', (7, 4): '고점 대비 -25%', (7, 5): '고점 대비 -30%', (9, 1): '4주 보유', (9, 3): '13주 보유', (9, 4): '26주 보유', (9, 5): '52주 보유'}
COST = {'KR': '0.5%', 'US': '0.3%'}


# ── 자료 ────────────────────────────────────────────────────────────
def ver(m: str) -> str:
    return json.load(open(INFO, encoding='utf-8'))[m]['ver']


def _sweep(m: str, band: str, keep: str):
    """지난 판을 지운다(판마다 압축을 푼 크기가 약 100MB). 막 바뀐 순간 다른 접속이 읽고 있을 수 있어 1시간 지난 것만."""
    import shutil
    import time
    for x in os.listdir(STORE):
        p = os.path.join(STORE, x)
        if x.startswith(f'{m}_{band}_') and p != keep and time.time() - os.path.getmtime(p) > 3600:
            shutil.rmtree(p, ignore_errors=True)


def fetch(m: str, band: str, url: str | None = None) -> str | None:
    """한 시장·구간의 성적을 받아 둔다(서버를 새로 띄운 뒤 한 번). 다 받은 뒤에만 제자리에 놓는다. url = 성적 말고 다른 묶음(매매 내역 입력)."""
    v = ver(m)
    d = os.path.join(STORE, f'{m}_{band}_{v}')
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
            with urllib.request.urlopen((url or URL).format(m, band.replace('deal', ''), v), timeout=90) as r, open(z, 'wb') as f:
                shutil.copyfileobj(r, f, 1 << 20)
            with zipfile.ZipFile(z) as q:
                for n in q.namelist():
                    if os.path.basename(n) == n:
                        q.extract(n, t)
            os.remove(z)
            os.rename(t, d)
            _sweep(m, band, d)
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
        t = meta['st'][a % n][int(a >= n)]
        return f"{t[:-2] + ' 상회' if t.endswith(' 위') else t[:-3] + ' 하회' if t.endswith(' 아래') else t} 시 {ACT[b]}"
    if k == 'R' and a < 10:                                  # 매도 방식(6~9)은 담는 방법에서 정한다
        return ''
    if k == 'R':
        return {10: lambda: f'매도 종목 {(0, 2, 4, 8, 13)[b]}주간 재매수 제한', 11: lambda: '상승 시 추가 매수(+{}·{}%)'.format(*((5, 10), (10, 20), (20, 40))[b - 1]),
                12: lambda: f'종목당 비중 상한 {(100, 5, 10, 15, 20, 30)[b]}%'}[a]()
    return f'{_months(a)} 현금 보유'


def _top(m: str) -> float:
    """세 개 조합 파일이 바뀐 때. 기억해 둔 값의 열쇠에 넣어, 새 결과를 올리면 1시간을 기다리지 않고 바로 다시 읽는다(2027-01-01)."""
    return os.path.getmtime(TOP3.format(m)) if os.path.exists(TOP3.format(m)) else 0.


def load(m: str, band: str) -> dict | None:
    return _load(m, band, _top(m), ver(m))


@st.cache_resource(ttl=3600, show_spinner=False, max_entries=6)
def _load(m: str, band: str, top: float, ver_: str) -> dict | None:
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
def collect(m: str, band: str, conds: tuple, logic: str, orders: tuple, counts: tuple, sells: tuple, nf: int, rec: tuple, xr: tuple | None, lim: tuple = (None, None, 0), ver_: str = '', top: float = 0.) -> dict:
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


def _wrap(t: str, n: int = 7) -> str:
    """막대 아래 이름을 좁은 칸에 맞춰 줄바꿈한다. 낱말 사이에서 나누고, 한 낱말이 길면 그 안에서 나눈다."""
    o = ['']
    for w in t.replace('(', ' (').split():
        while len(w) > n + 1:
            o.append(w[:n])
            w = w[n:]
        if o[-1] and len(o[-1]) + len(w) < n:
            o[-1] += ' ' + w
        else:
            o.append(w)
    return '<br>'.join(x for x in o if x)


def _rel_bars(U, X: list, m: str, h: int, key: str, by_bin: bool = False, flat: bool = False):
    """세로 막대(2027-01-01 차니 "오른쪽 공백 넘 많은데, 차라리 가로형으로"). flat=True 는 폰용 가로 막대(막대 아래 이름이 들어갈 폭이 없다)."""
    k = HOLD[h]
    X = X[::-1] if flat else X
    on = lambda x: x['b'] in (st.session_state.get(f"fillb|{x['f']}") or [])
    v = [x['x'][k] for x in X]
    bt = [_bin_txt(x['f'], x['b']).replace('순위 ', '') for x in X]
    nm = [NM[x['f']][0].split('(최근')[0] for x in X]
    lab = bt if by_bin else [f'{a} <b>{b}</b>' if flat else f'{_wrap(a)}<br><b>{b}</b>' for a, b in zip(nm, bt)]
    lo, hi = min(v + [0]), max(v + [0])
    pad = (hi - lo) * (.3 if flat else .12)
    rng = [lo - (pad if lo < 0 else 0), hi + (pad if hi > 0 else 0)]
    num = dict(visible=False, range=rng)
    fig = go.Figure(go.Bar(
        x=v if flat else lab, y=lab if flat else v, orientation='h' if flat else 'v', customdata=[f"{m}|{x['f']}|{x['b']}" for x in X],
        marker=dict(color=[U.COL[m] if a > 0 else U.NEG[m] for a in v], opacity=[1 if on(x) or not by_bin and not any(on(y) for y in X) or by_bin and x['ok'] else .5 for x in X],
                    line=dict(width=[2 if on(x) else 0 for x in X], color='#111827')),
        hovertext=[f"{NM[x['f']][0]} {_bin_txt(x['f'], x['b'])}<br>" + ' · '.join(f'{q}주 {x["x"][w]:+.1f}%p' for q, w in HOLD.items() if x['x'][w] is not None) + f"<br>같은 방향이던 해 {x['y'][0]}/{x['y'][1]} · 주당 평균 {x['n'] or 0:,.0f}종목<br>네 기준 {'모두 통과' if x['ok'] else '미통과'}" for x in X], hoverinfo='text'))
    cat = dict(automargin=True, tickfont=dict(size=12), type='category', fixedrange=True)
    fig.update_layout(height=max(150, 26 * len(X) + 12) if flat else 190, margin=dict(l=8, r=8, t=4, b=4), bargap=.28, showlegend=False, clickmode='event+select',
                      xaxis=num if flat else dict(cat, tickangle=0, side='bottom'), yaxis=cat if flat else num)
    for i, a in enumerate(v):                                # 숫자는 막대의 text 로 달면 누르기가 안 먹는다(streamlit 1.67 실측) — 주석으로 그린다
        t = dict(text=f'<b>{a:+.1f}</b>', showarrow=False, font=dict(size=13, color='#374151'))
        if flat:
            fig.add_annotation(x=a, y=i, xanchor='left' if a >= 0 else 'right', xshift=5 if a >= 0 else -5, **t)
        else:
            fig.add_annotation(x=i, y=a, yanchor='bottom' if a >= 0 else 'top', yshift=2 if a >= 0 else -2, **t)
    key = f"{key}_{'f' if flat else 'v'}_{st.session_state.get('rel_n', 0)}"
    with st.container(key=f"rel{'phone' if flat else 'wide'}_{key}"):
        st.plotly_chart(fig, use_container_width=True, key=key, on_select=lambda: _use(key), selection_mode='points', config={'displayModeBar': False})


def _rel_both(*a, **k):
    for flat in (False, True):                               # 넓은 화면 = 세로 막대, 폰 = 가로 막대. 안 맞는 쪽은 CSS 로 감춘다
        _rel_bars(*a, flat=flat, **k)


def _set_f():
    """맨 위에서 팩터를 바꾸면 아래 전략도 그 팩터를 쓴 것만 남긴다(앞서 고른 것은 뺀다)."""
    S = st.session_state
    a, b = S.get('rel_f0') or '', S.get('rel_f') or ''
    if a:
        S[f'fillv|{a}'], S[f'fillb|{a}'] = False, []
    if b:
        S[f'fillv|{b}'] = True
    S['rel_f0'] = b


def bar(U, market: str | None = None) -> dict:
    """화면 전체의 필터 한 줄(2027-01-01 차니 "필터 이거 둘 다 합치자. 지금은 독립적으로 되는 거 같은데"). 시장·팩터·분류는 위 그림과 아래 전략에 함께 걸린다."""
    st.html('<style>@media(max-width:640px){.st-key-lab_bar>div:has([data-testid=stSelectbox]),.st-key-lab_bar>div:has([data-testid=stPopover])'
            '{width:calc(50% - .5rem)!important;min-width:0!important;flex:0 0 calc(50% - .5rem)!important}[class*="st-key-relwide"]{display:none!important}}@media(min-width:641px){[class*="st-key-relphone"]{display:none!important}}</style>')        # 폰에서는 선택 칸을 한 줄에 둘씩
    S, hide = st.session_state, dict(label_visibility='collapsed')
    h = st.container(horizontal=True, vertical_alignment='center', gap='small', key='lab_bar')
    B = dict(nf=0, rec=[], lim=(None, None, 0), bands={})
    B['way'] = h.segmented_control('편입 방식', ['수시 편입', '정기 교체'], default='수시 편입', key='exh_way', width='content', **hide) or '수시 편입'
    fill = B['way'] == '수시 편입'
    msel = h.segmented_control('시장', ['전체', U.MK['KR'], U.MK['US']], default=U.MK.get(market, '전체'), key='fill_mkt', width='content', **hide) or '전체'
    B['msel'], B['mkts'] = msel, ['KR', 'US'] if msel == '전체' else [m for m in U.MK if U.MK[m] == msel]
    if fill:
        B['bands'] = {m: h.selectbox('시가총액 구간', list(BANDS[m]), format_func=BANDS[m].get, key=f'fill_band_{m}', width=172, **hide) or 'all' for m in B['mkts']}
        if S.get('rel_f') and not S.get(f"fillv|{S['rel_f']}"):       # 아래 조건 설정에서 그 팩터를 껐으면 여기도 푼다
            S['rel_f'] = S['rel_f0'] = ''
    have = {x['f'] for m in B['mkts'] for x in _rel(os.path.getmtime(REL))[m]['rows']} if os.path.exists(REL) else set()
    fs = [f for g in GROUPS.values() for f in g if f in have]
    if S.get('rel_f') and S['rel_f'] not in fs:                       # 시장을 바꿨더니 그 시장에는 없는 팩터
        S[f"fillv|{S['rel_f']}"] = False
        S['rel_f'] = S['rel_f0'] = ''
    B['f'] = h.selectbox('팩터', ['', *fs], format_func=lambda x: NM[x][0] if x else '팩터 전체', key='rel_f', width=168, on_change=_set_f, **hide)
    B['g'] = None if B['f'] else h.selectbox('분류', ['', *GROUPS], format_func=lambda x: x or '분류 전체', key='rel_g', width=122, **hide) or None
    if fill:
        B['nf'] = h.selectbox('조건 개수', [0, 1, 2, 3], format_func=lambda x: f'조건 {x}개' if x else '조건 개수 전체', key='fill_nf', width=142, **hide) or 0
    with h.popover('상세 필터'):
        B['h'] = st.segmented_control('팩터별 초과수익 — 보유 기간', list(HOLD), default=13, format_func=lambda x: f'{x}주', key='rel_h', width='content') or 13
        B['sc'] = None if B['f'] else st.segmented_control('팩터별 초과수익 — 표시 구간', ['기준 통과 구간', '모든 구간'], default='모든 구간' if msel == U.MK['US'] else '기준 통과 구간', key=f'rel_ok_{msel}', width='content') or '모든 구간'
        if fill:
            B['rec'] = st.pills('전략 성과 — 지수 상회 기간', ['c5', 'c3'], selection_mode='multi', format_func={'c5': '최근 5년', 'c3': '최근 3년'}.get, key='fill_rec') or []
            a = st.slider('전략 성과 — 최소 연 수익률 (%)', -20, 40, -20, key='fill_cmin')
            b = st.slider('전략 성과 — 낙폭 한도 (%)', -100, -5, -100, key='fill_dmax')
            n = st.select_slider('전략 성과 — 최소 매도 건수', [30, 50, 100, 200, 300, 500, 1000], key='fill_nmin')
            B['lim'] = (a if a > -20 else None, b if b > -100 else None, n if n > 30 else 0)
    return B


def relation(U, tsrc, B: dict):
    """팩터 구간별 이후 수익률(2027-01-01 차니 "제일 상단에 정리", "이것저것 눌러볼 수 있음 좋겠어"). 매수·매도 규칙을 섞지 않고 조건만 본 값이다."""
    if not os.path.exists(REL):
        return
    d = _rel(os.path.getmtime(REL))
    st.markdown('### 팩터별 초과수익')
    h, f, g = B['h'], B['f'], B['g']
    n = 10 // len(B['mkts'])                                 # 그림은 늘 한 줄(2027-01-01 차니 "저렇게까지 많은 공간이 할애되는게 맞나") — 두 시장이면 좌우로 나눠 5개씩, 한 시장이면 10개씩
    for box, m in zip(st.columns(len(B['mkts']), gap='small'), B['mkts']):
        R = d[m]['rows']
        ok = B['sc'] == '기준 통과 구간' and not (m == 'US' and len(B['mkts']) > 1)      # 미국은 통과 구간이 1개뿐이라 두 시장을 함께 볼 때는 모든 구간을 보인다
        with box:
            if f:
                X = [x for x in R if x['f'] == f and x['x'][HOLD[h]] is not None and (x['n'] or 0) >= 5]
                if X:
                    st.markdown(f"**{U._mn(m)} {NM[f][0]}** — 구간별 {h}주 초과수익(%p) · 연한 막대는 기준 미통과")
                    _rel_both(U, X, m, h, f'rel_one_{m}_{h}_{f}', by_bin=True)
                else:
                    st.caption(f'{U._mn(m)}: 측정된 구간 없음')
                continue
            P, Q = rel_pick(R, h, ok, g, n, 1), rel_pick(R, h, ok, g, n, -1)
            if not P and not Q:
                st.info(f"{U._mn(m)}: 기준을 통과한 구간이 없습니다. 상세 필터의 「모든 구간」에서 전체 결과를 확인할 수 있습니다.")
                continue
            st.markdown(f"**{U._mn(m)}** — {h}주 초과수익 상위 {len(P)}개 · 하위 {len(Q)}개 구간 (%p) · {'기준 통과 구간' if ok else '모든 구간'}")
            _rel_both(U, P + Q[::-1], m, h, f'rel_{m}_{h}_{g}_{ok}_{n}')
    if last := st.session_state.get('rel_last'):
        _, a, b, added = last
        st.markdown(f"**{NM[a][0]} {_bin_txt(a, b)}** 조건 {'적용' if added else '해제'}".replace('~', '\\~'))
    K = {m: d[m] for m in B['mkts']}
    st.caption(f"막대를 선택하면 해당 조건이 아래 전략 성과에 적용되고, 다시 선택하면 해제됩니다. 초과수익은 조건 충족 종목의 평균 수익률에서 같은 기간 대상 종목 전체의 평균 수익률을 뺀 값입니다(지수 대비가 아님). 매주 말 조건을 판정해 다음 주 시가에 사고 {h}주 뒤 시가에 판 결과를 모든 주에 걸쳐 평균했으며, 종목당 비중은 같고 비용은 차감하지 않았습니다. 통과 기준: 4·13·26·52주 방향 일치, 통계적 유의성, 최근 5년·3년 방향 일치, 과반 연도 방향 일치. "
               + ' · '.join(f"{U._mn(m)} {k['n']}개 구간 중 {k['ok']}개 통과" for m, k in K.items()) + '. 팩터 전체 보기는 팩터별로 차이가 가장 큰 구간만 표시합니다. 대상: ' + ' · '.join(f"{U._mn(m)} 시가총액 {'1,000억 원' if m == 'KR' else '3억 달러'} 이상, {k['start'][:4]}–{k['end'][:4]}년" for m, k in K.items()) + '. 주당 평균 5종목 이상.')


# ── 조건 고르기 ─────────────────────────────────────────────────────
def _clear():
    st.session_state['rel_f'] = st.session_state['rel_f0'] = ''
    for k in [k for k in st.session_state if str(k).startswith(('fillv|', 'fillb|', 'fillr|'))]:
        st.session_state[k] = False if k.startswith('fillv|') else []


def _pick(U, Ls: dict, grp: str | None = None) -> tuple:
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
    with st.expander('**조건 설정** — 팩터 · 시장 신호 · 매매 규칙', expanded=False, key='fill_combo'):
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
        sg = a.multiselect('시장 신호', states, key='fillr|sig', placeholder='전체')
        act = b.pills('신호 발생 시 대응', list(ACT), selection_mode='multi', format_func=ACT.get, key='fillr|act') or []
        a, b = st.columns([3, 2], gap='medium')
        sell = a.pills('매도 규칙', list(SELL), selection_mode='multi', format_func=SELL.get, key='fillr|sell') or []
        with b:
            od = st.pills('편입 순서', list(ORDER), selection_mode='multi', format_func=ORDER.get, key='fillr|ord') or []
            cn = st.pills('종목 수', list(COUNT), selection_mode='multi', format_func=lambda x: f'{COUNT[x]}종목', key='fillr|cnt') or []
        nc = len(fs) + bool(sg or act)
        logic = 'AND'
        with st.container(horizontal=True, vertical_alignment='center'):
            if nc > 1:
                logic = {'모두 충족': 'AND', '하나 이상 충족': 'OR'}[st.segmented_control('묶는 방법', ['모두 충족', '하나 이상 충족'], default='모두 충족', key='fill_logic', label_visibility='collapsed', width='content') or '모두 충족']
            if nc or sell or od or cn:
                st.button('전체 해제', key='fill_clear', type='tertiary', on_click=_clear)
        st.caption('선택한 조건을 포함한 전략만 표시합니다. 백분율 구간은 시장 내 순위(0~10% = 하위), 배수와 배당수익률은 실제 값입니다. 측정 범위: 조건 2개는 20종목, 고점 대비 -20%·-30%, 26주·52주 보유. 조건 1개와 3개는 5~50종목, 매도 규칙 9종.')
    conds = {}
    for m, M in metas.items():
        o, idx = [], {(t[0], t[1], t[2]): i for i, t in enumerate(M['it'])}
        for f in fs:
            o.append(tuple(i for i, t in enumerate(M['it']) if t[0] == 'C' and M['R'][t[1]][0] == f and (not bins.get(f) or M['R'][t[1]][2] in bins[f])))
        if sg or act:
            q = [j + M['nS'] * h for j, s in enumerate(M['st']) for h in (0, 1) if not sg or s[h] in sg]
            o.append(tuple(i for j in q for a in (act or ACT) if (i := idx.get(('S', j, a))) is not None))
        if grp and logic == 'AND':                            # 맨 위에서 고른 분류 — 그 분류의 팩터를 하나 이상 쓴 전략
            o.append(tuple(i for i, t in enumerate(M['it']) if t[0] == 'C' and M['R'][t[1]][0] in GROUPS[grp]))
        conds[m] = tuple(o)
    txt = [f'**{NM[f][0]}**' + (' ' + '/'.join(_bin_txt(f, b).replace('순위 ', '') for b in bins[f]) if bins.get(f) else '') for f in fs]
    if grp and logic == 'AND':
        txt.append(f'**{grp}** 팩터 사용')
    if sg or act:
        txt.append('**시장 신호**' + (' ' + '/'.join(sg) if sg else '') + (' → ' + '/'.join(ACT[a] for a in act) if act else ''))
    txt = [(' + ' if logic == 'AND' else ' 또는 ').join(txt)] if txt else []
    txt += [f'**{t}** ' + '/'.join(x) for t, x in (('매도 규칙', [SELL[x] for x in sell]), ('편입 순서', [ORDER[x] for x in od]), ('종목 수', [f'{COUNT[x]}' for x in cn])) if x]
    return conds, logic, tuple(od), tuple(cn), tuple(sell), ' · '.join(txt).replace('~', '\\~')


# ── 화면 ────────────────────────────────────────────────────────────
def _hover(L: dict, a: tuple) -> str:
    x = detail(L, a)
    return f"{name(L, a[2], a[3])}<br>{way(x['w'])}<br>CAGR {x['c']:.1f}% · MDD {x['d']:.1f}% · 최근 5년 {x['c5']:.1f}%<br>{x['start'][:4]}년 이후 · 동기간 지수 {x['b'][0]:.1f}% / {x['b'][1]:.0f}%"


@st.cache_data(ttl=3600, show_spinner=False, max_entries=12)
def _deal(m: str, band: str, ver_: str, items: tuple, orr: bool, w: tuple, s0: int):
    """전략 하나를 다시 돌린 (매매 내역, 자산, 성적). 자료를 받지 못하면 예외 — 실패는 기억하지 않는다."""
    import fill_deals as FD
    d = fetch(m, 'deal1' if band else 'deal0', DEAL)
    if not d:
        raise OSError('매매 자료를 받지 못했습니다. 잠시 후 다시 시도해 주세요.')
    return FD.deals(FD.Data(d), [tuple(x) for x in items], orr, w, s0, band)


def _deals(L: dict, m: str, a: tuple, at: str):
    import table_ui
    import ui_quant as UQ
    S = next(s for s in L['src'] if s['k'] == a[2])
    it = tuple(tuple(L['meta']['it'][int(i)]) for i in S['P'][a[3]] if i >= 0)
    try:
        with st.spinner('매매 내역을 계산하는 중입니다'):
            T, eq, _ = _deal(m, L['meta'].get('band') or '', ver(m), it, bool(S['orr'][a[3]]), tuple(int(x) for x in S['W'][a[4]]), int(S['s'][a[3]]))
    except Exception as e:
        return st.warning(str(e) if isinstance(e, (OSError, ValueError)) and str(e) else f'매매 내역을 계산하지 못했습니다 — {type(e).__name__}')
    st.markdown('**백테스트 매매 내역**' + (' · 첫 번째 시작 시점 기준' if a[2] == 3 else ''))
    if not len(T):
        return st.caption('매매가 없습니다.')
    UQ._trades(T, eq, m, lambda _, asof=None: table_ui.src('수시 편입 방식 백테스트 · 수익률은 거래 비용 차감 전', asof), key=f'fill_deal_{at}_{m}')


def _card(U, L: dict, m: str, a: tuple, at: str = 'dot'):
    x = detail(L, a)
    b = x['b']
    st.markdown(f"**{U._mn(m)} · {name(L, a[2], a[3])}**".replace('~', '\\~') + f"  \n{way(x['w'])} · {x['start']} 이후")
    tb = pd.DataFrame([{'구분': '전략', 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근 5년 CAGR(%)': x['c5'], '최근 3년 CAGR(%)': x['c3'], '매도(건)': x['n']},
                       {'구분': '지수', 'CAGR(%)': round(b[0], 1), 'MDD(%)': round(b[1], 1), '최근 5년 CAGR(%)': round(b[2], 1), '최근 3년 CAGR(%)': round(b[3], 1), '매도(건)': None}])
    st.dataframe(tb, hide_index=True, key=f'fill_card_{at}_{m}', src='수시 편입 방식 백테스트', asof=L['meta']['end'])
    _deals(L, m, a, at)


def _asof(Ls: dict) -> str:
    """자료의 마지막 주. 두 시장이 다르면 나눠 적는다(2027-01-01 — 미국이 한 주 늦은데 한국 날짜만 적혔다)."""
    e = {m: L['meta']['end'] for m, L in Ls.items()}
    return next(iter(e.values())) if len(set(e.values())) == 1 else ' · '.join(f"{'한국' if m == 'KR' else '미국'} {v}" for m, v in e.items())


def _row(ev, keep: list):
    at = list(getattr(getattr(ev, 'selection', None), 'rows', None) or [])
    return keep[at[0]] if at and at[0] < len(keep) else None


#   묶음 이름에는 모든 전략에 똑같은 규칙을, 열에는 전략마다 다른 것을 적는다
HEAD = {'전략': ('시장', '부문', '조건 수', '조건'), '성과(연 %)': ('CAGR(%)', 'MDD(%)', '최근5년(%)', '최근3년(%)'),
        '편입 — 주봉 종가로 판정, 다음 주 시가에 빈자리만 매수': ('편입 순서', '종목 수', '비중(%)', '비중 조정'), '매도 — 종목별로 판정, 전량 매도': ('매도 규칙', '판정 기준', '매도 시점', '매도(건)'),
        '같은 기간 지수': ('지수 CAGR(%)', '지수 MDD(%)', '시작')}


def _line(L: dict, m: str, a: tuple, **first) -> dict:
    """표의 한 줄 — 표만 보고 언제 무엇을 사고 언제 파는지 알 수 있게(2027-01-01 차니). 규칙은 research/lab_rules/simh.py 의 계산 순서 그대로다."""
    x = detail(L, a)
    o, c, kind, v = x['w']
    S = next(s for s in L['src'] if s['k'] == a[2])
    R = {q[1]: q[2] for q in (L['meta']['it'][int(i)] for i in S['P'][a[3]] if i >= 0) if q[0] == 'R'}      # 조건 가운데 비중 상한(12)·상승 시 추가 매수(11)
    cap = min(100 / COUNT[c], (100, 5, 10, 15, 20, 30)[R.get(12, 0)])
    stop = kind == 7
    wk = {1: 4, 3: 13, 4: 26, 5: 52}.get(v)
    return {'시장': m, **first, '조건 수': x['k'], '조건': name(L, a[2], a[3]), 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근5년(%)': x['c5'], '최근3년(%)': x['c3'],
            '편입 순서': ORDER[o], '종목 수': COUNT[c], '비중(%)': cap,
            '비중 조정': '상승 시 추가 매수' if R.get(11) else '없음',
            '매도 규칙': SELL[(kind, v)], '판정 기준': '최고 주봉 종가' if stop else f'매수 후 {wk}주', '매도 시점': '주중 도달 즉시' if stop else '다음 주 시가', '매도(건)': x['n'], '지수 CAGR(%)': round(x['b'][0], 1), '지수 MDD(%)': round(x['b'][1], 1), '시작': x['start'][:4] + '년'}


COLS = {'조건': st.column_config.Column('조건', width=210), **{c: st.column_config.NumberColumn(c.replace('지수 ', ''), format='%.1f') for c in ('CAGR(%)', 'MDD(%)', '최근5년(%)', '최근3년(%)', '지수 CAGR(%)', '지수 MDD(%)')},
        '비중(%)': st.column_config.NumberColumn('비중(%)', format='%.1f', help='종목당 매수 비중(자산 대비)')}


TOPS = {'부문별 1위': None, '수익÷낙폭': 'eff', '수익률': 'ret', '낙폭': 'mdd', '최근 5년': 'r5', '최근 3년': 'r3', '최상위': 'best'}


def _table(U, Ls: dict, X: dict, tsrc):
    h = st.container(horizontal=True, vertical_alignment='center', gap='small')
    h.markdown('#### 상위 전략', width='content')
    kind = h.segmented_control('정렬 기준', list(TOPS), default='수익÷낙폭', key='fill_top', label_visibility='collapsed', width='content') or '수익÷낙폭'
    one = kind == '부문별 1위'                                # 따로 있던 표를 이 표의 단추로 합쳤다(2027-01-01 차니)
    per = 30 // max(1, sum(bool(X[m]['ret' if one else TOPS[kind]]) for m in Ls))
    rows, keep = [], []
    for m, L in Ls.items():
        if one:
            q = [(a, dict(부문=t)) for t, k in (('종합', 'all'), ('수익률', 'ret'), ('낙폭', 'mdd')) for a in X[m][k][:1]]
        else:
            v = X[m][TOPS[kind]]
            q = [(a, {}) for a in (sorted(v, key=lambda a: -a[0]) if kind == '최상위' else v)[:per]]
        for a, t in q:
            keep.append((m, a))
            rows.append(_line(L, m, a, **t))
    if not rows:
        return
    df = pd.DataFrame(rows)
    tsrc(f"수시 편입 방식 백테스트 · {'부문별 1위' if one else '상위 30개'} · 단위 %/건", asof=_asof(Ls))
    ev = st.dataframe(df, hide_index=True, on_select='rerun', selection_mode='single-row', height=min(640, 90 + 30 * len(df)), key=f'fill_tab_{TOPS[kind] or "one"}', column_config=COLS, groups=HEAD)
    if k := _row(ev, keep):
        _card(U, Ls[k[0]], k[0], k[1], 'top')
    st.caption('행을 선택하면 전체 조건과 성과, 매매 내역이 표시됩니다. 조건에서 벗어나도 매도하지 않으며, 비중은 매수할 때 한 번 정하고 맞추지 않습니다. 고점에는 매수가도 포함하고, 고점 대비 매도의 기준가는 매주 종가로 올리며 매수한 다음 주부터 적용하며, 시가가 기준가보다 낮게 시작하면 시가로 매도한 것으로 계산했습니다. 채우지 못한 자리는 현금입니다. '
               '부문별 1위의 종합은 전체·최근 5년·최근 3년 수익률과 MDD가 모두 지수보다 우수한 전략 중 수익÷낙폭 1위입니다. 낙폭 정렬은 수익률이 지수를 상회한 전략, 수익÷낙폭 정렬은 수익률과 MDD가 모두 지수보다 우수한 전략이 대상입니다. 조건 1·2개는 단일 시작 시점 기준, 조건 3개는 12개 시작 시점의 수익률 중앙값과 최대 MDD입니다.')


def render(U, tsrc, B: dict):
    st.markdown('### 전략 성과')
    mkts, bands, nfi, rec, lim = B['mkts'], B['bands'], B['nf'], B['rec'], B['lim']
    Ls = {}
    with st.spinner('데이터를 불러오는 중입니다'):
        for m in mkts:
            L = load(m, bands[m])
            if L is None:
                _load.clear()
                st.warning(f'{U._mn(m)} {BANDS[m][bands[m]]} 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.')
            else:
                Ls[m] = L
    if not Ls:
        return
    mkts = list(Ls)
    conds, logic, od, cn, sell, txt = _pick(U, Ls, B['g'])
    xr = (-12., 40.)
    with st.spinner('전략을 집계하는 중입니다'):
        X = {m: collect(m, bands[m], conds[m], logic, od, cn, sell, nfi, tuple(rec), xr, lim, ver_=ver(m), top=_top(m)) for m in mkts}
    n = sum(x['n'] for x in X.values())
    txt = ' · '.join(x for x in (txt, f'**조건 {nfi}개**' if nfi else '', f"**{'·'.join({'c5': '최근 5년', 'c3': '최근 3년'}[r] for r in rec)}도 지수 상회**" if rec else '',
                                  f'**연 수익률 {lim[0]}% 이상**' if lim[0] is not None else '', f'**낙폭 {lim[1]}% 이내**' if lim[1] is not None else '', f'**매도 {lim[2]}건 이상**' if lim[2] else '') if x)
    if txt:
        st.markdown(txt)
    if not n:
        st.info('조건을 충족하는 전략이 없습니다. 조건 설정 하단의 측정 범위를 확인해 주세요.')
        return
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
        for v, nm, mk in ((False, f"그 외 {x['n'] - x['win']:,}개", dict(size=4, color=U._SHADE[m][1][1] if sel else '#A3ABB8', opacity=.7 if sel else .45)), (True, f"지수 대비 우수 {x['win']:,}개", dict(size=6, color=U.COL[m], opacity=.75))):
            q = [a for a in x['pts'] if a[5] == v]
            if q:
                fig.add_trace(go.Scattergl(x=[a[0] for a in q], y=[a[1] for a in q], mode='markers', name=nm, marker=mk, customdata=['|'.join(map(str, a)) for a in q], text=[_hover(L, a) for a in q], hovertemplate='%{text}<extra></extra>'))
        if x['best']:
            f = sorted(x['best'])
            fig.add_trace(go.Scattergl(x=[a[0] for a in f], y=[a[1] for a in f], mode='markers', name=f'최상위 {len(f):,}개', marker=dict(size=8, color='#F59E0B', line=dict(width=1, color='#FFFFFF')), customdata=['|'.join(map(str, a)) for a in f],
                                       text=[_hover(L, a) for a in f], hovertemplate='%{text}<extra></extra>'))
        fig.add_trace(go.Scattergl(x=[b[0]], y=[b[1]], mode='markers', showlegend=False, hovertemplate=f'{U._mn(m)} 지수<br>CAGR %{{x:.1f}}% · MDD %{{y:.1f}}%<extra></extra>', marker=dict(size=13, color='#111827', symbol='diamond', line=dict(width=2, color='#FFFFFF'))))
        fig.add_annotation(x=b[0], y=b[1], text=f'지수 {b[0]:.1f} / {b[1]:.0f}%', showarrow=False, xanchor='left', xshift=10, yshift=-14, bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827'))
        fig.update_layout(height=420, margin=dict(l=8, r=8, t=4, b=4), legend=dict(orientation='h', yanchor='top', y=-0.13, x=0, itemsizing='constant'),
                          xaxis=dict(title='연 수익률 (%)', range=[lo, hi], zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1), yaxis=dict(title='최대 낙폭 (%)', range=[ylo, 3]))
        with box:
            st.markdown(f"**{U._mn(m)}** — " + (f"표시 전략 {x['n']:,}개 중 지수 대비 우수 **{x['win']:,}개** ({x['win'] / x['n'] * 100:.1f}%) · 수익률 중앙값 {x['med']:.1f}% · {L['start'][0][:4]}–{L['meta']['end'][:4]}" if x['n'] else '해당 전략 없음'))
            evs.append(st.plotly_chart(U._axfit(fig), use_container_width=True, on_select='rerun', selection_mode='points', key=f'fill_scatter_{m}'))
    out = sum(1 for x in X.values() for a in x['best'] if a[0] > hi)
    st.caption('색칠한 영역은 수익률과 MDD가 모두 지수보다 우수한 구간이며, 점을 선택하면 상세 성과가 표시됩니다. 주황은 더 높은 수익률과 더 얕은 낙폭을 함께 가진 전략이 없는 최상위 전략입니다. 수시 편입은 매주 빈자리를 조건 충족 종목으로 채우고 매도 규칙에 도달할 때까지 보유하는 방식입니다. '
               f"비용은 편도 한국 {COST['KR']}, 미국 {COST['US']}를 반영했습니다. 매도 30건, 평균 5종목, 8년 미만은 제외했습니다. 조건 1~3개로 측정한 전략은 두 시장 합계 약 3억 4,000만 개입니다(조합 수 × 매매 방법 8가지, 시가총액 전체 기준). 이 화면은 조건 1·2개의 전체 결과와, 조건 3개(한국 5,736,007개, 미국 35,296,537개 조합) 중 상위 676개 조합을 표시합니다. "
               '미국은 상장폐지 종목이 빠져 있어 성과가 과대평가될 수 있습니다. 시작이 늦은 전략은 동기간 지수와 비교합니다. 과거 성과이며 미래 수익을 보장하지 않습니다.'
               + (f' 표시 범위를 벗어난 최상위 전략 {out}개는 목록에서 확인할 수 있습니다.' if out else ''))
    for e, m in zip(evs, mkts):
        p = (getattr(getattr(e, 'selection', None), 'points', None) or [])
        cd = next((q.get('customdata') for q in p if q.get('customdata')), None)
        cd = cd[0] if isinstance(cd, (list, tuple)) else cd
        if isinstance(cd, str) and cd.count('|') == 5:
            c, d, k, r, j, w = cd.split('|')
            _card(U, Ls[m], m, (float(c), float(d), int(k), int(r), int(j), w == 'True'))
    _table(U, Ls, X, tsrc)
