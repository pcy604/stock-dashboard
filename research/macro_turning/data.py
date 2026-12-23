# -*- coding: utf-8 -*-
"""매크로 변곡점 연구 — 시세·매크로 적재. 사전등록: research/macro_turning_prereg_2026-12-23.md

시세는 Yahoo 일봉을 MT_CACHE(저장소 밖)에 받아 둔다. 매크로는 저장소의 FRED 원본을 쓴다.
패널(quant_panel_KR/US.parquet)은 Release 'quant-panel' 에서 받아 MT_PANEL 에 둔다.
"""
import io, json, os, time, urllib.parse
import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.environ.get("MT_CACHE", os.path.expanduser("~/.cache/macro_turning"))
PANEL = os.environ.get("MT_PANEL", CACHE)
OUT = os.path.join(ROOT, "results", "macro_turning")
os.makedirs(CACHE, exist_ok=True); os.makedirs(OUT, exist_ok=True)
SECT = ["XLK", "XLF", "XLE", "XLV", "XLI", "XLP", "XLY", "XLU", "XLB"]
SYM = {"SPX": "^GSPC", "NDX": "^IXIC", "RUT": "^RUT", "SOX": "^SOX", "KOSPI": "^KS11", "KOSDAQ": "^KQ11", "BTC": "BTC-USD",
       "SPY": "SPY", "QQQ": "QQQ", "IWM": "IWM", "SMH": "SMH", "IWF": "IWF", "IWD": "IWD", "EFA": "EFA", "AGG": "AGG",
       "TLT": "TLT", "GLD": "GLD", **{s: s for s in SECT}}
END = "2026-12-22"          # 분석 종료일 고정(미국 12-22 마감 · 한국 12-22 마감) — 12-23 장중 값이 섞이지 않게


def yahoo(name):
    fp = os.path.join(CACHE, f"{name}.parquet")
    if not os.path.exists(fp):
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(SYM[name])}"
        p2 = int(time.time())
        r = requests.get(u, params=dict(period1=-1500000000 if name == "SPX" else 0, period2=p2, interval="1d"),
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=40)
        r.raise_for_status()
        j = r.json()["chart"]["result"][0]
        q, tz = j["indicators"]["quote"][0], j["meta"]["exchangeTimezoneName"]
        ix = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()
        d = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}, index=ix)
        a = j["indicators"].get("adjclose")
        d["adj"] = a[0]["adjclose"] if a else d["close"]
        d[~d.index.duplicated(keep="last")].to_parquet(fp)
    d = pd.read_parquet(fp)
    d = d[d.close > 0]
    return d[d.index <= END]


def fred():
    f = pd.read_parquet(os.path.join(ROOT, "data/research/macro_long_fred.parquet"))
    f["date"] = pd.to_datetime(f.date)
    return {k: g.set_index("date").v.astype(float).sort_index() for k, g in f.groupby("sid")}


def shiller():
    fp = os.path.join(CACHE, "shiller.csv")
    if not os.path.exists(fp):
        r = requests.get("https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv", timeout=40)
        r.raise_for_status(); open(fp, "w").write(r.text)
    d = pd.read_csv(fp, parse_dates=["Date"]).set_index("Date")
    return d


def cash_daily(ix):
    r = fred()["DTB3"].reindex(ix.union(fred()["DTB3"].index)).ffill().reindex(ix).fillna(0)
    gap = pd.Series(ix, index=ix).diff().dt.days.fillna(1)
    return (r / 100 * gap / 365).shift(1).fillna(0)


def spx_long():
    """S&P500 총수익 지수 1954~: 1988 이전 = 종가 + 실러 배당수익률 일할, 이후 = SPXTR."""
    c = yahoo("SPX").close
    h = pd.read_parquet(os.path.join(ROOT, "data/research/macro_long_px.parquet"))
    old = h["SPX"].dropna(); old.index = pd.to_datetime(old.index)
    c = pd.concat([old[old.index < c.index[0]], c]).sort_index()
    s = shiller(); dy = (s["Dividend"] / s["SP500"]).dropna()
    r = c.pct_change()
    gap = pd.Series(c.index, index=c.index).diff().dt.days.fillna(1)
    r = r + dy.reindex(c.index.union(dy.index)).ffill().reindex(c.index) * gap / 365
    tr = h["SPXTR"].dropna(); tr.index = pd.to_datetime(tr.index)
    rt = tr.pct_change().dropna()
    r.loc[r.index.isin(rt.index)] = rt.reindex(r.index[r.index.isin(rt.index)])
    r = r[(r.index >= "1954-01-01") & (r.index <= END)]
    return c[(c.index >= "1950-01-01") & (c.index <= END)], r


def avail(s, months=0, days=0):
    """관측일 → 알 수 있는 날. 월간(월초 날짜)은 그 달 말 + months, 주간은 + days."""
    s = s.dropna().copy()
    if months:
        s.index = s.index + pd.offsets.MonthEnd(0) + pd.offsets.MonthEnd(months)
    if days:
        s.index = s.index + pd.Timedelta(days=days)
    return s


def on(ix, s):
    """알 수 있는 날 기준 시계열 → 거래일 축(마지막으로 알려진 값)."""
    return s.reindex(ix.union(s.index)).ffill().reindex(ix)


def dump(name, obj):
    def f(o):
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.floating, float)): return None if not np.isfinite(o) else round(float(o), 4)
        if isinstance(o, (pd.Timestamp,)): return str(o.date())
        if isinstance(o, (np.bool_,)): return bool(o)
        if isinstance(o, dict): return {str(k): f(v) for k, v in o.items()}
        if isinstance(o, (list, tuple, np.ndarray)): return [f(x) for x in o]
        return o
    json.dump(f(obj), open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    for n in SYM:
        d = yahoo(n); print(n, d.index[0].date(), d.index[-1].date(), len(d), round(float(d.close.iloc[-1]), 2))
    c, r = spx_long(); print("SPX long", c.index[0].date(), len(r), "CAGR", ((1 + r).prod() ** (365.25 / (r.index[-1] - r.index[0]).days) - 1).round(4))
