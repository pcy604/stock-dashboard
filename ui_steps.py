# -*- coding: utf-8 -*-
"""팩터 3~5개 — 고른 조합을 그 자리에서 계산한다(2026-12-26 차니 승인). 같은 날 신호·운용 규칙까지 넓혔다.

왜: 미리 잰 결과는 평균 5종목 이상 담기는 조합뿐이고(2026-12-30), 구간을 넓히거나 규칙을 얹은 조합은 없다.
  ① 단계별: 조건을 하나씩 더할 때마다 성적이 어떻게 바뀌나 — 빼도 되는 조건이 드러난다.
  ② 하나씩 바꾸기: 나머지는 두고 한 팩터의 구간만 옮겨 본다 — 고른 구간만 홀로 높으면 우연일 수 있다.
메모리: 시장 하나만, 단추를 눌렀을 때만, 한 번에 한 사람씩 계산하고 숫자 몇 개만 남긴다(2026-12-26 한도 초과).
"""
import contextlib
import copy
import html
import json
import os
import threading
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import lab_start as LS

MAX = 5
# 2026-12-26 — 배포 서버가 이 계산 도중 멈췄다(503). 주가표를 열 때 메모리가 튀던 것을 줄이고, 여유가 없으면 계산하지 않는다.
#   서버 한도는 밖에서 볼 수 없다. 멈췄을 때와 같은 조작을 로컬에서 재니 1,149MB, 멈추지 않은 화면은 791MB 였다 → 그 사이에서 막는다.
LIMIT_MB = 1000
NEED_MB = {'US': 150, 'KR': 320}  # 주가표를 새로 열어 첫 계산을 마칠 때까지 더 드는 최고치 + 여유(12-28 무작위 36개 조합 실측 최고 118 · 273 — 나눠 계산하게 고치기 전에는 210 · 480)
MORE_MB = {'US': 60, 'KR': 150}   # 이미 열어 둔 주가표로 한 번 더 계산할 때(같은 실측 최고 44 · 141)
_HELD = {'m': None}               # 이 화면이 마지막으로 연 시장 — 시장을 바꾸면 앞의 주가표를 내려놓는다
START = {'KR': '2004-08-16', 'US': '2014-03-01'}      # 전 조합을 잴 때와 같은 날. 여기서부터 계속 돌린 뒤 보여 줄 기간만 떼어 낸다 — 저장된 성적과 똑같이 나오게(2026-12-26)
_LOCK = threading.RLock()


@contextlib.contextmanager
def turn(say):
    """한 사람의 계산 묶음을 통째로 끝낸 뒤 다음 사람. 칸마다 번갈아 돌리면 한국·미국 주가표를 매번 갈아 끼워 둘 다 안 끝난다(2026-12-26 라이브).
    run() 은 반드시 이 안에서 부른다 — 밖에서 부르면 캐시 자물쇠와 순서가 엇갈려 멈출 수 있다."""
    if not _LOCK.acquire(blocking=False):
        say('앞선 계산이 끝나면 시작합니다')
        _LOCK.acquire()
    try:
        yield
    finally:
        try:
            _tidy()
        finally:
            _LOCK.release()


def alts(EX, f: str, band, plan) -> list:
    """(첫 칸, 끝 칸) → 갈래 목록. 갈래 하나 = 모두 만족해야 하는 조건들, 갈래끼리는 '또는'. 적자 칸을 숫자 칸과 함께 고르면 두 갈래가 된다."""
    a, b = band
    x = EX._cond_of(f, a, plan)
    if a == b:
        return [x]
    if EX.bins_of(f, plan)[a][0] == 'flag':
        return [x] + alts(EX, f, (a + 1, b), plan)
    y = EX._cond_of(f, b, plan)
    if x[0]['op'] == 'pct_between':
        return [[dict(x[0], value=[x[0]['value'][0], y[0]['value'][1]])]]
    return [[c for c in x if c['op'] == '>='] + [c for c in y if c['op'] == '<']]


#   엔진에는 있지만 미리 재지 않은 규칙 — 화면에서 고르면 그 자리에서 계산한다(2026-12-26 차니 "보유 기간·불타기·손절도 고를 수 있어야").
def _hold(s, v):
    s['exit']['max_hold'] = int(v)


def _stop(s, v):
    s['exit']['stop'] = float(v)


def _pyr(s, v):
    lots = {'없음': [], '+10·20%': [10, 20], '+5·10%': [5, 10], '+20·40%': [20, 40]}[v]
    s['entry'].update(init=.5 if lots else 1.0, pyramid=[[g, .25] for g in lots])


def _mon(s, v):
    s['exposure'] = dict(s.get('exposure') or {}, months=sorted(int(x) for x in str(v).split(',')), rest=True)


def _brd(s, v):
    s['filters'] = s['filters'] + [dict(field=f'board:{v}', op='>=', value=1)]
    if v in ('KOSPI', 'KOSDAQ'):                      # 미국은 거래소를 나눠도 S&P 500 과 견준다
        s['bench'] = v


#   조건에 맞는 종목이 담을 자리보다 많을 때 무엇부터 담나(2026-12-27 차니 "RS 로만 거는 게 아니라 시총 상위·하위로도"). 그 값이 없는 종목(적자의 PER 등)은 담지 않는다.
ORDER = {'RS': ('rs', True), '시총 큰': ('marcap', True), '시총 작은': ('marcap', False), 'PER 낮은': ('per', False), 'PBR 낮은': ('pbr', False),
         'ROE 높은': ('roe', True), '신고가': ('dist_hi:52', True)}


def _ord(s, v):
    f, d = ORDER[v]
    s['rank'] = dict(field=f, desc=d)


