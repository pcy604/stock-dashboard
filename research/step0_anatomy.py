# -*- coding: utf-8 -*-
"""Step 0 — 답지 역추적: 대시세 직전 프로파일 (2026-12-14, 차니 설계)

질문: 대시세(26주 뒤 시장 내 상위 5%)가 나오기 직전 주에 어떤 조건이 있었나 —
      필요조건(Recall)·충분조건(Precision·Lift)·거부력을 분리해 잰다.

정의 (차니 승인 2026-12-14)
  · 패널: GitHub Release 'quant-panel' 주봉(quant_panel_KR/US.parquet), 전체 기간·전체 종목 — 구간 분할 없음.
  · 모수: 한국 시총 1,000억+ · 미국 $3억+, 4주 평균 주간 거래대금 하한(한국 50억 · 미국 $5M).
  · 진입 = t+1 주 시가(1주 지연), 결과 = t+26 주 종가(상장폐지·이탈 시 마지막 종가).
  · 대시세 = 그 주 모수 안에서 26주 수익률 상위 5% → 기저율 5%.
  · 사건 = 종목별 첫 대시세 주, 이후 26주는 같은 사건(긴 랠리 한 번 = 1건).
  · 측정 시점: lag0 = t(진입 직전 주 종가까지 정보) · lag3 = t−3(진입 4주 전).
지표 (조건 X)
  · Recall = 사건 중 X 비율 · Precision = X 만족 종목-주 중 대시세 비율 · Lift = Precision ÷ 기저율
  · 거부력 = P(대시세 | X 아님) ÷ 기저율 (낮을수록 'X 없으면 안 나온다')
  · 폭락 Lift = P(하위 5% | X) ÷ 5% · 평균·중앙 수익률 — 대시세 Lift 와 폭락 Lift 가 같이 오르면 '복권형'(분산만 키움)
  · 연속변수: 주별 백분위 5% 단위 20칸 + 임계 '≥q'·'≤q' 곡선, 칸별 평균·중앙·왜도·승률, 주별 Spearman IC
통과 문턱 (사전 등록)
  · 필요: Recall ≥ 0.6 & 거부력 ≤ 0.5 · 충분: Lift ≥ 2 & 사건 ≥ 100 · 조합: Lift ≥ 단독 최대 × 1.5 & 사건 ≥ 50
  · 연속 임계는 고원(인접 ±1칸 Lift ≥ 피크의 80%)일 때만 통과로 표시.
⚠️ 전 구간으로 고른 결과라 실전보다 좋게 나오는 쪽으로 치우친다. 한국 재무는 현재 상장 종목만 → F 계열 Lift 상향 편향.
출력: results/step0_<M>.json · results/step0_<M>_conds.csv · results/step0_<M>_bins.csv
사용: PANEL_DIR=<parquet 폴더> python research/step0_anatomy.py [KR|US]
"""
import json
import os
import sys
import time
from itertools import combinations

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANEL_DIR = os.environ.get("PANEL_DIR", os.path.join(ROOT, "results"))
OUT = os.path.join(ROOT, "results")

H = 26
TOP = 0.05
TARGET = os.environ.get("TARGET", "v1")       # v2 = 상위 5% & 보유 26주 동안 고점 −20% 스탑 미접촉(차니 승인 12-14)
STOP = 0.20
LAGS = tuple(int(x) for x in os.environ.get("LAGS", "0,3").split(","))
COOL = 26
CFG = {
    "KR": dict(cap=1e11, turn=5e9, big_cap=70e12),
    "US": dict(cap=3e8, turn=5e6, big_cap=50e9),
}
GATE = dict(need_recall=0.6, need_veto=0.5, suff_lift=2.0, suff_ep=100, pair_mult=1.5, pair_ep=50, plateau=0.8)

