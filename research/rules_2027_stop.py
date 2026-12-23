# -*- coding: utf-8 -*-
"""계좌 중단선·투자 비중 표 — research/rules_2027_prereg.md '계좌 중단선'. results/rules_2027_bot.json(봇과 같은 손절)의 주간 평가액 위에 얹는다.
  python research/rules_2027_stop.py  → results/rules_2027_stop.json"""
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
COST = 0.003


def perf(e):
    y = (e.index[-1] - e.index[0]).days / 365.25
    c, m = (e.iloc[-1] / e.iloc[0]) ** (1 / y) - 1, (e / e.cummax() - 1).min()
    return dict(cagr=round(c * 100, 2), mdd=round(m * 100, 2), calmar=round(c / abs(m), 3))


def halt(eq, line, how, weeks=13):
    """line(예 -0.2) 에 닿은 주 종가에 판정 → 그 주 수익까지 맞고 비용을 내고 현금. 재개도 비용을 낸다."""
    r = eq.pct_change().fillna(0).to_numpy(); ma = eq.rolling(10).mean().to_numpy(); hi = eq.cummax().to_numpy(); v = eq.to_numpy()
    out, peak, on, t_off, n, off = [1.0], 1.0, True, 0, 0, 0
    for t in range(1, len(v)):
        x = out[-1] * (1 + r[t] if on else 1)
        if on:
            peak = max(peak, x)
            if x / peak - 1 <= line:
                on, t_off, n = False, t, n + 1; x *= 1 - COST
        else:
            off += 1
            if (how == '13주 뒤' and t - t_off >= weeks) or (how == '10주 평균 회복' and v[t] > ma[t] and v[t - 1] <= ma[t - 1]) or (how == '신고점' and v[t] >= hi[t]):
                on = True; x *= 1 - COST; peak = x
        out.append(x)
    return dict(perf(pd.Series(out, index=eq.index)), 중단=n, 쉰주비율=round(off / len(v) * 100, 1))


def main():
    d = json.load(open('results/rules_2027_bot.json', encoding='utf-8'))['results']
    ix = pd.to_datetime(d['현행 v1.9']['main']['dates']); out = {}
    for name in ('현행 v1.9', '리버모어 랩'):
        eq = pd.Series(d[name]['main']['eq'], index=ix); r = eq.pct_change().fillna(0); o = {'중단 없음': perf(eq)}
        for ln in (20, 25, 30, 35):
            for how in ('13주 뒤', '10주 평균 회복', '신고점'):
                o[f'−{ln}% 중단 · {how}'] = halt(eq, -ln / 100, how)
        for w in (50, 60, 70, 80):
            o[f'투자 비중 {w}%'] = perf((1 + r * w / 100).cumprod())
        dd = eq / eq.cummax() - 1
        o['낙폭 도달 횟수'] = {f'−{k}%': int(((dd <= -k / 100) & (dd.shift() > -k / 100)).sum()) for k in (10, 15, 20, 25, 30, 35, 40)}
        yr = eq.resample('YE').last(); o['연도별(%)'] = {str(k.year): round(x * 100, 1) for k, x in yr.pct_change().fillna(yr.iloc[0] / eq.iloc[0] - 1).items()}
        out[name] = o
    json.dump(out, open('results/rules_2027_stop.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    for n, o in out.items():
        print('##', n)
        for k, v in o.items():
            print(k, *(v.values() if 'cagr' in v else [v]))


if __name__ == '__main__':
    main()
