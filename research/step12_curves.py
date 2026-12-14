# -*- coding: utf-8 -*-
"""Step 1·2 — 단독 성과 곡선 + 이산 × 연속 교차 (2026-12-14, 차니 설계)

Step 1 (n=1)
  · 연속변수: 매 4주 리밸런싱, 그 주 모수 안 백분위 5% 단위 20칸 → 칸별 균등 포트폴리오.
    진입 t+1 시가 → t+5 시가(이탈 시 마지막 종가). 비용 = 교체율 × 왕복(편도 비용+슬리피지 × 2).
    칸별 CAGR · MDD(4주 단위) · 4주 승률 · 평균 종목 수 · v2 대시세 Lift(26주 상위 5% & −20% 미접촉).
  · 이산변수: 상태별 같은 방식.
  · 비교: 모수 전체 균등(같은 리밸런싱·비용).
Step 2 (이산 × 연속)
  · 린치 유형(6) · 지수 레짐(4) 그룹마다, 그룹 **안에서** 다시 매긴 백분위 5분위 포트폴리오.
    Q5−Q1 CAGR 차(스프레드)와 그룹 내 주별 Spearman IC(26주 결과).
  · 교차 효과 = 전체 스프레드와 부호가 반대이면서 |스프레드| ≥ 5%p 인 그룹.
비용(차니 12-14): 편도 0.3% + 슬리피지 한국 0.2% · 미국 0.1%. 전 기간·전 종목, 분할 없음.
출력: results/step1_<M>.csv · results/step2_<M>.csv · results/step12_<M>.json
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

os.environ.setdefault("TARGET", "v2")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step0_anatomy as S0  # noqa: E402

OUT = S0.OUT
COST = {"KR": 0.003 + 0.002, "US": 0.003 + 0.001}
REB = 4


def port(member_sets, R, cost):
    """member_sets: (n_reb × syms) bool, R: (n_reb × syms) 4주 수익률 → 성적 dict."""
    n = member_sets.sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        g = np.where(n > 0, np.nansum(np.where(member_sets, R, 0), 1) / np.maximum(
            (member_sets & np.isfinite(R)).sum(1), 1), np.nan)
    prev = np.vstack([np.zeros((1, member_sets.shape[1]), bool), member_sets[:-1]])
    keep = (member_sets & prev).sum(1)
    turn = np.where(n > 0, 1 - keep / np.maximum(n, 1), 0.0)
    net = np.where(np.isfinite(g), g - turn * 2 * cost, 0.0)
    eq = np.cumprod(1 + net)
    yrs = len(net) * REB / 52
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100 if eq[-1] > 0 else -100.0
    mdd = float((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    act = np.isfinite(g)
    return dict(CAGR=round(float(cagr), 2), MDD=round(mdd, 2), win=round(float((net[act] > 0).mean()) * 100, 1),
                avg_n=round(float(n[act].mean()) if act.any() else 0, 1), turnover=round(float(turn[act].mean()), 3))


def main(m):
    t0 = time.time()
    w, meta = S0.load(m)
    elig, fwd, big, crash, ep, F, D, LAB = S0.build(m, w, meta)
    C, O = w["close"], w["open"]
    Cf = C.ffill()
    idx = np.arange(0, len(C) - REB - 1, REB)
    exit_px = O.shift(-(REB + 1)).where(O.shift(-(REB + 1)) > 0).fillna(Cf.shift(-REB))
    entry = O.shift(-1).where(O.shift(-1) > 0)
    R = (exit_px / entry - 1).values[idx]
    E = (elig & entry.notna()).values[idx]
    BIG = big.values[idx]
    br = np.nanmean(np.where(E, BIG, np.nan))
    cost = COST[m]
    rows = []
    allp = port(E, R, cost)
    rows.append(dict(feat="(전체 모수)", kind="base", bin=0, lo=np.nan, hi=np.nan, lift_v2=1.0, **allp))
    for f in S0.CONT:
        X = F[f].where(elig)
        if X.notna().mean().mean() < 0.05:
            continue
        q = X.rank(axis=1, pct=True).values[idx]
        b = np.ceil(q * 20)
        xv = X.values[idx]
        for k in range(1, 21):
            ms = (b == k) & E
            if ms.sum() < 200:
                continue
            r = port(ms, R, cost)
            lift = np.nanmean(np.where(ms, BIG, np.nan)) / br
            rows.append(dict(feat=f, kind="cont", bin=k, lo=float(np.nanmin(np.where(ms, xv, np.nan))),
                             hi=float(np.nanmax(np.where(ms, xv, np.nan))), lift_v2=round(float(lift), 3), **r))
    for f in S0.DISC:
        if f in ("month",):
            continue
        X = D[f].where(elig).values[idx]
        vals = pd.Series(X[np.isfinite(X)]).value_counts()
        vals = vals[vals >= 2000].index
        for v in sorted(vals):
            ms = (X == v) & E
            r = port(ms, R, cost)
            lift = np.nanmean(np.where(ms, BIG, np.nan)) / br
            rows.append(dict(feat=f, kind="disc", bin=int(v), lo=float(v), hi=float(v),
                             label=str(LAB.get(f, {}).get(int(v), int(v))), lift_v2=round(float(lift), 3), **r))
    T1 = pd.DataFrame(rows)
    # 고원: 칸 k 의 이웃 ±1 CAGR 이 둘 다 (전체 모수 CAGR) 보다 높으면 고원
    T1["plateau"] = np.nan
    for f, g in T1[T1.kind == "cont"].groupby("feat"):
        g = g.sort_values("bin")
        c = g.set_index("bin").CAGR
        for i in g.index:
            k = T1.at[i, "bin"]
            nb = [c.get(k - 1), c.get(k + 1)]
            nb = [x for x in nb if x is not None and np.isfinite(x)]
            T1.at[i, "plateau"] = float(len(nb) > 0 and all(x > allp["CAGR"] for x in nb) and T1.at[i, "CAGR"] > allp["CAGR"])
    T1.to_csv(os.path.join(OUT, f"step1_{m}.csv"), index=False)
    S0.log(m, "step1", len(T1))

    # ── Step 2 ──
    rows2 = []
    groups = {"lynch": D["lynch"], "regime": D["regime"]}
    fwd26 = fwd.values[idx]
    for gname, G in groups.items():
        Gv = G.where(elig).values[idx]
        for gv in sorted(pd.Series(Gv[np.isfinite(Gv)]).unique()):
            gm = (Gv == gv) & E
            if gm.sum() < 3000:
                continue
            gbase = port(gm, R, cost)
            for f in S0.CONT:
                X = F[f].where(elig).values[idx]
                Xg = np.where(gm, X, np.nan)
                if np.isfinite(Xg).sum() < 3000:
                    continue
                q = pd.DataFrame(Xg).rank(axis=1, pct=True).values
                qb = np.ceil(q * 5)
                res = {}
                for k in (1, 3, 5):
                    ms = (qb == k) & gm
                    res[k] = port(ms, R, cost) if ms.sum() >= 200 else None
                ics = []
                for i in range(len(idx)):
                    a, bb = q[i], fwd26[i]
                    ok = np.isfinite(a) & np.isfinite(bb)
                    if ok.sum() >= 30:
                        ics.append(pd.Series(a[ok]).corr(pd.Series(bb[ok]), method="spearman"))
                ics = np.array(ics)
                if not res[1] or not res[5]:
                    continue
                rows2.append(dict(group=gname, state=str(LAB[gname].get(int(gv), int(gv))), feat=f,
                                  group_CAGR=gbase["CAGR"], Q1_CAGR=res[1]["CAGR"], Q3_CAGR=res[3]["CAGR"] if res[3] else np.nan,
                                  Q5_CAGR=res[5]["CAGR"], Q1_MDD=res[1]["MDD"], Q5_MDD=res[5]["MDD"],
                                  spread=round(res[5]["CAGR"] - res[1]["CAGR"], 2),
                                  ic=round(float(np.nanmean(ics)), 4) if len(ics) else np.nan,
                                  ic_t=round(float(np.nanmean(ics) / (np.nanstd(ics) / np.sqrt(len(ics)))), 2) if len(ics) > 2 else np.nan,
                                  n_reb=len(ics)))
    T2 = pd.DataFrame(rows2)
    # 전체(그룹 없음) 5분위 스프레드
    whole = {}
    for f in S0.CONT:
        X = F[f].where(elig).values[idx]
        if np.isfinite(np.where(E, X, np.nan)).sum() < 3000:
            continue
        q = pd.DataFrame(np.where(E, X, np.nan)).rank(axis=1, pct=True).values
        qb = np.ceil(q * 5)
        a, b5 = port((qb == 1) & E, R, cost), port((qb == 5) & E, R, cost)
        whole[f] = round(b5["CAGR"] - a["CAGR"], 2)
    T2["spread_all"] = T2.feat.map(whole)
    T2["flip"] = (np.sign(T2.spread) != np.sign(T2.spread_all)) & (T2.spread.abs() >= 5)
    T2.to_csv(os.path.join(OUT, f"step2_{m}.csv"), index=False)
    S0.log(m, "step2", len(T2), int(T2.flip.sum()))

    top = T1[(T1.avg_n >= 10)]
    out = dict(market=m, cost=cost, rebalance=REB, base=allp, base_rate_v2=round(float(br), 4),
               best_cont=top[(top.kind == "cont") & (top.plateau == 1)].sort_values("CAGR", ascending=False).head(25).to_dict("records"),
               best_disc=top[top.kind == "disc"].sort_values("CAGR", ascending=False).head(25).to_dict("records"),
               worst=top.sort_values("CAGR").head(10).to_dict("records"),
               spread_all=whole,
               flips=T2[T2.flip].sort_values("spread", key=abs, ascending=False).head(30).to_dict("records"),
               sec=round(time.time() - t0))
    with open(os.path.join(OUT, f"step12_{m}.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=float)
    S0.log(m, "done", out["sec"])


if __name__ == "__main__":
    for mk in (sys.argv[1:] or ["KR", "US"]):
        main(mk)