CONT = {  # key: 설명
    "per": "PER", "pbr": "PBR", "psr": "PSR", "lmc": "시총(log)", "turn4": "거래대금 4주 평균(log)",
    "rev_yoy": "매출 YoY", "op_yoy": "영업익 YoY", "rev_qoq": "매출 QoQ", "oi_g": "이익 개선폭",
    "ni_yoy": "순이익 YoY", "opm": "영업이익률", "dopm": "영업이익률 13주 변화", "gpm": "매출총이익률",
    "roe": "ROE", "debt": "부채비율",
    "rs": "RS(0.4×13+0.2×26·39·52)", "rs_chg4": "RS 4주 변화", "ret1": "1주 수익률", "ret4": "4주 수익률",
    "ret13": "13주 수익률", "ret26": "26주 수익률", "gap5": "5주선 이격", "gap20": "20주선 이격",
    "max5_20": "5주선÷20주선", "dist_hi52": "52주 고점 대비", "dist_lo52": "52주 저점 대비",
    "above20_52": "1년 중 20주선 위 비율", "mdd52": "52주 최대낙폭", "volx20": "거래량÷20주 평균",
    "vol26": "26주 변동성", "rsi14": "RSI14(주)", "macd_n": "MACD 히스토그램÷주가",
}
DISC = {
    "op_turn": "영업 흑자전환", "acc": "이익·매출 동시 가속", "op_pos": "영업 흑자", "nh52": "52주 신고가",
    "ma_state": "이평 4분할(5·20주선 상/하)", "align": "정배열(5>10>20>40주)", "surge10": "주봉 +10%",
    "lynch": "린치 유형(시점 판정)", "regime": "지수 레짐(5주선·40주선 상/하)", "mkt": "시장",
    "month": "달", "sector": "업종",
}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load(m):
    d = pd.read_parquet(os.path.join(PANEL_DIR, f"quant_panel_{m}.parquet"))
    d = d.drop_duplicates(["sym", "date"], keep="last")
    W = lambda c: d.pivot(index="date", columns="sym", values=c).astype("float64")
    w = {c: W(c) for c in ["open", "high", "low", "close", "volume", "marcap", "per", "pbr", "psr", "rev_yoy",
                           "op_yoy", "rev_qoq", "oi_g", "opm", "gpm", "roe", "debt", "op_turn", "acc"]}
    meta = d.groupby("sym")[["market", "sector", "name"]].last()
    return w, meta


