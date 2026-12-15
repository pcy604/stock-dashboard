"""한국 재무 과거 보충 (2026-12-15) — 패널의 한국 재무가 2017년부터라 백테스트가 2017-06에서 시작했다.

A. KRX 정보데이터시스템 전 종목 PER·PBR·EPS·BPS·DPS — 매주 금요일 단면, 2013-12~ (pykrx · KRX_ID/KRX_PW 로그인)
   · 그날 거래소가 보여준 값이라 그 자체로 시점(point-in-time) 데이터다(결산 후 약 4개월 늦게 바뀐다 — 보수적).
   · EPS 는 액면분할·병합 미반영이라 쓰지 않는다 → 순이익 = 시총 / PER, 자본 = 시총 / PBR 로 되푼다(패널 쪽에서).
     적자면 PER 이 비므로 EPS **부호**만 흑자/적자 판단에 쓴다.
B. OpenDART 재무정보 일괄다운로드(2015~) — 해외 러너에서 닿는지 먼저 탐침만 한다(DART 는 해외 접속을 자주 막는다).
   닿으면 다음 단계에서 내려받기를 붙이고, 안 닿으면 서울 서버(Oracle)에서 돌린다.

산출
  data/kr_bulk/krx_fund.parquet  (date, sym, bps, per, pbr, eps, div, dps) — Release 'kr-bulk'
  results/kr_bulk_cover.json     연도별 커버리지: 현 패널 vs KRX · DART 탐침 결과
실행: KRX_ID=… KRX_PW=… python tools/kr_bulk.py [--from 2013-12-27]
"""
import argparse
import json
import os
import re
import time

import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "kr_bulk")
FP = os.path.join(OUT, "krx_fund.parquet")
COLS = {"BPS": "bps", "PER": "per", "PBR": "pbr", "EPS": "eps", "DIV": "div", "DPS": "dps"}


def fridays(a, b):
    return [d for d in pd.date_range(a, b, freq="W-FRI")]


def krx_weekly(start):
    from pykrx import stock
    old = pd.read_parquet(FP) if os.path.exists(FP) else pd.DataFrame(columns=["date", "sym"])
    have = set(pd.to_datetime(old.date).dt.normalize()) if len(old) else set()
    end = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
    todo = [d for d in fridays(start, end) if d not in have]
    print(f"[KRX] 기존 {len(have)}주 · 받을 {len(todo)}주", flush=True)
    parts, fail = [], []
    t0 = time.time()
    for i, d in enumerate(todo):
        df = None
        for k in range(3):
            try:
                df = stock.get_market_fundamental(d.strftime("%Y%m%d"), market="ALL", prev=True)
                break
            except Exception as e:
                print(f"  {d.date()} 재시도 {k + 1}: {str(e)[:80]}", flush=True)
                time.sleep(5 * (k + 1))
        if df is None or not len(df):
            fail.append(str(d.date()))
            continue
        df = df.rename(columns=COLS)[[c for c in COLS.values() if c in df.rename(columns=COLS).columns]]
        df.index.name = "sym"
        df = df.reset_index()
        df["sym"] = df.sym.astype(str).str.zfill(6)
        df["date"] = d
        parts.append(df)
        if i % 25 == 0:
            print(f"  {d.date()} {len(df):,}종 · {i + 1}/{len(todo)} · {time.time() - t0:.0f}s", flush=True)
        time.sleep(0.7)
    new = pd.concat([old] + parts, ignore_index=True) if parts else old
    if len(new):
        new["date"] = pd.to_datetime(new.date)
        for c in COLS.values():
            if c in new.columns:
                new[c] = pd.to_numeric(new[c], errors="coerce").astype("float32")
        new = new.drop_duplicates(["date", "sym"], keep="last").sort_values(["date", "sym"])
        new.to_parquet(FP, index=False, compression="zstd")
    return new, fail


