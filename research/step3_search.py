# -*- coding: utf-8 -*-
"""Step 3 — 매수 조합(n=2·3) + 매도 규칙 탐색 (2026-12-14, 차니 설계)

엔진: quant_engine(ui_quant.run_raw) — 실전 v1.9 와 같은 엔진·같은 체결(다음 주 시가, 고점 = 보유 중 최고 종가,
      스탑 = 주중 저가). 전 기간·전 종목, 분할 없음(차니). 비용 편도 0.3% + 슬리피지 한국 0.2%·미국 0.1%.
기준선 = 실전 v1.9 명세 그대로(비용만 위 값으로).

3a 매수 조합: Step 0 v2·Step 1 에서 남은 조건(백분위 = 그 주 모수 안)으로 2개·3개 조합(같은 계열끼리는 묶지 않음).
   매도는 '고점 −20%' 하나로 고정(조합마다 매도가 달라 섞이지 않게), 순위 RS, 10종목, 불타기·지수 게이트 v1.9 그대로.
3b 매도 탐색: 3a 상위 3개 + v1.9 매수 각각에 매도 규칙 단독 → 상위 8개의 2개 조합.
   계열: 가격(고점 −10~−30%·조이기·풀기) · 추세(5·10·20주선 종가 이탈) · 캔들·거래량(대량거래 도지·큰 음봉·클라이맥스)
         · 모멘텀(RS<70·<50·RSI 꺾임·MACD 약세) · 펀더멘털(영업익 YoY<0) · 시간(최소 보유 13·26주) · 순위(상위 m 밖)
   ① '주간 리밸런싱만' = 순위 이탈(rank_out, 상위 20 밖)로 근사 — 엔진에 '조건 탈락 매도'가 없다.
3c 비중 이산화: 최종 후보에 지수 레짐별 주식 비중 1.0/0.7/0.3/0.0(5주선·40주선 아래) 비교.
3d 고원: 최종 매수 조합의 각 임계를 ±5%p 흔들어 기준선 대비 우위가 유지되는지.
채택 = CAGR·MDD 둘 다 기준선보다 나을 것.
출력: results/step3_<M>.json · results/step3_<M>_runs.csv
"""
import copy
import itertools
import json
import os
import sys
import time

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ui_quant as UQ  # noqa: E402

COST = {"KR": 0.005, "US": 0.004}
V19 = "🟢 지금 실전 규칙 (v1.9 · 교집합 10종목)"

# (이름, 계열, 필터)
CANDS = {
    "KR": [
        ("변동성≤p60", "vol", dict(field="vol:26", op="pct<=", value=0.60)),
        ("26주수익≥p85", "mom", dict(field="ret:26", op="pct>=", value=0.85)),
        ("RS≥85", "mom", dict(field="rs", op=">=", value=85)),
        ("영업익YoY≥p80", "growth", dict(field="op_yoy", op="pct>=", value=0.80)),
        ("이익개선폭≥p85", "growth", dict(field="oi_g", op="pct>=", value=0.85)),
        ("순이익YoY≥p75", "growth", dict(field="ni_yoy", op="pct>=", value=0.75)),
        ("영업이익률≥p90", "quality", dict(field="opm", op="pct>=", value=0.90)),
        ("시총≥p60", "size", dict(field="marcap", op="pct>=", value=0.60)),
        ("PSR≤p10", "value", dict(field="psr", op="pct<=", value=0.10)),
        ("매출YoY≥20(고성장)", "type", dict(field="rev_yoy", op=">=", value=20)),
        ("흑자전환", "v19", dict(field="op_turn", op="==", value=1)),
        ("5주선 위", "trend", dict(field="ma_gap:5", op=">", value=0)),
    ],
}
# 미국: Step 0 v2 미국 상위(반도체·저PSR·고GPM·소형) + 한국에서 나온 '깨끗한 추세'(교차 확인용)
CANDS["US"] = [
    ("반도체 업종", "sector", dict(field="sector", op="contains", value="Semiconductors")),
    ("PSR≤p10", "value", dict(field="psr", op="pct<=", value=0.10)),
    ("매출총이익률≥p85", "quality", dict(field="gpm", op="pct>=", value=0.85)),
    ("시총≤p20", "size", dict(field="marcap", op="pct<=", value=0.20)),
    ("영업익YoY≥p90", "growth", dict(field="op_yoy", op="pct>=", value=0.90)),
    ("변동성≤p60", "vol", dict(field="vol:26", op="pct<=", value=0.60)),
    ("26주수익≥p85", "mom", dict(field="ret:26", op="pct>=", value=0.85)),
    ("RS≥85", "mom", dict(field="rs", op=">=", value=85)),
    ("매출YoY≥20(고성장)", "type", dict(field="rev_yoy", op=">=", value=20)),
    ("흑자전환", "v19", dict(field="op_turn", op="==", value=1)),
    ("5주선 위", "trend", dict(field="ma_gap:5", op=">", value=0)),
]