def build(m, w, meta):
    cfg = CFG[m]
    C, O, V, MC = w["close"], w["open"], w["volume"], w["marcap"]
    alive = C.notna()
    Cf = C.ffill()
    turn = (C * V).where(alive)
    turn4 = turn.rolling(4, min_periods=3).mean()
    elig = alive & (MC >= cfg["cap"]) & (turn4 >= cfg["turn"])

    # 결과: t+1 시가 → t+26 종가(이탈 시 마지막 종가)
    entry = O.shift(-1)
    exitp = Cf.shift(-H)
    has_future = Cf.index.to_series().shift(-H).notna().values[:, None]
    fwd = (exitp / entry - 1).where(elig & entry.notna() & (entry > 0) & has_future)
    rk = fwd.rank(axis=1, pct=True, ascending=False)
    big = (rk <= TOP).where(fwd.notna())
    crash = (fwd.rank(axis=1, pct=True, ascending=True) <= TOP).where(fwd.notna())   # 하위 5% = 폭락(복권형 판별)
    if TARGET == "v2":
        # 경로: 진입가(t+1 시가)에서 시작해 보유 중 최고 종가를 쫓고, 그 주 저가가 고점×0.8 이하면 스탑 접촉.
        #   엔진(quant_engine) 과 같은 규칙 — 고점 = 보유 중 최고 '종가', 판정 = 주중 저가.
        Lw = w["low"].where(w["low"] > 0)
        Lw = Lw.fillna(C)
        peak = entry.copy()
        touch = pd.DataFrame(False, index=C.index, columns=C.columns)
        for h in range(1, H + 1):
            lo = Lw.shift(-h)
            touch |= (lo <= peak * (1 - STOP)).fillna(False)
            peak = np.fmax(peak, C.shift(-h))
        big = (big.astype(bool) & ~touch).astype(float).where(fwd.notna())

    # 사건: 종목별 첫 대시세 주 + 26주 냉각
    B = big.fillna(0).values.astype(bool)
    ep = np.zeros_like(B)
    for j in range(B.shape[1]):
        last = -10 ** 9
        for i in np.flatnonzero(B[:, j]):
            if i - last >= COOL:
                ep[i, j] = True
                last = i
    ep = pd.DataFrame(ep, index=big.index, columns=big.columns)

    # 특징
    F = {}
    ma = {n: C.rolling(n, min_periods=max(2, int(n * 0.8))).mean() for n in (5, 10, 20, 40)}
    r = lambda n: C / C.shift(n) - 1
    F["per"], F["pbr"], F["psr"] = w["per"], w["pbr"], w["psr"]
    F["lmc"] = np.log(MC)
    F["turn4"] = np.log(turn4)
    for k in ["rev_yoy", "op_yoy", "rev_qoq", "oi_g", "opm", "gpm", "roe", "debt"]:
        F[k] = w[k]
    ni = MC / w["per"].where(w["per"] > 0)
    F["ni_yoy"] = (ni / ni.shift(52) - 1) * 100
    F["dopm"] = w["opm"] - w["opm"].shift(13)
    pr = lambda x: x.rank(axis=1, pct=True)
    rs = 0.4 * pr(r(13).where(elig)) + 0.2 * (pr(r(26).where(elig)) + pr(r(39).where(elig)) + pr(r(52).where(elig)))
    F["rs"] = rs * 99
    F["rs_chg4"] = F["rs"] - F["rs"].shift(4)
    for n in (1, 4, 13, 26):
        F[f"ret{n}"] = r(n) * 100
    F["gap5"] = (C / ma[5] - 1) * 100
    F["gap20"] = (C / ma[20] - 1) * 100
    F["max5_20"] = (ma[5] / ma[20] - 1) * 100
    hi52 = C.rolling(52, min_periods=40).max()
    lo52 = C.rolling(52, min_periods=40).min()
    F["dist_hi52"] = (C / hi52 - 1) * 100
    F["dist_lo52"] = (C / lo52 - 1) * 100
    above20 = (C > ma[20]).astype(float).where(ma[20].notna())
    F["above20_52"] = above20.rolling(52, min_periods=40).mean()
    F["mdd52"] = (C / C.rolling(52, min_periods=40).max() - 1).rolling(52, min_periods=40).min() * 100
    F["volx20"] = V / V.shift(1).rolling(20, min_periods=15).mean()
    F["vol26"] = (C / C.shift(1) - 1).rolling(26, min_periods=20).std() * np.sqrt(52) * 100
    dC = C.diff()
    up = dC.clip(lower=0).ewm(alpha=1 / 14, min_periods=14).mean()
    dn = (-dC.clip(upper=0)).ewm(alpha=1 / 14, min_periods=14).mean()
    F["rsi14"] = 100 - 100 / (1 + up / dn)
    macd = C.ewm(span=12).mean() - C.ewm(span=26).mean()
    F["macd_n"] = (macd - macd.ewm(span=9).mean()) / C * 100

    D = {}
    D["op_turn"] = w["op_turn"]
    D["acc"] = w["acc"]
    D["op_pos"] = (w["opm"] > 0).astype(float).where(w["opm"].notna())
    D["nh52"] = (C >= hi52).astype(float).where(hi52.notna())
    a5, a20 = (C > ma[5]), (C > ma[20])
    D["ma_state"] = (a5.astype(int) * 2 + a20.astype(int)).astype(float).where(ma[20].notna())   # 3=둘 다 위
    D["align"] = ((ma[5] > ma[10]) & (ma[10] > ma[20]) & (ma[20] > ma[40])).astype(float).where(ma[40].notna())
    D["surge10"] = (r(1) >= 0.10).astype(float).where(C.shift(1).notna())
    # 린치 유형(시점 판정) — stock_snapshot.lynch_type v1 규칙을 그 주 값으로
    opm = w["opm"]
    rng = opm.rolling(156, min_periods=52).max() - opm.rolling(156, min_periods=52).min()
    cyc = rng >= 10
    turnar = (w["op_turn"] == 1) | ((opm < 0) & (w["oi_g"] > 0))
    ry = w["rev_yoy"]
    L = pd.DataFrame(np.nan, index=C.index, columns=C.columns)
    L = L.mask(ry.notna(), 4.0)                                     # 중간 성장
    L = L.mask(ry.notna() & (MC >= cfg["big_cap"]) & (ry >= 5) & (ry < 20), 3.0)   # 대형우량
    L = L.mask(ry < 5, 5.0)                                         # 저성장
    L = L.mask(ry >= 20, 2.0)                                       # 고성장
    L = L.mask(cyc.fillna(False), 1.0)                              # 경기순환
    L = L.mask(turnar.fillna(False), 0.0)                           # 회생
    D["lynch"] = L
    # 지수 레짐: 패널 시총가중 지수(모수 안)
    ret_w = (C / C.shift(1) - 1).where(elig.shift(1, fill_value=False))
    wgt = MC.shift(1).where(ret_w.notna())
    idx = (1 + (ret_w * wgt).sum(axis=1) / wgt.sum(axis=1)).cumprod()
    i5, i40 = idx > idx.rolling(5).mean(), idx > idx.rolling(40).mean()
    reg = (i5.astype(int) * 2 + i40.astype(int)).astype(float)
    D["regime"] = pd.DataFrame(np.repeat(reg.values[:, None], C.shape[1], axis=1), index=C.index, columns=C.columns)
    mkt_code = {k: i for i, k in enumerate(sorted(meta.market.dropna().unique()))}
    D["mkt"] = pd.DataFrame(np.repeat(meta.reindex(C.columns).market.map(mkt_code).values[None, :], len(C), axis=0),
                            index=C.index, columns=C.columns).astype(float)
    D["month"] = pd.DataFrame(np.repeat(C.index.month.values[:, None], C.shape[1], axis=1), index=C.index,
                              columns=C.columns).astype(float)
    sec_code = {k: i for i, k in enumerate(sorted(meta.sector.dropna().unique()))}
    D["sector"] = pd.DataFrame(np.repeat(meta.reindex(C.columns).sector.map(sec_code).values[None, :], len(C), axis=0),
                               index=C.index, columns=C.columns).astype(float)
    labels = dict(
        ma_state={0: "5·20주선 아래", 1: "20주선 위·5주선 아래", 2: "5주선 위·20주선 아래", 3: "5·20주선 위"},
        lynch={0: "회생", 1: "경기순환", 2: "고성장", 3: "대형우량", 4: "중간 성장", 5: "저성장"},
        regime={0: "지수 5·40주선 아래", 1: "40주선 위·5주선 아래", 2: "5주선 위·40주선 아래", 3: "지수 5·40주선 위"},
        mkt={v: k for k, v in mkt_code.items()}, sector={v: k for k, v in sec_code.items()},
    )
    return elig, fwd, big, crash, ep, F, D, labels