def months(sel) -> str:
    """고른 달들 → 값 하나('1,2,…'). 다른 규칙과 달리 여러 개를 골라도 비교가 아니라 한 묶음이다. 전부 고르거나 비우면 규칙이 아니다."""
    m = sorted({int(x) for x in sel or []})
    return ','.join(map(str, m)) if 0 < len(m) < 12 else ''


EXTRA = {'max_hold': _hold, 'stop': _stop, 'pyramid': _pyr, 'months': _mon, 'board': _brd, 'order': _ord}
#   화면에서 고를 수 있는 규칙 값. 고르지 않은 규칙은 적용하지 않는다(2026-12-30 차니 "디폴트로 조건 단 하나도 두지 말고").
#   담을 종목·비중·교체 주기는 맨 위에서 따로 고른다. '시총 큰/작은' 순서도 거기 있어 여기서는 뺀다.
VALUES = {'max_pos': ['5', '10', '20', '30', '50'], 'order': [k for k in ORDER if not k.startswith('시총')], 'max_w': ['0.05', '0.1', '0.15', '0.2', '0.3'], 'pyramid': ['없음', '+5·10%', '+10·20%', '+20·40%'],
          'max_hold': ['0', '4', '8', '13', '26', '52'], 'stop': ['0', '5', '7', '10', '15', '20', '30'], 'trail': ['0', '10', '15', '20', '25', '30'], 'rs_exit': ['0', '50', '60', '70', '80'],
          'cooldown': ['0', '2', '4', '8', '13'], 'index_ma': ['0', '5', '10', '20', '40'], 'ma_entry': ['0', '5', '10', '20', '40'], 'months': [str(i) for i in range(1, 13)], 'board': ['KOSPI', 'KOSDAQ']}


def spec(EX, market: str, groups: list, rules: dict, start: str, end: str, logic: str = 'AND') -> dict:
    """조건 묶음(각 묶음 = 갈래 목록) + 직접 고른 규칙 → 명세. rules['way'] = 담을 종목·비중·교체 주기('big20-mcap-13'), 미리 잰 결과(`spec_of`)와 같은 뼈대다."""
    b = EX.base_spec(market, 'v19', start=start, end=end)
    s = dict(copy.deepcopy(b), filters=EX._mod('factor_search')._liq_filter(b), logic='')
    s = EX.free_spec(s, market, *rules['way'].split('-'))
    rules = {k: v for k, v in rules.items() if k != 'way'}
    if {'index_ma', 'months'} & set(rules):              # 지수 조건·운용월을 직접 골랐을 때만 — 지수가 약하면 새로 사지 않는 방식(보유 종목은 그대로)
        s['exposure'] = dict(copy.deepcopy(b['exposure']), index='')
    if rules:
        S = EX._mod('sweep')
        s = EX._uq()[1].apply(s, {k: next((x for x in S.SENS.get(k, []) if str(x) == str(v)), v) for k, v in rules.items() if k not in EXTRA}, (b.get('exposure') or {}).get('index') or '')
        for k in EXTRA:                                   # 처음 투입 비중과 불타기를 같이 고르면 불타기가 이긴다
            if k in rules:
                EXTRA[k](s, rules[k])
    F, n0, words = list(s['filters']), len(s['filters']), []
    for g in groups:
        ways = []
        for way in g:
            at = range(len(F), len(F) + len(way))
            F += way
            ways.append(' AND '.join(str(i + 1) for i in at))
        words.append(f"({' OR '.join(f'({w})' for w in ways)})")
    s['filters'] = F
    if words and (logic == 'OR' or any(len(g) > 1 for g in groups)):
        s['logic'] = ' AND '.join([str(i + 1) for i in range(n0)] + ['(' + (' AND ' if logic == 'AND' else ' OR ').join(words) + ')'])
    s['pct_base'] = list(range(n0))                      # 백분율 순위의 모수 = 시장 전체(늘 걸려 있는 시가총액 조건만). 저장된 성적도 같은 기준(2026-12-28)
    return s


def boarded(s: dict, b: str) -> dict:
    """저장된 전략의 명세를 상장 시장 하나로 좁힌다 — 시장별 장부를 잰 것(research 브랜치 by_board/run.py)과 같은 자리·같은 순위 기준."""
    if not b:
        return s
    s = copy.deepcopy(s)
    f = list(s['filters'])
    if s.get('logic') or not f or f[0]['field'] != 'marcap':
        raise ValueError('이 전략은 상장 시장별로 다시 계산할 수 없습니다')
    s['filters'] = f[:1] + [dict(field=f'board:{b}', op='>=', value=1)] + f[1:]
    if s.get('pct_base'):
        s['pct_base'] = [0, 1]
    if b in ('KOSPI', 'KOSDAQ'):
        s['bench'] = b
    return s


def rss_mb() -> int:
    try:
        with open('/proc/self/statm') as f:
            return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') // 2 ** 20
    except (OSError, ValueError):
        return 0


def limit_mb() -> int:
    """써도 되는 메모리. 서버(컨테이너)가 한도를 알려 주면 그보다 400MB 아래, 못 읽으면 LIMIT_MB."""
    for p in ('/sys/fs/cgroup/memory.max', '/sys/fs/cgroup/memory/memory.limit_in_bytes'):
        try:
            with open(p) as f:
                mb = int(f.read().strip()) // 2 ** 20
        except (OSError, ValueError):                 # 파일 없음 · 'max'(한도 없음)
            continue
        if 0 < mb < 64 * 1024:
            return max(LIMIT_MB, mb - 400) if mb > LIMIT_MB + 400 else min(LIMIT_MB, max(mb - 200, 0))
    return LIMIT_MB


