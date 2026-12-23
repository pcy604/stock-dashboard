# -*- coding: utf-8 -*-
"""R4 종목 매물대 — 매물 부담(직전 52주 거래량 중 지금보다 비싸게 거래된 비율)의 사건·분위·통제 회귀."""
import sys, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
import data as D, controls as K, panel as P
import warnings; warnings.filterwarnings("ignore")


def overhead(c, tp, v, W=52):
    """직전 W주(이번 주 제외). flat=True 는 거래량을 1로 바꾼 대조 — 거래량 정보의 몫을 본다."""
    n, d, k = np.zeros_like(c), np.zeros_like(c), np.zeros_like(c); ok = np.isfinite(tp) & np.isfinite(v) & (v > 0); vv, tt = np.where(ok, v, 0), np.where(ok, tp, -1)
    for i in range(1, W + 1): a = vv[:-i]; n[i:] += a * (tt[:-i] > c[i:]); d[i:] += a; k[i:] += ok[:-i]
    return np.where((k >= 40) & (d > 0) & np.isfinite(c), n / np.where(d > 0, d, 1) * 100, np.nan)


def first(arm, fire):
    """arm 이 한 번 켜진 뒤 처음 fire 가 되는 주."""
    s = np.zeros(arm.shape[1], bool); o = np.zeros_like(arm)
    for t in range(len(arm)): o[t] = s & fire[t]; s = (s | arm[t]) & ~o[t]
    return o


def main(m):
    dt, st, M = P.load(m); c = M["close"]; tp = (M["high"] + M["low"] + c) / 3; ov = overhead(c, tp, M["volume"]); eq = overhead(c, tp, np.where(M["volume"] > 0, 1., np.nan).astype(np.float32))
    U = np.isfinite(c) & (M["marcap"] >= P.FLOOR[m]) & np.isfinite(ov); r = P.rets(c); lc = np.nancumsum(np.log1p(np.nan_to_num(r)), axis=0); H = {}
    for h in (13, 26):                                                            # 다음 주 종가 → h주 뒤. 상장폐지는 마지막 가격에서 멈춘다
        f = np.full_like(c, np.nan); f[:-(h + 1)] = np.expm1(lc[h + 1:] - lc[1:-h]) * 100; f = np.where(U, f, np.nan); H[h] = f - np.nanmean(f, axis=1, keepdims=True)
    d52 = P.hi52(c, M["high"]); prior = P.lag(pd.DataFrame(M["high"]).rolling(52, min_periods=40).max().values.astype(np.float32), 1); RS = P.rs(c, U)
    E = {"매물대 돌파": first(ov >= 20, ov < 5), "52주 신고가 첫 돌파(대조)": first(d52 <= -.1, c > prior), "매물대 이탈": first(ov <= 50, ov > 80), "거래량 뺀 돌파(대조)": first(eq >= 20, eq < 5)}; out = dict(start=dt[52], end=dt[-1], n_syms=len(st), events={}, quint={})
    for k, e in E.items():
        e = e & U; o = dict(n=int(e.sum()))
        for h in (13, 26):
            x = np.where(e, H[h], np.nan); n = np.isfinite(x).sum(1); a = np.where(n > 0, np.nanmean(np.where(n[:, None] > 0, x, 0), 1), np.nan); a = a[n >= 1]; o[h] = dict(mean=np.nanmean(x), datemean=a.mean(), t=K.nw_t(a, h), win=np.mean(x[np.isfinite(x)] > 0) * 100, weeks=len(a))
        out["events"][k] = o
    q = P.rank(ov, U); f = H[13]
    for i in range(5): s = np.where((q > i / 5) & (q <= (i + 1) / 5), f, np.nan); a = np.nanmean(s, 1); out["quint"][i + 1] = dict(mean=np.nanmean(a), t=K.nw_t(a, 13))
    X = {"매물부담": q, "RS": RS, "52주고점거리": P.rank(d52, U), "거래량뺀부담": P.rank(eq, U)}
    for nm, ks in (("단독", ["매물부담"]), ("RS·고점거리 통제", ["매물부담", "RS", "52주고점거리"]), ("거래량 뺀 부담 통제", ["매물부담", "거래량뺀부담"])):
        B = []
        for t in range(len(dt)):
            Z = np.stack([X[k][t] for k in ks], 1); ok = np.isfinite(Z).all(1) & np.isfinite(f[t])
            if ok.sum() < 50: continue
            A = np.c_[np.ones(ok.sum()), Z[ok] - .5]; B.append(np.linalg.lstsq(A, f[t][ok], rcond=None)[0][1:])
        B = np.array(B); out.setdefault("reg", {})[nm] = {k: dict(b=B[:, i].mean(), t=K.nw_t(B[:, i], 13)) for i, k in enumerate(ks)}
    out["corr_hi52"] = np.nanmean([pd.Series(q[t]).corr(pd.Series(X["52주고점거리"][t])) for t in range(60, len(dt), 13)]); return m, out


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex: R = dict(ex.map(main, ("KR", "US")))
    D.dump("stock_vp", R); g = lambda x: f"{x:+.2f}"
    for m, o in R.items():
        print("==", m, o["start"], o["end"], "corr", g(o["corr_hi52"]))
        for k, e in o["events"].items(): print(k, e["n"], {h: (g(e[h]["mean"]), g(e[h]["datemean"]), "t" + g(e[h]["t"]), round(e[h]["win"])) for h in (13, 26)})
        print("분위", {k: (g(v["mean"]), g(v["t"])) for k, v in o["quint"].items()}); print({k: {a: (g(b["b"]), g(b["t"])) for a, b in v.items()} for k, v in o["reg"].items()})
