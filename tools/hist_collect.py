"""과거 데이터 한 번에 끝내기 (2026-12-15 차니: "이번 작업만 하면 과거 데이터 가지고 지지고 볶는 일 없게").

기준표(퀀트 데이터 표준 10항목)와 판정은 docs/현황.md '과거 데이터 원장'. 이 파일은 Actions 에서 도는 수집기들이다.
모든 부분은 **증분** — 끊겨도 다음 실행이 이어 받는다. 각 부분의 결과 요약은 results/hist_<part>.json.

  python tools/hist_collect.py kr_price     한국 가격 1995~(FinanceData/marcap, 상폐 포함) → 주봉 + 거래정지일수 + 상폐표
  python tools/hist_collect.py us_gap       미국 상폐 누락 크기 — Tiingo 공개 종목목록(시작·종료일)과 우리 유니버스 대조
  python tools/hist_collect.py us_actions   미국 배당·분할 이력(Yahoo chart events) — 패널 종목 + 상폐 후보 가격 가용성 표본
  python tools/hist_collect.py sec_insider  SEC 내부자 거래(Form 3/4/5 data sets, 2006~) — 장내 매수(P)·매도(S)만

산출 parquet 은 data/hist/ → Release 'hist-data'(워크플로가 올린다).
"""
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
OUT = os.path.join(ROOT, "data", "hist")
RES = os.path.join(ROOT, "results")
UA = {"User-Agent": "Mozilla/5.0 (stock-dashboard research)"}


