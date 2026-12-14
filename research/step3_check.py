# -*- coding: utf-8 -*-
"""Step 3 검증 — 비중 이산화(3c 재실행) + 최종 후보 고원 격자 (2026-12-14)

3c 정정: run_raw 는 지수 게이트가 'MKT'(소속 시장별)이면 exposure.below 를 쓰지 않고 신규 차단만 한다
  → step3_search 의 3c 는 비중이 안 바뀌어 전부 같은 숫자였다(무효). 여기서는 엔진의 cash 규칙
  (지수가 n주선 아래면 주식 비중 × level, entry 모드에서도 실제로 덜어냄)으로 1.0/0.7/0.3/0.0 을 잰다.
고원 격자: 최종 1위 명세의 매수 임계 2개 × 각 5값, 매도 고점 −15/−20/−25 × 추세선 5/10/20주 → 225회.
  '고원' = 격자 중 기준선(CAGR·MDD 둘 다) 을 이기는 비율 + 1위 이웃(한 칸씩) 이 이기는지.
출력: results/step3_check_<M>.json · results/step3_check_<M>_grid.csv
"""
import copy
import itertools
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step3_search as S3  # noqa: E402

UQ = S3.UQ
ROOT = S3.ROOT
CASH_IDX = {"KR": "KOSPI", "US": "SPX"}


def main(m):
    t0 = time.time()
    P = UQ._panel(m)
    base = UQ._fill(UQ.PRESETS[S3.V19], m)
    base = dict(base, start="2017-06-01" if m == "KR" else "2014-03-01", end="2026-12-31", cost=S3.COST[m])
    R = pd.read_csv(os.path.join(ROOT, "results", f"step3_{m}_runs.csv"))
    B = R[R.stage == "base"].iloc[0]
    beats = lambda r: r["CAGR"] > B.CAGR and r["MDD"] > B.MDD
    cands = {n: f for n, _g, f in S3.CANDS[m]}
    liq = [f for f in base["filters"] if f["field"] == "marcap"]

    def spec_of(buy, exits):
        if buy == "v1.9 매수":
            s = copy.deepcopy(base)
        else:
            s = dict(copy.deepcopy(base), filters=liq + [copy.deepcopy(cands[n]) for n in buy.split(" & ")], logic="")
        s["exit"] = S3._exit(*exits)
        return s

    def run(spec):
        st = UQ.run_raw(m, copy.deepcopy(spec), P)["stats"]
        g = lambda k: float(st[k]) if st.get(k) is not None and st[k] == st[k] else None
        return dict(CAGR=round(g("CAGR") if g("CAGR") is not None else -99, 2), MDD=round(g("MDD") if g("MDD") is not None else -99, 2),
                    Calmar=round(g("Calmar"), 3) if g("Calmar") is not None else None, sells=int(st.get("매도건수") or 0))

    fin = R[R.beats_base & R.stage.isin(["3b1", "3b2"])].sort_values("Calmar", ascending=False)
    fin = fin.drop_duplicates(subset=["CAGR", "MDD"]).head(3)
    out = dict(market=m, base=dict(CAGR=B.CAGR, MDD=B.MDD, Calmar=B.Calmar), finals=[], cash=[], grid=None)
    if not len(fin):
        out["note"] = "기준선을 CAGR·MDD 둘 다 이긴 후보 없음"
        json.dump(out, open(os.path.join(ROOT, "results", f"step3_check_{m}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(m, "no finals", flush=True)
        return
    for _, r in fin.iterrows():
        exits = eval(r.exits) if isinstance(r.exits, str) else r.exits
        spec = spec_of(r.buy, exits)
        out["finals"].append(dict(name=r["name"], CAGR=r.CAGR, MDD=r.MDD, Calmar=r.Calmar))
        for n in (5, 40):
            for lv in (0.7, 0.3, 0.0):
                s2 = dict(spec, cash=dict(index=CASH_IDX[m], rule="ma", n=n, unit="w", level=lv, reentry="ma"))
                x = run(s2)
                out["cash"].append(dict(name=r["name"], rule=f"{CASH_IDX[m]} {n}주선 아래 ×{lv}", **x, beats=beats(x)))
    print(m, "cash done", round(time.time() - t0), flush=True)

    # 고원 격자 — 1위
    top = fin.iloc[0]
    exits0 = eval(top.exits) if isinstance(top.exits, str) else top.exits
    spec0 = spec_of(top.buy, exits0)
    fi = [i for i, f in enumerate(spec0["filters"]) if f["field"] != "marcap" and f["op"] in ("pct<=", "pct>=", ">=")][:2]
    axes = []
    for i in fi:
        f = spec0["filters"][i]
        v = f["value"]
        step = 0.05 if f["op"].startswith("pct") else (5 if abs(v) >= 10 else 1)
        axes.append([round(v + k * step, 4) for k in (-2, -1, 0, 1, 2)])
    trails, mas = [15, 20, 25], [5, 10, 20]
    has_ma = any(s.get("type") == "ma_break" for s in spec0["exit"]["signals"])
    rows = []
    for vals in itertools.product(*axes):
        for tr in trails:
            for ma in (mas if has_ma else [None]):
                s = copy.deepcopy(spec0)
                for i, v in zip(fi, vals):
                    s["filters"][i]["value"] = v
                if s["exit"]["trail"]:
                    s["exit"]["trail"] = [[0, tr]]
                if ma:
                    for sg in s["exit"]["signals"]:
                        if sg.get("type") == "ma_break":
                            sg["n"] = ma
                x = run(s)
                rows.append(dict(**{f"v{k}": v for k, v in enumerate(vals)}, trail=tr, ma=ma, **x, beats=beats(x)))
    G = pd.DataFrame(rows)
    G.to_csv(os.path.join(ROOT, "results", f"step3_check_{m}_grid.csv"), index=False)
    c0 = G
    for k, v in enumerate(axes):
        c0 = c0[c0[f"v{k}"] == v[2]]
    out["grid"] = dict(name=top["name"], axes=[spec0["filters"][i]["field"] for i in fi], values=axes,
                       n=len(G), beat_share=round(float(G.beats.mean()), 3),
                       calmar_median=round(float(G.Calmar.median()), 3), calmar_p10=round(float(G.Calmar.quantile(0.1)), 3),
                       center=c0.to_dict("records"),
                       by_axis={c: G.groupby(c).agg(beat=("beats", "mean"), cagr=("CAGR", "median"), mdd=("MDD", "median"),
                                                     calmar=("Calmar", "median")).round(3).reset_index().to_dict("records")
                                for c in [f"v{k}" for k in range(len(axes))] + ["trail"] + (["ma"] if has_ma else [])})
    out["sec"] = round(time.time() - t0)
    with open(os.path.join(ROOT, "results", f"step3_check_{m}.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    print(m, "done", len(G), out["sec"], flush=True)


if __name__ == "__main__":
    for mk in (sys.argv[1:] or ["KR", "US"]):
        main(mk)