def coverage(k):
    pp = os.path.join(ROOT, "results", "quant_panel_KR.parquet")
    if not os.path.exists(pp) or not len(k):
        return {"note": "패널 또는 KRX 데이터 없음 — 비교 생략"}
    p = pd.read_parquet(pp, columns=["sym", "date", "per", "pbr", "psr", "marcap"])
    p["sym"] = p.sym.astype(str).str.zfill(6)
    k = k.copy()
    k["date"] = pd.to_datetime(k.date)
    p["date"] = pd.to_datetime(p.date).astype("datetime64[ns]")
    k["date"] = k.date.astype("datetime64[ns]")
    p = p.sort_values("date")
    k = k.sort_values("date")
    # 패널 날짜 라벨 = 다음 월요일(값은 그 전 금요일) → 금요일 단면을 뒤로(backward) 3일 안에서 붙인다
    m = pd.merge_asof(p, k[["date", "sym", "per", "pbr", "eps", "bps"]].rename(columns={"date": "kd"}),
                      left_on="date", right_on="kd", by="sym", direction="backward",
                      tolerance=pd.Timedelta(days=4), suffixes=("", "_krx"))
    m["y"] = m.date.dt.year
    pct = lambda s: round(float(s.mean() * 100), 1)
    out = {}
    for y, g in m.groupby("y"):
        out[int(y)] = {
            "PER(현재)": pct(g.per.notna()), "PER(KRX)": pct(g.per_krx.fillna(0) > 0),
            "흑/적 판단(KRX EPS 부호)": pct(g.eps.fillna(0) != 0),
            "PBR(현재)": pct(g.pbr.notna()), "PBR(KRX)": pct(g.pbr_krx.fillna(0) > 0),
            "매출 계열(현재 PSR)": pct(g.psr.notna())}
    # 겹치는 구간 정합: 현 패널 PER 과 KRX PER 의 차이(중앙값) — 두 원천이 같은 걸 재는지
    both = m[(m.per > 0) & (m.per_krx > 0)]
    rel = ((both.per_krx / both.per) - 1).abs()
    return {"by_year": out, "rows_panel": int(len(m)),
            "정합_PER": {"겹친 칸": int(len(both)), "상대차 중앙값": round(float(rel.median()), 3) if len(both) else None,
                        "20% 이내 비율": round(float((rel < 0.2).mean()), 3) if len(both) else None},
            "적자 EPS<0 비율": round(float((k.eps < 0).mean()), 3) if "eps" in k else None}


def dart_probe():
    """OpenDART 일괄다운로드 페이지가 이 러너에서 닿는지 + 파일 링크 모양."""
    u = "https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/main.do"
    try:
        r = requests.get(u, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        links = sorted(set(re.findall(r"""(?:href|onclick)=["']([^"']*(?:[Dd]own|\.zip)[^"']*)["']""", r.text)))
        return {"status": r.status_code, "bytes": len(r.content), "links": links[:40],
                "zip_names": sorted(set(re.findall(r"\d{4}_\d[A-Z]{1,2}_[A-Z]{2,4}_\d{8}\.zip", r.text)))[:60]}
    except Exception as e:
        return {"status": None, "error": str(e)[:200]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="a", default="2013-12-27")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    res = {"dart_probe": dart_probe()}
    print("[DART 탐침]", json.dumps(res["dart_probe"], ensure_ascii=False)[:800], flush=True)
    if os.environ.get("KRX_ID") and os.environ.get("KRX_PW"):
        k, fail = krx_weekly(pd.Timestamp(a.a))
        res.update({"krx_weeks": int(k.date.nunique()) if len(k) else 0, "krx_rows": int(len(k)), "krx_fail": fail})
        try:
            res["cover"] = coverage(k)
        except Exception as e:
            print(f"::warning::커버리지 비교 실패: {e}", flush=True)
            res["cover"] = {"error": str(e)[:300]}
    else:
        res["krx"] = "KRX_ID·KRX_PW 없음 — 건너뜀"
    with open(os.path.join(ROOT, "results", "kr_bulk_cover.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "dart_probe"}, ensure_ascii=False, default=str)[:3000])
    if res.get("krx_fail") and len(res["krx_fail"]) > 20:
        print(f"::error::KRX {len(res['krx_fail'])}주 실패")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