def long_frame(elig, fwd, big, crash, ep, F, D, lag):
    mask = elig & fwd.notna()
    st = lambda x: x.where(mask).stack(future_stack=True)
    base = pd.DataFrame({"fwd": st(fwd), "big": st(big), "crash": st(crash), "ep": st(ep.astype(float))}).dropna(subset=["fwd"])
    cols = {}
    for k, v in {**F, **D}.items():
        x = v.shift(lag) if lag else v
        cols[k] = x.where(mask).stack(future_stack=True).reindex(base.index)
    X = pd.DataFrame(cols, index=base.index)
    df = pd.concat([base, X], axis=1)
    df.index.names = ["date", "sym"]
    return df.reset_index()


CR = {}


def cond_row(name, family, kind, x, big, ep, n_ep, base_rate):
    """x: bool Series(만족 여부, NaN 은 판정 불가로 제외)."""
    ok = x.notna()
    xs = x[ok].astype(bool)
    b = big[ok]
    e = ep[ok]
    nX = int(xs.sum())
    if nX == 0 or (~xs).sum() == 0:
        return None
    prec = b[xs].mean()
    ep_x = int(e[xs].sum())
    ep_cov = int(e.sum())
    recall = ep_x / ep_cov if ep_cov else np.nan
    return dict(cond=name, family=family, kind=kind, n_obs=nX, share=nX / len(xs), episodes=ep_x,
                ep_covered=ep_cov, recall=recall, precision=prec, lift=prec / base_rate,
                veto=b[~xs].mean() / base_rate,
                crash_lift=CR["c"][ok][xs].mean() / CR["base"], mean_fwd=CR["f"][ok][xs].mean(),
                med_fwd=CR["f"][ok][xs].median(), mean_rest=CR["f"][ok][~xs].mean())


