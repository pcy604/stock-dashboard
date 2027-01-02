# -*- coding: utf-8 -*-
"""수시 편입 전략 하나의 매매 내역(2027-01-01 차니 "행 더블클릭해도 상세 매매내역이 안 뜨는데?").

성적은 수백만 개를 미리 재 두었지만 매매 기록은 저장하지 않았다. 고른 전략 하나만 그 자리에서 다시 돌려 기록을 만든다.
계산 순서는 research/lab_rules/simh.py 의 sim 과 한 줄씩 같다(사이트 서버에는 numba 가 없어 파이썬으로 옮겼다). 둘이 같은지는 tests/test_fill_deals.py 가 본다.
입력 = quant-panel 릴리스의 lab_deal_<시장>_<0|1>_<판>.zip (research/lab_rules/deal.py, 1 = 시총 하한 없음 — 시총 구간을 고른 전략용).
"""
from __future__ import annotations

import json
import zlib

import numpy as np
import pandas as pd

TRAIL, HOLD, COOL, MW, CNT = (0, 10, 15, 20, 25, 30), (0, 4, 8, 13, 26, 52), (0, 2, 4, 8, 13), (1., .05, .1, .15, .2, .3), (0, 5, 10, 20, 30, 50)
PYR = ((), (5, 10), (10, 20), (20, 40))
PY = 52.1775


class Data:
    """압축을 푼 폴더. 주가는 디스크에 둔 채 거래한 종목만 읽는다."""

    def __init__(self, d: str):
        self.d, self.meta = d, json.load(open(f'{d}/deal.json', encoding='utf-8'))
        for k in ('U', 'od', 'band', 'bl', 'dead', 'O', 'C', 'L', 'F', 'ix'):
            setattr(self, k, np.load(f'{d}/{k}.npy', mmap_mode='r'))
        self.st, self.mo, self.fd = (np.load(f'{d}/{k}.npy') for k in ('st', 'mo', 'fd'))
        self.fi = {(int(t), int(j)): (int(a), int(b)) for t, j, a, b in np.load(f'{d}/fi.npy')}
        self.D = self.meta['D']
        self.W, self.N = len(self.D), self.meta['n']

    def row(self, i: int) -> np.ndarray:
        o, n = self.meta['A'][i]
        if not n:
            raise ValueError('이 조건의 자료가 없습니다')
        with open(f'{self.d}/A.bin', 'rb') as f:
            f.seek(o)
            return np.frombuffer(zlib.decompress(f.read(n)), 'uint64').reshape(self.U.shape)


def rule(X: Data, items: list, orr: bool, way, band: str = '') -> tuple:
    """조건 묶음 → (주마다 담을 수 있는 종목 표, 규칙 칸). core3.py 의 spec3·measure 와 같다."""
    r = [0] * 16
    r[4] = r[14] = -1
    mk, seen = None, False
    for c, (k, a, b) in enumerate(items):
        if k == 'C':
            x = X.row(a)
            mk = x if mk is None else (mk | x if orr and c == 1 else mk & x)
        elif k == 'S':
            if seen:
                r[14], r[15] = a, b
            else:
                r[4], r[5] = a, b
            seen = True
        elif k == 'R':
            r[a] = b
        else:
            r[13] |= a
    bits = np.unpackbits((np.asarray(X.U) if mk is None else mk).view('uint8'), axis=1, bitorder='little')[:, :X.N].astype(bool)
    if band:
        bits &= np.unpackbits(X.band[X.meta['bands'].index(band)], axis=1, bitorder='little')[:, :X.N].astype(bool)
    r[0], r[1], r[2], r[3] = way[0], way[1], 0, 0
    r[way[2]] = way[3]
    return bits, r


def _lock(d, stop):
    late = False
    for o, h, l, c, dn in d.tolist():
        if not (o > 0 and h > 0 and l > 0):
            continue
        if late or l <= stop:
            if h <= l * 1.0001 and dn > 0:
                late = True
                continue
            return min(o, stop) if late or not dn > 0 else c
    return float(d[-1, 3])