def _sweep():
    """지금 바로 비운다. 배포해도 서버는 앞서 읽은 mem_trim 을 계속 쥐고 있다 → 새 인자를 부르면 전부 실패한다(2026-12-26 실제로 그랬다).
    옛 것·새 것 모두에 있는 이름만 쓴다."""
    import mem_trim
    mem_trim._state['at'] = 0.0
    mem_trim.trim()


def _tidy(force: bool = False):
    """계산 묶음이 끝날 때 — 중간표가 많이 쌓였으면 비운다. 한국은 조합마다 새 열을 열어 26명 뒤 750MB 까지 올랐다(2026-12-26 실측)."""
    if force or (_HELD['m'] and rss_mb() > limit_mb() * .6):
        import ui_quant as UQ
        if _HELD['m']:
            UQ._lab(_HELD['m']).slim()
        _sweep()


def room(market: str) -> bool:
    """이 시장을 계산할 메모리 여유가 있나. 주가표가 이미 올라와 있으면 계산 몫만 본다."""
    return rss_mb() + (MORE_MB if _HELD['m'] == market else NEED_MB)[market] <= limit_mb()


def _open(UQ, market: str):
    """시장을 바꾸면 앞서 연 주가표를 내려놓고 빈 메모리를 돌려준다."""
    if _HELD['m'] != market:                               # 배포로 이 파일이 새로 읽히면 _HELD 는 비지만 앞 주가표는 남아 있다 — 모를 때도 내려놓는다(2026-12-26)
        UQ._lab.clear()
        UQ._panel.clear()                                   # 다른 화면이 연 주가표까지 둘을 함께 들고 있지 않는다
        _HELD['m'] = None
        _sweep()      # 방금 했더라도 한 번 더
    if _HELD['m'] == market and not room(market):          # 여러 번 계산해 쌓인 중간표를 비우고 다시 잰다
        UQ._lab(market).slim()
        _sweep()
    for _ in range(4):                                     # 다른 사람의 화면이 다 그려지면 비는 일이 많다 — 바로 거절하지 않고 10초쯤 기다려 본다
        if room(market):
            break
        _log.clear()
        time.sleep(2.5)
        _sweep()
    if not room(market):                                   # 마지막으로 비운 뒤에도 다시 잰다
        raise MemoryError(f'지금은 서버 메모리가 부족해 계산하지 않았습니다. 잠시 뒤 다시 눌러 주세요 (사용 {rss_mb():,} / 기준 {limit_mb():,}MB)')
    P = UQ._lab(market)
    _HELD['m'] = market
    return P


def window(market: str, period: tuple, parts: list) -> tuple:
    """(첫 해, 끝 해) — 고른 팩터의 자료가 있는 해부터. 기간을 골랐으면 둘 중 늦은 해."""
    y0, y1 = period
    return max(LS.year(market, parts), y0 or 0), y1


def _years():
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'research', 'exhaustive_years.py')
    sp = importlib.util.spec_from_file_location('_yr_steps', p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


DATA = '|2026-12-30 조건 없는 측정'                       # 주가표를 바꾸면 고친다 — 저장해 둔 계산값(6시간)이 배포 뒤에도 옛 자료로 나오지 않게


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=400)
def _calc(market: str, sj: str, ver: str) -> dict:
    """명세 하나 → 연도별 조각(전략·지수). 주가표·거래내역은 남기지 않는다. 실패는 예외로 — 캐시에 남지 않게."""
    import ui_quant as UQ
    with _LOCK:
        P = _open(UQ, market)
        r = UQ.run_raw(market, json.loads(sj), P)
    Y, t, eq = _years(), r['trades'], r['equity']
    if eq is None or len(eq) < 8:
        raise ValueError('주가 자료가 모자라 계산할 수 없습니다')
    s = Y.slices(eq, t.loc[t['구분'] == '매도', '날짜'] if len(t) else [])
    ys, D = sorted(s), eq.index
    bm = r['bench'].dropna().reindex(D).ffill().bfill()
    return dict(y={c: np.array([[s[y][j] for y in ys]]) for j, c in enumerate(LS.COLS)},
                meta=dict(years=ys, bench={str(y): v[:4] for y, v in Y.slices(bm).items()}, base={str(y): str((D[D.year < y][-1:].append(D[:1]))[0])[:10] for y in ys},
                          last={str(y): str(D[D.year == y][-1])[:10] for y in ys}))


def score(q: dict, a: int, b=None) -> dict:
    """연도별 조각 → a~b 의 성적과 같은 기간의 지수. 저장된 성적(lab_real.fair)과 같은 식이다."""
    c, d, n, bc, bd = (float(x[0]) for x in LS.cut(_years(), q['y'], q['meta'], [a], None, b))
    bm = dict(BM_CAGR=bc if np.isfinite(bc) else None, BM_MDD=bd if np.isfinite(bd) else None)
    if not np.isfinite(c) or (not n and not c and not d):      # 한 번도 안 산 것은 0% 성적이 아니다 — 전에는 '수익률 0.0% · 낙폭 0.0%' 로 보였다(2026-12-26)
        return dict(CAGR=None, MDD=None, 매도=0, **bm)
    return dict(CAGR=c, MDD=d, 매도=int(n), **bm)


@st.cache_data(ttl=3600, show_spinner=False, max_entries=6)
def _log(market: str, sj: str, ver: str) -> tuple:
    import ui_quant as UQ
    with _LOCK:
        r = UQ.run_raw(market, dict(json.loads(sj), log_held=True), _open(UQ, market))
    b, e = r.get('bench'), r['equity']
    return r['trades'], e, b.dropna().reindex(e.index).ffill().bfill() if b is not None and e is not None else None, r.get('보유이력')


