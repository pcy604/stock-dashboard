# -*- coding: utf-8 -*-
"""연구실 백테스트 결과 — '빈자리마다 채우기' 방식(2027-01-01 차니 "지금 연구실 UI에서 크게 안 바꿔도 될 듯").

매주 빈자리만 조건에 맞는 종목으로 채우고, 종목마다 따로 판다(RS 는 조건·순서·매도 어디에도 쓰지 않는다).
성적은 미리 잰 값을 읽기만 한다. 만드는 곳 = claude/lab-rules-run 의 research/lab_rules/tri/site.py(1·2개), fin3.py(3·4개 상위).
  · 1·2개 조합: quant-panel 릴리스의 lab_fill_<시장>_<구간>_<판>.zip (낱개 성적 전부, 매주 토요일 lab-weekly 가 새로 잰다) — 처음 열 때 한 번 받는다
  · 3·4개 조합: data/research/fill_top3_<시장>.npz (기준마다 상위를 모은 조합 × 담는 방법 90가지. 조건 수는 P 의 다섯째 칸으로 나눈다)
그래프 모양·색은 ui_exhaustive 와 같다(U = 그 모듈).
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import threading

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
INFO = os.path.join(ROOT, 'data', 'research', 'lab_fill_info.json')        # 지금 걸린 판(시장별 이름·마지막 주). lab-weekly 가 매주 새 판을 올린 뒤 고친다
STORE = os.path.join(ROOT, 'results', 'lab_fill')
URL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_fill_{}_{}_{}.zip'
YEAR = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_yr_{}_{}_{}.zip'           # 해마다의 끝 자산(조건 1·2개 전부)
YTOP = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_yrtop_{}_{}.npz'          # 같은 것, 조건 3개 이상 상위
DEAL = 'https://github.com/pcy604/stock-dashboard/releases/download/quant-panel/lab_deal_{}_{}_{}.zip'      # 매매 내역을 다시 계산할 입력(0 = 시총 하한 이상, 1 = 시장 전체). 성적과 같은 판 이름
TINFO = os.path.join(ROOT, 'data', 'research', 'lab_turn_info.json')       # 정기 교체의 지금 판. lab-turn 이 매주 고친다
TURL, TYEAR, TDEAL = (URL.replace('lab_fill', k) for k in ('lab_turn', 'lab_turnyr', 'lab_deal'))
TOP3 = os.path.join(ROOT, 'data', 'research', 'fill_top3_{}.npz')
REL = os.path.join(ROOT, 'data', 'research', 'factor_relation.json')
_LOCK = threading.Lock()
BAD = -32768                                                 # 매도 30건·평균 5종목·8년을 채우지 못해 성적으로 세지 않은 칸

BANDS = {'KR': {'all': '1,000억 이상 전체', 'b0': '500억 이하', 'b1': '500억~1,000억', 'b2': '1,000억~3,000억', 'b3': '3,000억~6,000억', 'b4': '6,000억~1조', 'b5': '1조~10조', 'b6': '10조 초과', 'x0': '코스피', 'x1': '코스닥'},
         'US': {'all': '3억 달러 이상 전체', 'b0': '3억 달러 이하', 'b1': '3억~10억 달러', 'b2': '10억~30억 달러', 'b3': '30억~100억 달러', 'b4': '100억 달러 초과', 'x0': 'S&P 500', 'x1': '나스닥'}}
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
#   정기 교체의 방법 = (편입 범위 0~6, 비중 0~2, 교체 주기 0~4). fill_deals.TWAYS 와 같은 번호
TSCOPE = ((2, 0), (0, 10), (0, 20), (0, 50), (1, 10), (1, 20), (1, 50))       # (순서, 종목 수 0 = 전부)
TORDER = {2: '조건 충족 전 종목', **ORDER}
TCOUNT = {10: '10종목', 20: '20종목', 50: '50종목'}
TWEIGHT = {0: '동일 비중', 1: '시총 비중', 2: '시총×모멘텀 비중'}
TEVERY = {0: '매주', 1: '4주', 2: '13주', 3: '26주', 4: '52주'}


# ── 자료 ────────────────────────────────────────────────────────────
def _info(m: str) -> dict:
    return json.load(open(INFO, encoding='utf-8'))[m]


def turn_on(m: str) -> bool:
    """정기 교체를 같은 화면으로 볼 자료가 걸렸나."""
    return os.path.exists(TINFO) and m in json.load(open(TINFO, encoding='utf-8'))


def is_turn(band: str) -> bool:
    """정기 교체 묶음의 이름은 t_ 로 시작한다(t_all·t_x0·t_x1)."""
    return 't_' in band


def ver(m: str, band: str = '') -> str:
    return (json.load(open(TINFO, encoding='utf-8'))[m] if is_turn(band) else _info(m))['ver']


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
    v = ver(m, band)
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
            with urllib.request.urlopen((url or URL).format(*((m, v) if band == 'yrtop' else (m, 't' if band == 't_deal' else re.sub(r'^(yr_|t_|deal)+', '', band), v))), timeout=90) as r, open(z, 'wb') as f:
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
    """3·4개 조합 파일이 바뀐 때. 기억해 둔 값의 열쇠에 넣어, 새 결과를 올리면 1시간을 기다리지 않고 바로 다시 읽는다(2027-01-01)."""
    return os.path.getmtime(TOP3.format(m)) if os.path.exists(TOP3.format(m)) else 0.


def load(m: str, band: str) -> dict | None:
    return _load(m, band, _top(m), ver(m, band))


def _load_turn(d: str) -> dict:
    """정기 교체 성적(research/lab_rules/turn.py). 조건 수 순으로 놓여 있어 조건 수마다 이어진 구간으로 나눈다."""
    meta = json.load(open(f'{d}/meta.json', encoding='utf-8'))
    meta.setdefault('st', [])
    meta.setdefault('nS', 0)
    z = {k: np.load(f'{d}/{k}.npy', mmap_mode='r') for k in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')}
    P = np.load(f'{d}/p.npy')
    kk, src = (P >= 0).sum(1), []
    for k in np.unique(kk).tolist():
        a, b = np.searchsorted(kk, [k, k + 1])
        src.append(dict(k=k, P=P[a:b, :k], orr=np.zeros(b - a, bool), W=meta['ways'], row=None, at=np.arange(a, b), **{q: v[a:b] for q, v in z.items()}))
    ix = np.full((max(int(k) for k in meta['ix']) + 1, 4), np.nan)
    for k, v in meta['ix'].items():
        ix[int(k)] = v[:4]
    start = {int(k): v[4] for k, v in meta['ix'].items()}
    start.setdefault(0, meta['start0'])
    return dict(meta=meta, src=src, ix=ix, start=start, text=[item_text(meta, i) for i in range(len(meta['it']))])


@st.cache_resource(ttl=3600, show_spinner=False, max_entries=6)
def _load(m: str, band: str, top: float, ver_: str) -> dict | None:
    """낱개 성적. 배열은 디스크에 둔 채로 필요한 칸만 읽는다(mmap)."""
    d = fetch(m, band, TURL if is_turn(band) else None)
    if not d:
        return None
    if is_turn(band):
        return _load_turn(d)
    meta = json.load(open(f'{d}/meta.json', encoding='utf-8'))
    z = {k: np.load(f'{d}/{k}.npy', mmap_mode='r') for k in ('p', 'c', 'd', 'c5', 'c3', 'n', 's', 'u')}
    o = {k: np.load(f'{d}/one_{k}.npy') for k in ('p', 'c', 'd', 'c5', 'c3', 'n', 's', 'u')}
    two = np.flatnonzero(z['p'][:, 1] >= 0)                   # 하나짜리는 방법 90가지로 잰 표(one)를 쓴다
    src = [dict(k=1, P=o['p'].reshape(-1, 1), orr=np.zeros(len(o['p']), bool), W=meta['w90'], row=None, **{q: o[q] for q in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')}),
           dict(k=2, P=np.asarray(z['p'][:, :2]), orr=np.asarray(z['p'][:, 2]) > 0, W=meta['w8'], row=two, **{q: z[q] for q in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')})]
    if band == 'all' and os.path.exists(TOP3.format(m)):
        t = np.load(TOP3.format(m))
        if str(t['it']) == json.dumps(meta['it']):           # 조건 번호가 같은 판일 때만 붙인다
            P, cl = t['P'], [i for i in range(t['P'].shape[1]) if i != 2]      # (조건, 조건, 또는, 조건[, 조건 …]) — 모자란 칸은 -1
            kk = (P[:, cl] >= 0).sum(1)
            for k in np.unique(kk).tolist():
                g = np.flatnonzero(kk == k)
                src.append(dict(k=k, P=P[g][:, cl[:k]], orr=P[g, 2] > 0, W=meta['w90'], row=None, at=g, **{q: t[q][g] for q in ('c', 'd', 'c5', 'c3', 'n', 's', 'u')}))
    L = max(int(k) for k in meta['ix']) + 1
    ix = np.full((L, 4), np.nan)
    for k, v in meta['ix'].items():
        ix[int(k)] = v[:4]
    return dict(meta=meta, src=src, ix=ix, start={int(k): v[4] for k, v in meta['ix'].items()}, text=[item_text(meta, i) if i >= 0 else '' for i in range(len(meta['it']))])


@st.cache_resource(ttl=3600, show_spinner=False, max_entries=4)
def _years(m: str, band: str, top: float, ver_: str) -> dict | None:
    """해마다의 끝 자산(로그×1000, [해][매매 규칙][전략]). 연도 구간을 골랐을 때만 받는다."""
    d = fetch(m, f'yr_{band}', TYEAR if is_turn(band) else YEAR)
    if not d:
        return None
    if is_turn(band):
        return dict(json.load(open(f'{d}/yr.json')), y=dict.fromkeys(range(1, 7), np.load(f'{d}/y.npy', mmap_mode='r')))
    o = dict(json.load(open(f'{d}/yr.json')), y={1: np.load(f'{d}/one_y.npy', mmap_mode='r'), 2: np.load(f'{d}/y.npy', mmap_mode='r')})
    if band == 'all' and (e := fetch(m, 'yrtop', YTOP)):
        o['top'], P = np.load(f'{e}/y.npy', mmap_mode='r'), np.load(f'{e}/P.npy')
        o['s'].update(json.loads(str(np.load(f'{e}/meta.npy')))['s'])
        if os.path.exists(TOP3.format(m)) and not np.array_equal(P, np.load(TOP3.format(m))['P']):       # 상위 목록이 바뀐 직후에는 짝이 맞지 않는다
            o.pop('top')
    return o


def _rate(lg, wk):
    """로그 수익 → %. 1년이 안 되는 기간은 연율로 바꾸지 않는다."""
    return (np.exp(lg * np.where(wk >= 52, 52.1775 / np.maximum(wk, 1), 1.)) - 1) * 100


def _span(Y: dict, S: dict, j: int, rows: np.ndarray, yr: tuple) -> tuple:
    """고른 해들의 (전략 수익률 %, 같은 기간 지수 %, 그 기간 전체를 운용했나)."""
    a, b = (Y['years'].index(x) for x in yr)
    k = S['k']
    y = Y['y'].get(k, Y.get('top'))
    if y is None:
        return np.zeros(len(rows)), np.zeros(len(rows)), np.zeros(len(rows), bool)
    q = S['at'][rows] if 'at' in S else rows
    s0 = np.asarray(S['s'])[rows].astype(int)
    e1, e0 = np.asarray(y[b][j])[q].astype(float), np.asarray(y[a - 1][j])[q].astype(float) if a else np.full(len(rows), float(BAD))
    first = np.asarray(y[a][j])[q] != BAD                      # 고른 첫 해가 끝나기 전에 시작한 전략
    t0 = np.where(e0 == BAD, s0, Y['ye'][a - 1] if a else 0)
    i0 = np.where(e0 == BAD, _ixs(Y, s0), Y['ix'][a - 1] if a else 0.)
    wk = Y['ye'][b] - t0
    return _rate((e1 - np.where(e0 == BAD, 0., e0)) / 1000, wk), _rate(Y['ix'][b] - i0, wk), first & (e1 != BAD)


def _ixs(Y: dict, s0: np.ndarray) -> np.ndarray:
    u, i = np.unique(s0, return_inverse=True)
    return np.array([Y['s'][str(int(x))] for x in u])[i]


def name(L: dict, k: int, row: int) -> str:
    S = next(s for s in L['src'] if s['k'] == k)
    p = [L['text'][i] for i in S['P'][row]]
    if k == 1:
        return p[0]
    a = p[0] + (' 또는 ' if S['orr'][row] else ' + ') + p[1]
    return a if k == 2 else ' + '.join([f'({a})' if S['orr'][row] else a, *p[2:]])


def way(w) -> str:
    if len(w) == 3:
        o, n = TSCOPE[w[0]]
        return f"{TORDER[o]}{f' {n}종목' if n else ''} · {TWEIGHT[w[1]]} · {TEVERY[w[2]]}{'' if w[2] == 0 else '마다'} 교체"
    return f'{ORDER[w[0]]} · {COUNT[w[1]]}종목 · {SELL[(w[2], w[3])]}'


@st.cache_data(ttl=3600, show_spinner=False, max_entries=24)
def collect(m: str, band: str, conds: tuple, logic: str, orders: tuple, counts: tuple, sells: tuple, nf: int, rec: tuple, xr: tuple | None, lim: tuple = (None, None, 0), ver_: str = '', top: float = 0., yr: tuple | None = None, must: tuple = ()) -> dict:
    """고른 조건에 맞는 전략의 개수, 그림에 찍을 점, 목록. conds = 조건 번호 묶음들.

    점은 화면에서 겹치는 자리마다 하나만 남긴다(80만 개 × 8가지를 다 보내지 않는다). 개수는 전부 센 값이다.
    """
    L = load(m, band)
    lim = (*lim, None, None, None)[:6]                       # 최소 수익률 · 낙폭 한도 · 매도 건수 · 지수 초과 %p · 수익÷낙폭 · 운용 연수
    Y = _years(m, band, top, ver_) if yr else None
    if yr and not Y:
        raise OSError('연도별 자료를 받지 못했습니다')
    nit, out = len(L['meta']['it']), dict(n=0, win=0, by={}, pts=[], best=[])
    def table(c):
        t = np.zeros(nit + 1, bool)
        t[list(c)] = True
        t[-1] = False                                        # -1 = 빈 자리
        return t
    look, need = [table(c) for c in conds], [table(c) for c in must]      # need = 묶는 방법과 상관없이 늘 들어 있어야 하는 매매 규칙
    weeks = (pd.Timestamp(L['meta']['end']) - pd.Timestamp(L['start'][0])).days / 7 if lim[5] else 0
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
        for t in need:
            keep &= np.logical_or.reduce([t[S['P'][:, j]] for j in range(S['P'].shape[1])])
        if lim[5]:
            keep &= weeks - np.asarray(S['s']) >= lim[5] * 52.1775 - 4
        rows = np.flatnonzero(keep)
        if not len(rows):
            continue
        for j, w in enumerate(S['W']):
            if (orders and w[0] not in orders) or (counts and w[1] not in counts) or (sells and tuple(w[2:]) not in sells):
                continue
            c = np.asarray(S['c'][:, j])[rows]
            ok = c != BAD
            u = np.asarray(S['u'][:, j])[rows]               # 지수와 견준 결과(반올림 전 값): 1 수익률 2 낙폭 4 최근 5년 8 최근 3년
            if yr:                                            # 수익률은 고른 기간, 낙폭은 전체 기간
                v, i, g = _span(Y, S, j, rows, yr)
                ok &= g
                c, u = np.clip(np.round(v * 10), -32000, 32000), np.where(v > i, u | 1, u & ~1)
            for key, q in (('c5', 4), ('c3', 8)):
                if key in rec:
                    ok &= u & q > 0
            if lim[0] is not None:
                ok &= c >= lim[0] * 10
            if lim[1] is not None:
                ok &= np.asarray(S['d'][:, j])[rows] <= -lim[1] * 10
            if lim[2]:
                ok &= np.asarray(S['n'][:, j])[rows] >= lim[2]
            if lim[3] is not None:
                ok &= c / 10. >= (i if yr else L['ix'][np.asarray(S['s'])[rows].astype(int), 0]) + lim[3]
            if lim[4]:
                ok &= c >= lim[4] * np.maximum(np.asarray(S['d'][:, j])[rows], 10)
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
                           ('r5', np.asarray(S['c5'][:, j])[r] / 10.), ('r3', np.asarray(S['c3'][:, j])[r] / 10.), ('all', np.where((u & 3 == 3) if yr else u == 15, c / np.maximum(d, 1), -1e9))):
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


HOLD = (4, 13, 26, 52)


#   시장 신호를 이름별로 묶는다. 세부 값(평균 기간·위아래)은 이름을 고른 뒤에 나온다
SIGROW = {'지수·변동성': ('지수 이동평균선', 'VIX'), '금리·유동성': ('장단기 금리', '미국 기준금리', '미국 10년 금리', '미국 2년 금리', '10년-2년 금리차', '10년-3개월 금리차', '회사채 금리차', '실질금리', '한국 10년 금리', '금융여건', '금융여건지수', '연준 자산', '미국 통화량'),
          '경기·물가': ('미국 물가상승률', '미국 근원물가', '기대물가', '미국 실업률', '실업률(삼의 법칙)', '신규 실업수당', '미국 고용 증가율', '미국 산업생산', '미국 신규주문', '미국 경기활동지수', '한국 수출'), '환율·원자재': ('달러지수', '원/달러 환율', '유가', '구리', '금'),
          '해·대통령 주기': ('홀수해·짝수해', '미 대통령 임기', '미 대통령 재임(재선 포함)')}
RULES = ('편입 순서', '종목 수', '종목당 비중 상한', '추가 매수', '매도 규칙', '재매수 제한', '현금 보유 시기', '신호 발생 시 대응')
TRULES = ('편입 순서', '종목 수', '종목 비중', '교체 주기')
GOALS = ('평가 기간', '운용 기간', '조건 개수', '최소 연 수익률', '지수 대비 초과 수익률', '낙폭 한도', '수익÷낙폭', '최소 매도 건수')
#   전략의 조건으로 잰 매매 규칙 — 이름: (종류, 번호, {값: 표시})
EXTRA = {'종목당 비중 상한': ('R', 12, {1: '5%', 2: '10%', 3: '15%', 4: '20%', 5: '30%'}), '추가 매수': ('R', 11, {1: '+5·10%', 2: '+10·20%', 3: '+20·40%'}),
         '재매수 제한': ('R', 10, {1: '2주', 2: '4주', 3: '8주', 4: '13주'}), '현금 보유 시기': ('M', None, {**{1 << i: f'{i + 1}월' for i in range(12)}, 1008: '5~10월'})}


def sig_name(t: str) -> tuple:
    """신호 문구 → (묶음 이름, 세부 값)."""
    if t in ('홀수해', '짝수해'):
        return '홀수해·짝수해', t
    if g := re.fullmatch(r'(미 대통령 (임기|재임)) (\d년차(?: 외)?)', t):
        return g[1] + ('(재선 포함)' if g[2] == '재임' else ''), g[3]
    if g := re.fullmatch(r'지수 (\d+주선 (?:위|아래))', t):
        return '지수 이동평균선', g[1]
    if g := re.fullmatch(r'(.+?) (\d+(?:주|개월) 평균 (?:위|아래))', t):
        return g[1], g[2]
    for a, b in (('실업률 상승(삼의 법칙)', '상승'), ('실업률 안정', '안정')):
        if t == a:
            return '실업률(삼의 법칙)', b
    a, _, b = t.partition(' ') if t.startswith(('VIX', '금융여건')) else t.rpartition(' ')
    return a, b


def _on(kind: str, keys) -> list:
    return [k for k in keys if st.session_state.get(f'fillv|{kind}|{k}')]


def _rowline(title: str, kind: str, items: list):
    """분류 이름 왼쪽, 체크박스 오른쪽 한 줄(2027-01-02 차니 "지난번 조건 조합 필터 형태처럼 … 전체 필터에 대해 정갈하게")."""
    a, b = st.columns([1, 8.6], gap='small') if title else (None, st)
    if a:
        a.markdown(title)
    with b.container(horizontal=True, gap='small', key=f'exh_flow_fill_{kind}_{title}'.replace('·', '_').replace(' ', '_')):
        for k, nm in items:
            st.checkbox(nm, key=f'fillv|{kind}|{k}', width='content')


def _part(title: str):
    """대분류 한 칸(2027-01-02 차니 "앞에 대묶음으로 하나 더"). 왼쪽 = 이름, 오른쪽 = 그 안의 분류들."""
    with st.container(key=f"fill_part_{('팩터', '시장 신호', '매매 규칙', '성과 기준').index(title)}"):       # 한글 이름은 CSS 이름에서 지워져 번호로
        a, b = st.columns([1, 10.5], gap='small')
    a.markdown(f'**{title}**')
    return b


def bar(U, market: str | None = None) -> dict:
    """화면 전체의 필터 하나(2027-01-02 차니 "이 페이지 내의 항목을 한 필터에서"). 맨 윗줄 = 대상(편입 방식·시장·시가총액), 그 아래 조건 설정 = 나머지 전부.
    조건 설정은 분류마다 체크박스 한 줄이고, 체크한 것의 값만 아래에 나온다. 시장은 하나씩 본다(같은 날 "전체로 하지 말고, 그냥 한국, 미국만")."""
    st.html('''<style>@media(max-width:640px){.st-key-lab_bar>div:has([data-testid=stSelectbox]){width:100%!important;min-width:0!important;flex:0 0 100%!important}}
      [class*=st-key-fill_part_]{border-top:1px solid #E5E7EB;padding-top:12px}.st-key-fill_part_0{border-top:0;padding-top:0}.st-key-fill_head h3{padding:0!important}.st-key-fill_head [data-testid=stMarkdownContainer]{margin-bottom:0!important}.st-key-fill_head p{margin:0!important}[class*=st-key-fill_part_]>div>[data-testid=stHorizontalBlock]>div:first-child strong,[class*=st-key-fill_part_]>[data-testid=stHorizontalBlock]>div:first-child strong{color:#1D4ED8;font-size:1.02rem}
      [class*=st-key-exh_flow_fill_]{row-gap:2px!important}</style>''')
    S, hide = st.session_state, dict(label_visibility='collapsed')
    S.setdefault('fill_cmin', 10)
    S.setdefault('fill_dmax', -30)
    if S.get('fill_mkt') not in (None, U.MK['KR'], U.MK['US']):
        S.pop('fill_mkt')
    h = st.container(horizontal=True, vertical_alignment='center', gap='small', key='lab_bar')
    B = dict(nf=0, rec=[], lim=(None, None, 0), bands={}, yr=None)
    B['way'] = S.get('exh_way') or '수시 편입'                       # 고르는 자리는 조건 설정의 매매 규칙(2027-01-02 차니 "제일 앞에 있어야 하는 필터까지는 아닐 거 같거든?")
    fill = B['way'] == '수시 편입'
    msel = h.segmented_control('시장', [U.MK['KR'], U.MK['US']], default=U.MK.get(market, U.MK['KR']), key='fill_mkt', width='content', **hide) or U.MK.get(market, U.MK['KR'])
    m = next(k for k in U.MK if U.MK[k] == msel)
    B['msel'], B['mkts'] = msel, [m]
    B['new'] = new = fill or turn_on(m)                               # 같은 화면으로 볼 수 있나(정기 교체 자료가 걸리기 전에는 옛 화면)
    if new:
        x = ''
        if not fill or _info(m).get('x'):
            x = h.segmented_control('시장 구분', ['', 'x0', 'x1'], default='', format_func=lambda v: BANDS[m][v] if v else '전체', key=f'fill_seg_{m}', width='content', **hide) or ''
        B['bands'] = {m: f"t_{x or 'all'}"} if not fill else {m: x or h.selectbox('시가총액 구간', [k for k in BANDS[m] if k[0] != 'x'], format_func=BANDS[m].get, key=f'fill_band_{m}', width=180, **hide) or 'all'}
    have = {x['f'] for x in _rel(os.path.getmtime(REL))[m]['rows']} if os.path.exists(REL) else set()
    with st.expander('**조건 설정** — 팩터 · 시장 신호 · 매매 규칙 · 성과 기준' if fill else '**조건 설정** — 팩터 · 매매 규칙 · 성과 기준', expanded=False, key='fill_combo'):
        with _part('팩터'):
            for g, ks in GROUPS.items():
                if v := [(f, NM[f][0]) for f in ks if f in have]:
                    _rowline(g, 'f', v)
        if fill:
            B['box'] = _part('시장 신호')                             # 성적 파일을 읽은 뒤 채운다
        with _part('매매 규칙'):
            st.segmented_control('편입 방식', ['수시 편입', '정기 교체'], default=None if 'exh_way' in S else '수시 편입', key='exh_way', width='content', **hide)
            if new:
                _rowline('', 'r' if fill else 't', [(k, k) for k in (RULES if fill else TRULES)])
        if new:
            with _part('성과 기준'):
                _rowline('', 'g', [(k, k) for k in GOALS if k != '평가 기간' or not fill or _info(m).get('x')])      # 연도 자료가 걸린 뒤에만
        B['fs'] = _on('f', [f for ks in GROUPS.values() for f in ks if f in have])
        st.divider()
        B['sel'] = st.container()                                     # 체크한 것의 값
        B['end'] = st.container()
        if new:
            _goals(B, m, _on('g', GOALS))
        a, b = st.columns([3, 2], gap='medium')
        B['h'] = a.segmented_control('팩터 표 — 보유 기간', list(HOLD), default=13, format_func=lambda x: f'{x}주', key='rel_h', width='content') or 13
        B['sc'] = None if B['fs'] else b.segmented_control('팩터 표 — 표시 구간', ['기준 통과 구간', '모든 구간'], default='모든 구간' if m == 'US' else '기준 통과 구간', key=f'rel_ok_{msel}', width='content') or '모든 구간'
        B['g'] = None
        if not new:
            st.caption('정기 교체 전략의 조건은 아래 조건 조합에서 선택합니다.')
    return B


def _goals(B: dict, m: str, on: list):
    """성과 기준 — 체크한 것만."""
    if not on:
        return
    with B['end']:
        cs = iter([c for i in range(0, len(on), 3) for c in st.columns(3, gap='medium')])
        if '평가 기간' in on:
            y = list(range({'KR': 2004, 'US': 2014}[m], int(_info(m)['end'][:4]) + 1))
            a = next(cs).select_slider('평가 기간', y, value=(y[0], y[-1]), format_func=lambda v: f'{v}년', key=f'fill_yr_{m}')
            B['yr'] = None if tuple(a) == (y[0], y[-1]) else tuple(a)
        w = next(cs).select_slider('운용 기간 (년 이상)', list(range(8, 23 if m == 'KR' else 13)), value=10, key=f'fill_life_{m}') if '운용 기간' in on else None
        if '조건 개수' in on:
            B['nf'] = next(cs).segmented_control('조건 개수', list(range(1, (6 if B['way'] == '정기 교체' else _kmax(m, _top(m))) + 1)), format_func=lambda v: f'{v}개', key='fill_nf', width='content') or 0
        c = next(cs).slider('최소 연 수익률 (%)', -20, 40, key='fill_cmin') if '최소 연 수익률' in on else None
        x = next(cs).slider('지수 대비 초과 수익률 (연 %p 이상)', -10, 30, 0, key='fill_xmin') if '지수 대비 초과 수익률' in on else None
        d = next(cs).slider('낙폭 한도 (%)', -100, -5, key='fill_dmax') if '낙폭 한도' in on else None
        e = next(cs).slider('수익÷낙폭 (배 이상)', .1, 3., .5, .1, key='fill_emin') if '수익÷낙폭' in on else None
        n = next(cs).select_slider('최소 매도 건수', [30, 50, 100, 200, 300, 500, 1000], value=100, key='fill_nmin') if '최소 매도 건수' in on else 0
        B['lim'] = (c, d, n, x, e, w)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=8)
def _kmax(m: str, top: float) -> int:
    if not os.path.exists(TOP3.format(m)):
        return 2
    P = np.load(TOP3.format(m))['P']
    return int((np.delete(P, 2, 1) >= 0).sum(1).max())


def relation(U, tsrc, B: dict):
    """팩터 구간별 이후 수익률(2027-01-01 차니 "제일 상단에 정리", "이것저것 눌러볼 수 있음 좋겠어"). 매수·매도 규칙을 섞지 않고 조건만 본 값이다."""
    if not os.path.exists(REL):
        return
    import ui_factor
    d, h = _rel(os.path.getmtime(REL)), B['h']
    ui_factor.render(U, sys.modules[__name__], d, B)
    K = {m: d[m] for m in B['mkts']}
    st.caption(f"표의 팩터를 선택하면 구간별·연도별·집단별 결과가 표시되고, 구간별 막대를 선택하면 해당 구간이 필터에 추가됩니다(다시 선택하면 해제). 조건 설정에서 팩터를 하나 고르면 그 팩터의 모든 구간을, 둘 이상 고르면 팩터마다 평균 대비 수익률이 가장 높은 구간을 표시합니다. 팩터마다 전체 종목 평균을 가장 크게 상회한 구간을 표시하므로 결과를 확인한 뒤 고른 구간입니다. 평균 대비는 조건 충족 종목의 평균 수익률에서 같은 주에 매수한 대상 종목 전체의 평균 수익률을 뺀 값입니다(지수 대비가 아님). 반복성은 평균을 상회한 해의 수(26주 이상 측정된 해만, 8년 미만인 구간은 팩터를 직접 선택할 때만 표시), 재현성은 시가총액 구간과 상장 시장별로 나눠 다시 측정했을 때 평균을 상회한 집단의 수입니다. 매주 말 조건을 판정해 다음 주 시가에 사고 {h}주 뒤 시가에 판 결과를 모든 주에 걸쳐 평균했으며, 종목당 비중은 같고 비용은 차감하지 않았습니다. 통과 기준: 4·13·26·52주 방향 일치, 통계적 유의성, 최근 5년·3년 방향 일치, 과반 연도 방향 일치. "
               + ' · '.join(f"{U._mn(m)} {k['n']}개 구간 중 {k['ok']}개 통과" for m, k in K.items()) + '. 대상: ' + ' · '.join(f"{U._mn(m)} 시가총액 {'1,000억 원' if m == 'KR' else '3억 달러'} 이상, {k['start'][:4]}–{k['end'][:4]}년" for m, k in K.items()) + '. 주당 평균 5종목 이상.')


# ── 조건 고르기 ─────────────────────────────────────────────────────
def _clear():
    S = st.session_state
    for k in [k for k in S if str(k).startswith('fillv|')]:       # 체크를 풀면 값 고르기도 함께 사라진다
        S[k] = False
    for k in [k for k in S if str(k).startswith(('fillb|', 'fillr|', 'fills|'))]:
        S[k] = []


def _pick(U, Ls: dict, B: dict) -> tuple:
    """조건 조합. 돌려주는 것 = ({시장: 조건 번호 묶음}, 묶는 방법, 순서, 종목 수, 매도, 조건 문장)."""
    turn = B['way'] == '정기 교체'
    metas = {m: L['meta'] for m, L in Ls.items()}
    have = {}
    for m, M in metas.items():
        for f, _, b in M['R']:
            if f in NM and b not in have.setdefault(f, []):
                have[f].append(b)
    sigs = {}
    for M in metas.values():
        for j, x in enumerate(M['st']):
            for i, t in enumerate(x):
                sigs.setdefault(sig_name(t)[0], {})[sig_name(t)[1]] = j + M['nS'] * i
    fs = [f for g in GROUPS.values() for f in g if f in have and f in B['fs']]
    with B['box'] if not turn else contextlib.nullcontext():
        left = [k for k in sigs if not any(k in v for v in SIGROW.values())]
        for g, ks in SIGROW.items() if sigs else ():
            _rowline(g, 's', [(k, k) for k in [*ks, *(left if g == '경기·물가' else [])] if k in sigs])
    sg, rl = _on('s', sigs), _on('t', TRULES) if turn else _on('r', RULES)
    act, od, cn, sell, pick, ext = [], [], [], [], {}, {}
    with B['sel']:
        bins = {}
        if fs:
            c = st.columns(2, gap='medium')
            for i, f in enumerate(fs):
                with c[i % 2]:
                    bins[f] = st.pills(NM[f][0], have[f], selection_mode='multi', key=f'fillb|{f}', format_func=lambda b, _f=f: _bin_txt(_f, b).replace('순위 ', '')) or []
        if sg:
            c = st.columns(2, gap='medium')
            for i, k in enumerate(sg):
                with c[i % 2]:
                    pick[k] = st.pills(k, sorted(sigs[k], key=lambda v: ([int(x) for x in re.findall(r'\d+', v)] or [0], v)), selection_mode='multi', key=f'fills|{k}') or []
                    if k in SIGROW['해·대통령 주기'] and pick[k]:          # 몇 해를 근거로 잰 값인지(2027-01-02)
                        import fill_deals as FD
                        a, b = (min(int(L['meta']['ix'][q][4][:4]) for L in Ls.values() for q in L['meta']['ix']), max(int(M['end'][:4]) for M in metas.values()))
                        st.caption(' / '.join(f"{v}: {len(y)}개 연도({', '.join(map(str, y))})" for v in pick[k] if (y := FD.cycle_years(v if k.startswith('홀수') else f"{k.split('(')[0]} {v}", a, b))))
        if rl and turn:
            c = st.columns(2, gap='medium')
            tv = {k: c[i % 2].pills(k, list(o), selection_mode='multi', format_func=o.get, key=f'fillrt|{k}') or [] for i, k in enumerate(rl) for o in [dict(zip(TRULES, (TORDER, TCOUNT, TWEIGHT, TEVERY)))[k]]}
            x, y = tv.get('편입 순서'), tv.get('종목 수')
            if x or y:
                od = [i for i, (o, q) in enumerate(TSCOPE) if (not x or o in x) and (not y or q in y)] or [-1]
            cn, sell = tv.get('종목 비중') or [], [(e,) for e in tv.get('교체 주기') or []]
        elif rl:
            c = st.columns(2, gap='medium')
            for i, k in enumerate(rl):
                o, f = {'신호 발생 시 대응': (ACT, ACT.get), '편입 순서': (ORDER, ORDER.get), '종목 수': (COUNT, lambda v: f'{COUNT[v]}종목'), '매도 규칙': (SELL, SELL.get)}.get(k) or (EXTRA[k][2], EXTRA[k][2].get)
                v = c[i % 2].pills(k, list(o), selection_mode='multi', format_func=f, key=f'fillr|{k}') or []
                if k in EXTRA:
                    ext[k] = v
                act, od, cn, sell = (v if k == '신호 발생 시 대응' else act), (v if k == '편입 순서' else od), (v if k == '종목 수' else cn), (v if k == '매도 규칙' else sell)
        nc = len(fs) + (len(sg) or bool(act))
        logic = 'AND'
        with st.container(horizontal=True, vertical_alignment='center'):
            if nc > 1:
                logic = {'모두 충족': 'AND', '하나 이상 충족': 'OR'}[st.segmented_control('묶는 방법', ['모두 충족', '하나 이상 충족'], default='모두 충족', key='fill_logic', label_visibility='collapsed', width='content') or '모두 충족']
    with B['end']:
        if nc or rl or _on('g', GOALS):
            st.button('전체 해제', key='fill_clear', type='tertiary', on_click=_clear)
        st.caption('선택한 조건을 포함한 전략만 표시합니다. 백분율 구간은 시장 내 순위(0~10% = 하위), 배수와 배당수익률은 실제 값입니다. 측정 범위: 조건 1~6개, 편입 범위 7종(전 종목, 시총 큰 순·작은 순 10·20·50종목), 비중 3종, 교체 주기 5종. 시장 신호와 시가총액 구간은 정기 교체로 측정하지 않았습니다.' if turn else '선택한 조건을 포함한 전략만 표시합니다. 백분율 구간은 시장 내 순위(0~10% = 하위), 배수와 배당수익률은 실제 값입니다. 측정 범위: 조건 2개는 20종목, 고점 대비 -20%·-30%, 26주·52주 보유. 조건 1개와 3개 이상은 5~50종목, 매도 규칙 9종.')
    conds, must = {}, {}
    for m, M in metas.items():
        o, idx = [], {(t[0], t[1], t[2]): i for i, t in enumerate(M['it'])}
        for f in fs:
            o.append(tuple(i for i, t in enumerate(M['it']) if t[0] == 'C' and M['R'][t[1]][0] == f and (not bins.get(f) or M['R'][t[1]][2] in bins[f])))
        for k in sg or ([None] if act else []):               # 신호마다 조건 하나. 대응만 골랐으면 신호를 쓰는 전략 전부
            q = range(2 * M['nS']) if k is None else [j for t, j in sigs[k].items() if not pick.get(k) or t in pick[k]]
            o.append(tuple(i for j in q for a in (act or ACT) if (i := idx.get(('S', j, a))) is not None))
        conds[m] = tuple(o)
        must[m] = tuple(tuple(i for i, t in enumerate(M['it']) if t[0] == EXTRA[k][0] and (t[0] == 'M' or t[1] == EXTRA[k][1]) and (not v or t[1 if t[0] == 'M' else 2] in v)) for k, v in ext.items())
    txt = [f'**{NM[f][0]}**' + (' ' + '/'.join(_bin_txt(f, b).replace('순위 ', '') for b in bins[f]) if bins.get(f) else '') for f in fs]
    txt += [f'**{k}**' + (' ' + '/'.join(pick[k]) if pick.get(k) else '') for k in sg]
    if act:
        txt.append('**신호 발생 시** ' + '/'.join(ACT[a] for a in act))
    txt = [(' + ' if logic == 'AND' else ' 또는 ').join(txt)] if txt else []
    if turn:
        return conds, must, logic, tuple(od), tuple(cn), tuple(sell), ' · '.join(txt + [f'**{k}** ' + '/'.join(dict(zip(TRULES, (TORDER, TCOUNT, TWEIGHT, TEVERY)))[k][v] for v in tv[k]) for k in rl if tv[k]]).replace('~', '\\~')
    txt += [f'**{t}** ' + '/'.join(x) for t, x in (('매도 규칙', [SELL[x] for x in sell]), ('편입 순서', [ORDER[x] for x in od]), ('종목 수', [f'{COUNT[x]}' for x in cn])) if x]
    txt += [f'**{k}**' + (' ' + '/'.join(EXTRA[k][2][x] for x in v) if v else '') for k, v in ext.items()]
    return conds, must, logic, tuple(od), tuple(cn), tuple(sell), ' · '.join(txt).replace('~', '\\~')


# ── 화면 ────────────────────────────────────────────────────────────
def _hover(L: dict, a: tuple) -> str:
    x = detail(L, a)
    return f"{name(L, a[2], a[3])}<br>{way(x['w'])}<br>CAGR {x['c']:.1f}% · MDD {x['d']:.1f}% · 최근 5년 {x['c5']:.1f}%<br>{x['start'][:4]}년 이후 · 동기간 지수 {x['b'][0]:.1f}% / {x['b'][1]:.0f}%"


@st.cache_data(ttl=3600, show_spinner=False, max_entries=12)
def _deal(m: str, band: str, ver_: str, items: tuple, orr: bool, w: tuple, s0: int):
    """전략 하나를 다시 돌린 (매매 내역, 자산, 지수, 보유 종목, 종목별 매수~매도). 자료를 받지 못하면 예외 — 실패는 기억하지 않는다."""
    import fill_deals as FD
    if len(w) == 3:
        d = fetch(m, 't_deal', TDEAL)
        if not d:
            raise OSError('매매 자료를 받지 못했습니다. 잠시 후 다시 시도해 주세요.')
        return FD.view_turn(FD.Data(d), [tuple(x) for x in items], w, s0, band)
    d = fetch(m, 'deal1' if band[:1].isdigit() else 'deal0', DEAL)      # 시총 구간은 하한 없는 입력, 시장 구분은 하한이 있는 입력
    if not d:
        raise OSError('매매 자료를 받지 못했습니다. 잠시 후 다시 시도해 주세요.')
    return FD.view(FD.Data(d), [tuple(x) for x in items], orr, w, s0, band)


def _deals(U, L: dict, m: str, a: tuple, at: str):
    import table_ui
    S = next(s for s in L['src'] if s['k'] == a[2])
    it = tuple(tuple(L['meta']['it'][int(i)]) for i in S['P'][a[3]] if i >= 0)
    turn = len(S['W'][0]) == 3
    try:
        with st.spinner('매매 내역을 계산하는 중입니다'):
            T, eq, bm, H, G = _deal(m, L['meta'].get('band') or '', ver(m, 't_' if turn else ''), it, bool(S['orr'][a[3]]), tuple(int(x) for x in S['W'][a[4]]), int(S['s'][a[3]]))
    except Exception as e:
        return st.warning(str(e) if isinstance(e, (OSError, ValueError)) and str(e) else f'매매 내역을 계산하지 못했습니다 — {type(e).__name__}')
    src = lambda t: lambda _, asof=None: table_ui.src(f"{'정기 교체' if turn else '수시 편입'} 방식 백테스트 · " + t, asof)
    U._time_view(eq, bm, H, m, (None, None), str((L['meta'].get('band'), a[2:])), f'fill_time_{at}_{m}', src('단위 %'))
    st.markdown('**백테스트 매매 내역**' + (' · 첫 번째 시작 시점 기준' if a[2] >= 3 and not turn else ''))
    if not len(T):
        return st.caption('매매가 없습니다.')
    cur = '원' if m == 'KR' else '달러'
    hold = G['사유'] == '보유 중'
    V = pd.DataFrame({'종목': G['종목'], '코드': G['코드'], '수익률(%)': G['수익률'], '손익': G['손익'], '첫 매수 주': G['매수 주'], f'매수가({cur})': G['매수가'], '비중(%)': G['비중'], '첫 매수액': G['매수'],
                      '횟수': G['추가 횟수'], '추가 매수액': G['추가'], '매도 주': G['매도 주'].mask(hold, '보유 중'), f'매도가·현재가({cur})': G['매도가'], '회수·평가액': G['회수'], '사유': G['사유'].mask(hold, '-'),
                      '보유 주수': G['주수']})
    if not V['횟수'].any():                                  # 추가 매수가 없는 전략은 빈 칸을 늘어놓지 않는다
        V = V.drop(columns=['횟수', '추가 매수액'])
    f1, f2 = (st.column_config.NumberColumn(format=x) for x in ('%.1f', '%,.0f' if m == 'KR' else '%,.2f'))
    src('금액은 시작 자산 100 기준 · 거래 비용 차감 후')(None, asof=str(eq.index[-1].date()))
    if hold.any():
        box = lambda c, t: f'<span style="white-space:nowrap"><span style="display:inline-block;width:11px;height:11px;border-radius:3px;background:rgba({c[0]},{c[1]},{c[2]},.45);margin-right:4px"></span>{t}</span>'
        g, r = table_ui.GREEN, table_ui.RED
        st.markdown('<div style="display:flex;flex-wrap:wrap;gap:2px 14px;font-size:13px"><span><b>확정</b>(매도 완료)</span>' + box(g, '이익') + box(r, '손실')
                    + '<span style="margin-left:10px"><b>진행 중</b>(보유, 마지막 주 종가 기준)</span>' + box(table_ui.LIVE[g], '이익') + box(table_ui.LIVE[r], '손실') + '</div>', unsafe_allow_html=True)
    st.dataframe(V, hide_index=True, height=min(460, 90 + 30 * len(V)), key=f'fill_deal_{at}_{m}', groups={'추가 매수(비중 조정)' if turn and k[:2] == '추가' else k: v for k, v in DEAL_HEAD.items()}, live=('매도 주', '보유 중'),
                 column_config={**{c: f1 for c in ('비중(%)', '첫 매수액', '추가 매수액', '회수·평가액', '손익', '수익률(%)')}, f'매수가({cur})': f2, f'매도가·현재가({cur})': f2})
    st.download_button('⬇ 매매 내역 CSV', T.to_csv(index=False).encode('utf-8-sig'), f'trades_{m}.csv', 'text/csv', key=f'fill_deal_{at}_{m}_csv')
    d = G[~hold]
    st.caption(f"매도 {len(d):,}건 중 이익 {int((d['손익'] > 0).sum()):,}건 · 실현 손익 {d['손익'].sum():+,.1f} · 보유 중 평가 손익 {G['손익'][hold].sum():+,.1f} · "
               f"추가 매수 {int(G['추가 횟수'].sum()):,}회. 금액은 시작 자산을 100으로 둔 값이며, 100만원으로 시작했다면 단위는 만원입니다. 비중은 첫 매수 시점의 자산 대비 값입니다. 가격은 분할·증자·감자를 반영한 수정주가입니다." + (' 회수액에는 교체 시점에 비중을 줄이며 매도한 금액을 포함합니다.' if turn else ''))


def _card(U, L: dict, m: str, a: tuple, at: str = 'dot'):
    x = detail(L, a)
    b = x['b']
    st.markdown(f"**{U._mn(m)} · {name(L, a[2], a[3])}**".replace('~', '\\~') + f"  \n{way(x['w'])} · {x['start']} 이후")
    if at == 'top':                                          # 표에서 고른 전략은 같은 숫자가 바로 위 줄에 있다(2027-01-02 차니 "중복 같아")
        return _deals(U, L, m, a, at)
    tb = pd.DataFrame([{'구분': '전략', 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근 5년 CAGR(%)': x['c5'], '최근 3년 CAGR(%)': x['c3'], '매도(건)': x['n']},
                       {'구분': '지수', 'CAGR(%)': round(b[0], 1), 'MDD(%)': round(b[1], 1), '최근 5년 CAGR(%)': round(b[2], 1), '최근 3년 CAGR(%)': round(b[3], 1), '매도(건)': None}])
    st.dataframe(tb, hide_index=True, key=f'fill_card_{at}_{m}', src=('정기 교체' if len(x['w']) == 3 else '수시 편입') + ' 방식 백테스트', asof=L['meta']['end'])
    _deals(U, L, m, a, at)


def _asof(Ls: dict) -> str:
    """자료의 마지막 주. 두 시장이 다르면 나눠 적는다(2027-01-01 — 미국이 한 주 늦은데 한국 날짜만 적혔다)."""
    e = {m: L['meta']['end'] for m, L in Ls.items()}
    return next(iter(e.values())) if len(set(e.values())) == 1 else ' · '.join(f"{'한국' if m == 'KR' else '미국'} {v}" for m, v in e.items())


def _row(ev, keep: list):
    at = list(getattr(getattr(ev, 'selection', None), 'rows', None) or [])
    return keep[at[0]] if at and at[0] < len(keep) else None


DEAL_HEAD = {'결과': ('수익률(%)', '손익'), '매수': ('첫 매수 주', '매수가(원)', '매수가(달러)', '비중(%)', '첫 매수액'), '추가 매수(불타기)': ('횟수', '추가 매수액'),
             '매도': ('매도 주', '매도가·현재가(원)', '매도가·현재가(달러)', '회수·평가액', '사유', '보유 주수')}
#   묶음 이름에는 모든 전략에 똑같은 규칙을, 열에는 전략마다 다른 것을 적는다
HEAD = {'전략': ('조건 수', '조건'), '성과(연 %)': ('선택 기간(%)', '기간 지수(%)', 'CAGR(%)', 'MDD(%)', '최근5년(%)', '최근3년(%)'),
        '편입 — 주봉 종가로 판정, 다음 주 시가에 빈자리만 매수': ('편입 순서', '종목 수', '비중(%)', '비중 조정'), '매도 — 종목별로 판정, 전량 매도': ('매도 규칙', '판정 기준', '매도 시점', '매도(건)')}


def _line(L: dict, m: str, a: tuple, **first) -> dict:
    """표의 한 줄 — 표만 보고 언제 무엇을 사고 언제 파는지 알 수 있게(2027-01-01 차니). 규칙은 research/lab_rules/simh.py 의 계산 순서 그대로다."""
    x = detail(L, a)
    if len(x['w']) == 3:
        o, n = TSCOPE[x['w'][0]]
        return {'조건 수': x['k'], '조건': name(L, a[2], a[3]), **first, 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근5년(%)': x['c5'], '최근3년(%)': x['c3'],
                '교체 주기': TEVERY[x['w'][2]], '편입 순서': TORDER[o], '종목 수': str(n) if n else '충족 종목 전부', '종목 비중': TWEIGHT[x['w'][1]],
                '매도 사유': '조건 미충족' if not n else '조건 미충족 또는 순위 밖', '매도(건)': x['n']}
    o, c, kind, v = x['w']
    S = next(s for s in L['src'] if s['k'] == a[2])
    R = {q[1]: q[2] for q in (L['meta']['it'][int(i)] for i in S['P'][a[3]] if i >= 0) if q[0] == 'R'}      # 조건 가운데 비중 상한(12)·상승 시 추가 매수(11)
    cap = min(100 / COUNT[c], (100, 5, 10, 15, 20, 30)[R.get(12, 0)])
    stop = kind == 7
    wk = {1: 4, 3: 13, 4: 26, 5: 52}.get(v)
    return {'조건 수': x['k'], '조건': name(L, a[2], a[3]), **first, 'CAGR(%)': x['c'], 'MDD(%)': x['d'], '최근5년(%)': x['c5'], '최근3년(%)': x['c3'],
            '편입 순서': ORDER[o], '종목 수': COUNT[c], '비중(%)': cap,
            '비중 조정': '상승 시 추가 매수' if R.get(11) else '없음',
            '매도 규칙': SELL[(kind, v)], '판정 기준': '최고 주봉 종가' if stop else f'매수 후 {wk}주', '매도 시점': '주중 도달 즉시' if stop else '다음 주 시가', '매도(건)': x['n']}


THEAD = {**{k: v for k, v in HEAD.items() if k in ('전략', '성과(연 %)')}, '편입 — 교체 주마다 주봉 종가로 다시 구성, 다음 주 시가에 매매': ('교체 주기', '편입 순서', '종목 수', '종목 비중'), '매도 — 교체 주에만 판정': ('매도 사유', '매도(건)')}
COLS = {'조건': st.column_config.Column('조건', width=210), **{c: st.column_config.NumberColumn(c, format='%.1f') for c in ('선택 기간(%)', '기간 지수(%)', 'CAGR(%)', 'MDD(%)', '최근5년(%)', '최근3년(%)')},
        '비중(%)': st.column_config.NumberColumn('비중(%)', format='%.1f', help='종목당 매수 비중(자산 대비)')}


TOPS = {'수익÷낙폭': 'eff', '수익률': 'ret', '낙폭': 'mdd'}


def _main_start(ys: list) -> str:
    """표에서 가장 많은 전략이 시작한 해. 같으면 이른 해."""
    return min(set(ys), key=lambda y: (-ys.count(y), y))


def _table(U, L: dict, m: str, x: dict, tsrc, band: str, yr: tuple | None):
    h = st.container(horizontal=True, vertical_alignment='center', gap='small', key='fill_top_head')
    h.markdown('#### 상위 전략', width='content')
    kind = h.segmented_control('정렬 기준', list(TOPS), default='수익÷낙폭', key='fill_top', label_visibility='collapsed', width='content') or '수익÷낙폭'
    keep = x[TOPS[kind]]
    if not keep:
        return
    rows, Y = [], _years(m, band, _top(m), ver(m, band)) if yr else None
    for a in keep:
        S = next(s for s in L['src'] if s['k'] == a[2])
        v = _span(Y, S, a[4], np.array([a[3]]), yr) if yr else None
        rows.append(_line(L, m, a, **({'선택 기간(%)': round(float(v[0][0]), 1), '기간 지수(%)': round(float(v[1][0]), 1)} if yr else {})))
    df = pd.DataFrame(rows)
    b = {detail(L, a)['start'][:4]: detail(L, a)['b'] for a in keep}
    y = _main_start([detail(L, a)['start'][:4] for a in keep])       # 시작 해가 섞여 있어도 지수는 하나만(2027-01-02 차니 "하나만 하장")
    h.markdown(f'**같은 기간 지수** (CAGR / MDD) — {y}년 시작 **{b[y][0]:.1f}% / {b[y][1]:.1f}%**', width='stretch', text_alignment='right')
    turn = is_turn(band)
    tsrc(f"{'정기 교체' if turn else '수시 편입'} 방식 백테스트 · 상위 {len(df)}개 · 단위 %/건", asof=L['meta']['end'])
    ev = st.dataframe(df, hide_index=True, on_select='rerun', selection_mode='single-row', height=min(640, 90 + 30 * len(df)), key=f"fill_tab_{'t' if turn else ''}{TOPS[kind]}", column_config=COLS, groups=THEAD if turn else HEAD)
    if k := _row(ev, keep):
        _card(U, L, m, k, 'top')
    if turn:
        return st.caption('행을 선택하면 전체 조건과 성과, 매매 내역이 표시됩니다. 교체 주의 주봉 종가로 조건 충족 종목을 다시 정하고 다음 주 시가에 매매합니다. 남는 종목도 목표 비중에 맞춰 사고팔며, 교체 주 사이에는 매매하지 않습니다. 손절 규칙은 없습니다. 거래가 정지된 종목은 재개된 주의 시가에 매도하고, 채우지 못한 자리는 현금입니다. '
                          '모멘텀 점수는 12개월 상승률(최근 1개월 제외)을 변동성으로 나눈 값이며 이력이 1년보다 짧으면 1로 둡니다. 낙폭 정렬은 수익률이 지수를 상회한 전략, 수익÷낙폭 정렬은 수익률과 MDD가 모두 지수보다 우수한 전략이 대상입니다. 모든 결과는 단일 시작 시점 기준입니다.'
                          + (' 1년 미만의 선택 기간 수익률은 연율로 바꾸지 않았습니다. MDD는 전체 기간 값입니다.' if yr else ''))
    st.caption('행을 선택하면 전체 조건과 성과, 매매 내역이 표시됩니다. 조건에서 벗어나도 매도하지 않으며, 비중은 매수할 때 한 번 정하고 맞추지 않습니다. 고점에는 매수가도 포함하고, 고점 대비 매도의 기준가는 매주 종가로 올리고 '
               + ('매수한 주부터' if _info(m).get('first') else '매수한 다음 주부터') + ' 적용하며, 시가가 기준가보다 낮게 시작하면 시가로 매도한 것으로 계산했습니다. 채우지 못한 자리는 현금입니다. '
               '낙폭 정렬은 수익률이 지수를 상회한 전략, 수익÷낙폭 정렬은 수익률과 MDD가 모두 지수보다 우수한 전략이 대상입니다. 조건 1·2개는 단일 시작 시점 기준, 조건 3개 이상은 12개 시작 시점의 수익률 중앙값과 최대 MDD입니다.'
               + (' 선택 기간 수익률은 첫 번째 시작 시점의 값이며, 1년 미만은 연율로 바꾸지 않았습니다. MDD는 전체 기간 값입니다.' if yr else ''))


def _bench(m: str, L: dict, band: str, yr: tuple | None) -> tuple:
    """그래프의 지수 점 (수익률, 낙폭). 연도 구간을 골랐으면 그 기간의 수익률."""
    b = L['ix'][0]
    if not yr or not (Y := _years(m, band, _top(m), ver(m, band))):
        return tuple(b)
    i, j = (Y['years'].index(x) for x in yr)
    t = Y['ye'][i - 1] if i else 0
    return float(_rate(Y['ix'][j] - (Y['ix'][i - 1] if i else 0.), Y['ye'][j] - t)), float(b[1])


#   조건 3개 이상에서 잰 조합 수(조건 1·2개는 성적 파일에서 센다)
TESTED = {'KR': 5736007 + 88077621, 'US': 35296537 + 330584168}


def render(U, tsrc, B: dict):
    head = st.container(horizontal=True, vertical_alignment='center', gap='medium', key='fill_head')       # 2027-01-02 차니 "전략 성과 오른쪽으로 옮겨서 세로 공간 아끼자"
    head.markdown('### 전략 성과', width='content')
    mkts, bands, nfi, rec, lim = B['mkts'], B['bands'], B['nf'], B['rec'], B['lim']
    turn = B['way'] == '정기 교체'
    if turn:
        head.markdown('정기 교체', width='content')
    Ls = {}
    with st.spinner('데이터를 불러오는 중입니다'):
        for m in mkts:
            L = load(m, bands[m])
            if L is None:
                _load.clear()
                st.warning(f'{U._mn(m)} {BANDS[m][bands[m].removeprefix('t_')]} 데이터를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.')
            else:
                Ls[m] = L
    if not Ls:
        return
    mkts = list(Ls)
    conds, must, logic, od, cn, sell, txt = _pick(U, Ls, B)
    xr = (-12., 40.)
    with st.spinner('전략을 집계하는 중입니다'):
        try:
            X = {m: collect(m, bands[m], conds[m], logic, od, cn, sell, nfi, tuple(rec), xr, lim, ver_=ver(m, bands[m]), top=_top(m), yr=B['yr'], must=must[m]) for m in mkts}
        except OSError as e:
            return st.warning(f'{e}. 잠시 후 다시 시도해 주세요.')
    n = sum(x['n'] for x in X.values())
    lim = (*lim, None, None, None)[:6]
    txt = ' · '.join(x for x in (txt, f'**조건 {nfi}개**' if nfi else '', f"**{B['yr'][0]}–{B['yr'][1]}년 수익률 기준**" if B['yr'] else '',
                                  f'**연 수익률 {lim[0]}% 이상**' if lim[0] is not None else '', f'**낙폭 {lim[1]}% 이내**' if lim[1] is not None else '', f'**매도 {lim[2]}건 이상**' if lim[2] else '',
                                  f'**지수 대비 {lim[3]:+d}%p 이상**' if lim[3] is not None else '', f'**수익÷낙폭 {lim[4]:.1f}배 이상**' if lim[4] else '', f'**운용 {lim[5]}년 이상**' if lim[5] else '') if x)
    if txt:
        st.markdown(txt)
    if not n:
        st.info('조건을 충족하는 전략이 없습니다. 조건 설정 하단의 측정 범위를 확인해 주세요.')
        return
    sel = bool(any(conds.values()) or any(must.values()) or od or cn or sell or nfi or B['yr'] or any(v is not None and v != 0 for v in lim))
    pts = [a for x in X.values() for a in x['pts'] + x['best']]
    bms = {m: _bench(m, Ls[m], bands[m], B['yr']) for m in mkts}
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
                          xaxis=dict(title=f"{B['yr'][0]}–{B['yr'][1]}년 수익률 (연 %)" if B['yr'] else '연 수익률 (%)', range=[lo, hi], zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1), yaxis=dict(title='최대 낙폭 (%)', range=[ylo, 3]))
        with box:
            head.markdown(f"**{U._mn(m)}** — " + (f"표시 전략 {x['n']:,}개 중 지수 대비 우수 **{x['win']:,}개** ({x['win'] / x['n'] * 100:.1f}%) · 수익률 중앙값 {x['med']:.1f}% · {L['start'][0][:4]}–{L['meta']['end'][:4]}" if x['n'] else '해당 전략 없음'), width='stretch')
            evs.append(st.plotly_chart(U._axfit(fig), use_container_width=True, on_select='rerun', selection_mode='points', key=f"fill_scatter_{'t' if turn else ''}{m}"))
    out, m0 = sum(1 for x in X.values() for a in x['best'] if a[0] > hi), mkts[0]
    st.caption('색칠한 영역은 수익률과 MDD가 모두 지수보다 우수한 구간이며, 점을 선택하면 상세 성과가 표시됩니다. 주황은 더 높은 수익률과 더 얕은 낙폭을 함께 가진 전략이 없는 최상위 전략입니다. ' + ('정기 교체는 정해진 주기마다 조건 충족 종목으로 포트폴리오를 다시 구성하는 방식입니다. ' if turn else '수시 편입은 매주 빈자리를 조건 충족 종목으로 채우고 매도 규칙에 도달할 때까지 보유하는 방식입니다. ')
               + f"비용은 편도 {COST[m0]}를 반영했습니다. 매도 30건, 평균 5종목, 8년 미만은 제외했습니다. "
               + (f"{U._mn(m0)}에서 측정한 조합은 {Ls[m0]['meta']['tried']:,}개이며 조합마다 매매 규칙 105가지를 적용했습니다. 조건 1개는 모든 구간을, 조건 2~6개는 정해 둔 조합 목록을 매주 다시 측정합니다(가능한 모든 조합은 아님). " if turn else f"{U._mn(m0)}에서 측정한 조합은 {Ls[m0]['meta']['n'] + TESTED[m0]:,}개이며 조합마다 매매 규칙 8가지를 적용했습니다. 조건 1·2개는 전체 결과를, 조건 3개 이상은 상위 조합을 표시합니다. 조건 3개는 매매 규칙 8가지 중 5가지 이상, 조건 4개는 8가지 모두에서 지수 수익률을 상회한 조합에 조건을 하나 더해 측정했습니다. " if bands[m0] == 'all' else '조건 3개 이상은 시가총액 전체에서만 측정했습니다. ')
               + ('미국은 상장폐지 종목이 빠져 있어 성과가 과대평가될 수 있습니다. ' if m0 == 'US' else '')
               + ('S&P 500은 해당 주에 편입되어 있던 종목이 대상이며, 상장폐지 종목이 빠져 2014년 502종목 중 365종목만 포함합니다. ' if (m0, bands[m0].removeprefix('t_')) == ('US', 'x0') else '나스닥은 현재 상장 거래소 기준입니다. ' if (m0, bands[m0].removeprefix('t_')) == ('US', 'x1') else '')
               + ('비교 지수는 시장 전체 결과와 같은 지수입니다. ' if 'x' in bands[m0] else '')
               + ('지수 대비 우수는 선택 기간 수익률과 전체 기간 MDD로 판정하며, 선택 기간 이후에 시작한 전략은 제외합니다. ' if B['yr'] else '')
               + '시작이 늦은 전략은 동기간 지수와 비교합니다. 과거 성과이며 미래 수익을 보장하지 않습니다.'
               + (f' 표시 범위를 벗어난 최상위 전략이 {out}개 있습니다.' if out else ''))
    for e, m in zip(evs, mkts):
        p = (getattr(getattr(e, 'selection', None), 'points', None) or [])
        cd = next((q.get('customdata') for q in p if q.get('customdata')), None)
        cd = cd[0] if isinstance(cd, (list, tuple)) else cd
        if isinstance(cd, str) and cd.count('|') == 5:
            c, d, k, r, j, w = cd.split('|')
            _card(U, Ls[m], m, (float(c), float(d), int(k), int(r), int(j), w == 'True'))
    _table(U, Ls[mkts[0]], mkts[0], X[mkts[0]], tsrc, bands[mkts[0]], B['yr'])