EXITS = {
    "고점-10%": dict(trail=[[0, 10]]), "고점-15%": dict(trail=[[0, 15]]), "고점-20%": dict(trail=[[0, 20]]),
    "고점-25%": dict(trail=[[0, 25]]), "고점-30%": dict(trail=[[0, 30]]),
    "조이기(25→20→15)": dict(trail=[[0, 25], [50, 20], [100, 15]]), "풀기(15→25→35)": dict(trail=[[0, 15], [50, 25], [100, 35]]),
    "5주선 이탈": dict(signals=[dict(type="ma_break", n=5)]), "10주선 이탈": dict(signals=[dict(type="ma_break", n=10)]),
    "20주선 이탈": dict(signals=[dict(type="ma_break", n=20)]),
    "대량거래 도지(2배)": dict(signals=[dict(type="doji_vol", vol_x=2)]), "대량거래 도지(3배)": dict(signals=[dict(type="doji_vol", vol_x=3)]),
    "큰 음봉 -10%": dict(signals=[dict(type="bear", pct=10)]), "큰 음봉 -15%": dict(signals=[dict(type="bear", pct=15)]),
    "클라이맥스 전량": dict(signals=[dict(type="climax", rule="combo", action="sell")]),
    "클라이맥스 절반": dict(signals=[dict(type="climax", rule="combo", action="half")]),
    "RS<70": dict(signals=[dict(type="field", field="rs", op="<", value=70)]),
    "RS<50": dict(signals=[dict(type="field", field="rs", op="<", value=50)]),
    "RSI 꺾임(14·70)": dict(signals=[dict(type="rsi_down", n=14, level=70)]),
    "MACD 약세": dict(signals=[dict(type="macd_neg")]),
    "영업익YoY<0": dict(signals=[dict(type="field", field="op_yoy", op="<", value=0)]),
    "최소보유13주+고점-20%": dict(trail=[[0, 20]], min_hold=13),
    "최소보유26주+고점-20%": dict(trail=[[0, 20]], min_hold=26),
    "①주간 리밸런싱만(상위20 밖)": dict(signals=[dict(type="rank_out", m=20)]),
}


def _exit(*names):
    e = dict(stop=0, trail=[], cooldown=2, min_hold=0, signals=[])
    for n in names:
        x = EXITS[n]
        if x.get("trail"):
            e["trail"] = x["trail"] if not e["trail"] else e["trail"]     # 둘 다 트레일이면 첫 번째
        e["min_hold"] = max(e["min_hold"], x.get("min_hold", 0))
        e["signals"] = e["signals"] + copy.deepcopy(x.get("signals", []))
    return e


