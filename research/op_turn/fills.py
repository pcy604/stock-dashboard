# -*- coding: utf-8 -*-
"""하한가 주의 손절 체결가를 일봉으로 계산한다. 2026-12-25: '손절가 체결'(후함)도 '그 주 종가 체결'(가혹)도 실제와 달랐다.
규칙(손절선 s, 그 주 일봉을 날짜순): 저가>s → 다음 날 / 하루 종일 하한가 잠김(고=저) → 못 판다, 다음 날 시가로 / 닿은 날이 하한가로 끝남 → 그날 종가(하한가) / 그 외 → min(시가, s). 주말까지 못 팔면 그 주 종가.
python fills.py build <px 폴더> <패널> <out.parquet>"""
import glob, os, sys
import numpy as np, pandas as pd
def week(d): return d - pd.to_timedelta(d.dt.weekday, unit="D")
def build(px, panel, out):
    w = pd.read_parquet(panel, columns=["sym", "date", "close"]); w["date"] = pd.to_datetime(w.date); w = w.sort_values(["sym", "date"]); w["r"] = w.close / w.groupby("sym").close.shift(1) - 1; w["wk"] = week(w.date); R = []; prev = None
    for f in sorted(glob.glob(os.path.join(px, "px-*.parquet"))):
        d = pd.read_parquet(f, columns=["Code", "Date", "Open", "High", "Low", "Close", "ChangesRatio", "Volume"]); d["sym"] = d.Code.astype(str).str.zfill(6); d["d"] = pd.to_datetime(d.Date.astype(str)); lim = np.where(d.d >= "2015-06-15", -29.0, -14.0); d["dn"] = (d.ChangesRatio <= lim) & (d.Close <= d.Low * 1.0001) & (d.Volume > 0); d["wk"] = week(d.d)
        k = pd.concat([d.loc[d.dn, ["sym", "wk"]], w.loc[w.r <= -.35, ["sym", "wk"]]]).drop_duplicates(); R.append(d.merge(k, on=["sym", "wk"])[["sym", "wk", "d", "Open", "High", "Low", "Close", "dn"]])
    d = pd.concat(R).drop_duplicates(["sym", "d"]).merge(w[["sym", "wk", "date", "close"]], on=["sym", "wk"]).sort_values(["sym", "d"]); k = d.close / d.groupby(["sym", "wk"]).Close.transform("last")
    for c in ("Open", "High", "Low", "Close"): d[c] = d[c] * k                       # 패널과 같은 수정주가 눈금
    d[["sym", "date", "d", "Open", "High", "Low", "Close", "dn"]].reset_index(drop=True).to_parquet(out, index=False); print("체결표", len(d), "주", d.groupby(["sym", "date"]).ngroups, flush=True)
def price(days, s):
    late = False
    for o, h, l, c, dn in days:
        if not (o > 0 and h > 0 and l > 0): continue                                # 거래정지 날
        if late or l <= s:
            if h <= l * 1.0001 and dn: late = True; continue
            if late: return min(o, s)
            return c if dn else min(o, s)
    return days[-1][3]
def attach(P, table):
    """패널에 체결표를 달고, 얼린 패널에서 종가로 눌러 둔 −35% 주의 시·고·저가를 일봉에서 되돌린다."""
    d = table if isinstance(table, pd.DataFrame) else pd.read_parquet(table); T = {x: i for i, x in enumerate(P.dates)}; J = {x: i for i, x in enumerate(P.syms)}; P.fills = {}; [P.base(k) for k in ("open", "high", "low", "close")]; O, H, L, C = (P._base[k].to_numpy(copy=True) for k in ("open", "high", "low", "close")); n = 0
    for (s, t), g in d.groupby(["sym", "date"]):
        a = (T.get(pd.Timestamp(t)), J.get(s))
        if None in a: continue
        v = list(g[["Open", "High", "Low", "Close", "dn"]].itertuples(index=False, name=None)); P.fills[a] = v; q = [x for x in v if x[0] > 0 and x[1] > 0 and x[2] > 0]
        if q and O[a] == H[a] == L[a] == C[a] and any(x[1] != x[2] for x in q): O[a], H[a], L[a] = q[0][0], max(x[1] for x in q), min(x[2] for x in q); n += 1
    for k, v in (("open", O), ("high", H), ("low", L)): P._base[k] = pd.DataFrame(v, index=P._base[k].index, columns=P._base[k].columns)
    P._m.clear(); print("체결표 주", len(P.fills), "시고저 되돌린 주", n, flush=True)
def patch(root="."):
    """엔진의 주봉 손절 체결 한 줄만 바꾼다(측정용 체크아웃에서만). 못 찾으면 멈춘다."""
    p = os.path.join(root, "quant_engine.py"); s = open(p, encoding="utf-8").read(); a = "closed, dpx = True, (min(O[t, j], p['stop']) if np.isfinite(O[t, j]) else p['stop'])"; b = "closed, dpx = True, (__import__('fills').price(P.fills[(t, j)], p['stop']) if (t, j) in getattr(P, 'fills', {}) else (min(O[t, j], p['stop']) if np.isfinite(O[t, j]) else p['stop']))"
    if b not in s: assert s.count(a) == 1, "엔진 체결 줄이 바뀌었다"; open(p, "w", encoding="utf-8").write(s.replace(a, b))
if __name__ == "__main__": build(*sys.argv[2:5])
