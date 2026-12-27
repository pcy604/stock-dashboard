"""SEC Financial Statement Data Sets(분기 일괄 ZIP, 2009Q1~) → 미국 분기 재무 원천 (2026-12-15).

왜: 지금 미국 재무는 leaders_build 가 회사별 companyfacts API 를 한 장씩 받아 태그 4개(매출·매출총이익·
    OperatingIncomeLoss·순이익)만 본다. 그래서 패널에서 영업익 YoY 51%·매출총이익률 44%·2014~17 매출 약 78%.
    회사마다 같은 숫자를 다른 태그로 적는다(은행 InterestAndDividendIncomeOperating, 리츠 임대수익 등).
    일괄 ZIP 은 전 제출자·전 태그가 한 번에 들어 있어 태그 후보를 넓히고 파생(매출 − 원가)으로 메울 수 있다.

산출
  data/sec_fsds/fsds_long.parquet  — (cik, adsh, form, filed, tag, ddate, qtrs, value) · 고른 태그만 · git 에 안 올린다
  data/sec_fsds/fsds_q.parquet     — 종목·분기 표준 계열(revenue·gross·opinc·netinc·equity·liab·assets) + 공시일
  results/sec_fsds_cover.json      — 연도별 커버리지: 현 패널 vs FSDS (얻는 것이 얼마인지 먼저 잰다)

규칙
  · 공시일(filed) 기준 — 같은 값이 수정 제출되면 **가장 먼저 제출된 것**만 쓴다(look-ahead 방지).
  · 분기값 = qtrs 1. Q4 = 연간(qtrs 4) − 같은 회계연도 3개 분기(leaders_build.qseries 와 같은 방식).
  · 연결 전체만: coreg·segments 가 빈 행. 단위 USD.
  · 매출은 us_revenue 규칙(총매출 먼저), 나머지 태그는 우선순위 순 — 앞 태그가 있으면 그걸 쓴다. 파생은 마지막 수단이고 어떤 경로로 채웠는지 src 열에 남긴다.

실행: SEC_CONTACT=… python tools/sec_fsds.py [--from 2009q1] [--to 2026q3]   (sec.gov 가 닿는 곳에서 — Actions)
"""
import argparse
import io
import json
import os
import sys
import time
import zipfile

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import us_revenue as UR  # noqa: E402  매출 항목 고르기는 이 한 곳에서만
OUT = os.path.join(ROOT, "data", "sec_fsds")
ZIPS = os.path.join(OUT, "zips")
URLS = ["https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip",
        "https://www.sec.gov/files/dera/data/financial-statement-data-sets-archive/{q}-archive.zip"]

# ── 태그 후보(우선순위 순). 손익은 기간(qtrs 1·4), 재무상태표는 시점(qtrs 0) ──
REV = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
       "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "SalesRevenueServicesNet",
       "RevenuesNetOfInterestExpense", "RegulatedAndUnregulatedOperatingRevenue", "OperatingLeasesIncomeStatementLeaseRevenue",
       "RealEstateRevenueNet", "InterestAndDividendIncomeOperating", "ElectricUtilityRevenue", "OilAndGasRevenue",
       "HealthCareOrganizationRevenue", "FinancialServicesRevenue", "BrokerageCommissionsRevenue", "PremiumsEarnedNet"]
COGS = ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices",
        "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"]