def _save(part, obj):
    with open(os.path.join(RES, f"hist_{part}.json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps(obj, ensure_ascii=False, default=str)[:3000], flush=True)


def _get(url, tries=4, **kw):
    for k in range(tries):
        try:
            r = requests.get(url, timeout=kw.pop("timeout", 120), headers=kw.pop("headers", UA), **kw)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return r
        except requests.RequestException as e:
            print(f"  재시도 {k + 1} {url[:80]}: {str(e)[:80]}", flush=True)
        time.sleep(4 * (k + 1))
    return None


# ───────────────────────── 한국 가격 1995~ ─────────────────────────
MARCAP_BASE = None


def _marcap_base():
    """FinanceData/marcap 파일 위치를 GitHub API 로 찾는다(2026-12-15: master/data/marcap-YYYY.parquet 가 전부 404).
    기본 브랜치·data 폴더 파일 이름을 직접 보고 {y} 자리 주소를 돌려준다."""
    try:
        repo = requests.get("https://api.github.com/repos/FinanceData/marcap", timeout=30).json()
        br = repo.get("default_branch", "master")
        print(f"  marcap 저장소: 기본 브랜치 {br} · 보관 {repo.get('archived')} · 최근 push {repo.get('pushed_at')}", flush=True)
        ls = requests.get(f"https://api.github.com/repos/FinanceData/marcap/contents/data?ref={br}", timeout=30).json()
        names = [x["name"] for x in ls] if isinstance(ls, list) else []
        print(f"  data/ {len(names)}개: {names[:6]} … {names[-4:]}", flush=True)
        for n in names:
            if "2014" in n:
                return f"https://raw.githubusercontent.com/FinanceData/marcap/{br}/data/" + n.replace("2014", "{y}"), names
    except Exception as e:
        print(f"  marcap 위치 찾기 실패: {e}", flush=True)
    return None, []


def kr_price():
    dd = os.path.join(OUT, "marcap")
    os.makedirs(dd, exist_ok=True)
    yr = pd.Timestamp.today().year
    base, names = _marcap_base()
    print(f"  주소 틀: {base}", flush=True)
    got, miss = [], []
    for y in range(1995, yr + 1):
        f = os.path.join(dd, f"marcap-{y}.parquet")
        if not os.path.exists(f):
            # 패널(quant_panel)과 같은 방식(curl)으로 — 같은 주소가 12-12 패널 빌드에선 됐는데 requests 로는 전부 404 였다
            import subprocess
            url = (base or "https://raw.githubusercontent.com/FinanceData/marcap/master/data/marcap-{y}.parquet").format(y=y)
            raw = f + (".csv.gz" if url.endswith(".csv.gz") else "")
            rc = subprocess.run(["curl", "-sSfL", "-o", raw, url], capture_output=True, text=True)
            if rc.returncode == 0 and raw != f and os.path.exists(raw):      # csv.gz 면 parquet 로 바꿔 둔다
                pd.read_csv(raw, dtype={"Code": str}).to_parquet(f, index=False)
                os.remove(raw)
            if rc.returncode != 0 or not os.path.exists(f) or os.path.getsize(f) < 1000:
                if os.path.exists(f):
                    os.remove(f)
                if y in (1995, 2014, yr):                # 진단: 다른 이름이 있는지
                    for alt in (f"marcap-{y}.csv.gz", f"marcap-{y}.csv"):
                        c2 = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                                             f"https://raw.githubusercontent.com/FinanceData/marcap/master/data/{alt}"],
                                            capture_output=True, text=True).stdout
                        print(f"  진단 {alt}: {c2}", flush=True)
                    print(f"  curl {y}: {rc.stderr.strip()[:120]}", flush=True)
                miss.append(y)
                continue
        got.append(y)
    print(f"[KR 가격] 받은 해 {got[0] if got else '-'}~{got[-1] if got else '-'} ({len(got)}) · 없음 {miss}", flush=True)
    cols = ["Code", "Name", "Date", "Open", "High", "Low", "Close", "Volume", "Amount", "Marcap", "Stocks", "ChangesRatio", "MarketId"]
    parts = []
    for y in got:
        x = pd.read_parquet(os.path.join(dd, f"marcap-{y}.parquet"))
        x = x[[c for c in cols if c in x.columns]]
        parts.append(x[x.MarketId.isin(["STK", "KSQ"])])
    d = pd.concat(parts, ignore_index=True)
    d["Date"] = pd.to_datetime(d.Date)
    d["Code"] = d.Code.astype(str).str.zfill(6)
    d = d.drop_duplicates(["Code", "Date"], keep="last").sort_values(["Code", "Date"]).reset_index(drop=True)
    # 거래정지 = 그날 거래량 0(시세는 전일가로 찍힘). 상폐 = 그 종목 마지막 날짜.
    if "Amount" not in d.columns:
        d["Amount"] = np.nan
    d["halt"] = (d.Volume.fillna(0) == 0).astype(int)
    live = d[d.Close > 0].copy()
    import kr_adjust                                    # 패널과 같은 수정주가(무상증자·분할 — KRX 등락률 기준)
    live = live.reset_index(drop=True)
    live["_f"] = kr_adjust.factor(live).values
    for k in ("Open", "High", "Low", "Close"):
        live[k] = live[k] / live["_f"]
    live["week"] = live.Date - pd.to_timedelta(live.Date.dt.weekday, unit="D")
    w = live.groupby(["Code", "week"]).agg(name=("Name", "last"), open=("Open", "first"), high=("High", "max"),
                                           low=("Low", "min"), close=("Close", "last"), volume=("Volume", "sum"),
                                           amount=("Amount", "sum"), marcap=("Marcap", "last"), stocks=("Stocks", "last"),
                                           mid=("MarketId", "last"), days=("Date", "size"), halt_days=("halt", "sum"),
                                           last_day=("Date", "last")).reset_index().rename(columns={"Code": "sym", "week": "date"})
    for c in ("open", "high", "low", "close", "marcap", "amount", "volume"):
        w[c] = w[c].astype("float64")
    w.to_parquet(os.path.join(OUT, "kr_weekly_1995.parquet"), index=False, compression="zstd")
    last = d.Date.max()
    life = d.groupby("Code").agg(name=("Name", "last"), first=("Date", "min"), last=("Date", "max"),
                                 market=("MarketId", "last"), halt_days=("halt", "sum"), days=("Date", "size")).reset_index()
    life["delisted"] = life["last"] < last - pd.Timedelta(days=30)
    life.to_csv(os.path.join(OUT, "kr_lifetimes.csv"), index=False)
    # 정답 점검(패널과 같은 3건) — 수정주가가 1995~ 확장에서도 깨지지 않는가
    chk = {}
    for s_, a_, b_ in (("072870", "2018-06-11", "2018-06-18"), ("005930", "2018-04-23", "2018-05-07"), ("086520", "2024-04-15", "2024-04-29")):
        x_ = w[(w.sym == s_) & (w.date >= pd.Timestamp(a_)) & (w.date <= pd.Timestamp(b_))].sort_values("date")
        chk[s_] = round(float(x_.close.iloc[-1] / x_.close.iloc[0]), 3) if len(x_) >= 2 else None
    w["y"] = w.date.dt.year
    by = w.groupby("y").agg(종목=("sym", "nunique"), 주행=("sym", "size")).reset_index()
    dl = life[life.delisted].copy()
    dl["y"] = dl["last"].dt.year
    _save("kr_price", {"years": [got[0], got[-1]] if got else None, "missing_years": miss,
                       "weekly_rows": int(len(w)), "syms": int(w.sym.nunique()),
                       "by_year": {int(r.y): [int(r.종목), int(r.주행)] for r in by.itertuples()},
                       "delisted_by_year": dl.groupby("y").size().astype(int).to_dict(),
                       "halt_week_share": round(float((w.halt_days > 0).mean()), 4),
                       "split_check(>0.7 정상)": chk})