def main(m):
    t0 = time.time()
    P = UQ._panel(m)
    base = UQ._fill(UQ.PRESETS[V19], m)
    base = dict(base, start="2017-06-01" if m == "KR" else "2014-03-01", end="2026-12-31", cost=COST[m])
    runs = []

    def run(name, stage, spec, **meta):
        r = UQ.run_raw(m, copy.deepcopy(spec), P)
        st = r["stats"]
        g = lambda k, d=3: (round(float(st[k]), d) if st.get(k) is not None and st[k] == st[k] else None)
        row = dict(stage=stage, name=name, CAGR=g("CAGR", 2) if g("CAGR") is not None else -99.0,
                   MDD=g("MDD", 2) if g("MDD") is not None else -99.0, Calmar=g("Calmar"), Sharpe=g("Sharpe"),
                   sells=int(st.get("매도건수") or 0), win=g("승률", 1), BM_CAGR=g("BM_CAGR", 2), **meta)
        runs.append(row)
        return row

    B = run("v1.9 기준선", "base", base)
    print(m, "base", B, flush=True)
    liq = [f for f in base["filters"] if f["field"] == "marcap"]
    ex20 = _exit("고점-20%")
    ref = run("v1.9 매수 + 고점-20%만", "3a", dict(base, exit=ex20))
    beats = lambda r: r["CAGR"] > B["CAGR"] and r["MDD"] > B["MDD"]

    # 3a 매수 조합
    C = CANDS[m]
    combos = [c for k in (2, 3) for c in itertools.combinations(range(len(C)), k)
              if len({C[i][1] for i in c}) == k]
    print(m, "3a combos", len(combos), flush=True)
    a_rows = []
    for c in combos:
        spec = dict(base, filters=liq + [copy.deepcopy(C[i][2]) for i in c], logic="", exit=ex20)
        r = run(" & ".join(C[i][0] for i in c), "3a", spec, n=len(c), ids=list(c))
        a_rows.append((r, spec))
    a_ok = sorted([x for x in a_rows if beats(x[0])], key=lambda x: -(x[0]["Calmar"] or -9))
    print(m, "3a beats", len(a_ok), round(time.time() - t0), "s", flush=True)

    # 3d 고원(상위 3개)
    plate = []
    for r, spec in a_ok[:3]:
        ok = tot = 0
        for j, f in enumerate(spec["filters"]):
            if f["field"] == "marcap" or f["op"] not in ("pct<=", "pct>=", ">="):
                continue
            for d in (-1, 1):
                s2 = copy.deepcopy(spec)
                v = s2["filters"][j]["value"]
                s2["filters"][j]["value"] = (v + d * 0.05) if f["op"].startswith("pct") else (v + d * 5)
                rr = run(r["name"] + f" | 고원 {f['field']} {s2['filters'][j]['value']:g}", "3d", s2)
                tot += 1
                ok += beats(rr)
        plate.append(dict(name=r["name"], neighbors=tot, beat=ok))

    # 3b 매도 탐색
    buys = [("v1.9 매수", base)] + [(r["name"], spec) for r, spec in a_ok[:3]]
    b_best = []
    for bname, bspec in buys:
        singles = []
        for en in EXITS:
            r = run(f"{bname} | {en}", "3b1", dict(bspec, exit=_exit(en)), buy=bname, exits=[en])
            singles.append(r)
        top = sorted(singles, key=lambda r: -(r["Calmar"] or -9))[:8]
        for a, b in itertools.combinations([r["exits"][0] for r in top], 2):
            run(f"{bname} | {a} + {b}", "3b2", dict(bspec, exit=_exit(a, b)), buy=bname, exits=[a, b])
        cand = [r for r in runs if r.get("buy") == bname and r["stage"] in ("3b1", "3b2")]
        b_best += sorted([r for r in cand if beats(r)], key=lambda r: -(r["Calmar"] or -9))[:5]
        print(m, "3b", bname, len(cand), round(time.time() - t0), "s", flush=True)

    # 3c 비중 이산화(레짐별 1.0/0.7/0.3/0.0) — 최종 상위 3개에
    fin = sorted(b_best, key=lambda r: -(r["Calmar"] or -9))[:3]
    for r in fin:
        bspec = dict(buys)[r["buy"]]
        for ma in (5, 40):
            for lv in (0.7, 0.3, 0.0):
                # ⚠️ 12-14 정정: exposure.below 는 지수 'MKT'(소속 시장 게이트)일 때 run_raw 가 쓰지 않는다(신규 차단만)
                #   → 첫 실행의 3c 는 전부 같은 숫자(무효). cash 규칙으로 잰다 — 결과는 step3_check.py 가 정본.
                s2 = dict(bspec, exit=_exit(*r["exits"]),
                          cash=dict(index={"KR": "KOSPI", "US": "SPX"}[m], rule="ma", n=ma, unit="w", level=lv, reentry="ma"))
                run(f"{r['name']} | 비중 {ma}주선 아래 ×{lv}", "3c", s2, buy=r["buy"], exits=r["exits"])

    R = pd.DataFrame(runs)
    R["beats_base"] = (R.CAGR > B["CAGR"]) & (R.MDD > B["MDD"])
    R.to_csv(os.path.join(ROOT, "results", f"step3_{m}_runs.csv"), index=False)
    out = dict(market=m, cost=COST[m], base=B, ref_v19_buy_trail20=ref, n_runs=len(R),
               a_beats=[x[0] for x in a_ok[:15]], plateau=plate,
               best=R[R.beats_base & R.stage.isin(["3b1", "3b2", "3c"])].sort_values("Calmar", ascending=False)
               .head(20).to_dict("records"),
               sec=round(time.time() - t0))
    with open(os.path.join(ROOT, "results", f"step3_{m}.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    print(m, "done", len(R), out["sec"], "s", flush=True)


if __name__ == "__main__":
    for mk in (sys.argv[1:] or ["KR", "US"]):
        main(mk)
