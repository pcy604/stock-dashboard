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
실행: KRX_ID=… KRX_PW=… python tools/kr_bulk.py [fund|flows|short]
  fund  = PER·PBR·EPS·BPS·DPS 2000~ · flows = 외국인·기관 주간 순매수 2000~ · short = 공매도 잔고 2016-06~
  (2026-12-15 확장: 2013-12 → 2000, 수급·공매도 추가, 30주마다 중간 저장 + 시간 한도로 이어 받기)
"""
import argparse
import io
import zipfile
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


def weekly_collect(name, fp, start, fetch, budget=5 * 3600, end=None):
    """금요일 단면을 증분으로 쌓는다. 30주마다 중간 저장 + 시간 한도 — 끊겨도 다음 실행이 이어 받는다.
    fetch(Timestamp) → DataFrame(sym, …) 또는 None."""
    old = pd.read_parquet(fp) if os.path.exists(fp) else pd.DataFrame(columns=["date", "sym"])
    have = set(pd.to_datetime(old.date).dt.normalize()) if len(old) else set()
    end = end or (pd.Timestamp.today().normalize() - pd.Timedelta(days=1))
    todo = [d for d in fridays(start, end) if d not in have]
    todo = todo[::-1]                                    # 최근부터 — 끊겨도 쓸모 있는 쪽이 먼저 찬다
    print(f"[{name}] 기존 {len(have)}주 · 받을 {len(todo)}주", flush=True)
    parts, fail, t0 = [], [], time.time()

    def flush():
        nonlocal old, parts
        if not parts:
            return
        new = pd.concat([old] + parts, ignore_index=True)
        new["date"] = pd.to_datetime(new.date)
        for c in new.columns:
            if c not in ("date", "sym", "name"):
                new[c] = pd.to_numeric(new[c], errors="coerce").astype("float64")
        new = new.drop_duplicates(["date", "sym"], keep="last").sort_values(["date", "sym"])
        new.to_parquet(fp, index=False, compression="zstd")
        old, parts = new, []

    for i, d in enumerate(todo):
        df = None
        for k in range(3):
            try:
                df = fetch(d)
                break
            except Exception as e:
                print(f"  {d.date()} 재시도 {k + 1}: {str(e)[:80]}", flush=True)
                time.sleep(5 * (k + 1))
        if df is None or not len(df):
            fail.append(str(d.date()))
        else:
            df["date"] = d
            parts.append(df)
        if i % 30 == 29:
            flush()
            print(f"  {d.date()} · {i + 1}/{len(todo)} · {time.time() - t0:.0f}s", flush=True)
        time.sleep(0.7)
        if time.time() - t0 > budget:
            print(f"::notice::[{name}] 시간 한도 — {i + 1}/{len(todo)}주에서 멈춤, 다음 실행이 이어 받는다", flush=True)
            break
    flush()
    return old, fail, len(todo)


def _fund(d):
    from pykrx import stock
    df = None
    for back in range(3):                                # 금요일 휴장이면 목·수요일 단면(pykrx 1.2.x 에 prev 인자 없음)
        df = stock.get_market_fundamental((d - pd.Timedelta(days=back)).strftime("%Y%m%d"), market="ALL")
        if df is not None and len(df) and float(df.select_dtypes("number").abs().sum().sum()) > 0:
            break
        df = None
    if df is None:
        return None
    df = df.rename(columns=COLS)[[c for c in COLS.values() if c in df.rename(columns=COLS).columns]]
    df.index.name = "sym"
    df = df.reset_index()
    df["sym"] = df.sym.astype(str).str.zfill(6)
    return df


def _flows(d):
    """그 주(월~금) 외국인·기관합계 순매수 거래대금(원). 개인 ≈ −(외국인+기관+기타)라 따로 받지 않는다."""
    from pykrx import stock
    a, b = (d - pd.Timedelta(days=4)).strftime("%Y%m%d"), d.strftime("%Y%m%d")
    out = None
    for inv, col in (("외국인", "frgn"), ("기관합계", "inst")):
        x = stock.get_market_net_purchases_of_equities_by_ticker(a, b, "ALL", inv)
        if x is None or not len(x):
            continue
        x = x[["순매수거래대금"]].rename(columns={"순매수거래대금": col})
        x.index.name = "sym"
        x = x.reset_index()
        out = x if out is None else out.merge(x, on="sym", how="outer")
    if out is not None:
        out["sym"] = out.sym.astype(str).str.zfill(6)
    return out


def _short(d):
    """공매도 잔고(주)·비중(%) — 2016-06 잔고 공시제도 이후."""
    from pykrx import stock
    out = []
    for m in ("KOSPI", "KOSDAQ"):
        x = None
        for back in range(3):                            # 금요일 휴장이면 그 전 영업일
            x = stock.get_shorting_balance_by_ticker((d - pd.Timedelta(days=back)).strftime("%Y%m%d"), m)
            if x is not None and len(x):
                break
        if x is None or not len(x):
            continue
        x = x.rename(columns={"공매도잔고": "short_bal", "비중": "short_pct"})[["short_bal", "short_pct"]]
        x.index.name = "sym"
        out.append(x.reset_index())
    if not out:
        return None
    x = pd.concat(out)
    x["sym"] = x.sym.astype(str).str.zfill(6)
    return x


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
        snips = [ln.strip()[:240] for ln in r.text.splitlines()
                 if re.search(r"(?i)down|\.do\b|zip|fileNm|flNm|atch|submit|<form|<option", ln)][:120]
        i = r.text.find("function download_ext002")
        func = r.text[i - 1500:i + 2500] if i >= 0 else ""
        return {"status": r.status_code, "bytes": len(r.content), "links": links[:40], "func": func,
                "zip_names": sorted(set(re.findall(r"\d{4}_\d[A-Z]{1,2}_[A-Z]{2,4}_\d{8}\.zip", r.text)))[:60]}
    except Exception as e:
        return {"status": None, "error": str(e)[:200]}



# ───── 한국 일별 전 종목 시세·시총 (2026-12-15 — FinanceData/marcap 저장소가 사라져 자체 원본을 만든다) ─────
PXD = os.path.join(OUT, "px")


def _px_day(d):
    """그날 전 종목: 시장별 OHLCV(시장 구분을 얻으려고 두 번) + 전체 시총·상장주식수."""
    from pykrx import stock
    ds = d.strftime("%Y%m%d")
    parts = []
    for m, mid in (("KOSPI", "STK"), ("KOSDAQ", "KSQ")):
        x = stock.get_market_ohlcv_by_ticker(ds, market=m)
        if x is None or not len(x):
            continue
        x = x.rename(columns={"시가": "Open", "고가": "High", "저가": "Low", "종가": "Close", "거래량": "Volume",
                              "거래대금": "Amount", "등락률": "ChangesRatio"})
        x["MarketId"] = mid
        x.index.name = "Code"
        parts.append(x.reset_index())
    if not parts:
        return None
    x = pd.concat(parts)
    if float(x.Volume.fillna(0).sum()) == 0 and float(x.Close.fillna(0).sum()) == 0:
        return None                                       # 휴장일(빈 단면)
    c = stock.get_market_cap_by_ticker(ds, market="ALL")
    if c is not None and len(c):
        c = c.rename(columns={"시가총액": "Marcap", "상장주식수": "Stocks"})[["Marcap", "Stocks"]]
        c.index.name = "Code"
        x = x.merge(c.reset_index(), on="Code", how="left")
    x["Code"] = x.Code.astype(str).str.zfill(6)
    x["Date"] = d
    return x


def px_collect(start="1999-01-28", budget=5 * 3600):   # KRX 전 종목 일별 단면은 1999-01-28 부터(그 전 전부 실패 — 12-16 확인)
    """영업일마다 하루 단면 → 연도별 parquet. 휴장일은 empty.json 에 적어 다시 묻지 않는다. 최근부터 채운다."""
    os.makedirs(PXD, exist_ok=True)
    ej = os.path.join(PXD, "empty.json")
    empty = set(json.load(open(ej))) if os.path.exists(ej) else set()
    have = set()
    for f in sorted(os.listdir(PXD)):
        if f.startswith("px-") and f.endswith(".parquet"):
            have |= set(pd.read_parquet(f"{PXD}/{f}", columns=["Date"]).Date.dt.strftime("%Y-%m-%d").unique())
    end = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
    todo = [d for d in pd.bdate_range(start, end)[::-1] if d.strftime("%Y-%m-%d") not in have | empty]
    print(f"[px] 기존 {len(have)}일 · 휴장 {len(empty)} · 받을 {len(todo)}일", flush=True)
    buf, fail, t0 = {}, [], time.time()

    def flush():
        for y, ps in list(buf.items()):
            fp = f"{PXD}/px-{y}.parquet"
            old = [pd.read_parquet(fp)] if os.path.exists(fp) else []
            d = pd.concat(old + ps, ignore_index=True).drop_duplicates(["Code", "Date"], keep="last")
            d.sort_values(["Date", "Code"]).to_parquet(fp, index=False, compression="zstd")
        buf.clear()
        json.dump(sorted(empty), open(ej, "w"))

    for i, d in enumerate(todo):
        x, err = None, None
        for k in range(3):
            try:
                x = _px_day(d)
                err = None
                break
            except Exception as e:
                err = str(e)[:80]
                time.sleep(5 * (k + 1))
        if err:
            fail.append(str(d.date()))
        elif x is None:
            empty.add(d.strftime("%Y-%m-%d"))
        else:
            buf.setdefault(d.year, []).append(x)
        if i % 40 == 39:
            flush()
            print(f"  {d.date()} · {i + 1}/{len(todo)} · {time.time() - t0:.0f}s", flush=True)
        time.sleep(0.3)
        if time.time() - t0 > budget:
            print(f"::notice::[px] 시간 한도 — {i + 1}/{len(todo)}일에서 멈춤, 다음 실행이 이어 받는다", flush=True)
            break
    flush()
    days = 0
    by = {}
    for f in sorted(os.listdir(PXD)):
        if f.startswith("px-"):
            z = pd.read_parquet(f"{PXD}/{f}", columns=["Date", "Code"])
            by[f[3:7]] = [int(z.Date.nunique()), int(z.Code.nunique())]
            days += z.Date.nunique()
    return {"days_have": int(days), "days_todo_left": int(len(todo) - (i + 1 if todo else 0)) if todo else 0,
            "fail_n": len(fail), "fail": fail[:30], "by_year[일,종목]": by}


PARTS = {"fund": ("krx_fund.parquet", "2000-01-07", _fund),
         "flows": ("krx_flows.parquet", "2000-01-07", _flows),
         "short": ("krx_short.parquet", "2016-06-30", _short)}


DARTD = os.path.join(OUT, "dart")


def dart_bulk():
    """OpenDART 재무정보 일괄다운로드 원본 ZIP 전부(2015~, 상폐 회사 포함 — 그때 제출된 보고서 단위).
    목록 = POST /disclosureinfo/fnltt/dwld/list.do · 파일 = GET /cmm/downloadFnlttZip.do?fl_nm=…
    원본만 모은다(파싱·표준화는 통합 단계). 받은 파일은 다시 받지 않는다."""
    os.makedirs(DARTD, exist_ok=True)
    base = "https://opendart.fss.or.kr"
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Referer": base + "/disclosureinfo/fnltt/dwld/main.do"})
    s.get(base + "/disclosureinfo/fnltt/dwld/main.do", timeout=30)
    names, raw = set(), ""
    r = s.post(base + "/disclosureinfo/fnltt/dwld/list.do", data={}, timeout=60)
    raw = r.text
    # onclick="download_ext002('2015','…','…','<경로 그대로>')" — 4번째 인자를 손대지 않고 fl_nm 으로 넘긴다
    args = re.findall(r"download_ext002\(\s*['\"]([^'\"]*)['\"]\s*,\s*['\"]([^'\"]*)['\"]\s*,\s*['\"]([^'\"]*)['\"]\s*,\s*['\"]([^'\"]*)['\"]", raw)
    names = {a[3] for a in args}
    if not names:
        names = set(re.findall(r"download_ext002\([^)]*?['\"]([^'\"]+\.zip)['\"]\s*\)", raw))
    sample = re.findall(r"download_ext002\([^)]*\)", raw)[:3]
    print(f"  인자 예: {sample}", flush=True)
    print(f"[DART 일괄] 목록 {len(names)}개 · 응답 {len(raw):,}B", flush=True)
    if not names:
        return {"error": "목록에서 파일 이름을 못 찾음", "head": raw[:1500]}
    got, fail = [], []
    for n in sorted(names):
        f = os.path.join(DARTD, os.path.basename(n.replace("\\", "/")))
        if os.path.exists(f) and os.path.getsize(f) > 1000:
            got.append(n)
            continue
        try:
            r = s.get(base + "/cmm/downloadFnlttZip.do", params={"fl_nm": n}, timeout=300)
            if r.status_code == 200 and r.content[:2] == b"PK":
                open(f, "wb").write(r.content)
                got.append(n)
            else:
                txt = re.sub(r"<[^>]+>", " ", r.content.decode("utf-8", "replace"))
                txt = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>", " ", txt))
                fail.append([n, r.status_code, r.headers.get("Content-Type"), txt[:50]])
                if len(fail) == 1:
                    body = r.content.decode("utf-8", "replace")
                    m = re.search(r"(?s)<body.*", body)
                    hints = [ln.strip()[:200] for ln in body.splitlines()
                             if re.search(r"(?i)alert|location|login|로그인|권한|잘못|오류|error|msg", ln)][:40]
                    fail.append(["hints", hints])
        except Exception as e:
            fail.append([n, str(e)[:80]])
        time.sleep(1.0)
    sz = sum(os.path.getsize(os.path.join(DARTD, x)) for x in os.listdir(DARTD) if x.endswith(".zip"))
    return {"files_listed": len(names), "files_have": len(got), "fail": fail[:20], "bytes": sz, "arg_sample": sample,
            "names": sorted(names)[:200]}


REPRT = {"11013": 1, "11012": 2, "11014": 3, "11011": 4}      # 1분기·반기·3분기·사업보고서


def dart_multi(budget=5 * 3600):
    """DART OpenAPI 다중회사 주요계정(fnlttMultiAcnt) — 100사씩, 2015~ 전 보고서.
    대상 = corpCode.xml 에서 종목코드가 있는 회사(상폐 회사도 남아 있으면 포함 — 몇 개인지 기록).
    rcept_no 앞 8자리 = 접수일 → 공시 시점(known). 이미 받은 (연도, 보고서, 묶음)은 건너뛴다."""
    key = os.environ.get("DART_KEY")
    if not key:
        return {"error": "DART_KEY 없음"}
    os.makedirs(DARTD, exist_ok=True)
    r = requests.get("https://opendart.fss.or.kr/api/corpCode.xml", params={"crtfc_key": key}, timeout=120)
    z = zipfile.ZipFile(io.BytesIO(r.content))
    import xml.etree.ElementTree as ET
    root = ET.fromstring(z.read(z.namelist()[0]))
    cc = pd.DataFrame([{k: (e.findtext(k) or "").strip() for k in ("corp_code", "corp_name", "stock_code", "modify_date")}
                       for e in root.iter("list")])
    cc = cc[cc.stock_code.str.len() == 6].sort_values("corp_code").reset_index(drop=True)
    cc.to_csv(os.path.join(DARTD, "corp_codes.csv"), index=False)
    fp = os.path.join(DARTD, "multi_acnt.parquet")
    old = pd.read_parquet(fp) if os.path.exists(fp) else pd.DataFrame()
    done = set(old["_job"].unique()) if len(old) else set()
    chunks = [cc.corp_code.iloc[i:i + 100].tolist() for i in range(0, len(cc), 100)]
    y1 = pd.Timestamp.today().year
    jobs = [(y, rc, i) for y in range(y1, 2014, -1) for rc in REPRT for i in range(len(chunks))]
    todo = [j for j in jobs if f"{j[0]}-{j[1]}-{j[2]}" not in done]
    print(f"[DART 다중] 대상 {len(cc):,}사 · 묶음 {len(chunks)} · 작업 {len(jobs)} · 남음 {len(todo)}", flush=True)
    rows, t0, err = [], time.time(), {}
    for n, (y, rc, i) in enumerate(todo):
        try:
            j = requests.get("https://opendart.fss.or.kr/api/fnlttMultiAcnt.json", timeout=60,
                             params={"crtfc_key": key, "corp_code": ",".join(chunks[i]), "bsns_year": str(y), "reprt_code": rc}).json()
        except Exception as e:
            err[str(e)[:40]] = err.get(str(e)[:40], 0) + 1
            time.sleep(3)
            continue
        st = j.get("status")
        if st == "020":                                  # 한도 초과 — 오늘은 여기까지
            print("::notice::DART 일일 한도 — 다음 실행이 이어 받는다", flush=True)
            break
        if st not in ("000", "013"):
            err[st] = err.get(st, 0) + 1
            continue
        lst = j.get("list") or []
        x = pd.DataFrame(lst) if lst else pd.DataFrame([{}])
        x["_job"] = f"{y}-{rc}-{i}"
        rows.append(x)
        if n % 100 == 99:
            print(f"  {y} {rc} · {n + 1}/{len(todo)} · {time.time() - t0:.0f}s", flush=True)
        if len(rows) >= 200:
            old = pd.concat([old] + rows, ignore_index=True); rows = []
            old.astype(str).to_parquet(fp, index=False, compression="zstd")
        time.sleep(0.25)
        if time.time() - t0 > budget:
            break
    if rows:
        old = pd.concat([old] + rows, ignore_index=True)
    if len(old):
        old.astype(str).to_parquet(fp, index=False, compression="zstd")
    d = old[old.get("stock_code", pd.Series(dtype=str)).astype(str).str.len() == 6] if len(old) and "stock_code" in old else pd.DataFrame()
    by = {}
    if len(d):
        for (y, rc), g in d.groupby(["bsns_year", "reprt_code"]):
            by[f"{y}-{REPRT.get(rc, rc)}Q"] = int(g.stock_code.nunique())
    cur = set()
    try:
        from pykrx import stock
        cur = set(stock.get_market_ticker_list(market="ALL"))
    except Exception:
        pass
    return {"corps_with_code": int(len(cc)), "not_in_current_listing": int((~cc.stock_code.isin(cur)).sum()) if cur else None,
            "jobs_done": int(old["_job"].nunique()) if len(old) else 0, "jobs_all": len(jobs), "errors": err,
            "rows": int(len(old)), "companies_by_report": by}


def dart_api_probe():
    """DART OpenAPI 로 2015 이전 재무가 나오는지(삼성전자 단일회사 전체 재무제표 · 연도별)."""
    key = os.environ.get("DART_KEY")
    if not key:
        return {"error": "DART_KEY 없음"}
    out = {}
    for y in (2011, 2013, 2014, 2015, 2016):
        try:
            r = requests.get("https://opendart.fss.or.kr/api/fnlttSinglAcntAll.json", timeout=20,
                             params={"crtfc_key": key, "corp_code": "00126380", "bsns_year": str(y),
                                     "reprt_code": "11011", "fs_div": "CFS"})
            j = r.json()
            out[y] = {"status": j.get("status"), "msg": j.get("message"), "rows": len(j.get("list") or [])}
        except Exception as e:
            out[y] = {"error": str(e)[:120]}
        time.sleep(0.5)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("part", nargs="?", default="fund", choices=list(PARTS) + ["px", "dart", "dart_bulk", "dart_multi"])
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    res = {}
    if a.part == "dart":
        res = {"bulk_page": dart_probe(), "api_by_year": dart_api_probe()}
        with open(os.path.join(ROOT, "results", "kr_bulk_dart.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1, default=str)
        print(json.dumps(res, ensure_ascii=False, default=str)[:3000])
        return
    if a.part == "dart_multi":
        res = dart_multi()
        with open(os.path.join(ROOT, "results", "kr_bulk_dart_multi.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1, default=str)
        print(json.dumps(res, ensure_ascii=False, default=str)[:3000])
        return
    if a.part == "dart_bulk":
        res = dart_bulk()
        with open(os.path.join(ROOT, "results", "kr_bulk_dart_bulk.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1, default=str)
        print(json.dumps(res, ensure_ascii=False, default=str)[:3000])
        return
    if a.part == "px":
        if not (os.environ.get("KRX_ID") and os.environ.get("KRX_PW")):
            res["krx"] = "KRX_ID·KRX_PW 없음 — 건너뜀"
        else:
            res = px_collect()
        with open(os.path.join(ROOT, "results", "kr_bulk_px.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1, default=str)
        print(json.dumps(res, ensure_ascii=False, default=str)[:2000])
        return
    fn, start, fetch = PARTS[a.part]
    if a.part == "fund":
        res["dart_probe"] = dart_probe()
        print("[DART 탐침]", json.dumps(res["dart_probe"], ensure_ascii=False)[:800], flush=True)
    if not (os.environ.get("KRX_ID") and os.environ.get("KRX_PW")):
        res["krx"] = "KRX_ID·KRX_PW 없음 — 건너뜀"
    else:
        k, fail, n_todo = weekly_collect(a.part, os.path.join(OUT, fn), pd.Timestamp(start), fetch)
        k = k.copy()
        if len(k):
            k["date"] = pd.to_datetime(k.date)
        weeks_all = len(fridays(pd.Timestamp(start), pd.Timestamp.today() - pd.Timedelta(days=1)))
        res.update({"part": a.part, "weeks_have": int(k.date.nunique()) if len(k) else 0, "weeks_all": weeks_all,
                    "first": str(k.date.min().date()) if len(k) else None, "rows": int(len(k)),
                    "fail_this_run": fail[:50], "fail_n": len(fail)})
        if a.part == "fund":
            try:
                res["cover"] = coverage(k)
            except Exception as e:
                print(f"::warning::커버리지 비교 실패: {e}", flush=True)
                res["cover"] = {"error": str(e)[:300]}
        else:
            res["per_week_syms_median"] = int(k.groupby("date").sym.nunique().median()) if len(k) else 0
    name = "kr_bulk_cover.json" if a.part == "fund" else f"kr_bulk_{a.part}.json"
    with open(os.path.join(ROOT, "results", name), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "dart_probe"}, ensure_ascii=False, default=str)[:3000])


if __name__ == "__main__":
    main()