def run(X: Data, bits: np.ndarray, r: list, s0: int, held: list | None = None, trip: list | None = None) -> tuple:
    """(매매 기록, 주마다의 자산). s0 주 전에는 사지 않는다. held 를 주면 주마다의 보유 종목을, trip 을 주면 종목마다 처음 산 때부터 다 판 때까지를 한 줄씩 적는다."""
    od, D, W, N, st_, cost = X.od[r[0]], X.D, X.W, X.N, X.st, X.meta['cost']
    S = len(st_)
    nmax, gs, ga, tr, mh, cd = CNT[r[1]], r[4], r[5], TRAIL[r[7]], HOLD[r[9]], COOL[r[10]]
    py, mw, off, g2, a2 = PYR[r[11]], MW[r[12]], r[13], r[14], r[15]
    px_ = {}

    def q(j):                                                # 시가·종가·저가·평가값·가격 끊김
        if j not in px_:
            px_[j] = [getattr(X, k)[j].tolist() for k in ('O', 'C', 'L', 'F')] + [(X.dead[:, j >> 3] >> (j & 7) & 1).tolist()]
        return px_[j]

    def on(g, t):
        return bool(st_[g, t]) if g < S else not st_[g - S, t]

    def hit(g, t, j):
        b = g if g < S else g - S
        v = bool(X.bl[b, t, j >> 3] >> (j & 7) & 1) if b < 4 else bool(st_[b, t])
        return v if g < S else not v

    def barred(t, j):
        return (gs >= 0 and ga == 1 and hit(gs, t, j)) or (g2 >= 0 and a2 == 1 and hit(g2, t, j))

    pos, act, aw, cool, log = {}, {}, {}, {}, []             # pos[j] = [수량, 평단, 첫 매수가, 최고가, 손절선, 목표 비중, 산 주, 추가 매수 횟수]
    picks, cash, Ep, prev = [], 1., 1., 1.
    eq = np.ones(W)
    sn = f'고점 대비 -{tr}%'

    def first(p):                                            # 산 주부터 걸리는 기준가. 2027-01-02 전에 잰 성적(표시 없음)은 산 다음 주부터 걸었다
        return p * (1 - tr / 100) if tr > 0 and X.meta.get('first') else 0.

    def put(t, j, side, px, w, why, ret=None):
        log.append(dict(날짜=D[t], 종목=X.meta['name'][j], 코드=X.meta['sym'][j], 구분=side, 가격=px, 금액비중=round(w * 100, 2), 사유=why, 수익률=None if ret is None else round(ret * 100, 1)))

    book = {}                                                # 지금 들고 있는 종목의 한 줄. 금액은 처음 자산 = 1

    def sold(t, j, px, got, why):
        b = book.pop(j)
        trip.append({**b, '매도 주': D[t], '매도가': px, '회수': got, '사유': why, '주수': t - b.pop('t')})

    for t in range(W):
        need = sum(aw[j] for j in picks if act.get(j, (0,))[0] >= 3 and q(j)[0][t] > 0)
        for j in [j for j in pos if act.get(j, (0,))[0] == 1]:
            p, x = q(j)[0][t], pos[j]
            if p > 0:
                cash += x[0] * p * (1 - cost)
                put(t, j, '매도', p, x[0] * p / Ep, act[j][1], p / x[1] - 1)
                if trip is not None:
                    sold(t, j, p, x[0] * p * (1 - cost), act[j][1])
                del pos[j], act[j]
                cool[j] = t + cd
        need *= Ep * (1 + cost)
        sc = min(1., cash / need) if need > 0 else 1.
        for ph in (5, 4):
            for j in picks:
                if act.get(j, (0,))[0] != ph:
                    continue
                del act[j]
                p = q(j)[0][t]
                if not p > 0:
                    continue
                amt = min(aw[j] * Ep * sc, cash / (1 + cost))
                if amt <= Ep * 1e-4:
                    continue
                cash -= amt * (1 + cost)
                if j in pos:
                    x = pos[j]
                    x[1] = (x[1] * x[0] + amt) / (x[0] + amt / p)
                    x[0] += amt / p
                    x[7] += ph == 5
                else:
                    pos[j] = [amt / p, p, p, p, first(p), tw[j], t, 0]
                if trip is not None:
                    if ph == 5:
                        book[j]['추가'] += amt * (1 + cost)
                        book[j]['추가 횟수'] += 1
                    else:
                        book[j] = {'t': t, '종목': X.meta['name'][j], '코드': X.meta['sym'][j], '매수 주': D[t], '매수가': p, '매수': amt * (1 + cost), '비중': amt / Ep * 100, '추가': 0., '추가 횟수': 0}
                put(t, j, '불타기' if ph == 5 else '매수', p, amt / Ep, '상승 시 추가 매수' if ph == 5 else '조건 충족')
        picks, v = [], cash
        for j in list(pos):
            x, (o, c, l, f, dead) = pos[j], q(j)
            if x[4] > 0 and l[t] <= x[4]:
                a, b = X.fi.get((t, j), (0, 0))
                p = _lock(X.fd[a:b], x[4]) if b > a else min(o[t], x[4]) if o[t] > 0 else x[4]
                why = sn
            elif c[t] > 0:
                x[3] = max(x[3], c[t])
                if tr > 0:
                    x[4] = max(x[4], x[3] * (1 - tr / 100))
                v += x[0] * f[t]
                continue
            elif dead[t]:
                p, why = f[t], '가격 끊김(상장폐지 등)'
            else:
                v += x[0] * f[t]
                continue
            cash += x[0] * p * (1 - cost)
            v += x[0] * p * (1 - cost)
            put(t, j, '매도', p, x[0] * p / Ep, why, p / x[1] - 1)
            if trip is not None:
                sold(t, j, p, x[0] * p * (1 - cost), why)
            del pos[j]
            act.pop(j, None)
            if why == sn:
                cool[j] = t + cd
        eq[t] = v
        if held is not None and v > 1e-9:
            for j, x in pos.items():
                f = q(j)[3][t]
                held.append((D[t], X.meta['name'][j], X.meta['sym'][j], x[0] * f / v * 100, (f / x[1] - 1) * 100, D[x[6]]))
        if v <= 1e-9:
            eq[t:] = 1e-9
            break
        if t + 1 >= W:
            break
        Ep, tgt, why = v, 1., '시장 조건에 따른 현금화'
        if gs >= 0 and ga > 1 and on(gs, t):
            tgt = .5 if ga == 2 else 0.
        if g2 >= 0 and a2 > 1 and on(g2, t):
            tgt = min(tgt, .5 if a2 == 2 else 0.)
        if off >> (int(X.mo[t]) - 1) & 1:
            tgt, why = 0., '현금 보유 기간'
        for j in pos:
            if j in act:
                if tgt > 0:
                    del act[j]                               # 거래정지로 못 판 종목은 다시 판단한다
                else:
                    continue
            if mh and t - pos[j][6] >= mh - 1:
                act[j] = (1, f'{mh}주 보유')
            elif tgt <= 0:
                act[j] = (1, why)
        if tgt <= 0:
            continue
        for j in pos if py else ():
            x, c = pos[j], q(j)[1][t]
            if j not in act and c > 0 and x[7] < len(py) and (c / x[2] - 1) * 100 >= py[x[7]] and not barred(t, j):
                w = min(.25 * x[5], min(x[5], mw) - x[0] * c / v)
                if w > .001:
                    act[j], aw[j] = (5,), w
                    picks.append(j)
        room = nmax - sum(act.get(j, (0,))[0] != 1 for j in pos)
        if room <= 0 or t < s0:
            continue
        o = np.asarray(od[t])
        o = o[o >= 0]
        tw, n = {}, 0
        for j in o[bits[t, o]].tolist():
            if j in pos or cool.get(j, -1) > t or barred(t, j):
                continue
            act[j], tw[j] = (4,), min(tgt / nmax, mw)
            aw[j] = tw[j] * (.5 if py else 1.)
            picks.append(j)
            n += 1
            if n >= room:
                break
    if trip is not None:                                     # 아직 팔지 않은 종목은 마지막 주 값으로(매도 비용은 아직 내지 않았다)
        for j in list(book):
            f = q(j)[3][W - 1]
            sold(W - 1, j, f, pos[j][0] * f, '보유 중')
    return log, eq