DUR = {"revenue": REV,
       "gross": ["GrossProfit"],
       "opinc": ["OperatingIncomeLoss"],
       "costexp": ["CostsAndExpenses", "OperatingExpenses"],      # 파생 opinc = 매출 − 총비용 (OperatingExpenses 는 원가 포함일 때만 맞다 → src 로 구분)
       "cogs": COGS,
       "netinc": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"]}
INST = {"equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
        "liab": ["Liabilities"],
        "assets": ["Assets"]}
ALL_TAGS = sorted({t for v in list(DUR.values()) + list(INST.values()) for t in v})
FORMS = {"10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT", "10-QT"}


def quarters(a, b):
    y, q = int(a[:4]), int(a[-1])
    while f"{y}q{q}" <= b:
        yield f"{y}q{q}"
        q += 1
        if q == 5:
            y, q = y + 1, 1


def _ua():
    c = (os.environ.get("SEC_CONTACT") or "").strip()
    if not c:
        raise SystemExit("SEC_CONTACT 가 없다 — SEC 는 연락처 없는 User-Agent 를 403 으로 막는다")
    return {"User-Agent": f"stock-dashboard research {c}", "Accept-Encoding": "gzip, deflate"}


def fetch(q, s):
    p = os.path.join(ZIPS, f"{q}.zip")
    if os.path.exists(p) and os.path.getsize(p) > 10_000:
        return p
    for u in URLS:
        for k in range(4):
            try:
                r = s.get(u.format(q=q), timeout=180)
            except requests.RequestException as e:
                print(f"  {q} 재시도 {k + 1}: {e}", flush=True)
                time.sleep(5 * (k + 1))
                continue
            if r.status_code == 200 and r.content[:2] == b"PK":
                with open(p, "wb") as f:
                    f.write(r.content)
                time.sleep(0.5)                          # SEC 공정 사용(초당 10회 한도) — 넉넉히
                return p
            if r.status_code in (403, 429, 503):
                time.sleep(10 * (k + 1))
                continue
            break                                        # 404 → 다음 URL
    return None


def parse(p):
    """ZIP 하나 → 고른 태그의 긴 표."""
    with zipfile.ZipFile(p) as z:
        names = {n.split("/")[-1].lower(): n for n in z.namelist()}
        sub = pd.read_csv(z.open(names["sub.txt"]), sep="\t", dtype=str,
                          usecols=lambda c: c in {"adsh", "cik", "form", "filed", "period", "fy", "fp", "afs"})
        sub = sub[sub.form.isin(FORMS)]
        keep = set(sub.adsh)
        parts = []
        for ch in pd.read_csv(z.open(names["num.txt"]), sep="\t", dtype=str, chunksize=1_000_000,
                              usecols=lambda c: c in {"adsh", "tag", "ddate", "qtrs", "uom", "coreg", "segments", "value"},
                              quoting=3, on_bad_lines="skip", encoding_errors="replace"):
            ch = ch[ch.tag.isin(ALL_TAGS) & (ch.uom == "USD") & ch.adsh.isin(keep) & ch.qtrs.isin(["0", "1", "4"])]
            for c in ("coreg", "segments"):
                if c in ch.columns:
                    ch = ch[ch[c].isna() | (ch[c] == "")]
            if len(ch):
                parts.append(ch[["adsh", "tag", "ddate", "qtrs", "value"]])
    if not parts:
        return pd.DataFrame()
    n = pd.concat(parts)
    n = n.merge(sub[["adsh", "cik", "form", "filed"]], on="adsh")
    n["value"] = pd.to_numeric(n.value, errors="coerce")
    n["qtrs"] = n.qtrs.astype(int)
    return n.dropna(subset=["value"])


def first_filed(long):
    """같은 (cik, tag, ddate, qtrs) 는 가장 먼저 제출된 값만 — 수정 제출을 그 시점에 알았다고 하지 않는다."""
    long = long.sort_values("filed")
    return long.drop_duplicates(["cik", "tag", "ddate", "qtrs"], keep="first")


def _pick(df, tags):
    """(cik, ddate) 당 한 값 — **가장 먼저 공시된 값**을 고르고, 같은 날 공시된 것끼리만 태그 우선순위로 가른다.

    2026-12-15 사고: 우선순위부터 보면 2018(ASC 606 도입) 분기에서 회사가 이듬해 보고서 비교란에 새 태그
    (RevenueFromContractWith…)로 다시 적은 값을 골라, 2018년에 이미 'Revenues' 로 공시된 숫자를 1년 늦게 안 것으로
    만들었다(2017~18 분기 공시 지연 p75 ≈ 400일). 시점 정합이 태그 일관성보다 먼저다.
    filed 는 YYYYMMDD 문자열이라 문자열 정렬 = 날짜 정렬."""
    df = df[df.tag.isin(tags)].copy()
    df["_r"] = df.tag.map({t: i for i, t in enumerate(tags)})
    df = df.sort_values(["cik", "ddate", "filed", "_r"]).drop_duplicates(["cik", "ddate"], keep="first")
    return df.drop(columns="_r")


def _pick_rev(df, tags):
    """매출 전용 _pick — 가장 먼저 나온 공시 안에서 us_revenue.choose 로 고른다."""
    df = df[df.tag.isin(tags)]
    df = df[df.filed == df.groupby(["cik", "ddate"]).filed.transform("min")]
    base = _pick(df, tags)
    #   규칙이 우선순위와 달라질 수 있는 건 고객계약 매출과 (총매출 | 은행 이자)가 한 공시에 같이 있을 때뿐이다
    n = df[df.tag.isin([UR.PART, UR.TOTAL, UR.BANK])].groupby(["cik", "ddate"]).size()
    multi = df.set_index(["cik", "ddate"]).index.isin(n[n > 1].index)
    if not multi.any():
        return base
    sub = df[multi]
    best = {k: UR.choose(dict(zip(g.tag, g.value)), tags) for k, g in sub.groupby(["cik", "ddate"])}
    want = pd.Series([best[k] for k in zip(sub.cik, sub.ddate)], index=sub.index)
    fixed = sub[sub.tag == want].drop_duplicates(["cik", "ddate"])
    keep = ~base.set_index(["cik", "ddate"]).index.isin(fixed.set_index(["cik", "ddate"]).index)
    return pd.concat([base[keep], fixed], ignore_index=True)


def _rev_q4(a, q, raw, tags):
    """매출 4분기 — 같은 항목끼리 뺀다(us_revenue.q4_value). a·q = 고른 연간·분기, raw = 항목별 분기 전부."""
    has = q.set_index(["cik", "ddate"]).index
    a = a[~a.set_index(["cik", "ddate"]).index.isin(has)]

    def window(right, on, late=False):
        j = a.merge(right[["cik", "ddate", "value", "filed", "tag"]], on=on, suffixes=("", "_q"))
        j = j[(j.ddate_q < j.ddate) & (j.ddate_q > j.ddate - pd.Timedelta(days=370)) & (late | (j.filed_q <= j.filed))]
        return j.groupby(["cik", "ddate"]).value_q.agg(list).to_dict()
    same = window(raw[raw.tag.isin(tags)], ["cik", "tag"])
    mixed = window(q, ["cik"], late=True)        # 상장 첫해처럼 앞 분기가 이듬해 비교란에만 있는 경우
    v = [UR.q4_value(x, same.get(k, []), mixed.get(k, [])) for k, x in zip(zip(a.cik, a.ddate), a.value)]
    out = a.assign(value=pd.array(v, dtype="Float64").to_numpy(dtype=float, na_value=np.nan),
                   tag=a.tag + "(Q4=연간-3분기)")
    return out.dropna(subset=["value"])


def standard(long):
    """긴 표 → 종목·분기 표준 계열."""
    long = first_filed(long)
    long["ddate"] = pd.to_datetime(long.ddate, format="%Y%m%d", errors="coerce")
    long["filed"] = pd.to_datetime(long.filed, format="%Y%m%d", errors="coerce")
    out = None
    for k, tags in DUR.items():
        pick = _pick_rev if k == "revenue" else _pick
        q = pick(long[long.qtrs == 1], tags)[["cik", "ddate", "value", "filed", "tag"]]
        a = pick(long[long.qtrs == 4], tags)[["cik", "ddate", "value", "filed", "tag"]]
        if k == "revenue":
            q = pd.concat([q, _rev_q4(a, q, long[long.qtrs == 1], tags)], ignore_index=True)
        else:
            # Q4 역산: 연간 − 그 회계연도 안 3개 분기(종료일이 연간 종료일 전 370일 안) — 벡터화
            j = a.merge(q[["cik", "ddate", "value"]], on="cik", suffixes=("", "_q"))
            j = j[(j.ddate_q < j.ddate) & (j.ddate_q > j.ddate - pd.Timedelta(days=370))]
            g = j.groupby(["cik", "ddate"]).agg(n=("value_q", "size"), s=("value_q", "sum")).reset_index()
            a4 = a.merge(g[g.n == 3], on=["cik", "ddate"])
            a4 = a4.merge(q[["cik", "ddate"]].assign(_has=1), on=["cik", "ddate"], how="left")
            a4 = a4[a4._has.isna()]
            if len(a4):
                q4 = pd.DataFrame({"cik": a4.cik, "ddate": a4.ddate, "value": a4.value - a4.s,
                                   "filed": a4.filed, "tag": a4.tag + "(Q4=연간-3분기)"})
                q = pd.concat([q, q4], ignore_index=True)
        q = q.rename(columns={"value": k, "filed": f"{k}_filed", "tag": f"{k}_src"})
        out = q if out is None else out.merge(q, on=["cik", "ddate"], how="outer")
    for k, tags in INST.items():
        i = _pick(long[long.qtrs == 0], tags)[["cik", "ddate", "value", "filed", "tag"]]
        i = i.rename(columns={"value": k, "filed": f"{k}_filed", "tag": f"{k}_src"})
        out = out.merge(i, on=["cik", "ddate"], how="left")
    # ── 파생(마지막 수단) ──
    m = out.gross.isna() & out.revenue.notna() & out.cogs.notna()
    out.loc[m, "gross"] = out.revenue - out.cogs
    out.loc[m, "gross_src"] = "파생:매출-원가"
    out.loc[m, "gross_filed"] = out[["revenue_filed", "cogs_filed"]].max(axis=1)
    m = out.opinc.isna() & out.revenue.notna() & out.costexp.notna() & (out.costexp_src == "CostsAndExpenses")
    out.loc[m, "opinc"] = out.revenue - out.costexp
    out.loc[m, "opinc_src"] = "파생:매출-총비용"
    out.loc[m, "opinc_filed"] = out[["revenue_filed", "costexp_filed"]].max(axis=1)
    m = out.liab.isna() & out.assets.notna() & out.equity.notna()
    out.loc[m, "liab"] = out.assets - out.equity
    out.loc[m, "liab_src"] = "파생:자산-자본"
    out.loc[m, "liab_filed"] = out[["assets_filed", "equity_filed"]].max(axis=1)
    # 이 분기 숫자를 시장이 안 날 = 분기 보고서가 나온 날. 매출이 있으면 매출 공시일, 없으면 칸들 중 가장 이른 공시일.
    #   그보다 45일 넘게 늦게 '처음' 나온 칸(이듬해 비교란에서야 나온 값)은 그 분기 시점엔 몰랐던 것 → 비운다.
    #   (전 칸의 최댓값을 쓰면 한 칸 때문에 분기 전체가 1년 늦게 알려진 것이 된다 — 2026-12-15 사고)
    keys = ["revenue", "gross", "opinc", "netinc", "equity", "liab", "assets"]
    fc = {k: f"{k}_filed" for k in keys}
    out["known"] = out["revenue_filed"].fillna(out[list(fc.values())].min(axis=1))
    for k, c in fc.items():
        late = out[c].notna() & (out[c] > out["known"] + pd.Timedelta(days=45))
        out.loc[late, [k, f"{k}_src"]] = None
        out.loc[late, c] = pd.NaT
    out = out.drop(columns=[c for c in out.columns if c.startswith(("costexp", "cogs"))])
    return out.sort_values(["cik", "ddate"])


def coverage(std):
    """현 패널(Release quant-panel 의 US) 대비 FSDS 로 얻는 커버리지 — 종목·주 단위, 연도별."""
    pp = os.path.join(ROOT, "results", "quant_panel_US.parquet")
    if not os.path.exists(pp):
        return {"note": "패널 파일 없음 — 비교 생략"}
    p = pd.read_parquet(pp, columns=["sym", "date", "psr", "op_yoy", "pbr"])
    cik = json.load(open(os.path.join(ROOT, "data", "edgar_cik.json")))
    p["cik"] = p.sym.map(lambda s: str(int(cik[s])) if s in cik else None)
    s = std.copy()
    s["cik"] = s.cik.astype(str).str.lstrip("0")
    s = s.dropna(subset=["known"]).sort_values("known")
    # 그 주에 알려진 가장 최근 분기(known ≤ date) — 매출·영업익 4분기 전 비교까지
    s["op4"] = s.groupby("cik").opinc.shift(4)
    s["rev4"] = s.groupby("cik").revenue.shift(4)
    s["f_rev_yoy"] = s.revenue.notna() & s.rev4.notna() & (s.rev4 > 0)
    s["f_op_yoy"] = s.opinc.notna() & s.op4.notna() & (s.op4 > 0)
    s["f_op_any"] = s.opinc.notna() & s.op4.notna()                 # 흑자전환 판단까지 되는가
    s["f_gpm"] = s.gross.notna() & s.revenue.notna()
    s["f_eq"] = s.equity.notna()
    p = p.dropna(subset=["cik"]).sort_values("date")
    p["date"] = pd.to_datetime(p.date).astype("datetime64[ns]")          # 패널은 us, 여기는 ns — merge_asof 가 거부한다
    s["known"] = pd.to_datetime(s.known).astype("datetime64[ns]")
    m = pd.merge_asof(p, s[["cik", "known", "f_rev_yoy", "f_op_yoy", "f_op_any", "f_gpm", "f_eq"]],
                      left_on="date", right_on="known", by="cik", direction="backward",
                      tolerance=pd.Timedelta(days=200))
    m["y"] = m.date.dt.year
    f = lambda c: m.groupby("y")[c].apply(lambda x: round(float((x == True).mean() * 100), 1)).to_dict()
    now = lambda c: m.groupby("y")[c].apply(lambda x: round(float(x.notna().mean() * 100), 1)).to_dict()
    src = {k: std[f"{k}_src"].fillna("없음").str.replace(r"\(Q4.*", "", regex=True).value_counts().head(8).to_dict()
           for k in ("revenue", "gross", "opinc", "equity", "liab")}
    return {"rows_panel": int(len(m)), "syms_panel": int(m.sym.nunique()),
            "매출YoY": {"현재": now("psr"), "FSDS": f("f_rev_yoy")},
            "영업익YoY(전년>0)": {"현재": now("op_yoy"), "FSDS": f("f_op_yoy")},
            "영업익 비교 가능(흑자전환 포함)": {"FSDS": f("f_op_any")},
            "매출총이익률": {"FSDS": f("f_gpm")},
            "자본(PBR)": {"현재": now("pbr"), "FSDS": f("f_eq")},
            "태그 출처": src}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="a", default="2009q1")
    ap.add_argument("--to", dest="b", default=None)
    a = ap.parse_args()
    t = pd.Timestamp.today()
    b = a.b or (f"{t.year}q{(t.month - 1) // 3}" if t.month > 3 else f"{t.year - 1}q4")   # 끝난 직전 분기
    os.makedirs(ZIPS, exist_ok=True)
    s = requests.Session()
    s.headers.update(_ua())
    parts, miss = [], []
    t0 = time.time()
    for q in quarters(a.a, b):
        p = fetch(q, s)
        if not p:
            miss.append(q)
            print(f"::warning::{q} 받기 실패", flush=True)
            continue
        n = parse(p)
        parts.append(n)
        print(f"{q}: {len(n):,}행 · 제출 {n.adsh.nunique() if len(n) else 0:,} · {time.time() - t0:.0f}s", flush=True)
    if not parts:
        raise SystemExit("받은 분기가 없다")
    long = pd.concat(parts, ignore_index=True)
    long.to_parquet(os.path.join(OUT, "fsds_long.parquet"), index=False, compression="zstd")
    std = standard(long)
    std.to_parquet(os.path.join(OUT, "fsds_q.parquet"), index=False, compression="zstd")
    try:
        cov = coverage(std)
    except Exception as e:                       # 비교가 깨져도 수집물은 올라가야 한다
        print(f"::warning::커버리지 비교 실패: {e}", flush=True)
        cov = {"error": str(e)[:300]}
    cov.update({"quarters": [a.a, b], "missing": miss, "long_rows": int(len(long)), "std_rows": int(len(std)),
                "ciks": int(std.cik.nunique()), "sec": round(time.time() - t0)})
    with open(os.path.join(ROOT, "results", "sec_fsds_cover.json"), "w", encoding="utf-8") as f:
        json.dump(cov, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: v for k, v in cov.items() if k != "태그 출처"}, ensure_ascii=False, default=str)[:3000])
    if len(miss) > 4:
        print(f"::error::분기 {len(miss)}개 못 받음: {miss}")
        sys.exit(1)


if __name__ == "__main__":
    main()
