# -*- coding: utf-8 -*-
"""백테스트 패널 검수 — 긴 측정을 돌리기 **전에** 재료를 본다(2026-12-24).

왜: 전수 측정 1등 성적에 유전 펀드(+1,436%)와 2023-04 하한가 종목의 비현실적 매도가가 섞여 있었고,
    데이터가 바뀔 때마다 전체를 다시 쟀다. known_answers 는 '값이 맞나'를 보고, 이것은 '재도 되나'를 본다.

    python tools/panel_audit.py <패널.parquet> [--market KR] [--freeze]
      --freeze  지금 패널의 연도별 지문을 results/panel_freeze_<시장>.json 에 적는다(측정 시작 직전 한 번)
종료 코드 1 = 🔴 가 하나라도 있다 → 측정을 시작하지 않는다. 판정만 하고 데이터는 고치지 않는다.
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUND = re.compile(r"(?<!메)(?<!블)리츠|유전$|패러랠|베트남개발|니켈\d호|맥쿼리인프라|발해인프라|스팩\d|투융자")
CAP = {"KR": 1e11, "US": 3e8}
FUND_COLS = ("per", "pbr", "psr", "roe", "debt", "opm", "rev_yoy", "op_yoy", "oi_g")


def fingerprint(d: pd.DataFrame) -> dict:
    """연도별 지문 — 과거 어느 해가 바뀌었는지까지 짚는다. 열·행 순서와 무관."""
    c = [x for x in ("sym", "date", "open", "high", "low", "close", "marcap") + FUND_COLS if x in d]
    x = d[c].sort_values(["date", "sym"])
    x[c[2:]] = x[c[2:]].astype("float64").round(6)
    h = pd.util.hash_pandas_object(x, index=False)
    return {str(y): f"{int(v):016x}" for y, v in h.groupby(x["date"].dt.year.values).sum().items()}


def audit(d: pd.DataFrame, market: str = "KR", frozen: dict | None = None, today=None) -> list[tuple[str, str, str]]:
    """[(🔴|🟡|✅, 질문, 답)]"""
    d = d.copy(); d["date"] = pd.to_datetime(d["date"]); d["sym"] = d["sym"].astype(str)
    d = d.sort_values(["sym", "date"]); big = d["marcap"] >= CAP[market]; name = d.drop_duplicates("sym", keep="last").set_index("sym").get("name", pd.Series(dtype=str))
    out = []
    add = lambda bad, q, a, lv="🔴": out.append((lv if bad else "✅", q, a))
    show = lambda s: ", ".join(f"{name.get(x, '')}({x})" for x in list(s)[:6])

    n = int(d.duplicated(["sym", "date"]).sum())
    add(n, "같은 종목·같은 주가 두 번 있나", f"{n:,}행")
    num = d.select_dtypes("number"); n = int(np.isinf(num.to_numpy("float64")).sum())
    add(n, "무한대 값이 있나", f"{n:,}칸")
    if {"open", "high", "low"} <= set(d):
        o = d[["open", "high", "low", "close"]].astype(float); t = 1.001; o = o[(o > 0).all(axis=1)]      # 거래정지 주는 시가·고가·저가가 0 이다(엔진이 빈칸으로 본다)
        n = int(((o["high"] * t < o[["open", "close"]].max(axis=1)) | (o["low"] > o[["open", "close"]].min(axis=1) * t)).sum())
        add(n > len(d) * 1e-4, "고가·저가가 시가·종가와 어긋나나", f"{n:,}행")

    f = [s for s in d.loc[big, "sym"].unique() if FUND.search(str(name.get(s, "")))]
    add(f, "주식이 아닌 것(펀드·리츠·스팩)이 매매 대상 크기로 섞였나", f"{len(f)}종 {show(f)}")
    g = d.groupby("sym")["close"]; r = d["close"] / g.shift(1) - 1; near = d["date"] - d.groupby("sym")["date"].shift(1) <= pd.Timedelta(days=15)
    up = d[(r >= 2) & near & big]
    add(len(up) > 0, "한 주에 3배 이상 뛴 칸(액면병합·감자 미보정 의심)", f"{len(up)}칸 {show(up['sym'].unique())}", "🟡")
    dn = d[(r <= -.35) & near & big]
    add(len(dn) > 0, "한 주 −35% 이하(손절가에 못 판다 — 체결 가정 확인)", f"{len(dn)}칸 · 최근 {show(dn.sort_values('date', ascending=False)['sym'].unique())}", "🟡")

    last = d["date"].max(); age = ((pd.Timestamp(today) if today else pd.Timestamp.today()) - last).days
    add(age > 21, "최신 주가 3주 이내인가", f"{last:%Y-%m-%d} · {age}일 전")
    alive = d.groupby("sym")["date"].max(); dead = set(alive[alive < last - pd.Timedelta(weeks=8)].index)
    add(len(dead) < len(alive) * .1, "상장폐지 종목이 들어 있나(생존 편향)", f"{len(dead):,}종 / {len(alive):,}종", "🟡" if dead else "🔴")
    cov = [c for c in ("per", "opm", "rev_yoy") if c in d]
    if dead and cov:
        x = d[big].assign(dead=d["sym"].isin(dead), has=d.loc[big, cov].notna().any(axis=1), era=np.where(d.loc[big, "date"] < "2017", "2010~16", "2017~"))
        t = x[x["date"] >= "2010"].groupby(["era", "dead"])["has"].mean().mul(100).round().unstack()
        gap = (t.get(False, 0) - t.get(True, 0)).max() if len(t) else 0
        add(gap > 20, "상폐사 재무가 생존사만큼 차 있나", " · ".join(f"{i} 생존 {r.get(False, np.nan):.0f}% 상폐 {r.get(True, np.nan):.0f}%" for i, r in t.iterrows()))

    if frozen is None:
        add(True, "과거 값이 얼려 둔 뒤로 바뀌었나", "얼린 지문이 없다 — 측정 직전에 --freeze", "🟡")
    else:
        now, end = fingerprint(d), str(frozen["end"])[:4]
        ch = sorted(y for y in set(now) | set(frozen["years"]) if y < end and now.get(y) != frozen["years"].get(y))
        add(ch, "과거 값이 얼려 둔 뒤로 바뀌었나", f"바뀐 해 {', '.join(ch)}" if ch else f"{frozen['end']} 에 얼린 것과 같다")
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument("panel"); a.add_argument("--market", default="KR", choices=list(CAP)); a.add_argument("--freeze", action="store_true"); a = a.parse_args()
    d = pd.read_parquet(a.panel); fz = os.path.join(ROOT, "results", f"panel_freeze_{a.market}.json")
    R = audit(d, a.market, json.load(open(fz, encoding="utf-8")) if os.path.exists(fz) else None)
    for lv, q, t in R:
        print(lv, q, "—", t)
    red = sum(r[0] == "🔴" for r in R)
    print(f"\n{'🔴 측정하지 말 것 — 먼저 고치거나 이유를 적고 예외로 둘 것' if red else '✅ 측정해도 된다'} (🔴 {red} · 🟡 {sum(r[0] == '🟡' for r in R)})")
    if a.freeze:
        d["date"] = pd.to_datetime(d["date"])
        json.dump({"end": f"{d['date'].max():%Y-%m-%d}", "years": fingerprint(d)}, open(fz, "w", encoding="utf-8"), indent=1); print("얼림 →", fz)
    sys.exit(1 if red else 0)


if __name__ == "__main__":
    main()
