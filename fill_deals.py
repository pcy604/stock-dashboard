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
                    pos[j] = [amt / p, p, p, p, 0., tw[j], t, 0]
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
