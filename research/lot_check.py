# -*- coding: utf-8 -*-
"""1주 단위 검증 (2026-12-14) — 랩당 원금 300만·500만·1,000만 원, 정수 주식(quant_engine lot_capital).
두 랩: v1.9(실전) · 새 전략(리버모어 랩 확정 후보). 매달 적립은 넣지 않는다(원금이 작은 채로 가는 보수적 가정).
⚠️ 패널 가격은 수정주가 — 과거 액면분할 전 실제 호가는 더 비쌌다(삼성 등). 그래서 과거 구간은 1주 제약이 실제보다 느슨하게 잡힌다.
출력 results/lot_check_KR.json"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step3_search as S3  # noqa: E402
UQ, ROOT = S3.UQ, S3.ROOT

def specs():
    base = UQ._fill(UQ.PRESETS[S3.V19], "KR"); base = dict(base, start="2017-06-01", end="2026-12-31", cost=S3.COST["KR"])
    liq = [f for f in base["filters"] if f["field"] == "marcap"]
    new = dict(copy.deepcopy(base), filters=liq + [dict(field="vol:26", op="pct<=", value=0.6), dict(field="rev_yoy", op=">=", value=20)], logic="",
               entry=dict(copy.deepcopy(base["entry"]), init=0.25, pyramid=[[5, 0.25], [10, 0.25], [15, 0.25]], on="nh", cap=0.2),
               exit=dict(stop=0, trail=[[0, 15]], cooldown=2, min_hold=0, signals=[dict(type="ma_break", n=10)]), max_pos=10, max_new=2)
    return {"v1.9": base, "새 전략(리버모어 랩)": new}

def main():
    P = UQ._panel("KR"); out = {}
    for name, sp in specs().items():
        for cap in (None, 3e6, 5e6, 1e7):
            s = dict(copy.deepcopy(sp), lot_capital=cap)
            r = UQ.run_raw("KR", s, P); st = r["stats"]; t = r["trades"]
            key = f"{name} | " + ("소수 주식(기존)" if cap is None else f"{int(cap/1e4)}만 원")
            out[key] = dict(CAGR=round(float(st["CAGR"]), 2), MDD=round(float(st["MDD"]), 2), Calmar=round(float(st["Calmar"]), 3),
                            buys=int(t["구분"].isin(["매수"]).sum()), adds=int((t["구분"] == "불타기").sum()),
                            avg_stock=round(float(r["exposure"].mean()) * 100, 1))
            print(key, out[key], flush=True)
    json.dump(out, open(os.path.join(ROOT, "results", "lot_check_KR.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
