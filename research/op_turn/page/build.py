# -*- coding: utf-8 -*-
"""전 전략 표의 자료(rows.csv · conds.json)를 만든다. main 체크아웃에서: python build.py <가혹 결과…,> <현실 결과 or -> <out 폴더>"""
import gzip, json, os, sys, csv
sys.path[:0] = [os.path.join(os.getcwd(), "research"), os.getcwd()]
import exhaustive_search as E
N = {"rs": "상대강도(RS)", "ma_gap:5": "5주선 이격", "ma_gap:20": "20주선 이격", "ma_gap:40": "40주선 이격", "dist_hi:52": "52주 고점 근접도", "ma_x:10-40": "10주선/40주선 간격", "macd_hist": "MACD 오실레이터", "ret:13": "13주 수익률", "rs_chg:13": "RS 13주 변화", "rsi:14": "RSI", "vol:26": "26주 변동성", "vol_x:4": "거래량 배수(4주)", "per": "PER", "pbr": "PBR", "psr": "PSR", "opm": "영업이익률", "roe": "ROE", "debt": "부채비율", "rev_yoy": "매출 증가율(전년비)", "rev_qoq": "매출 증가율(전분기비)", "op_yoy": "영업이익 증가율", "ni_yoy": "순이익 증가율", "oi_g": "이익 개선폭", "op_turn": "흑자전환", "acc": "이익가속"}
K = {"max_pos": "최대 종목", "max_w": "종목당 비중", "rebalance": "교체 주기(주)", "trail": "고점 대비 손절%", "cooldown": "재매수 금지(주)", "index_ma": "지수 이평", "max_new": "주당 신규", "init": "첫 매수 비율", "min_hold": "최소 보유(주)", "rank_out": "순위 이탈", "ma_entry": "진입 이평", "weight": "비중 방식", "trim": "비중 줄이기"}
g = lambda x: f"{x:g}"
def cond(f):
    k, o, v = f["field"], f["op"], f["value"]; n = N.get(k, k)
    if o == "pct_between": a, b = (round(x * 100) for x in v); return f"{n} 상위 {100 - a}%" if b >= 100 else f"{n} 하위 {b}%" if a <= 0 else f"{n} 하위 {a}~{b}%"
    if o.startswith("pct"): v = round(float(v) * 100); return f"{n} 상위 {100 - v}%" if ">" in o else f"{n} 하위 {v}%"
    if k in ("op_turn", "acc"): return n
    return f"{n} {({'>=': '≥', '<=': '≤'}).get(o, o)} {g(float(v)) if isinstance(v, (int, float)) else v}"
def label(u, b):
    if u.endswith("|base"): return ["v1.9 (기준)"]
    s = E.spec_of(u, b); L = [cond(f) for f in s["filters"] if f["field"] != "marcap"]; t = u.split("|")[3].split("~")[1:]
    for x in t:
        if "=" in x: L += [f"{K.get(a, a)} {c}" for a, _, c in (y.partition("=") for y in x.split(","))]
    return L
REV = {"psr", "opm", "gpm", "rev_yoy", "rev_qoq", "rev_acc"}
def main(worst, real, out):
    W, R = {}, {}
    for p in worst.split(","):
        for l in gzip.open(p, "rt", encoding="utf-8"): r = json.loads(l); W[r["uid"]] = r
    if real != "-":
        for l in gzip.open(real, "rt", encoding="utf-8"): r = json.loads(l); R[r["uid"]] = r
    C, rows, x = {}, [], lambda r, k, n=1: "" if not r or r.get(k) is None else g(round(r[k], n))
    for m, st in (("KR", "2004-08-16"), ("US", "2014-03-01")):
        b = E.base_spec(m, start=st, end="2026-12-07")
        for l in open(f"results/exhaustive/tried.{m}.jsonl", encoding="utf-8"):
            r = json.loads(l); u = r["uid"]; L = label(u, b); w = W.get(u) if m == "KR" else None; q = R.get(u); rev = m == "US" and any(z.split(":")[0].split("pct")[0].rstrip("<>=") in REV for z in u.split("|")[3].split("~")[0].split("+"))
            rows.append([m[0], " ".join(str(C.setdefault(c, len(C))) for c in L), x(r, "CAGR"), x(r, "MDD"), x(r, "Sharpe", 2), x(r, "승률", 0), x(r, "매도", 0), x(w, "CAGR"), x(w, "MDD"), x(q, "CAGR"), x(q, "MDD"), 1 if rev else ""])
    os.makedirs(out, exist_ok=True); json.dump(list(C), open(f"{out}/conds.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",\n", ":"))
    with open(f"{out}/rows.csv", "w", encoding="utf-8", newline="") as f: csv.writer(f, lineterminator="\n").writerows([["m", "conds", "cagr", "mdd", "sharpe", "win", "sells", "cagr_low", "mdd_low", "cagr_real", "mdd_real", "rev"]] + rows)
    print(len(rows), len(C), os.path.getsize(f"{out}/rows.csv"))
main(*sys.argv[1:4])