def score(eq: np.ndarray, s0: int) -> tuple:
    """(연 수익률 %, 최대 낙폭 %)"""
    e = eq[s0:]
    return ((e[-1] / e[0]) ** (PY / (len(e) - 1)) - 1) * 100, float((e / np.maximum.accumulate(e) - 1).min() * 100)


def deals(X: Data, items: list, orr: bool, way, s0: int, band: str = '', held: list | None = None, trip: list | None = None) -> tuple:
    bits, r = rule(X, items, orr, way, band)
    T, eq = run(X, bits, r, s0, held, trip)
    return pd.DataFrame(T, columns=['날짜', '종목', '코드', '구분', '가격', '금액비중', '사유', '수익률']), pd.Series(eq[s0:], index=pd.to_datetime(X.D[s0:])), score(eq, s0)


def view(X: Data, items: list, orr: bool, way, s0: int, band: str = '') -> tuple:
    """화면용 (매매 내역, 자산, 같은 주의 지수, 주마다의 보유 종목, 종목별 처음 매수~매도). 마지막 표의 금액은 시작 자산 = 100."""
    h, g = [], []
    T, eq, _ = deals(X, items, orr, way, s0, band, h, g)
    H = pd.DataFrame(h, columns=['주', '종목', '코드', '비중', '수익률', '산 주'])
    H['주'] = pd.to_datetime(H['주'])
    return T, eq, pd.Series(np.asarray(X.ix, float)[s0:], index=eq.index), H, trips(g)