def trades(EX, uid: str, market: str, board: str = '') -> tuple:
    """재 둔 전략 하나를 다시 돌려 (매매 내역, 자산곡선, 같은 날짜의 지수, 주마다의 보유 종목). 두 곡선은 첫 해 바로 앞 주(성적을 재는 출발점)부터 담는다. 자료가 있는 해부터만 보인다 — 목록의 성적과 같은 기간."""
    end = str(EX._manifest_end())
    s = EX.spec_of(uid, EX.base_spec(market, 'v19', start=START[market], end=end))
    if not s:
        raise ValueError('이 전략의 조건을 되살리지 못했습니다')
    s = boarded(s, board)
    T, eq, bm, H = _log(market, json.dumps(s, ensure_ascii=False, sort_keys=True), end + DATA)
    y = LS.of_uid(uid)
    at = max(int((eq.index.year < y).sum()) - 1, 0)
    return (T[pd.to_datetime(T['날짜']).dt.year >= y] if len(T) else T), eq.iloc[at:], bm.iloc[at:] if bm is not None else None, H


def run(EX, market, groups, rules, win, end, logic='AND') -> dict:
    try:
        return score(_calc(market, json.dumps(spec(EX, market, groups, rules, START[market], end, logic), ensure_ascii=False, sort_keys=True), end + DATA), *win)
    except Exception as e:
        return {'오류': str(e) if isinstance(e, MemoryError) else f'{type(e).__name__}: {e}'[:160]}