# ───────────────────────── 미국 상폐 누락 크기 ─────────────────────────
def _tiingo_list():
    r = _get("https://apimedia.tiingo.com/docs/tiingo/daily/supported_tickers.zip", timeout=180)
    if r is None or r.status_code != 200:
        return None
    z = zipfile.ZipFile(io.BytesIO(r.content))
    t = pd.read_csv(z.open(z.namelist()[0]))
    t.columns = [c.strip() for c in t.columns]
    return t


def us_gap():
    t = _tiingo_list()
    res = {}
    if t is None:
        _save("us_gap", {"error": "Tiingo 종목목록 받기 실패"})
        return
    t = t[(t.assetType == "Stock") & (t.priceCurrency == "USD") & t.exchange.isin(["NYSE", "NASDAQ", "AMEX", "NYSE MKT", "NYSE ARCA", "BATS"])]
    for c in ("startDate", "endDate"):
        t[c] = pd.to_datetime(t[c], errors="coerce")
    t = t.dropna(subset=["startDate", "endDate"])
    t["ticker"] = t.ticker.astype(str).str.upper().str.replace("-", ".", regex=False)
    end = t.endDate.max()
    alive = t.endDate >= end - pd.Timedelta(days=10)
    dead = t[(~alive) & (t.endDate >= "2014-03-01") & (t.startDate <= t.endDate - pd.Timedelta(days=365))]
    uni = pd.read_csv(os.path.join(ROOT, "data", "universe_ever.csv"), keep_default_na=False).iloc[:, 0].astype(str).str.upper()
    uni = set(uni.str.replace("-", ".", regex=False))
    dead = dead.assign(in_uni=dead.ticker.isin(uni), y=dead.endDate.dt.year)
    t.to_parquet(os.path.join(OUT, "tiingo_tickers.parquet"), index=False)
    res = {"tiingo_us_stocks": int(len(t)), "alive": int(alive.sum()),
           "상폐(2014-03~, 1년+ 거래)": int(len(dead)), "그중 우리 유니버스에 있음": int(dead.in_uni.sum()),
           "연도별 상폐[전체, 우리에 있음]": {int(y): [int(len(g)), int(g.in_uni.sum())] for y, g in dead.groupby("y")},
           "note": "티커 재사용 때문에 '우리에 있음'은 과대 추정일 수 있다(같은 티커 다른 회사). 시총 필터 전이라 상한."}
    _save("us_gap", res)