def trips(g: list) -> pd.DataFrame:
    G = pd.DataFrame(g, columns=['종목', '코드', '매수 주', '매수가', '매수', '비중', '추가', '추가 횟수', '매도 주', '매도가', '회수', '사유', '주수'])
    G[['매수', '추가', '회수']] *= 100
    G['손익'] = G['회수'] - G['매수'] - G['추가']
    G['수익률'] = G['손익'] / (G['매수'] + G['추가']) * 100
    return G.sort_values(['매도 주', '매수 주'], ascending=False, kind='stable').reset_index(drop=True)


# ── 정기 교체(2027-01-02 차니 "정기 교체도 수시 편입 UI 기준으로") ─────────────────
#   정해진 주마다 조건에 맞는 종목으로 다시 짜고 비중을 맞춘다. 그 사이에는 사고팔지 않는다. 계산 순서는 research/lab_rules/turn.py 의 sim 과 같다(종목마다 돌지 않고 한 주를 한꺼번에 계산한다).
THOLD = ((0, 0), (0, 10), (0, 20), (0, 50), (1, 10), (1, 20), (1, 50))       # (0 시총 큰 순 1 작은 순, 종목 수 0 = 전부)
TEV = (1, 4, 13, 26, 52)
TWAYS = [(h, w, e) for h in range(7) for w in range(3) for e in range(5)]     # 편입 범위 × 비중(같은 금액·시총·시총×모멘텀) × 교체 주기


TERM = ((2001, 2008, 2000), (2009, 2016, 2008), (2017, 2020, 2016), (2021, 2024, 2020), (2025, 2028, 2020))       # 미국 대통령 (첫해, 끝해, 빼는 수). 2025년은 두 번째 임기라 5년차


def tenure(y: int) -> int:
    """그해 미국 대통령의 재임 연차(재선이면 5~8). 표에 없는 해는 멈춘다 — 새 임기가 시작되면 TERM 에 적는다."""
    return next(y - c for a, b, c in TERM if a <= y <= b)


def cycle_years(t: str, a: int, b: int) -> list:
    """'홀수해'·'미 대통령 임기 2년차'·'미 대통령 재임 6년차 외' 가 a~b 년 가운데 어느 해인지. 주기 신호가 아니면 빈 목록."""
    if t in ('홀수해', '짝수해'):
        return [y for y in range(a, b + 1) if y % 2 == (t == '홀수해')]
    if not t.startswith('미 대통령 '):
        return []
    k, f = int(t.split('년차')[0][-1]), tenure if '재임' in t else lambda y: (y - 2001) % 4 + 1
    return [y for y in range(a, b + 1) if (f(y) == k) != t.endswith(' 외')]