def steps_fig(rows: list, c: str, color: str, min_sell: int, diff: bool = True):
    """rows = [(이름, 결과)] 위에서 아래로. 막대 끝에 값과 앞 단계 대비 변화를 적는다."""
    b, v = rows[-1][1].get('BM_' + c), [r[c] for _, r in rows]
    txt = [f'<b>{x:.1f}</b>' + (f' ({x - v[i - 1]:+.1f})' if i and diff else '') for i, x in enumerate(v)]
    fig = go.Figure(go.Bar(
        y=list(range(len(rows))), x=v, orientation='h', width=.62, text=txt, textposition='outside', cliponaxis=False, textfont=dict(size=12, color='#111827'),
        marker=dict(color=[color if b is not None and x > b else '#B8C0CC' for x in v], opacity=[1 if r['매도'] >= min_sell else .35 for _, r in rows], cornerradius=3),
        customdata=[[n, r['매도']] for n, r in rows], hovertemplate='%{customdata[0]}<br>%{x:.1f}% · 매도 %{customdata[1]:,}건<extra></extra>'))
    if b is not None:
        fig.add_vline(x=b, line=dict(color='#111827', width=1.5, dash='dot'), annotation_text=f'지수 {b:.1f}%', annotation_position='top',
                      annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827')))
    lo, hi = min(v + [b or 0, 0]), max(v + [b or 0, 0])
    pad = max(hi - lo, 1) * .34                                       # 막대 밖 글자 자리
    fig.update_layout(height=70 + 44 * len(rows), margin=dict(l=8, r=8, t=24, b=8), showlegend=False,
                      xaxis=dict(range=[lo - (pad if lo < 0 else 0), hi + (pad if hi > 0 else 0)], zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1),
                      yaxis=dict(tickmode='array', tickvals=list(range(len(rows))), ticktext=[n for n, _ in rows], autorange='reversed', showgrid=False))
    return fig


def verdict(rows: list, min_sell: int) -> str:
    """단계 결과를 한 줄로 — 숫자만 옮긴다."""
    a = [(n, r['CAGR'] - p['CAGR'], r['MDD'] - p['MDD'], r) for (_, p), (n, r) in zip(rows, rows[1:])]
    worse = [n for n, c, d, r in a if c <= 0 and d <= 0]
    out = [f"더했을 때 수익률과 낙폭이 모두 나아지지 않은 조건: **{', '.join(worse)}**" if worse else '모든 조건이 수익률이나 낙폭 중 하나 이상을 개선했습니다']
    if rows[-1][1]['매도'] < min_sell:
        out.append(f"⚠️ **표본 부족** — 마지막 단계의 매도가 {rows[-1][1]['매도']:,}건({min_sell}건 미만)입니다")
    return ' · '.join(out).replace('~', '\\~').replace('+ ', '')


ROLE = {'꼭 필요': ('#166534', '#DCFCE7'), '맞바꿈': ('#92400E', '#FEF3C7'), '영향 작음': ('#4B5563', '#E5E7EB'), '도움 안 됨': ('#991B1B', '#FEE2E2')}


def role(dc: float, dd: float) -> str:
    """조건을 넣어서 달라진 수익률·낙폭(%p, 클수록 좋음) → 하는 일. 기준은 화면 아래에 그대로 적는다."""
    up, down = dc >= 1 or dd >= 3, dc <= -1 or dd <= -3          # 1%p · 3%p 에 못 미치는 변화는 없는 것으로 친다
    return '맞바꿈' if up and down else '꼭 필요' if up else '도움 안 됨' if down else '영향 작음'


def roles(full: dict, drops: list) -> list:
    """[(이름, 그 조건만 뺀 성적)] → [(이름, 수익률 차이, 낙폭 차이, 하는 일)]. 뺀 쪽에 거래가 없으면 None."""
    out = []
    for n, r in drops:
        if None in (full.get('CAGR'), full.get('MDD'), r.get('CAGR'), r.get('MDD')):
            out.append((n, None, None, '비교 불가'))
        else:
            c, d = full['CAGR'] - r['CAGR'], full['MDD'] - r['MDD']
            out.append((n, c, d, role(c, d)))
    return out


def _summary(X, mk, full, drops):
    """① 한 줄 결론 + 조건마다 하는 일 (2026-12-26 차니: 세 화면을 다 넣고 쓰면서 고른다)"""
    if full.get('CAGR') is None or full.get('MDD') is None:
        return
    st.markdown('#### ① 한 줄 결론과 조건마다 하는 일')
    R = roles(full, drops)
    for box, t, c in zip(st.columns(2, gap='small'), ('연 수익률', '최대 낙폭'), ('CAGR', 'MDD')):
        b = full.get('BM_' + c)
        box.metric(f"{X['MK'][mk]} {t}", f'{full[c]:.1f}%', f'지수({b:.1f}%)보다 {full[c] - b:+.1f}%p' if b is not None else None)
    R1 = [r for r in R if r[1] is not None]
    for box, t, i in zip(st.columns(2, gap='small'), ('수익률', '낙폭'), (1, 2)):
        v = [r[i] for r in R1]
        m = max([abs(x) for x in v] + [1]) * 1.55
        fig = go.Figure(go.Bar(y=[r[0] for r in R1], x=v, orientation='h', width=.5, marker=dict(color=[X['COL'][mk] if x > 0 else X['neg'][mk] for x in v], cornerradius=4),
                               text=[f'<b>{x:+.1f}%p</b>' for x in v], textposition='outside', cliponaxis=False, hovertemplate='%{y}<br>%{x:+.1f}%p<extra></extra>'))
        fig.update_layout(height=70 + 44 * len(R1), margin=dict(l=8, r=8, t=8, b=8), showlegend=False,
                          xaxis=dict(range=[-m, m], title='← 나빠짐 · 좋아짐 →', zeroline=True, zerolinecolor='#9AA2AE'), yaxis=dict(autorange='reversed', automargin=True))
        with box:
            st.markdown(f"**이 조건을 넣어서 달라진 {t}**{X['sign_key'](mk)}", unsafe_allow_html=True)
            st.plotly_chart(X['fit'](fig), use_container_width=True, key=f'exh_role_{i}')
    pill = lambda w: f"<span style='background:{ROLE.get(w, ROLE['영향 작음'])[1]};color:{ROLE.get(w, ROLE['영향 작음'])[0]};border-radius:999px;padding:3px 10px;font-weight:700;font-size:.85rem'>{w}</span>"
    st.markdown("<div style='display:flex;flex-wrap:wrap;gap:8px 18px;margin:.1rem 0 .4rem'>" + ''.join(f'<span>{html.escape(n)} {pill(w)}</span>' for n, _, _, w in R) + '</div>', unsafe_allow_html=True)
    st.caption('조건을 하나만 뺀 성적과 비교한 차이입니다. **꼭 필요** = 좋아지기만 함 · **맞바꿈** = 하나는 좋아지고 하나는 나빠짐 · **도움 안 됨** = 나빠지기만 함 · **영향 작음** = 거의 그대로. 수익률 1%p, 낙폭 3%p 미만의 변화는 없는 것으로 봅니다.'
               + (f" ⚠️ 매도가 {full['매도']:,}건으로 적어({X['min_sell']}건 미만) 판정을 믿기 어렵습니다." if (full.get('매도') or 0) < X['min_sell'] else ''))


def _maps(X, mk):
    """② 둘씩 짝지은 색 지도 — 미리 재 둔 2개 조합을 읽기만 한다(계산 없음)."""
    F, plan = X['facs'], X['plan']
    P = [(a, b) for i, a in enumerate(F) for b in F[i + 1:]]
    st.markdown('#### ② 둘씩 짝지은 색 지도')
    st.markdown(X['sign_key'](mk), unsafe_allow_html=True)
    if len(F) > MAX:                                       # 6개면 15장이라 한 팩터를 축으로 고른 것만 그린다
        ks = {f[0]: f[1] for f in F}
        k = st.pills('기준 팩터 — 나머지와 하나씩 짝짓습니다', list(ks), default=F[0][0], format_func=ks.get, key='exh_pairbase') or F[0][0]
        a = next(f for f in F if f[0] == k)
        P = [(a, b) for b in F if b[0] != k]
    for k in range(0, len(P), 3):
        for box, (a, b) in zip(st.columns(3, gap='small'), P[k:k + 3]):
            na, nb = (len(X['EX'].bins_of(f[0], plan)) for f in (a, b))
            if na > nb:                                        # 칸이 많은 팩터를 세로로
                a, b, na, nb = b, a, nb, na
            g = X['grid']([a[0], b[0]], mk)
            g = g[g['매도'] >= X['min_sell']]
            with box:
                st.markdown(f'**{a[1]} × {b[1]}** 연 수익률 (%)')
                if not len(g):
                    st.caption(f"매도 {X['min_sell']}건 이상인 칸이 없습니다.")
                    continue
                Z = g.pivot(index='j', columns='i', values='CAGR').reindex(index=range(nb), columns=range(na))
                lab = [[X['short'](f[0], i, plan) for i in range(n)] for f, n in ((a, na), (b, nb))]
                fig = go.Figure(go.Heatmap(z=Z.to_numpy(), x=list(range(na)), y=list(range(nb)), xgap=1, ygap=1, hoverongaps=False, colorscale=X['high'](mk), showscale=False,
                                           zmin=-X['lim'](g['CAGR']), zmax=X['lim'](g['CAGR']),
                                           customdata=[[[p, q] for p in lab[0]] for q in lab[1]], hovertemplate=f'{a[1]} %{{customdata[0]}}<br>{b[1]} %{{customdata[1]}}<br>%{{z:.1f}}%<extra></extra>'))
                (x0, x1), (y0, y1) = a[2] or (0, na - 1), b[2] or (0, nb - 1)
                if a[2] or b[2]:
                    fig.add_shape(type='rect', x0=x0 - .5, x1=x1 + .5, y0=y0 - .5, y1=y1 + .5, line=dict(color='#F59E0B', width=3))
                fig.update_layout(height=320, margin=dict(l=8, r=8, t=8, b=8), plot_bgcolor='#F6F7F9', xaxis=X['axis'](a[0], plan), yaxis={**X['axis'](b[0], plan), 'title': b[1]})
                st.plotly_chart(X['fit'](fig), use_container_width=True, key=f'exh_pairmap_{a[0]}_{b[0]}')
                in_ = g[g['i'].between(x0, x1) & g['j'].between(y0, y1)]['CAGR']
                st.caption(('고른 칸 평균 ' + (f'{in_.mean():.1f}%' if len(in_) else '측정값 없음') + ' · ' if a[2] or b[2] else '') + f"전체 평균 {g['CAGR'].mean():.1f}%")
    st.caption(('주황 테두리가 지금 고른 구간입니다. ' if any(f[2] for f in F) else '') + f"두 팩터만 조건으로 쓰고 모든 칸에 같은 방법({X['way_txt']})으로 미리 측정한 성적이며, 고른 신호와 규칙은 반영하지 않습니다. 빈칸은 매도 {X['min_sell']}건 미만입니다.")


def _pair(X, mk, rows, titles, key, diff=True):
    for box, c, t in zip(st.columns(2, gap='small'), ('CAGR', 'MDD'), titles):
        with box:
            st.markdown(t)
            st.plotly_chart(X['fit'](steps_fig(rows, c, X['COL'][mk], X['min_sell'], diff)), use_container_width=True, key=f'{key}_{c}')


def render(X: dict):
    """X = 화면(ui_exhaustive)이 넘기는 것: EX · mkts · facs[(키,이름,칸)] · sigs · rules · logic · period · min_sell · plan · MK · COL · short · axis · fit · tsrc · asof

    고를 수 있는 것은 전부 계산한다(2026-12-26 차니 "무조건 돼야 해"). 구간이 '전체'인 팩터는 조건이 아니므로 빼고, 그중 하나를 구간별로 펼친다.
    """
    EX, F, MK, plan, logic = X['EX'], X['facs'], X['MK'], X['plan'], X['logic']
    st.markdown('#### 고른 조합 계산')
    D = {d[0]: d for d in EX.DIGITAL}
    wide = {k: n for k, n, b in F if b is None}
    facs = [(k, n, b, alts(EX, k, b, plan)) for k, n, b in F if b is not None]
    sigs = [(X['SIG'].get(g, g), [[dict(field=D[g][1], op=D[g][2], value=D[g][3])]]) for g in X['sigs'] if g in D]
    many = [k for k, v in X['rules'].items() if len(v) > 1]
    rules = {k: v[0] for k, v in X['rules'].items() if len(v) == 1}
    c = st.columns(2, gap='small')
    with c[0]:
        mk = X['mkts'][0] if len(X['mkts']) == 1 else st.segmented_control(
            '계산할 시장', X['mkts'], default=X['mkts'][0], format_func=MK.get, key='exh_step_mkt', label_visibility='collapsed') or X['mkts'][0]
    whole = None
    if wide:
        with c[1]:
            whole = next(iter(wide)) if len(wide) == 1 else st.segmented_control('구간별로 펼칠 팩터', list(wide), default=next(iter(wide)), format_func=wide.get, key='exh_step_wide') or next(iter(wide))
        if len(wide) > 1:
            st.caption(f"{', '.join(n for k, n in wide.items() if k != whole)} — 구간이 전체라 조건으로 작용하지 않습니다. 위에서 구간을 좁히면 조건이 됩니다.")
    comp = many[0] if many else None                      # 값을 여러 개 고른 규칙 하나를 나란히 비교한다
    fixed = dict(rules, **{k: X['rules'][k][0] for k in many[1:]})
    end = str(EX._manifest_end())
    #   모든 단계를 같은 기간으로 — 가장 늦게 시작하는 팩터에 맞춘다
    win = window(mk, X['period'], [k for k, *_ in facs] + [f'{k}:{b[0]}' for k, _, b, _ in facs if b[0] == b[1]] + [whole] * bool(whole))
    seg = lambda k, b: X['short'](k, b[0], plan) if b[0] == b[1] else f"{X['short'](k, b[0], plan).split('~')[0]}~{X['short'](k, b[1], plan).split('~')[-1]}"
    names = [f'{n} {seg(k, b)}' for k, n, b, _ in facs] + [n for n, _ in sigs]
    groups = [g for *_, g in facs] + [g for _, g in sigs]
    rule_name = ' · '.join(f"{X['rname'](k)} {X['rlab'](k, v)}" for k, v in fixed.items())
    #   단계 = 조건 없음 → 조건 하나씩 → 마지막에 운용 규칙. '하나라도 만족' 은 더할수록 넓어진다
    plus = '+ ' if logic == 'AND' else '또는 '
    steps = [('조건 없음', [], {})] + [((plus if i or logic == 'AND' else '') + n, groups[:i + 1], {}) for i, n in enumerate(names)] + ([(f'+ {rule_name}', groups, fixed)] if fixed else [])
    three = len(F) > 2 and logic == 'AND'                      # 팩터 3개부터 ①②③ 을 붙인다(조건이 둘 이상이어야 '하나를 뺀 성적' 이 있다)
    alone = names if three and len(names) > 1 else []
    runs = len(alone) + len(steps) + (len(X['rules'][comp]) if comp else 0) + (len(EX.bins_of(whole, plan)) if whole else 0)
    sig = json.dumps([X['way'], mk, X.get('board'), whole, names, X['rules'], logic, win, end], ensure_ascii=False)
    slot = st.empty()
    if st.session_state.get('exh_step_on') != sig:
        with slot.container():
            sec = (10 + int(1.3 * runs), 20 + 3 * runs) if mk == 'KR' else (4 + runs // 3, 8 + runs)
            go_ = st.button(f'계산하기 — {runs}번 계산, 약 {sec[0]}~{sec[1]}초', key='exh_step_go')
            st.caption('누르면 고른 조건과 운용 규칙 그대로 바로 계산합니다. 조건을 바꾸면 다시 눌러야 합니다.')
        if not go_:
            if three:                                          # ② 는 미리 재 둔 값이라 누르기 전에도 보여 준다
                _maps(X, mk)
            return
        st.session_state['exh_step_on'] = sig
        slot.empty()
    bd = dict({'board': X['board']} if X.get('board') else {}, way=X['way'])          # 위에서 고른 상장 시장과 방법 — 모든 단계에 똑같이 건다
    rows, cmp_, got, drops, B = [], [], [], [], EX.bins_of(whole, plan) if whole else []
    bar = st.progress(0.0, '계산하는 중…')

    def one(g, r):
        q = run(EX, mk, g, dict(r, **bd), win, end, logic)
        one.n += 1
        bar.progress(min(one.n / runs, 1.0), f'계산하는 중… {one.n}/{runs}')
        return q
    one.n = 0
    with turn(lambda t: bar.progress(0.0, t)):
        for n, g, r in steps:
            rows.append((n, one(g, r)))
            if rows[-1][1].get('오류'):
                break
        fail = next((r['오류'] for _, r in rows if r.get('오류')), None)
        if not fail and alone:
            drops = [(n, one(groups[:i] + groups[i + 1:], fixed)) for i, n in enumerate(alone)]
            fail = next((r['오류'] for _, r in drops if r.get('오류')), None)
        if not fail:
            cmp_ = [(X['rlab'](comp, v), one(groups, dict(fixed, **{comp: v}))) for v in X['rules'][comp]] if comp else []
            got = [one(groups + [[EX._cond_of(whole, i, plan)]], fixed if not comp else dict(fixed, **{comp: X['rules'][comp][0]})) for i in range(len(B))]
            fail = next((r['오류'] for r in [r for _, r in cmp_] + got if r.get('오류')), None)
        bar.empty()
    if comp == 'board' and not fail:                           # 둘을 나란히 볼 때는 같은 지수(코스피) 하나와 견준다
        k = next(r for v, (_, r) in zip(X['rules'][comp], cmp_) if v == 'KOSPI')
        cmp_ = [(n, dict(r, BM_CAGR=k['BM_CAGR'], BM_MDD=k['BM_MDD'])) for n, r in cmp_]
    if fail:
        st.session_state.pop('exh_step_on', None)              # 다시 누를 수 있게
        return st.error(f'계산하지 못했습니다 — {fail}')
    full = rows[-1][1]
    none = [n for n, r in rows if r.get('CAGR') is None or r.get('MDD') is None]
    if none:                                                   # 조건이 너무 좁아 한 종목도 안 걸린 단계 — 나머지는 그대로 보인다
        st.info(f"**{', '.join(none)}** 단계에서는 조건에 맞는 종목이 없어 거래가 없습니다.")
        rows = [x for x in rows if x[0] not in none]
    if whole and not any(r.get('매도') for r in got):
        st.info('모든 구간에서 조건에 맞는 종목이 없어 거래가 없습니다. 조건을 줄이거나 구간을 넓혀야 합니다.')
    if drops:
        _summary(X, mk, full, drops)
    if three:
        _maps(X, mk)
    if whole:
        cond = ' + '.join(names + ([rule_name] if rule_name else []) + ([f"{X['rname'](comp)} {X['rlab'](comp, X['rules'][comp][0])}"] if comp else []))
        _vary(X, mk, whole, wide[whole], got, None, 'exh_whole', f'#### {wide[whole]} 구간별' + (f' — {cond}' if cond else ''))
    if comp:
        st.markdown(f"#### {X['rname'](comp)} 비교")
        no = [n for n, r in cmp_ if r.get('CAGR') is None]
        cmp_ = [x for x in cmp_ if x[1].get('CAGR') is not None]
        if no:
            st.info(f"**{', '.join(no)}** — 조건에 맞는 종목이 없어 거래가 없습니다.")
    if cmp_:
        _pair(X, mk, cmp_, [f'**{MK[mk]} {t} (%)**' for t in ('연 수익률', '최대 낙폭')], 'exh_cmp', diff=False)
        st.markdown('- 매도 건수: ' + ' · '.join(f"{n} {r['매도']:,}" for n, r in cmp_))
    if len(rows) > 1:
        st.markdown('#### 조건을 하나씩 더했을 때')
        _pair(X, mk, rows, [f'**{MK[mk]} {t} (%)** — 괄호는 앞 단계 대비 변화' for t in ('연 수익률', '최대 낙폭')], 'exh_step')
        st.markdown('- ' + verdict(rows, X['min_sell']))
        st.markdown('- 매도 건수: ' + ' → '.join(f"{r['매도']:,}" for _, r in rows))
    note = f'위에서 고른 방법({X["way_txt"]})에 직접 고른 조건과 규칙만 더했습니다. {win[0]}년부터 {min(str(win[1] or end)[:4], end[:4])}년까지의 성적이며, 지수도 같은 기간입니다. '
    if win[0] > max(LS.BASE[mk], X['period'][0] or 0):
        note += f'고른 팩터 가운데 {win[0]}년 전에는 자료가 없는 것이 있어 모든 단계를 {win[0]}년부터 비교합니다. '
    note += '미리 측정한 결과와 같은 주가와 방식으로 계산합니다. '
    note += {'KOSPI': '', 'KOSDAQ': '비교 지수는 코스닥(배당 포함)입니다. ', None: '비교 지수는 코스피(배당 포함)입니다. ' if comp == 'board' else ''}[X.get('board') if mk == 'KR' and X.get('board') else fixed.get('board')]
    note += '하한가에 잠겨 팔지 못하는 경우도 반영했습니다. ' if mk == 'KR' else '주중에 손절가를 건너뛰어 급락한 경우도 손절가에 팔린 것으로 계산합니다. ' if {'stop', 'trail'} & set(X['rules']) else ''
    note += f"색 막대는 지수보다 나은 단계, 흐린 막대는 매도 {X['min_sell']}건 미만입니다."
    st.caption(note + (f" 값을 여러 개 고른 규칙이 둘 이상이면 {X['rname'](comp)}만 비교하고 나머지는 첫 값을 씁니다." if len(many) > 1 else ''))
    X['tsrc'](X['src'] + ' · 단위 % · 이 화면에서 계산', asof=X['asof'])

    # ② 한 팩터만 바꿔 보기
    if not facs or whole or logic != 'AND':
        return
    st.markdown('#### ' + ('③ 하나씩 움직여 보기' if three else '한 팩터만 바꿔 보기'))
    name = {k: n for k, n, *_ in facs}
    size = {k: len(EX.bins_of(k, plan)) for k in name}
    ALL = '모두'
    pick = st.pills('바꿔 볼 팩터', list(name) + ([ALL] if len(name) > 1 else []), format_func=lambda k: name.get(k, f'모두 ({sum(size.values())}번 계산)'), key='exh_step_vary', label_visibility='collapsed')
    if not pick:
        return st.caption('팩터를 하나 누르면 나머지 조건은 그대로 두고 그 팩터의 구간만 옮겨 가며 계산합니다(미국 약 10초, 한국 약 30초~1분).')
    todo = list(name) if pick == ALL else [pick]
    bar, done, res = st.progress(0.0, '계산하는 중…'), 0, {}
    tot = sum(size[k] for k in todo)
    with turn(lambda t: bar.progress(0.0, t)):
        for f in todo:
            rest = [g for k, *_, g in facs if k != f] + [g for _, g in sigs]
            res[f] = []
            for i in range(size[f]):
                res[f].append(run(EX, mk, [[EX._cond_of(f, i, plan)]] + rest, dict(fixed, **bd), win, end))
                done += 1
                bar.progress(done / tot, f'계산하는 중… {done}/{tot}')
    bar.empty()
    bad = next((r['오류'] for g in res.values() for r in g if r.get('오류')), None)
    if bad:                                              # 조용히 빈 칸으로 두지 않는다
        st.error(f'일부 구간을 계산하지 못했습니다 — {bad}')
    for f, got in res.items():
        _vary(X, mk, f, name[f], got, next(b for k, _, b, _ in facs if k == f), f'exh_vary_{f}', f'**{name[f]}만 옮겼을 때**' if len(res) > 1 else '')


def _vary(X, mk, f, name, got, band, key, head=''):
    if head:
        st.markdown(head.replace('~', '\\~'))
    for box, c, t in zip(st.columns(2, gap='small'), ('CAGR', 'MDD'), ('연 수익률', '최대 낙폭')):
        with box:
            st.markdown(f"**{X['MK'][mk]} {t} (%)**")
            st.plotly_chart(X['fit'](vary_fig(got, c, X['COL'][mk], X['min_sell'], band, X['axis'](f, X['plan']),
                                              [X['short'](f, i, X['plan']) for i in range(len(got))], name)), use_container_width=True, key=f'{key}_{c}')
    st.caption(('배경이 칠해진 자리가 지금 고른 구간입니다. ' if band else '') + f"양옆 구간까지 함께 높아야 경향이고, 한 구간만 홀로 높으면 우연일 수 있습니다. 매도 {X['min_sell']}건 미만인 구간은 흐리게 표시하고, 거래가 없는 구간은 비워 둡니다.")


def vary_fig(got: list, c: str, color: str, min_sell: int, band: tuple, axis: dict, labels: list, name: str):
    ok = [(i, r) for i, r in enumerate(got) if r.get(c) is not None and r.get('매도')]
    b = next((r['BM_' + c] for r in got if r.get('BM_' + c) is not None), None)
    fig = go.Figure(go.Bar(x=[i for i, _ in ok], y=[r[c] for _, r in ok], width=.78,
                           marker=dict(color=[color if b is not None and r[c] > b else '#B8C0CC' for _, r in ok], opacity=[1 if r['매도'] >= min_sell else .35 for _, r in ok], cornerradius=3),
                           customdata=[[labels[i], r['매도']] for i, r in ok], hovertemplate=f'{name} %{{customdata[0]}}<br>%{{y:.1f}}% · 매도 %{{customdata[1]:,}}건<extra></extra>'))
    if band:
        fig.add_vrect(x0=band[0] - .5, x1=band[1] + .5, fillcolor='#F59E0B', opacity=.16, line_width=0, layer='below')
    if b is not None:
        fig.add_hline(y=b, line=dict(color='#111827', width=1.5, dash='dot'), annotation_text=f'지수 {b:.1f}%', annotation_position='top right' if c == 'CAGR' else 'bottom right',
                      annotation=dict(bgcolor='rgba(255,255,255,0.88)', font=dict(size=11, color='#111827')))
    fig.update_layout(height=260, margin=dict(l=8, r=8, t=14, b=8), showlegend=False, xaxis=axis, yaxis=dict(zeroline=True, zerolinecolor='#9AA2AE', zerolinewidth=1))
    return fig