def analyse(m, df, lag, n_trials):
    base_rate = df.big.mean()
    CR.update(c=df.crash, f=df.fwd, base=df.crash.mean())
    n_ep = int(df.ep.sum())
    big, ep = df.big, df.ep
    rows, bins, ics = [], [], []
    # 연속
    R = {}
    for f in CONT:
        if df[f].notna().mean() < 0.2:
            continue
        q = df.groupby("date")[f].rank(pct=True)
        R[f] = q
        b20 = np.ceil(q * 20).clip(1, 20)
        g = df.assign(_b=b20).dropna(subset=["_b"]).groupby("_b")
        st = g.agg(n=("fwd", "size"), lo=(f, "min"), hi=(f, "max"), mean=("fwd", "mean"), median=("fwd", "median"),
                   skew=("fwd", "skew"), win=("fwd", lambda s: (s > 0).mean()), precision=("big", "mean"),
                   episodes=("ep", "sum"))
        st["lift"] = st.precision / base_rate
        st["recall"] = st.episodes / df.loc[q.notna(), "ep"].sum()
        st = st.reset_index().rename(columns={"_b": "bin"})
        st.insert(0, "feat", f)
        bins.append(st)
        tmp = pd.DataFrame({"d": df.date, "a": q, "b": df.groupby("date").fwd.rank(pct=True)}).dropna()
        ic = tmp.groupby("d").apply(lambda z: z.a.corr(z.b) if len(z) >= 30 else np.nan, include_groups=False).dropna()
        ics.append(dict(feat=f, ic=ic.mean(), t=ic.mean() / (ic.std() / np.sqrt(len(ic))) if len(ic) > 2 else np.nan,
                        weeks=len(ic)))
        for k in range(1, 20):
            for op, xs in ((">=", q >= k / 20), ("<=", q <= k / 20)):
                rr = cond_row(f"{f} {op} p{k * 5}", f, "cont", xs.where(q.notna()), big, ep, n_ep, base_rate)
                if rr:
                    rr.update(feat=f, op=op, k=k, val=float(df.loc[(q - k / 20).abs() < 0.025, f].median()))
                    rows.append(rr)
                    n_trials += 1
    # 이산
    for f in DISC:
        v = df[f]
        if v.notna().mean() < 0.2:
            continue
        vals = v.dropna().unique()
        if f == "sector":
            vc = df.loc[df.ep == 1, f].value_counts()
            vals = vc[vc >= 30].index
        for val in sorted(vals):
            rr = cond_row(f"{f} = {LAB.get(f, {}).get(int(val), int(val))}", f, "disc", (v == val).where(v.notna()),
                          big, ep, n_ep, base_rate)
            if rr:
                rr.update(feat=f, op="==", k=int(val), val=float(val))
                rows.append(rr)
                n_trials += 1
    C = pd.DataFrame(rows)
    # 고원(연속 임계): 같은 feat·op 에서 이웃 ±1 칸 lift ≥ 피크×0.8
    C["plateau"] = np.nan
    for (f, op), g in C[C.kind == "cont"].groupby(["feat", "op"]):
        g = g.sort_values("k")
        l = g.lift.values
        for i, idx in enumerate(g.index):
            nb = [l[j] for j in (i - 1, i + 1) if 0 <= j < len(l)]
            C.loc[idx, "plateau"] = float(all(x >= GATE["plateau"] * l[i] for x in nb))
    C["need"] = (C.recall >= GATE["need_recall"]) & (C.veto <= GATE["need_veto"])
    C["suff"] = (C.lift >= GATE["suff_lift"]) & (C.episodes >= GATE["suff_ep"])
    C.loc[C.kind == "cont", "need"] &= C.plateau == 1
    C.loc[C.kind == "cont", "suff"] &= C.plateau == 1

    # 조합(2개): 계열별 최고 조건(사건 ≥100, 고원) 상위 40개끼리, 다른 계열만
    cand = C[(C.episodes >= GATE["suff_ep"]) & ((C.kind == "disc") | (C.plateau == 1)) & (C.lift > 1)]
    cand = cand.sort_values("lift", ascending=False).groupby("family").head(2).head(40)
    pairs = []
    masks = {}
    for _, r in cand.iterrows():
        if r.kind == "cont":
            q = R[r.feat]
            masks[r.cond] = ((q >= r.k / 20) if r.op == ">=" else (q <= r.k / 20)).where(q.notna())
        else:
            masks[r.cond] = (df[r.feat] == r.val).where(df[r.feat].notna())
    lift1 = cand.set_index("cond").lift
    for a, b in combinations(cand.cond, 2):
        if cand.set_index("cond").family[a] == cand.set_index("cond").family[b]:
            continue
        x = (masks[a].astype("boolean") & masks[b].astype("boolean"))
        x = x.where(masks[a].notna() & masks[b].notna())
        rr = cond_row(f"{a} & {b}", "pair", "pair", x, big, ep, n_ep, base_rate)
        n_trials += 1
        if rr:
            rr["gain"] = rr["lift"] / max(lift1[a], lift1[b])
            rr["pass"] = (rr["lift"] >= GATE["pair_mult"] * max(lift1[a], lift1[b])) and rr["episodes"] >= GATE["pair_ep"]
            pairs.append(rr)
    P = pd.DataFrame(pairs)
    return C, pd.concat(bins), pd.DataFrame(ics), P, base_rate, n_ep, n_trials


