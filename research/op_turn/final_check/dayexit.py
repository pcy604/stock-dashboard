# -*- coding: utf-8 -*-
"""주간 엔진의 손절만 일별 주가로 다시 푼다. 매수·불타기·순위는 그대로(주 1회).
 touch   손절선은 주 1회 갱신, 주중 저가가 닿으면 min(시가, 손절선)  = 원래 백테스트의 가정
 touchd  고점·손절선을 매일 종가로 갱신, 다음 날부터 닿으면 min(시가, 손절선) = 증권사 자동 손절
 moc     매일 종가로 판정, 그날 종가에 판다
 bot     매일 종가로 판정, 다음 거래일 시가에 판다 = 지금 주문 봇
 한국은 하한가에 잠긴 날(고=저 또는 하한가 마감)에는 못 팔고 다음 날로 넘긴다."""
import json, os, time, urllib.request
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
class KR:
    def __init__(s, P, px, y0=2004):
        J = {x: i for i, x in enumerate(P.syms)}; R = []
        for y in range(y0, 2027):
            d = pd.read_parquet(f"{px}/px-{y}.parquet", columns=["Code", "Date", "Open", "High", "Low", "Close", "ChangesRatio", "Volume"])
            j = d.Code.astype(str).str.zfill(6).map(J); k = j.notna(); d = d[k]; dt = pd.to_datetime(d.Date.astype(str)); mon = dt - pd.to_timedelta(dt.dt.weekday, unit="D")
            t = P.dates.get_indexer(mon); lim = np.where(dt >= "2015-06-15", -29.0, -14.0)
            a = pd.DataFrame(dict(j=j[k].astype("int32").values, t=t, o=d.Open.astype("float32").values, h=d.High.astype("float32").values, l=d.Low.astype("float32").values, c=d.Close.astype("float32").values, r=d.ChangesRatio.astype("float32").values, v=(d.Volume > 0).values, d=dt.values)); a["dn"] = (a.r.values <= lim) & (a.c <= a.l * 1.0001) & a.v
            R.append(a[a.t >= 0].drop(columns="v"))
        a = pd.concat(R).sort_values(["j", "d"], kind="stable").reset_index(drop=True); n = len(P.dates)
        key = a.j.values.astype("int64") * n + a.t.values; s.key, s.st = np.unique(key, return_index=True); s.en = np.append(s.st[1:], len(a)); s.n = n
        s.a = a[["o", "h", "l", "c", "r"]].to_numpy("float64"); s.dn = a.dn.values
    def week(s, t, j):
        k = j * s.n + t; i = np.searchsorted(s.key, k)
        if i >= len(s.key) or s.key[i] != k: return None
        x = s.a[s.st[i]:s.en[i]]; dn = s.dn[s.st[i]:s.en[i]]; f = 1.0; out = []
        for q in range(len(x) - 1, -1, -1):                     # 주중 액면분할 — 등락률로 되짚어 2% 넘게 어긋날 때만 고친다
            o, h, l, c, r = x[q]; out.append((o * f, h * f, l * f, c * f, bool(dn[q])))
            if q and x[q - 1][3] > 0 and np.isfinite(r) and r > -99:
                g = c / (1 + r / 100) / x[q - 1][3]
                if abs(g - 1) > .02: f *= g
        return out[::-1]
class US:
    def __init__(s, P): s.P, s.m = P, {}
    def load(s, j):
        sym = str(s.P.syms[j]); f = f"{H}/y/{sym.replace('/', '_')}.npz"
        if not os.path.exists(f):
            r = None
            for w in (0, 2, 5):
                time.sleep(w)
                try:
                    q = urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=1388534400&period2=1798200000&interval=1d", headers={"User-Agent": "Mozilla/5.0"}); r = json.load(urllib.request.urlopen(q, timeout=20))["chart"]["result"][0]; break
                except urllib.error.HTTPError as e:
                    if e.code in (404, 400): break
                except Exception: pass
            if r is None or "timestamp" not in r: np.savez(f, d=np.array([], "int64"), x=np.zeros((0, 4)))
            else:
                q = r["indicators"]["quote"][0]; x = np.array([[np.nan if v is None else v for v in q[k]] for k in ("open", "high", "low", "close")], float).T; d = (np.array(r["timestamp"]) + r["meta"].get("gmtoffset", -18000)) // 86400; np.savez(f, d=d, x=x)
        z = np.load(f); d, x = z["d"], z["x"]; k = np.isfinite(x).all(1) if len(x) else np.zeros(0, bool); d, x = d[k], x[k]; mon = d - (d + 3) % 7
        s.m[j] = {int(w): x[mon == w] for w in np.unique(mon)}
    def week(s, t, j):
        if j not in s.m: s.load(j)
        x = s.m[j].get(int(s.P.dates[t].value // 86400000000000)); return None if x is None or not len(x) else [(*r, False) for r in x]
MISS = [0, 0]
def walk(D, mode, C, t, j, p, tr_l, can):
    """(팔렸나, 가격). 일별 자료가 없으면 None — 엔진의 주간 방식으로."""
    days = D.week(t, j); MISS[1] += 1; cw = C[t, j]
    if days is None or not np.isfinite(cw): MISS[0] += 1; return None
    lc = next((x[3] for x in reversed(days) if x[3] > 0), None)
    if not lc: MISS[0] += 1; return None
    k = cw / lc
    for o, h, l, c, dn in days:
        if not (o > 0 and h > 0 and l > 0 and c > 0): continue
        o, h, l, c = o * k, h * k, l * k, c * k; lock = dn and h <= l * 1.0001
        if p.get("late"):                                          # 어제 정해진 매도
            if lock: continue
            return True, o
        if mode in ("touch", "touchd") and p["stop"] and l <= p["stop"]:
            if lock: p["late"] = True; continue
            return True, (c if dn else min(o, p["stop"]))
        if mode == "touch": continue
        p["peak"] = max(p["peak"], c); g = p["peak"] / p["entry"] - 1
        if can:
            for th, trl in tr_l:
                if g * 100 >= th: p["stop"] = max(p["stop"], p["peak"] * (1 - trl / 100))
        if mode in ("moc", "bot") and p["stop"] and c <= p["stop"]:
            if mode == "moc" and not dn: return True, c
            p["late"] = True
    return False, None
def patched(src):
    a = "            closed, dpx = _daily_walk(t, j, p)\n            if not closed and dpx is None and p['stop']"; assert src.count(a) == 1
    return src.replace(a, "            _w = __import__('dayexit').walk(P.D, P.mode, C, t, j, p, tr_l, t - p['t0'] >= int(S['exit'].get('min_hold', 0))) if getattr(P, 'mode', '') else None\n            closed, dpx = _w if _w else (False, None)\n            if _w is None and p['stop']")