# ───────────────────────── 미국 배당·분할 + 상폐 가격 가용성 ─────────────────────────
def _yahoo_events(sym):
    r = _get(f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}?period1=946684800&period2={int(time.time())}"
             f"&interval=1mo&events=div%2Csplits", tries=2, timeout=30)
    if r is None or r.status_code != 200:
        return None, None, False
    try:
        j = r.json()["chart"]["result"][0]
    except Exception:
        return None, None, False
    ev = j.get("events") or {}
    dv = [(pd.to_datetime(v["date"], unit="s"), v["amount"]) for v in (ev.get("dividends") or {}).values()]
    sp = [(pd.to_datetime(v["date"], unit="s"), v.get("numerator"), v.get("denominator")) for v in (ev.get("splits") or {}).values()]
    has_px = bool(j.get("timestamp"))
    return dv, sp, has_px


def us_actions():
    fp = os.path.join(OUT, "us_actions.parquet")
    old = pd.read_parquet(fp) if os.path.exists(fp) else pd.DataFrame(columns=["sym", "kind", "date", "a", "b"])
    # 2026-12-22 — 한 번 받은 종목을 다시 안 받아 그 뒤의 분할·배당이 영영 안 들어왔다. 25일 넘으면 다시 받는다(시총 계산이 쓴다).
    chk = old[old.kind == "_checked"].groupby("sym").date.max() if len(old) else pd.Series(dtype="datetime64[ns]")
    done = set(chk[pd.to_datetime(chk) >= pd.Timestamp.today() - pd.Timedelta(days=25)].index)
    uni = pd.read_csv(os.path.join(ROOT, "data", "universe_ever.csv"), keep_default_na=False).iloc[:, 0].astype(str)
    todo = [s for s in uni if s not in done]
    rows, nopx = [], []
    t0 = time.time()
    for i, s in enumerate(todo):
        dv, sp, has = _yahoo_events(s.replace(".", "-"))
        if dv is None:
            nopx.append(s)
        else:
            rows += [(s, "div", d, a, None) for d, a in dv] + [(s, "split", d, n, m) for d, n, m in sp]
            rows.append((s, "_checked", pd.Timestamp.today(), None, None))
        if i % 200 == 0:
            print(f"  {i}/{len(todo)} · {time.time() - t0:.0f}s", flush=True)
        time.sleep(0.25)
        if time.time() - t0 > 3 * 3600:                 # 잡 시간 한도 전에 저장하고 다음 실행에 넘긴다
            break
    rows = pd.DataFrame(rows, columns=old.columns)
    new = pd.concat([old[~old.sym.isin(set(rows.sym))], rows], ignore_index=True)      # 다시 받은 종목은 통째로 교체
    new.to_parquet(fp, index=False)
    # 상폐 종목 가격이 Yahoo 에 남아 있나 — us_gap 이 만든 목록에서 우리 유니버스 밖 표본 300개
    samp = {}
    tp = os.path.join(OUT, "tiingo_tickers.parquet")
    if not os.path.exists(tp):
        us_gap()                                         # 목록이 없으면 먼저 만든다
    if os.path.exists(tp):
        t = pd.read_parquet(tp)
        end = t.endDate.max()
        dead = t[(t.endDate < end - pd.Timedelta(days=10)) & (t.endDate >= "2014-03-01")]
        dead = dead[~dead.ticker.isin(set(uni.str.upper()))].sample(min(300, len(dead)), random_state=1)
        ok = 0
        for s in dead.ticker:
            _, _, has = _yahoo_events(s.replace(".", "-"))
            ok += int(has)
            time.sleep(0.25)
        samp = {"표본": int(len(dead)), "Yahoo 에 가격 있음": ok}
    _save("us_actions", {"checked_syms": int(new[new.kind == "_checked"].sym.nunique()), "universe": int(len(uni)),
                         "no_response": len(nopx), "div_rows": int((new.kind == "div").sum()),
                         "split_rows": int((new.kind == "split").sum()), "상폐 가격 가용성(우리 밖 표본)": samp})