LAB = {}


def main(m):
    global LAB
    t0 = time.time()
    w, meta = load(m)
    log(m, "load", w["close"].shape)
    elig, fwd, big, crash, ep, F, D, LAB = build(m, w, meta)
    log(m, "build")
    out = dict(market=m, gate=GATE, horizon=H, top=TOP, cool=COOL, cfg=CFG[m], lags={})
    n_trials = 0
    for lag in LAGS:
        df = long_frame(elig, fwd, big, crash, ep, F, D, lag)
        log(m, f"lag{lag} rows", len(df))
        C, Bn, IC, P, br, n_ep, n_trials = analyse(m, df, lag, n_trials)
        tag = f"{m}_lag{lag}" + ("_v2" if TARGET == "v2" else "")
        C.to_csv(os.path.join(OUT, f"step0_{tag}_conds.csv"), index=False)
        Bn.to_csv(os.path.join(OUT, f"step0_{tag}_bins.csv"), index=False)
        IC.to_csv(os.path.join(OUT, f"step0_{tag}_ic.csv"), index=False)
        if len(P):
            P.sort_values("lift", ascending=False).to_csv(os.path.join(OUT, f"step0_{tag}_pairs.csv"), index=False)
        keep = ["cond", "recall", "precision", "lift", "veto", "crash_lift", "mean_fwd", "med_fwd", "episodes"]
        out["lags"][lag] = dict(
            rows=len(df), base_rate=br, episodes=n_ep, weeks=int(df.date.nunique()),
            start=str(df.date.min().date()), end=str(df.date.max().date()),
            need=C[C.need].sort_values("recall", ascending=False)[keep].head(30).to_dict("records"),
            suff=C[C.suff].sort_values("lift", ascending=False)[keep].head(30).to_dict("records"),
            pairs=(P[P["pass"]].sort_values("lift", ascending=False)[keep + ["gain"]].head(30).to_dict("records")
                   if len(P) else []),
            ic=IC.sort_values("ic", key=abs, ascending=False).to_dict("records"),
        )
        log(m, f"lag{lag} need {int(C.need.sum())} suff {int(C.suff.sum())} pairs {int(P['pass'].sum()) if len(P) else 0}")
    out["n_trials"] = n_trials
    out["sec"] = round(time.time() - t0)
    out["target"] = TARGET
    with open(os.path.join(OUT, f"step0_{m}" + ("_v2" if TARGET == "v2" else "") + ".json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=float)
    log(m, "done", out["sec"], "s")


if __name__ == "__main__":
    for mk in (sys.argv[1:] or ["KR", "US"]):
        main(mk)