def momentum(C: np.ndarray, un: np.ndarray) -> np.ndarray:
    """종목별 모멘텀 점수 [주, 종목]. 12개월 상승률(최근 1개월 제외)을 주간 변동성으로 나눠 그 주 대상 종목 안에서 표준화하고, 양수면 1+z 음수면 1/(1−z). 이력이 모자라면 1."""
    c = pd.DataFrame(np.where(C > 0, C, np.nan).astype(float))
    f = c.ffill(limit=4)
    x = ((f.shift(4) / f.shift(52) - 1) / f.pct_change(fill_method=None).rolling(52, min_periods=45).std()).to_numpy()
    x = np.where(un & np.isfinite(x), x, np.nan)
    n = np.isfinite(x).sum(1, keepdims=True)
    x0 = np.nan_to_num(x)
    mu = x0.sum(1, keepdims=True) / np.maximum(n, 1)
    sd = np.sqrt(np.where(np.isfinite(x), (x0 - mu) ** 2, 0).sum(1, keepdims=True) / np.maximum(n, 1))
    q = np.clip((x - mu) / np.maximum(sd, 1e-12), -3, 3)
    with np.errstate(divide='ignore', invalid='ignore'):
        g = np.where(q > 0, 1 + q, 1 / (1 - np.minimum(q, 0)))
    return np.where(np.isfinite(q) & (n >= 2), g, 1.)