# ───────────────────────── SEC 내부자 거래 ─────────────────────────
def sec_insider():
    c = (os.environ.get("SEC_CONTACT") or "").strip()
    if not c:
        _save("sec_insider", {"error": "SEC_CONTACT 없음"})
        return
    hdr = {"User-Agent": f"stock-dashboard research {c}", "Accept-Encoding": "gzip, deflate"}
    zd = os.path.join(OUT, "insider_zips")
    os.makedirs(zd, exist_ok=True)
    t = pd.Timestamp.today()
    last = f"{t.year}q{(t.month - 1) // 3}" if t.month > 3 else f"{t.year - 1}q4"
    qs, y, q = [], 2006, 1
    while f"{y}q{q}" <= last:
        qs.append(f"{y}q{q}")
        q += 1
        if q == 5:
            y, q = y + 1, 1
    parts, miss = [], []
    for qq in qs:
        p = os.path.join(zd, f"{qq}.zip")
        if not (os.path.exists(p) and os.path.getsize(p) > 10_000):
            r = _get(f"https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{qq}_form345.zip",
                     headers=hdr, timeout=180)
            if r is None or r.status_code != 200 or r.content[:2] != b"PK":
                miss.append(qq)
                continue
            open(p, "wb").write(r.content)
            time.sleep(0.5)
        try:
            with zipfile.ZipFile(p) as z:
                nm = {n.split("/")[-1].upper(): n for n in z.namelist()}
                rd = lambda k, cols: pd.read_csv(z.open(nm[k]), sep="\t", dtype=str, usecols=lambda x: x in cols,
                                                 quoting=3, on_bad_lines="skip", encoding_errors="replace")
                sub = rd("SUBMISSION.TSV", {"ACCESSION_NUMBER", "FILING_DATE", "ISSUERCIK", "ISSUERTRADINGSYMBOL", "DOCUMENT_TYPE"})
                tr = rd("NONDERIV_TRANS.TSV", {"ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
                                               "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD", "SHRS_OWND_FOLWNG_TRANS"})
                ow = rd("REPORTINGOWNER.TSV", {"ACCESSION_NUMBER", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"})
        except Exception as e:
            print(f"::warning::{qq} 파싱 실패 {e}", flush=True)
            miss.append(qq)
            continue
        tr = tr[tr.TRANS_CODE.isin(["P", "S"])]
        ow = ow.drop_duplicates("ACCESSION_NUMBER")
        x = tr.merge(sub, on="ACCESSION_NUMBER").merge(ow, on="ACCESSION_NUMBER", how="left")
        parts.append(x)
        print(f"{qq}: 장내 매수·매도 {len(x):,}", flush=True)
    d = pd.concat(parts, ignore_index=True)
    for k in ("TRANS_SHARES", "TRANS_PRICEPERSHARE", "SHRS_OWND_FOLWNG_TRANS"):
        d[k] = pd.to_numeric(d[k], errors="coerce")
    for k in ("TRANS_DATE", "FILING_DATE"):
        d[k] = pd.to_datetime(d[k], format="mixed", dayfirst=True, errors="coerce")
    d.columns = [c.lower() for c in d.columns]
    d.to_parquet(os.path.join(OUT, "sec_insider_ps.parquet"), index=False, compression="zstd")
    d["y"] = d.filing_date.dt.year
    _save("sec_insider", {"quarters": [qs[0], qs[-1]], "missing": miss, "rows": int(len(d)),
                          "issuers": int(d.issuercik.nunique()),
                          "by_year[P,S]": {int(y): [int((g.trans_code == "P").sum()), int((g.trans_code == "S").sum())]
                                           for y, g in d.groupby("y") if y == y}})


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"kr_price": kr_price, "us_gap": us_gap, "us_actions": us_actions, "sec_insider": sec_insider}[sys.argv[1]]()
