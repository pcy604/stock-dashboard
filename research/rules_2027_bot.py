# -*- coding: utf-8 -*-
"""실제 봇과 같은 손절로 다시 재기 — 매일 종가로 고점·손절선을 보고, 걸리면 **다음 거래일 시가**에 판다(live/bot.decide).
엔진(quant_engine)은 주중 저가가 손절선에 닿으면 그 가격에 판다고 가정한다. 손절만 바꾸고 나머지는 같다.
일봉 = GitHub Release kr-bulk 의 px-YYYY.parquet(거래소 일봉)을 그 주 패널 종가에 맞춰 수정주가로 바꾼 것.

  python research/rules_2027_bot.py <px 폴더> [RULES_STOP=touch 일 때 결과 이름]  → results/rules_2027_bot.json (사전 등록 '실전과의 차이' 항목 · 판정 기준은 같은 것을 쓴다)"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

import rules_2027 as R

O5 = C5 = L5 = None
TOUCH = os.environ.get('RULES_STOP') == 'touch'              # 비교용: 증권사 조건주문처럼 장중에 닿으면 그 가격에 판다(고점은 매일 종가)
WPEAK = os.environ.get('RULES_PEAK') == 'week'               # 비교용: 고점을 매일 종가 대신 주 마지막 종가로만 올린다(판정·체결은 봇과 같다)


def build(folder):
    """(주 × 요일 5 × 종목) 수정 시가·종가. 주중 액면분할 등으로 패널 주봉 시가와 2% 넘게 어긋나는 주는 비운다(그 주는 엔진 방식)."""
    P = R.P; T, N = len(P.dates), len(P.syms)
    o, c, l = (np.full((T, 5, N), np.nan, 'float32') for _ in range(3))
    wk = {d: i for i, d in enumerate(P.dates)}; sj = pd.Series(np.arange(N), index=[str(s) for s in P.syms])
    for f in sorted(glob.glob(os.path.join(folder, 'px-*.parquet'))):
        d = pd.read_parquet(f, columns=['Code', 'Open', 'Low', 'Close', 'Date']); d = d[d.Code.isin(sj.index)]
        t = (d.Date - pd.to_timedelta(d.Date.dt.weekday, unit='D')).map(wk); k = t.notna() & (d.Date.dt.weekday < 5)
        d, t = d[k], t[k].astype(int).to_numpy(); w, j = d.Date.dt.weekday.to_numpy(), sj[d.Code].to_numpy()
        o[t, w, j] = d.Open.where(d.Open > 0).to_numpy('float32'); c[t, w, j] = d.Close.where(d.Close > 0).to_numpy('float32')
        l[t, w, j] = d.Low.where(d.Low > 0).to_numpy('float32')
    first, last = np.full((T, N), np.nan), np.full((T, N), np.nan)
    for w in range(5):
        first = np.where(np.isnan(first), o[:, w], first); last = np.where(np.isfinite(c[:, w]), c[:, w], last)
    k = P.base('close').to_numpy() / last; po = P.base('open').to_numpy()
    good = np.abs(first * k / po - 1) <= 0.02
    use = np.asarray(P.dates >= R.START); have = np.isfinite(P.base('close').to_numpy()[use]) & np.isfinite(po[use]) & (P.base('marcap').to_numpy()[use] >= 1e11)
    print(f'일봉과 패널이 맞는 비율(시총 1,000억+ · 종목·주) {100 * good[use][have].mean():.2f}%', flush=True)
    k = np.where(good, k, np.nan)[:, None, :].astype('float32')
    return o * k, c * k, l * k


def engine():
    import types
    src = open('quant_engine.py', encoding='utf-8').read()
    a = "closed, dpx = _daily_walk(t, j, p)"
    assert src.count(a) == 1
    src = src.replace(a, "closed, dpx = _bot_stop(t, j, p, tr_l)")
    # 지난 금요일 종가로 이미 걸린 종목은 새 주 첫 시가에 판다. 일봉이 없는 주는 (False, None) → 엔진 방식
    fn = '''
def _bot_stop(t, j, p, tr_l):
    o, c = O5[t, :, j], C5[t, :, j]
    if not np.isfinite(c).any():
        return False, None
    for w in range(5):
        if p.get('flag') and np.isfinite(o[w]):
            return True, float(o[w])
        if TOUCH and p['stop'] and np.isfinite(o[w]) and L5[t, w, j] <= p['stop']:
            return True, float(min(o[w], p['stop']))
        if np.isfinite(c[w]):
            if not WPEAK or not np.isfinite(c[w + 1:]).any():
                p['peak'] = max(p['peak'], float(c[w]))
            for th, trl in tr_l:
                if (p['peak'] / p['entry'] - 1) * 100 >= th:
                    p['stop'] = max(p['stop'], p['peak'] * (1 - trl / 100))
            if not TOUCH and p['stop'] and c[w] <= p['stop']:
                p['flag'] = True
    return False, 0.0
'''
    m = types.ModuleType('qe_bot'); m.__dict__.update(__file__='quant_engine.py', O5=O5, C5=C5, L5=L5, TOUCH=TOUCH, WPEAK=WPEAK)
    exec(compile(src + fn, 'qe_bot', 'exec'), m.__dict__)
    return m


def main(folder):
    global O5, C5, L5
    R.load(); O5, C5, L5 = build(folder)
    R.Q = engine()                                          # rules_2027.run 이 쓰는 엔진만 바꾼다
    R.CKPT = os.environ.get('RULES_CKPT_BOT', 'results/_rules_2027_bot_ckpt.jsonl')
    V = R.variants()
    if len(sys.argv) > 2:
        V = {k: V[k] for k in ('현행 v1.9', '리버모어 랩')}
    D = R.judge(R.execute(V))
    if len(sys.argv) > 2:
        json.dump(D, open(f'results/rules_2027_{sys.argv[2]}.json', 'w', encoding='utf-8'), ensure_ascii=False, default=lambda v: v.item()); return
    json.dump(dict(made='2026-12-23', prereg='research/rules_2027_prereg.md', stop='매일 종가 판정 → 다음 거래일 시가', results=D),
              open('results/rules_2027_bot.json', 'w', encoding='utf-8'), ensure_ascii=False, default=lambda v: v.item())


if __name__ == '__main__':
    main(sys.argv[1])