def turn(X: Data, items: list, w, s0: int, band: str = '') -> tuple:
    """(매매 기록, 주마다의 자산, 주마다의 보유, 종목별 처음 매수~다 판 때)."""
    bits, _ = rule(X, items, False, (0, 1, 7, 0), band)
    (small, nmax), wt, R = THOLD[w[0]], w[1], TEV[w[2]]
    W, N, D, cost = X.W, X.N, X.D, X.meta['cost']
    O, C, F = (np.ascontiguousarray(getattr(X, k)).T.astype(float) for k in 'OCF')
    dead = np.unpackbits(np.asarray(X.dead), axis=1, bitorder='little')[:, :N].astype(bool)
    V = None
    if wt:
        V = np.nan_to_num(np.load(f'{X.d}/M.npy', mmap_mode='r').astype(float))
        if wt == 2:
            un = np.unpackbits(np.asarray(X.U).view('uint8'), axis=1, bitorder='little')[:, :N].astype(bool)
            if band:
                un &= np.unpackbits(X.band[X.meta['bands'].index(band)], axis=1, bitorder='little')[:, :N].astype(bool)
            V = V * momentum(C, un)
    nm, sy = np.array(X.meta['name'], object), np.array(X.meta['sym'], object)
    u, av, t0 = np.zeros(N), np.zeros(N), np.zeros(N, int)
    buy, add, got, na, w0, p0 = (np.zeros(N) for _ in range(6))            # 처음 산 금액 · 더 산 금액 · 덜어 판 금액 · 더 산 횟수 · 처음 비중 · 처음 산 값
    cash, Ep, plan, wait = 1., 1., None, np.zeros(N, bool)
    eq, log, H, G = np.ones(W), [], [], []

    def out(t, j, px, why):
        nonlocal cash
        if not len(j):
            return
        amt = u[j] * px
        cash += float((amt * (1 - cost)).sum())
        log.append(pd.DataFrame({'날짜': D[t], '종목': nm[j], '코드': sy[j], '구분': '매도', '가격': px, '금액비중': np.round(amt / Ep * 100, 2), '사유': why, '수익률': np.round((px / av[j] - 1) * 100, 1)}))
        end(t, j, px, amt * (1 - cost), why)
        u[j] = 0.
        wait[j] = False

    def end(t, j, px, amt, why):
        G.append(pd.DataFrame({'종목': nm[j], '코드': sy[j], '매수 주': [D[i] for i in t0[j]], '매수가': p0[j], '매수': buy[j], '비중': w0[j], '추가': add[j], '추가 횟수': na[j].astype(int), '매도 주': D[t], '매도가': px, '회수': got[j] + amt, '사유': why, '주수': t - t0[j]}))

    for t in range(W):
        o = O[t]
        up = o > 0
        if plan is None and wait.any():                      # 거래정지로 못 판 종목 — 풀린 주의 시가에
            j = np.flatnonzero(wait & up & (u > 0))
            out(t, j, o[j], '교체(거래 재개)')
        if plan is not None:
            pk, tw = plan
            drop = u > 0
            drop[pk] = False
            wait[:] = drop & ~up
            j = np.flatnonzero(drop & up)
            out(t, j, o[j], '교체')
            j = pk[(tw < 0) & up[pk] & (u[pk] > 0)]           # 덜기
            if len(j):
                cut = np.maximum(0., u[j] * o[j] + tw[(tw < 0) & up[pk] & (u[pk] > 0)] * Ep)
                u[j] -= cut / o[j]
                got[j] += cut * (1 - cost)
                cash += float(cut.sum()) * (1 - cost)
            g = (tw > 0) & up[pk]
            j, x = pk[g], tw[g]
            need = float(x.sum()) * Ep * (1 + cost)
            amt = x * Ep * (min(1., cash / need) if need > 0 else 1.)
            g = amt > Ep * 1e-4
            j, amt = j[g], amt[g]
            cash -= float(amt.sum()) * (1 + cost)
            new = u[j] <= 0
            a, m = j[~new], amt[~new]
            av[a] = (av[a] * u[a] + m) / (u[a] + m / o[a])
            add[a] += m * (1 + cost)
            na[a] += 1
            a, m = j[new], amt[new]
            av[a] = p0[a] = o[a]
            buy[a], add[a], got[a], na[a], w0[a], t0[a] = m * (1 + cost), 0., 0., 0, m / Ep * 100, t
            u[j] += amt / o[j]
            if len(a):
                log.append(pd.DataFrame({'날짜': D[t], '종목': nm[a], '코드': sy[a], '구분': '매수', '가격': o[a], '금액비중': np.round(m / Ep * 100, 2), '사유': '조건 충족', '수익률': np.nan}))
            plan = None
        j = np.flatnonzero((u > 0) & dead[t])
        out(t, j, F[t, j], '가격 끊김(상장폐지 등)')
        j = np.flatnonzero(u > 0)
        val = u[j] * F[t, j]
        v = eq[t] = cash + float(val.sum())
        if t >= s0 and len(j):
            H.append(pd.DataFrame({'주': D[t], '종목': nm[j], '코드': sy[j], '비중': val / v * 100, '수익률': (F[t, j] / av[j] - 1) * 100, '산 주': [D[i] for i in t0[j]]}))
        if t + 1 >= W:
            break
        if t < s0 or (t - s0) % R:
            continue
        q = np.asarray(X.od[0][t])
        q = q[q >= 0]
        q = q[bits[t, q]]
        q = (q[::-1] if small else q)[:nmax or None]
        x = np.ones(len(q)) if not wt else V[t, q]
        x = x / x.sum() if len(q) else x
        cur = np.where(u[q] > 0, u[q] * np.nan_to_num(C[t, q]) / v, 0.)
        plan = (q, np.where(u[q] > 0, np.where(cur > x, -x, x - cur), x))
        Ep = v
    j = np.flatnonzero(u > 0)                                # 아직 팔지 않은 종목은 마지막 주 값으로
    end(W - 1, j, F[W - 1, j], u[j] * F[W - 1, j], '보유 중')
    cat = lambda q, c: pd.concat(q, ignore_index=True) if q else pd.DataFrame(columns=c)
    T = cat(log, ['날짜', '종목', '코드', '구분', '가격', '금액비중', '사유', '수익률'])
    return T, eq, cat(H, ['주', '종목', '코드', '비중', '수익률', '산 주']), G


def view_turn(X: Data, items: list, w, s0: int, band: str = '') -> tuple:
    """화면용 — view 와 같은 꼴."""
    T, eq, H, G = turn(X, items, w, s0, band)
    H['주'] = pd.to_datetime(H['주'])
    e = pd.Series(eq[s0:], index=pd.to_datetime(X.D[s0:]))
    return T, e, pd.Series(np.asarray(X.ix, float)[s0:], index=e.index), H, trips(pd.concat(G, ignore_index=True))
