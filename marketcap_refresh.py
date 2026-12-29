# -*- coding: utf-8 -*-
"""
marketcap_refresh.py — 미국 시총을 매일 다시 만든다 (SEC 공시 주식수 × 최신 종가)

왜 만들었나 (2026-08-18):
  data/us_marketcap.csv 가 **2024년 4~5월 손수 받은 스냅샷**이었다. 27개월간 아무도
  갱신하지 않았고, 생산 스크립트도 없었다. 결과가 셋 겹쳐 터졌다.

    1) 수집 유니버스가 낡은 시총으로 정해진다(leaders_build.universe).
       AXTI 는 스냅샷 당시 $151M 이라 하한을 겨우 넘겼고, 그 뒤 60배 올라
       실제 $5.4B 인데 우리 DB 는 여전히 $151M 로 본다.
    2) leaders_build 가 주식수를 `낡은시총 ÷ 최신종가` 로 역산한다(line 395).
       → 주식수가 (실제주가/스냅샷주가) 배만큼 틀리고, 그 오차가
         marcap·PER·PSR **전부**에 그대로 곱해진다. 전 주차 동일 배수로.
       실측: 2,476종 중 시총 오차 ±25% 안은 681종(27.5%)뿐.
    3) 그래서 규칙⑥의 `marcap >= $2B` 문턱이 실제로는
       `진짜시총 >= 2B × 오차배수` 가 된다. 오차배수는 '스냅샷 이후 많이 오른 종목'
       일수록 크므로, **가장 크게 오른 종목일수록 구조적으로 배제**된다.
       실측: 실제로 $2B 넘는데 DB가 못 보는 종목 212종 (RKLB·ASTS·IONQ·SITM…).

설계:
  · 주식수는 역산하지 않는다. SEC XBRL `dei:EntityCommonStockSharesOutstanding`
    을 쓴다 — 표지에 찍히는 공시 주식수이고 `filed`(제출일)가 붙어 있어
    "그 시점에 알 수 있었던 값"으로 쓸 수 있다(look-ahead 없음).
  · 시총 = 주식수 × 종가. 종가는 매일 갱신되므로 **시총도 매일 자동으로 맞다.**
    주식수만 분기에 한 번 바뀌니 SEC 조회는 20일 캐시로 충분하다.
  · ⚠️ 분할 주의. SEC 주식수는 '그때 그대로' 값이고 우리 가격 캐시는
    소급 분할조정된 값이다. **현재 시총**은 둘 다 오늘 기준이라 문제없지만,
    **과거 시계열**은 분할배수로 보정해야 한다 → us_shares.csv 의 shares_adj
    (오늘 주식수 기준으로 환산) 를 쓴다. 분할 이력은 Yahoo events=split.

산출물:
  data/us_marketcap.csv  — 기존 스키마 유지(Rank,Name,Symbol,marketcap,price (USD),country)
                           + shares, px_date, as_of 추가. 소비자 5곳이 이 스키마를 읽는다.
  data/us_shares.csv     — sym,filed,end,shares,shares_adj  (백테스트용 point-in-time 시계열)

CLI
  python marketcap_refresh.py frames     # SEC frames — 분기당 1콜로 5천개사 (주경로)
  python marketcap_refresh.py shares     # 종목별 companyconcept — frames 빈칸 메우기
  python marketcap_refresh.py splits     # 분할 이력 (Yahoo)
  python marketcap_refresh.py domicile   # 외국 발행사(ADR) 판정 — 20-F/40-F 제출사
  python marketcap_refresh.py build      # 위 결과 + 종가 → us_marketcap.csv
  python marketcap_refresh.py all        # frames → shares → splits → build
    --all-tickers   가격캐시 없는 종목까지 (edgar_cik 전체 1만종, 신규 발굴용)
    --net-price     가격캐시가 없으면 시세를 받아 온다 (GitHub Actions 용)
    --force         주식수 캐시 무시하고 다시 받는다

운영:
  · 매일  : `build --net-price`  — 주가만 바뀌므로 이것만으로 시총이 최신이 된다
  · 주 1회: `frames` + `shares`  — 새 공시 반영 (us_shares.csv 갱신)
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
CACHE = os.path.join(DATA, "leaders_cache")
SHDIR = os.path.join(DATA, "shares_cache")
OUT_MC = os.path.join(DATA, "us_marketcap.csv")
OUT_SH = os.path.join(DATA, "us_shares.csv")
OUT_SH_CHECK = os.path.join(DATA, "us_shares_checked.json")   # 2026-11-16 점검 날짜(공시 행이 같아도 매일 갱신)
SPLITS = os.path.join(DATA, "us_splits.csv")

# SEC 연락처는 설정에서 읽는다(2026-11-22 백로그 #4 — 공개 저장소에 이메일을 박지 않는다).
#   edgar_client.contact(): 환경변수 SEC_CONTACT → st.secrets['sec']['contact'] → secrets.toml
#   없으면 RuntimeError. import 시점이 아니라 '요청할 때' 읽는다.
_SUA_CACHE = {}


def _sua():
    from edgar_client import contact
    c = contact()
    if _SUA_CACHE.get('c') != c:
        _SUA_CACHE.clear()
        _SUA_CACHE.update({'c': c, 'h': {'User-Agent': f'leaders-research {c}',
                                         'Accept-Encoding': 'gzip, deflate'}})
    return _SUA_CACHE['h']

YUA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"}
STALE_DAYS = 20          # 주식수는 분기 공시라 20일이면 충분하다
WORKERS = 8
# --net-price 로 한 번에 새로 받을 시세 상한 (2026-09-07).
# 2026-10-10: 환경변수로 뺀다. CI 는 시간 제한이 있어 600 이 맞지만, 로컬에서
#   밀린 유니버스를 한 번에 복구할 때는 이 값이 오히려 발목을 잡았다
#   (상한 2,460종인데 1,781종에서 멈춰 있었다).
MAX_FETCH = int(os.environ.get("MAX_FETCH", 600))

# dei 가 없는 종목(외국계·구형 제출인)을 위한 대체 태그. 앞에서부터 먼저 잡히는 걸 쓴다.
FALLBACK = ["CommonStockSharesOutstanding", "CommonStockSharesIssued",
            # 2026-10-19 — 복수 종류주식 회사는 위 태그들이 전부 '종류별(차원)'로만 공시돼
            #   companyconcept 가 빈값을 준다. 그래서 CMCSA(~$130B)·STZ·ERIE·FOXA·NWSA·GEF 가
            #   시총 파일·주도주 유니버스에서 통째로 빠져 있었다(정답 점검으로 발견).
            #   가중평균 기본주식수는 전 종류 합계로 차원 없이 공시된다 — 기말 주식수와 몇 % 차이(근사).
            "WeightedAverageNumberOfSharesOutstandingBasic"]


class Missing(Exception):
    """그 태그가 정말 없다(404). 재시도해도 소용없고 다음 태그로 넘어가야 한다."""


def get(url, hdr, tries=4):
    """⚠️ 403 을 '없음'으로 처리하면 안 된다. SEC 는 속도제한을 403 으로 응답한다.
    첫 판에서 이걸 즉시 포기 처리하는 바람에 BAC·IBM 처럼 데이터가 멀쩡히 있는
    종목이 763종이나 '주식수 없음'으로 캐시됐다. 404 만 확정 부재로 본다."""
    import urllib.request, urllib.error
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    import gzip
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise Missing()
            time.sleep(1.2 * (k + 1))          # 403=속도제한 → 물러섰다 다시
        except Exception:
            time.sleep(0.8 * (k + 1))
    return None


# 같은 CIK 에 티커가 여럿일 때 대표 티커를 고르는 규칙 (2026-10-19)
#   전에는 '짧은 티커'를 골랐다 → Comcast 는 CCZ(교환사채)가 이겨 CMCSA 가 시총 파일에서 사라지고,
#   CCZ 가 사채 가격 × 회사 주식수 = $225B 라는 엉뚱한 시총으로 들어가 있었다.
#   SEC company_tickers 의 **첫 번째 티커가 대표 보통주**다(JPM·BAC·GOOGL·CMCSA·FOXA 모두 확인).
#   예외: 버크셔는 주식수를 'A주 환산'으로 공시하므로 A주 가격과 곱해야 맞다.
PRIMARY_OVERRIDE = {"1067983": "BRK-A"}


def primary_ticker_rank():
    """{티커: 같은 CIK 안에서의 순번(0=대표)} — SEC 목록 순서."""
    raw = json.load(open(os.path.join(DATA, "edgar_cik.json"), encoding="utf-8"))
    seen, rank = {}, {}
    for t, c in raw.items():
        k = str(c).lstrip("0")
        rank[t.upper()] = seen.get(k, 0)
        seen[k] = seen.get(k, 0) + 1
    for k, t in PRIMARY_OVERRIDE.items():
        rank[t] = -1
    return rank


def cikmap():
    return {k.upper(): str(v).zfill(10) for k, v in
            json.load(open(os.path.join(DATA, "edgar_cik.json"), encoding="utf-8")).items()}


# ───────────────────────── 1) SEC 주식수 ─────────────────────────
def _pull_shares(sym, cik):
    """dei 우선, 없으면 us-gaap 대체 태그.

    ⚠️ 복수 종류주식(GOOG·KO 등)은 태그에 ClassOfStockAxis 차원이 붙는데
    companyconcept API 는 차원 붙은 사실을 빼고 준다 → 여기서 빈값이 나온다.
    그런 종목은 frames 로도 안 잡히는 경우가 있어 최종적으로 못 얻을 수 있다.
    실패를 빈 리스트로 캐시하지 않는다 — None 을 돌려 다음 실행에서 다시 시도한다.
    """
    hit = False
    for ns, tag in [("dei", "EntityCommonStockSharesOutstanding")] + \
                   [("us-gaap", t) for t in FALLBACK]:
        try:
            raw = get(f"https://data.sec.gov/api/xbrl/companyconcept/"
                      f"CIK{cik}/{ns}/{tag}.json", _sua())
        except Missing:
            hit = True                    # 404 = 확정 부재. 조회 자체는 성공한 셈.
            continue
        if not raw:
            continue                      # 403/타임아웃 — 실패지 '없음'이 아니다
        hit = True
        try:
            units = json.loads(raw).get("units", {}).get("shares", [])
        except Exception:
            continue
        rows = [dict(end=e.get("end"), filed=e.get("filed"), shares=float(e["val"]))
                for e in units
                if e.get("end") and e.get("filed") and e.get("val")]
        if rows:
            return rows
    return [] if hit else None            # None = 네트워크 실패 → 캐시하지 않는다


def fetch_shares(sym, cik, force=False):
    p = os.path.join(SHDIR, f"{sym}.json")
    if not force and os.path.exists(p):
        age = (time.time() - os.path.getmtime(p)) / 86400
        try:
            empty = json.load(open(p, encoding="utf-8")) == []
        except Exception:
            empty = True
        # 빈 결과는 짧게만 믿는다. 첫 판에 403 을 '없음'으로 굳혀버린 사고 재발 방지.
        if age < (2 if empty else STALE_DAYS):
            return None
    rows = _pull_shares(sym, cik)
    if rows is None:
        return None                       # 실패 — 파일을 쓰지 않는다
    os.makedirs(SHDIR, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rows, f)
    return len(rows)


# ── frames: 한 번에 전 종목 ────────────────────────────────────────
# companyconcept 는 종목당 1콜(2,460종 = 20분)인데 frames 는 분기당 1콜로
# 4,000~5,000개사를 한꺼번에 준다. 이게 주경로여야 한다.
#   I 접미(CY2026Q2I) = 시점값(주식수), 접미 없음(CY2026Q2) = 기간값(가중평균주식수)
FRAMES = [("dei", "EntityCommonStockSharesOutstanding", True),
          ("us-gaap", "CommonStockSharesOutstanding", True),
          ("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding", False),
          ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic", False)]
FRAMES_CSV = os.path.join(DATA, "shares_frames.csv")


def cmd_frames(since=2017):
    cm = cikmap()
    inv = {}
    rk = primary_ticker_rank()
    for s, c in cm.items():                      # 같은 CIK 에 티커 여럿이면 대표 티커(SEC 순서)
        k = c.lstrip("0")
        if k not in inv or rk.get(s, 99) < rk.get(inv[k], 99):
            inv[k] = s
    now = pd.Timestamp.today()
    qs = [f"CY{y}Q{q}" for y in range(since, now.year + 1) for q in (1, 2, 3, 4)
          if not (y == now.year and (q - 1) * 3 + 1 > now.month)]
    jobs = [(ns, tag, q + ("I" if inst else "")) for ns, tag, inst in FRAMES for q in qs]
    print(f"frames {len(jobs)}콜 ({len(qs)}분기 × {len(FRAMES)}태그)", flush=True)
    rows, n = [], {"i": 0}

    def work(a):
        ns, tag, q = a
        try:
            raw = get(f"https://data.sec.gov/api/xbrl/frames/{ns}/{tag}/shares/{q}.json", _sua())
        except Missing:
            raw = None
        n["i"] += 1
        if n["i"] % 40 == 0:
            print(f"  {n['i']}/{len(jobs)}", flush=True)
        if not raw:
            return []
        try:
            data = json.loads(raw)["data"]
        except Exception:
            return []
        out = []
        for c in data:
            s = inv.get(str(c.get("cik")))
            if s and c.get("val") and c.get("end"):
                out.append((s, c["end"], float(c["val"]), tag))
        return out

    with ThreadPoolExecutor(WORKERS) as ex:
        for r in ex.map(work, jobs):
            rows += r
    d = pd.DataFrame(rows, columns=["sym", "end", "shares", "tag"])
    # 같은 (종목, 분기말)에 태그가 겹치면 FRAMES 우선순위대로 하나만 남긴다
    order = {t: i for i, (_, t, _) in enumerate(FRAMES)}
    d["o"] = d.tag.map(order)
    d = d.sort_values("o").drop_duplicates(["sym", "end"], keep="first").drop(columns="o")
    d.sort_values(["sym", "end"]).to_csv(FRAMES_CSV, index=False)
    print(f"→ {FRAMES_CSV}  ({len(d):,}행 · {d.sym.nunique():,}종)", flush=True)


def cmd_shares(syms, force=False):
    cm = cikmap()
    todo = [(s, cm[s]) for s in syms if s in cm]
    print(f"SEC 주식수 조회 {len(todo)}종 (캐시 {STALE_DAYS}일)", flush=True)
    done = {"n": 0, "hit": 0}

    def work(a):
        r = fetch_shares(*a, force=force)
        done["n"] += 1
        if r:
            done["hit"] += 1
        if done["n"] % 250 == 0:
            print(f"  {done['n']}/{len(todo)}  (신규 {done['hit']})", flush=True)

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(work, todo))
    print(f"완료 — 신규·갱신 {done['hit']}종", flush=True)


# ───────────────────────── 2) 분할 이력 ─────────────────────────
def _pull_splits(sym):
    """월봉 + events=split. 페이로드가 작아 전 종목 돌려도 가볍다."""
    try:
        raw = get(f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
                  f"?period1=946684800&period2=1893456000&interval=1mo&events=split", YUA)
    except Missing:                     # 2026-12-28 — 야후에 없는 티커 하나(404)가 전 종목 분할 조회를 통째로 죽였다
        return []
    if not raw:
        return []
    try:
        ev = json.loads(raw)["chart"]["result"][0].get("events", {}).get("splits", {})
    except Exception:
        return []
    out = []
    for e in ev.values():
        try:
            out.append(dict(sym=sym,
                            date=str(pd.Timestamp(int(e["date"]), unit="s").date()),
                            ratio=float(e["numerator"]) / float(e["denominator"])))
        except Exception:
            pass
    return out


def merge_splits(new):
    """기존 us_splits.csv 와 합침 — 10일 안의 같은 배수는 같은 분할(원천마다 하루이틀 다르게 적는다)."""
    old = pd.read_csv(SPLITS, keep_default_na=False) if os.path.exists(SPLITS) else pd.DataFrame(columns=["sym", "date", "ratio"])
    a = pd.concat([old, new], ignore_index=True)
    a["ratio"] = pd.to_numeric(a.ratio, errors="coerce")
    a = a[a.ratio > 0].sort_values(["sym", "date"], kind="stable")
    keep, last = [], {}
    for s, d, r in zip(a.sym, pd.to_datetime(a.date), a.ratio):
        dup = any(abs((d - d0).days) <= 10 and abs(r / r0 - 1) < 0.05 for d0, r0 in last.get(s, ()))
        keep.append(not dup)
        if not dup:
            last.setdefault(s, []).append((d, r))
    return a[keep].reset_index(drop=True)


def cmd_splits(syms):
    print(f"분할 이력 조회 {len(syms)}종", flush=True)
    rows, n = [], {"i": 0}

    def work(s):
        r = _pull_splits(s)
        n["i"] += 1
        if n["i"] % 250 == 0:
            print(f"  {n['i']}/{len(syms)}", flush=True)
        return r

    with ThreadPoolExecutor(WORKERS) as ex:
        for r in ex.map(work, syms):
            rows += r
    d = pd.DataFrame(rows, columns=["sym", "date", "ratio"])
    # 2026-12-22 — 덮지 않고 합친다. 야후가 막힌 날 통째로 비는 것과, 상폐로 사라진 종목의 기록을 잃는 것을 막는다.
    #   (이 파일은 08-14 이후 아무도 갱신하지 않았다 — SITM·SNDK·V 시총이 분할 배수만큼 틀렸다)
    print(f"  새로 받은 분할 {len(d)}건", flush=True)
    if len(syms) >= 500 and len(d) < 200:
        print(f"::error title=분할 이력 수집 실패::{len(syms)}종에서 {len(d)}건뿐 — 기존 파일만 유지", flush=True)
    d = merge_splits(d)
    d.to_csv(SPLITS, index=False)
    print(f"→ {SPLITS}  ({len(d)}건 · {d.sym.nunique() if len(d) else 0}종)", flush=True)


# ───────────────────────── 3) 조립 ─────────────────────────
FRAMES_LAG = 60          # frames 에는 제출일이 없다. 분기말 + 60일을 '알 수 있게 된 날'로 본다.
                         # 미국 대형가속제출인 10-Q 40일 / 10-K 60일 → 60은 보수적(늦게 잡음)이다.
                         # 보수적이어야 look-ahead 가 안 생긴다.


# ── 도메사일(외국 발행사) 판정 ──────────────────────────────────
DOM_CSV = os.path.join(DATA, "us_domicile.csv")
# 외국 사기업(FPI)은 20-F/40-F 로 보고한다. 이들의 dei 주식수는 **현지 보통주** 수인데
# 우리가 곱하는 주가는 **ADR 1주 가격**이라 ADR 비율(보통 1:2~1:10)만큼 시총이 부풀려진다.
#   실측: TSM $11.2조(실제 ~$1조), LTM $30조, TM $2.46조(실제 ~$3천억)
# 구 스냅샷은 country 열로 이들을 통째로 뺐었다. 그 동작을 유지한다 —
# ADR 을 넣으려면 ADR 비율 테이블이 따로 필요하고, 없는 채로 넣으면 쓰레기가 섞인다.
FPI_FORMS = {"20-F", "40-F", "6-K"}


def _domicile(sym, cik):
    try:
        raw = get(f"https://data.sec.gov/submissions/CIK{cik}.json", _sua(), tries=3)
    except Missing:
        return None
    if not raw:
        return None
    try:
        j = json.loads(raw)
    except Exception:
        return None
    forms = set(j.get("filings", {}).get("recent", {}).get("form", []) or [])
    fpi = bool(forms & FPI_FORMS)
    ex = j.get("exchanges") or []
    return dict(sym=sym, country="Foreign" if fpi else "United States",
                state=j.get("stateOfIncorporation") or "",
                fiscal_end=j.get("fiscalYearEnd") or "",
                sic=str(j.get("sic") or ""),
                sic_desc=(j.get("sicDescription") or "")[:40],
                exchange=",".join(map(str, ex))[:24])


DOM_COLS = ["sym", "country", "state", "fiscal_end", "sic", "sic_desc", "exchange"]


def cmd_domicile(syms):
    have = {}
    if os.path.exists(DOM_CSV):
        d = pd.read_csv(DOM_CSV)
        for c in DOM_COLS:
            if c not in d.columns:
                d[c] = ""
        # sic 이 비어 있는 행은 옛 스키마로 받은 것 — 다시 받아 업종을 채운다.
        d = d[d.sic.astype(str).str.strip().ne("")]
        have = {r.sym: r for r in d.itertuples()}
    cm = cikmap()
    todo = [s for s in syms if s not in have and s in cm]
    print(f"도메사일·업종 판정 {len(todo)}종 (기보유 {len(have)})", flush=True)
    rows = [{c: getattr(r, c, "") for c in DOM_COLS} for r in have.values()]
    n = {"i": 0}

    def work(s):
        r = _domicile(s, cm[s])
        n["i"] += 1
        if n["i"] % 300 == 0:
            print(f"  {n['i']}/{len(todo)}", flush=True)
        return r

    # submissions JSON 은 수 MB 라 무겁다. 8워커로 돌리면 SEC 가 403(속도제한)을
    # 뱉고 3,000종이 통째로 미판정으로 남는다 — 실측. 4워커로 낮춘다.
    # 실패는 저장하지 않으므로 다시 돌리면 빠진 것만 증분으로 채운다.
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(work, todo):
            if r:
                rows.append(r)
    d = pd.DataFrame(rows).drop_duplicates("sym")
    d.to_csv(DOM_CSV, index=False)
    print(f"→ {DOM_CSV}  (US {int((d.country=='United States').sum()):,} · "
          f"외국 {int((d.country=='Foreign').sum()):,})", flush=True)


def load_domicile():
    if not os.path.exists(DOM_CSV):
        return {}
    d = pd.read_csv(DOM_CSV)
    return dict(zip(d.sym.astype(str), d.country.astype(str)))


def load_shares_series():
    """{sym: DataFrame(end, filed, shares)} — filed 오름차순.

    두 출처를 합친다. 같은 (종목, 분기말) 이 겹치면 **companyconcept 우선** —
    거기엔 실제 제출일(filed)이 있어 point-in-time 이 정확하다.
    frames 는 제출일이 없어 분기말+60일로 근사하므로 빈칸 메우기용이다.
    """
    parts = []
    if os.path.isdir(SHDIR):
        for fn in os.listdir(SHDIR):
            if not fn.endswith(".json"):
                continue
            try:
                rows = json.load(open(os.path.join(SHDIR, fn), encoding="utf-8"))
            except Exception:
                continue
            if rows:
                d = pd.DataFrame(rows)
                d["sym"], d["src"] = fn[:-5], 0
                parts.append(d[["sym", "end", "filed", "shares", "src"]])
    if os.path.exists(FRAMES_CSV):
        f = pd.read_csv(FRAMES_CSV)
        if len(f):
            f["filed"] = (pd.to_datetime(f.end) +
                          pd.Timedelta(days=FRAMES_LAG)).dt.strftime("%Y-%m-%d")
            f["src"] = 1
            parts.append(f[["sym", "end", "filed", "shares", "src"]])
    # ⚠️ 2026-10-19 — 러너의 shares_cache 가 2,376종짜리로 복원된 날, sh 가 그만큼으로
    #   쪼그라들어 시총 파일 쓰기가 급감 가드에 막혔고(TSLA 복구 실패), us_shares.csv 는
    #   6,543 → 2,376종으로 **덮였다**. 커밋된 us_shares.csv 를 마지막 순위 출처로 깐다 —
    #   캐시가 비어도 지난번까지 알던 주식수는 잃지 않는다.
    if os.path.exists(OUT_SH):
        try:
            u = pd.read_csv(OUT_SH, usecols=["sym", "end", "filed", "shares"])
            u["src"] = 2
            parts.append(u[["sym", "end", "filed", "shares", "src"]])
        except Exception as e:
            print(f"[WARN] us_shares.csv 폴백 실패: {e}", flush=True)
    if not parts:
        return {}
    a = pd.concat(parts, ignore_index=True).dropna(subset=["sym", "end", "filed", "shares"])
    a = (a.sort_values(["sym", "end", "src"])
           .drop_duplicates(["sym", "end"], keep="first")           # concept 우선
           .sort_values(["sym", "filed", "end"])
           .drop_duplicates(["sym", "filed"], keep="last"))         # 같은 제출일이면 최근 분기
    n_c = int((a.src == 0).sum())
    n_f = int((a.src == 1).sum())
    print(f"  주식수 출처 — companyconcept {n_c:,}행 · frames {n_f:,}행 · 커밋본 폴백 {len(a)-n_c-n_f:,}행 "
          f"· {a.sym.nunique():,}종")
    return {s: g.drop(columns="src").reset_index(drop=True)
            for s, g in a.groupby("sym", sort=False)}


# 분기말 값이 자사주를 포함한 '발행주식'이라 표지 값이 맞는 회사(에버레스트: 발행 7,450만 · 유통 3,704만).
COVER_OK = {"EG"}


def latest_shares(d, sym="") -> float:
    """오늘 시총에 쓸 주식수 = **기준일(end)이 가장 늦은** 행.

    2026-12-22 외부 감사 — RBC 시총이 3.5% 높았다. 10-Q 표지의 실제 유통주식(기준 10-23 · 제출 10-30)보다
    frames 의 분기말 값(기준 09-26 · 제출일은 '분기말+60일' 추정 = 11-25)이 나중에 제출된 것처럼 줄을 섰다.
    frames 값에는 자사주 포함 발행주식·가중평균이 섞여 있어 DIS 는 11% 높고 LLY 는 5% 낮았다.

    예외 — 표지 값이 분기말 값보다 25% 넘게 적으면 종류주식 중 **한 종류만** 적힌 것일 수 있어
    (MBLY 표지 2.5억 = A주만 · 전체 8.2억) 예전대로 제출일이 가장 늦은 행을 쓴다."""
    new = float(d.sort_values(["end", "filed"]).shares.iloc[-1])
    old = float(d.shares.iloc[-1])
    if sym not in COVER_OK and new < old * 0.75:
        return old
    return new


def today_shares(d, sym="", splits=()) -> float:
    """오늘 시총 = 이 값 × 오늘 주가. latest_shares 에 셋을 더한다(2026-12-22).
      ① 그 공시 **뒤에** 일어난 주식 분할 — V 는 마지막 공시가 2010년이라 2015년 4:1 분할이 빠져 $203B(실제 ~$800B)로 나왔다.
         스핀오프는 야후가 '분할'로 적지만 주식수는 그대로다(us_capfix.split_kinds 가 가른다 — CTVA 6.665).
      ② ADS 비율(ONC 1 ADS = 보통주 13주 — $665B 로 미국 16위에 올라 있었다)
      ③ 천 배로 적힌 공시 — $1 넘는 미국 종목 중 주식수 400억을 넘는 곳은 없다(RPAY 835억 주 → $301B)."""
    import us_capfix as F
    n = latest_shares(d, sym)
    g = d.assign(end=pd.to_datetime(d.end)).sort_values(["end", "filed"])
    real, _ = F.split_kinds(list(splits), g.end, g.shares)
    if real:
        end = g.end[g.shares.astype(float) == n].max()
        c = pd.Series(F.clean_shares(g.end, g.shares, real), index=g.index)
        hit = c[(g.end == end) & (g.shares.astype(float) == n)].dropna()
        k = 1.0
        for t, r in real:
            k *= r if t > end else 1.0
        n = float(hit.iloc[-1]) if len(hit) and 0.99 < hit.iloc[-1] / (n * k) < 1.01 else (n * k if not len(hit) else float(hit.iloc[-1]))
    return n / F.ADS.get(sym, 1.0)


def split_events():
    """{sym: [(날짜, 배수)]} — data/us_splits.csv."""
    return {s: list(zip(pd.to_datetime(g.date), g.ratio.astype(float))) for s, g in split_factors().items()}


def split_factors():
    """{sym: DataFrame(date, ratio)} — 그 날짜 '이전' 주식수에 곱해야 오늘 기준이 된다."""
    if not os.path.exists(SPLITS):
        return {}
    d = pd.read_csv(SPLITS, keep_default_na=False)
    d["ratio"] = pd.to_numeric(d.ratio, errors="coerce")
    d = d[d.ratio > 0]
    return {s: g.sort_values("date") for s, g in d.groupby("sym")} if len(d) else {}


def last_price(sym):
    """마지막 종가. 2026-10-10: px_*.csv → market.db(prices).

    대량 조회는 price_store.last_close_map() 을 쓴다 — 종목마다 이 함수를 부르면
    쿼리가 종목 수만큼 나간다. 여기는 단건 조회용으로만 남긴다.
    """
    try:
        import price_store
        d = price_store.get(sym, "US")
        if d is None or not len(d):
            return None, None
        return float(d.Close.iloc[-1]), str(d.index[-1].date())
    except Exception:
        return None, None


FAIL_JSON = os.path.join(DATA, "quote_fail.json")


def _load_fails():
    """{sym: [연속 실패 횟수, 마지막 실패일]} — 죽은 티커가 매일 앞자리를 차지하지 않게."""
    try:
        return json.load(open(FAIL_JSON, encoding="utf-8"))
    except Exception:
        return {}


def _save_fails(f):
    try:
        json.dump(f, open(FAIL_JSON, "w", encoding="utf-8"), separators=(",", ":"), sort_keys=True)
    except Exception as e:
        print(f"[WARN] quote_fail.json 저장 실패: {e}", flush=True)


_QSRC = {"yahoo": 0, "fdr": 0}


def quote(sym):
    """가격 캐시가 없을 때(=GitHub Actions) 최근 종가만 가볍게 받는다.
    data/leaders_cache 는 저장소에 없으므로 CI 에서는 이 경로를 탄다.

    2026-10-28 — 직접 호출이 실패하면 FinanceDataReader 로 한 번 더 받는다(같은 러너에서 perf_run 이 쓰는 경로).
       ※ 10-28 시총 정지의 원인은 이 호출이 아니었다(600/600 성공) — need 구성의 순서 편향이었다(아래 build)."""
    px, d = _quote_yahoo(sym)
    if px:
        _QSRC["yahoo"] += 1
        return px, d
    px, d = _quote_fdr(sym)
    if px:
        _QSRC["fdr"] += 1
    return px, d


def _quote_fdr(sym):
    try:
        import FinanceDataReader as fdr
        start = (pd.Timestamp.today() - pd.Timedelta(days=14)).strftime("%Y-%m-%d")
        df = fdr.DataReader(sym.replace(".", "-"), start)
        if df is None or not len(df) or "Close" not in df:
            return None, None
        cl = df["Close"].dropna()
        if not len(cl):
            return None, None
        return float(cl.iloc[-1]), str(pd.Timestamp(cl.index[-1]).date())
    except Exception:
        return None, None


def _quote_yahoo(sym):
    try:
        raw = get(f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
                  f"?range=10d&interval=1d", YUA, tries=2)
    except Missing:
        return None, None
    if not raw:
        return None, None
    try:
        r = json.loads(raw)["chart"]["result"][0]
        cl = [v for v in r["indicators"]["quote"][0]["close"] if v]
        ts = r["timestamp"]
        if not cl:
            return None, None
        return float(cl[-1]), str(pd.Timestamp(int(ts[-1]), unit="s").date())
    except Exception:
        return None, None


# SIC 6726 투자회사(ETF·폐쇄형펀드·트러스트) / 6221 원자재 / 6770 SPAC
_ETF_SIC = {"6726", "6221", "6770"}


def _drop_untrustworthy(m):
    """시총을 **믿을 수 없는 행은 파일에 넣지 않는다.**

    이 CSV 는 leaders_build 말고도 perf_run·turnaround_run·backtest_run·universe
    네 곳이 더 읽는다. 거기엔 티커 위생 필터가 없어서, 여기서 안 거르면
    GLD(금 ETF) 가 '주도주 후보'로 올라온다. 남기느니 빼는 게 맞다 —
    이 파일은 '미국 영업회사의 신뢰 가능한 시총' 목록이다.

    빼는 것과 이유:
      · 외국 사기업 — dei 주식수가 현지 보통주라 ADR 비율만큼 시총이 틀린다
        (TSM $11.2조, LTM $30조). 비율 테이블 없이는 못 고친다.
      · 우선주(-P)·워런트(…W) — 모회사와 CIK 를 공유해 모회사 주식수를 가져온다
        (JPM-PC 가 $964B 로 잡혔다).
      · 같은 CIK 의 중복 클래스 — GOOGL/GOOG/GOOGM/GOOGN 이 4번 계상된다.
      · ETF·트러스트·SPAC — 영업회사가 아니다.
    """
    n0 = len(m)
    dom = {}
    sic = {}
    if os.path.exists(DOM_CSV):
        d = pd.read_csv(DOM_CSV)
        dom = dict(zip(d.sym.astype(str), d.country.astype(str)))
        if "sic" in d.columns:
            sic = dict(zip(d.sym.astype(str),
                           d.sic.astype(str).str.split(".").str[0]))
    s = m.Symbol.astype(str).str.upper()
    keep = (~s.str.contains(r"-P") & ~s.str.match(r"^[A-Z]{4}W$") & (s.str.len() <= 5)
            & ~s.map(lambda x: dom.get(x) == "Foreign")
            & ~s.map(lambda x: sic.get(x, "") in _ETF_SIC))
    m = m[keep].copy()
    try:                                   # CIK 중복 → 대표 티커 하나만 (SEC 순서, 2026-10-19)
        cm = json.load(open(os.path.join(DATA, "edgar_cik.json"), encoding="utf-8"))
        cik = m.Symbol.astype(str).str.upper().map({k.upper(): str(v) for k, v in cm.items()})
        rk = primary_ticker_rank()
        m = (m.assign(_c=cik, _l=m.Symbol.astype(str).str.upper().map(rk).fillna(0))
              .query("_l <= 0")                # 대표가 아닌 티커(사채·우선주·다른 종류주)는 대신 서지 못한다
              .sort_values(["_c", "_l", "Symbol"])
              .drop_duplicates("_c", keep="first")
              .drop(columns=["_c", "_l"]))
    except Exception:
        pass
    print(f"  신뢰 불가 {n0 - len(m):,}행 제외 "
          f"(외국·우선주·워런트·중복클래스·ETF) → {len(m):,}종", flush=True)
    return m


def _yahoo_bulk(syms):
    """야후 묶음 일봉 → {티커: (마지막 종가, 날짜)}. 못 받은 종목은 빠진다."""
    import yfinance as yf
    d = yf.download(syms, period="5d", interval="1d", progress=False, auto_adjust=False, threads=True)["Close"]
    if isinstance(d, pd.Series):
        d = d.to_frame(syms[0])
    out = {}
    for c in d.columns:
        v = d[c].dropna()
        if len(v) and float(v.iloc[-1]) > 0:
            out[c] = (float(v.iloc[-1]), v.index[-1].strftime("%Y-%m-%d"))
    return out


def last_session(dl, today):
    """시세가 나온 마지막 미국 거래일(YYYY-MM-DD). 이보다 오래된 종가는 전부 다시 받는다.

    2026-12-30 — 전에는 '이틀 넘게 묵은 것'만 받아, 어제 받은 종목은 오늘 건너뛰었다. 12-29 실행에서 최신 종가로
      시총이 계산된 $3억+ 종목이 26% 뿐이었다. 대형주 시세도 못 받으면 어제보다 오래된 것만 받는다(전과 같다)."""
    try:
        d = max(v[1] for v in dl(["SPY", "AAPL", "MSFT"]).values())
    except Exception:
        d = str((today - pd.Timedelta(days=1)).date())
    return d


def bulk_close(syms, alive, dl, waits=(30, 60, 90), size=100, budget=600):
    """묶음 시세를 받고, 빠진 종목(alive 만)은 쉬었다가 다시 받는다.

    2026-12-29 — 12-28 실행에서 6,107종 중 2,291종이 빠졌는데(YFRateLimitError 와, 같은 한도 때문에
      'possibly delisted' 로 찍힌 AES·AVB 같은 멀쩡한 종목) 다시 받지 않아 $3억+ 종목의 32% 가 묵은 주가로
      시총이 계산됐다. budget(초)을 넘기면 멈춘다 — daily-refresh 의 시간 상한을 먹지 않게."""
    t0, out = time.time(), {}

    def _pass(todo):
        for i in range(0, len(todo), size):
            if time.time() - t0 > budget:
                print(f"::warning title=미국 묶음 시세 시간 초과::{len(todo) - i}종을 남기고 멈춤", flush=True)
                return
            try:
                out.update(dl(todo[i:i + size]))
            except Exception as e:
                print(f"  Yahoo 묶음 실패: {str(e)[:80]}", flush=True)

    _pass(list(syms))
    for w in waits:
        miss = [x for x in syms if x in alive and x not in out]
        if not miss or time.time() - t0 + w > budget:
            break
        time.sleep(w)
        n0 = len(out)
        _pass(miss)
        print(f"  묶음 시세 다시 받기: {len(miss)}종 중 {len(out) - n0}종 성공", flush=True)
        if len(out) == n0 and len(miss) < size:       # 막힌 게 아니라 정말 시세가 없는 소수 — 더 기다리지 않는다
            break
    return out


def cmd_build(net_price=False):
    sh = load_shares_series()
    import us_capfix
    sp, spe = split_factors(), split_events()
    dom = load_domicile()
    if not dom:
        print("⚠️ data/us_domicile.csv 없음 — 외국 발행사(ADR)를 못 거른다. "
              "`python marketcap_refresh.py domicile` 을 먼저 돌려라.", flush=True)
    print(f"주식수 보유 {len(sh)}종 · 분할 이력 {len(sp)}종 · 도메사일 {len(dom)}종", flush=True)

    name = {}
    if os.path.exists(OUT_MC):
        old = pd.read_csv(OUT_MC)
        name = dict(zip(old.Symbol.astype(str), old.Name.astype(str)))
    # 2026-10-14 — 이름이 비었거나 티커와 같으면 SEC 공식 회사명으로 채운다(96% 가 티커였다).
    try:
        import edgar_client
        sec_names = edgar_client.name_map(refresh=True)
        for k, v in sec_names.items():
            if v and (name.get(k) in (None, "", "nan", k)):
                name[k] = v
    except Exception as _e:
        print(f"  [warn] SEC 회사명 조회 실패 — 기존 이름 유지: {str(_e)[:80]}", flush=True)

    # 캐시에 가격이 없는 종목은 (CI 등에서) 시세를 받아 온다. 로컬은 거의 안 탄다.
    #
    # ⚠️ 2026-09-07 — 여기서 19일짜리 조용한 고장이 났다.
    #   대상은 sh(SEC 주식수 보유 6,260종)인데 가격 캐시는 2,755종뿐이라, 매일
    #   3,506종을 새로 조회하려 했다. 500종에 약 4분이니 30분 이상 걸리고
    #   daily-refresh 의 timeout-minutes: 55 를 다른 단계와 합쳐 넘긴다.
    #   그런데 워크플로에 `continue-on-error: true` 가 붙어 있어 **실패해도 초록불**
    #   이었고, us_marketcap.csv 는 08-18 이후 19일간 갱신되지 않았다.
    #   화면에서는 낡은 시총으로 필터가 돌아가는 형태로 나타난다.
    #
    #   한 번에 다 받으려 하지 않고 **하루 상한(MAX_FETCH)만큼만** 받는다. 매일
    #   조금씩 채워지고, 다 채워지면 이 구간은 그냥 비어서 즉시 지나간다.
    #   깨지는 지점: 새로 편입된 종목은 시총이 채워지기까지 며칠 걸린다. 그동안
    #   그 종목은 유니버스 선정에서 빠진다 — 조용히 늦게 들어온다.
    # 2026-10-10: 종목마다 px_*.csv 를 열던 last_price() 를 쿼리 1번으로 대체.
    #   3,500종이면 파일 I/O 3,500번이었다. 실측 2,247종 0.20초.
    try:
        import price_store
        _LC = price_store.last_close_map('US')
    except Exception as _e:
        print(f"[WARN] prices 조회 실패 — 파일 폴백: {str(_e)[:80]}", flush=True)
        _LC = {}

    prices = {}
    if net_price:
        # ⚠️ 2026-10-10 — 여기가 유니버스가 스스로 복구하지 못한 이유다.
        #   quote() 는 **캐시 파일을 만들지 않는다**. 그래서 need(=px_ 캐시가 없는
        #   종목)가 실행을 거듭해도 줄지 않고, need[:MAX_FETCH] 는 **매번 같은 앞
        #   600종**이었다. 실측: 4회 연속 "5,956종 중 600종"이 찍히고 결과는
        #   682종에서 꼼짝하지 않았다. 위 주석의 "매일 조금씩 채워지고 다 채워지면
        #   이 구간은 그냥 비어서 지나간다"는 **실제로 일어나지 않았다**.
        #   둘로 고친다.
        #     ① 이어받기 — 지난 결과의 가격을 기본값으로 깐다. 그래야 이번에 안
        #        받은 종목이 결과에서 사라지지 않고 **누적**된다.
        #     ② 로테이션 — 한 번도 못 받아본 종목을 먼저 주고, 나머지는 날짜로
        #        돌린다. 5,956 / 600 ≈ 10일이면 한 바퀴다.
        #   깨지는 지점: 이어받은 가격은 최대 10일쯤 낡는다. 시총이 그만큼 틀리지만
        #   이 파일의 용도는 **유니버스 선정**(하한 $150M)이라 그 오차는 감당된다.
        #   px_date 에 실제 기준일이 남으므로 낡음은 추적 가능하다.
        carry = {}
        if os.path.exists(OUT_MC):
            try:
                _pm = pd.read_csv(OUT_MC)
                for _, _r in _pm.iterrows():
                    _px = _r.get("price (USD)")
                    if _px and float(_px) > 0:
                        carry[str(_r["Symbol"])] = (float(_px), str(_r.get("px_date") or ""))
            except Exception as _e:
                print(f"[WARN] 직전 시총을 못 읽어 이어받기를 건너뛴다: {_e}", flush=True)
        prices.update(carry)

        # 2026-10-10: px_*.csv 존재 검사 → prices 테이블 조회. 가격의 단일
        #   보관소가 DB 가 됐으므로 '갖고 있나'는 DB 에 물어야 한다.
        need = [s for s in sh if s not in _LC]
        if len(need) > MAX_FETCH:
            unknown = [x for x in need if x not in carry]
            known = [x for x in need if x in carry]
            off = (pd.Timestamp.today().dayofyear * MAX_FETCH) % max(len(known), 1)
            # ⚠️ 2026-10-19 — 세 번째 조용한 고장. unknown(한 번도 못 받은 종목)을
            #   **알파벳 순서 그대로** 맨 앞에 깔았다. unknown 이 2,966종이고 그중
            #   상당수는 영영 시세가 안 나오는 죽은 티커라, 매일 **같은 앞 600종**
            #   (A~R)만 시도하고 실패했다. S~Z 로 시작하는 1,300여 종은 09-07 이후
            #   한 번도 시도되지 않았다 — TSLA·V·WMT·XOM·UBER 가 시총 파일에서
            #   사라졌고, 그래서 주도주 유니버스에도 없었다(테슬라 신호 '0회').
            #   고친다: ① 실패 기억(quote_fail.json) — 실패 횟수가 적은 종목부터
            #   ② 같은 실패 횟수 안에서는 날짜로 회전 → 어떤 글자도 굶지 않는다.
            fails = _load_fails()
            # 같은 실패 횟수 안에서는 **큰 회사부터**(공시 주식수 많은 순) — 2026-10-19 GOOGL·CMCSA 가
            #   600종 안에 못 들어 하루 더 빠졌다. 성공한 종목은 이어받기로 빠지므로 굶는 글자는 없다.
            _sz = {x: float(sh[x].shares.iloc[-1]) if x in sh and len(sh[x]) else 0.0 for x in unknown}
            unknown = sorted(unknown, key=lambda x: (min(fails.get(x, [0])[0], 3), -_sz[x]))
            # ⚠️ 2026-10-28 — 네 번째 조용한 고장. '신규 우선'이라 600칸을 매일 unknown 이 다 먹었다.
            #   그런데 unknown 상위는 시세는 잘 받히지만(10-28 실측 600/600 성공) 뒤의 _drop_untrustworthy 가
            #   **600행 전부** 버리는 외국·우선주·워런트·ETF 였다 → 결과 파일에 안 남으니 내일도 unknown →
            #   매일 같은 쓰레기만 받고, 이미 아는 4,673종은 10-19 이후 한 번도 새로 안 받았다.
            #   px_date 최대 10-19 고정 → 계약 검사가 파일을 되돌림 → '미국 시총 정지' 경보.
            #   고친다: unknown 은 하루 1/4 까지만, 나머지는 아는 종목 회전(약 10일에 한 바퀴).
            _nu = min(len(unknown), MAX_FETCH // 4)
            need = (unknown[:_nu] + known[off:] + known[:off])[:MAX_FETCH]
            print(f"가격 캐시 없는 {len(unknown) + len(known):,}종 중 {len(need)}종을 받는다 "
                  f"(신규 {_nu}종 · 아는 종목 회전 {len(need) - _nu}종 · 이어받기 {len(carry):,}종)",
                  flush=True)
        else:
            print(f"가격 캐시 없는 {len(need)}종 시세 조회 (이어받기 {len(carry):,}종)", flush=True)
        n = {"i": 0}

        def w(s):
            r = quote(s)
            n["i"] += 1
            if n["i"] % 500 == 0:
                print(f"  {n['i']}/{len(need)}", flush=True)
            return s, r

        fails = _load_fails()
        today = str(pd.Timestamp.today().date())
        with ThreadPoolExecutor(WORKERS) as ex:
            for s, r in ex.map(w, need):
                if r[0]:
                    prices[s] = r
                    fails.pop(s, None)
                else:
                    fails[s] = [fails.get(s, [0])[0] + 1, today]
        _save_fails(fails)
        got = sum(1 for s in need if s in prices)
        print(f"  시세 성공 {got}/{len(need)} (야후 직접 {_QSRC['yahoo']} · FDR {_QSRC['fdr']}) · 실패 기억 {len(fails):,}종", flush=True)
        # 2026-10-28 — 10-20 이후 시세가 하나도 안 들어와(px_date 최대 10-19) 계약 검사가 파일을 되돌렸는데,
        #   이 줄이 일반 로그에만 있어 원인을 못 봤다. 절반 넘게 실패하면 주석(::error)으로 올려 실행 요약에 보이게 한다.
        if need and got < len(need) * 0.5:
            print(f"::error title=미국 시세 수집 실패::{got}/{len(need)}종만 성공 — Yahoo 가 이 러너를 막았을 수 있다", flush=True)

    # 2026-11-27 — '하루 600종' 회전 때문에 시총 $3억+ 2,633종 중 1,888종의 시세가 3일 넘게 묵어 있었다
    #   (중앙 7일 · 최대 57일, 11-25 실측). 600 은 종목별 개별 조회 상한일 뿐이다. 알려진 티커는
    #   Yahoo 묶음 일봉(100종씩 · market_internals 와 같은 방식)으로 **매일 전부** 최신 종가로 덮는다.
    if net_price and os.environ.get("BULK_PX", "1") == "1":
        try:
            _today = pd.Timestamp.today().normalize()
            _last = last_session(_yahoo_bulk, _today)
            def _old(x):
                v = _LC.get(x) or prices.get(x)
                return not v or not v[1] or str(v[1])[:10] < _last
            stale = [x for x in sh if _old(x)]
            # 큰 회사부터 — 야후가 중간에 막아도 유니버스에 걸리는 종목은 이미 받은 뒤다(12-29)
            def _cap(x):
                v = _LC.get(x) or prices.get(x)
                return float(v[0]) * float(sh[x].shares.iloc[-1]) if v and len(sh[x]) else 0.0
            # 다시 받을 가치가 있는 것 = 최근 한 달 안에 시세가 있던 종목(죽은 티커·워런트 수천 개로 한도를 쓰지 않는다)
            def _alive(x):
                v = _LC.get(x) or prices.get(x)
                return bool(v and v[1]) and (_today - pd.Timestamp(str(v[1])[:10])).days <= 31
            stale.sort(key=lambda x: (_alive(x), _cap(x)), reverse=True)
            _got = bulk_close(stale, {x for x in stale if _alive(x)}, _yahoo_bulk)
            _LC.update(_got)
            fresh = len(_got)
            print(f"  묶음 시세 갱신 {fresh}/{len(stale)}종 (낡은 시세 → 최신 종가)", flush=True)
            if stale and fresh < len(stale) * 0.5:
                print(f"::warning title=미국 묶음 시세 부족::{fresh}/{len(stale)}종만 갱신", flush=True)
        except Exception as _e:
            print(f"[WARN] 묶음 시세 단계 실패: {_e}", flush=True)

    mc_rows, ts_rows = [], []
    for sym, d in sh.items():
        px, pxd = _LC.get(sym, (None, None))
        if px is None:
            px, pxd = prices.get(sym, (None, None))
        latest = today_shares(d, sym, spe.get(sym, ()))
        if px and px >= 1 and latest > 4e10:
            latest /= 1e3                      # 천 배로 적힌 공시(RPAY) — today_shares ③

        # ── 과거 주식수를 '오늘 기준'으로 환산 (분할 보정) ──
        # 가격 캐시는 소급 분할조정돼 있는데 SEC 주식수는 그때 그대로다.
        # 분할일 t 의 비율 r 은 t 이전 공시 주식수에 곱해야 오늘 기준이 된다.
        adj = d.shares.astype(float).copy()
        for t, r in us_capfix.split_kinds(spe.get(sym, []), pd.to_datetime(d.end), d.shares)[0]:   # 스핀오프는 주식수가 안 변한다
            adj = adj.where(~(d.filed < str(t.date())), adj * r)
        for k in range(len(d)):
            ts_rows.append(dict(sym=sym, filed=d.filed.iloc[k], end=d.end.iloc[k],
                                shares=float(d.shares.iloc[k]),
                                shares_adj=float(adj.iloc[k])))

        if px is None or latest <= 0:
            continue
        mc_rows.append(dict(Name=name.get(sym, sym), Symbol=sym,
                            marketcap=latest * px, **{"price (USD)": px},
                            country=dom.get(sym, "United States"), shares=latest,
                            px_date=pxd, as_of=str(pd.Timestamp.today().date())))

    ts = pd.DataFrame(ts_rows).sort_values(["sym", "filed"])
    ts["as_of"] = str(pd.Timestamp.today().date())   # data_freshness 감시용
    # 2026-10-19 — 시총 파일만 급감 가드가 있었고 이 파일은 없었다(6,543 → 2,376종으로 덮임).
    _prev_n = 0
    if os.path.exists(OUT_SH):
        try:
            _prev_n = pd.read_csv(OUT_SH, usecols=["sym"]).sym.nunique()
        except Exception:
            _prev_n = 0
    if _prev_n >= 100 and ts.sym.nunique() < _prev_n * 0.7:
        print(f"::error title=us_shares 급감::{_prev_n:,} → {ts.sym.nunique():,}종 — 기존 파일을 지킨다", flush=True)
    else:
        # 2026-11-16 경량화 — as_of(오늘 날짜)가 32만 행 전부에 찍혀 내용이 같아도 매일 19.6MB 파일 전체가 다시 커밋됐다
        #   (한 달 20회 → 저장소 이력 비대). 공시 행이 같으면 파일은 그대로 두고, 점검 날짜만 옆 파일에 남긴다.
        _same = False
        if os.path.exists(OUT_SH):
            try:
                _old = pd.read_csv(OUT_SH)
                _c = ["sym", "filed", "end", "shares", "shares_adj"]
                _same = (_old[_c].sort_values(["sym", "filed"]).to_csv(index=False)
                         == ts[_c].sort_values(["sym", "filed"]).to_csv(index=False))
            except Exception:
                _same = False
        if not _same:
            ts.to_csv(OUT_SH, index=False)
        else:
            print("us_shares.csv 공시 행 변화 없음 — 파일 유지(점검 날짜만 갱신)", flush=True)
        with open(OUT_SH_CHECK, "w", encoding="utf-8") as _f:
            json.dump({"checked": str(pd.Timestamp.today().date()), "rows": int(len(ts)),
                       "syms": int(ts.sym.nunique()), "changed": not _same}, _f, ensure_ascii=False)
    print(f"→ {OUT_SH}  ({len(ts_rows):,}행 · {len(sh)}종)", flush=True)

    m = pd.DataFrame(mc_rows)
    m = _drop_untrustworthy(m)
    m = m.sort_values("marketcap", ascending=False).reset_index(drop=True)
    m.insert(0, "Rank", m.index + 1)
    m = m[["Rank", "Name", "Symbol", "marketcap", "price (USD)", "country",
           "shares", "px_date", "as_of"]]
    # ⚠️ 2026-09-09 — 부실한 결과가 멀쩡한 파일을 덮는 사고가 났다.
    #   MAX_FETCH(하루 600종) 를 넣은 뒤, 가격 캐시가 없는 러너에서 이 스크립트가
    #   **470종짜리** us_marketcap.csv 를 만들어 커밋했다. 그게 로컬의 3,095종을
    #   덮었고 연쇄로 무너졌다:
    #     시총 470종 → 수집 유니버스 319종 → factor_weekly 259행 → **신호 0종**
    #   화면은 "8/31 기준"이라 표시하면서 실제로는 259종만 본 결과를 보여줬다.
    #   에러가 아니라 조용한 오염이라 로그만 봐서는 안 보인다.
    #   종목 수가 직전 파일의 70% 아래로 떨어지면 쓰지 않는다.
    if os.path.exists(OUT_MC):
        try:
            prev = len(pd.read_csv(OUT_MC))
            if prev >= 100 and len(m) < prev * 0.7:
                print(f"::error title=us_marketcap 급감::{prev:,} → {len(m):,}종 — 기존 파일을 지키고 쓰지 않는다.", flush=True)
                print(f"        가격을 못 얻은 종목이 많다는 뜻이다 — 캐시(data/leaders_cache)가 "
                      f"비어 있거나 MAX_FETCH({MAX_FETCH})에 걸렸을 수 있다.", flush=True)
                return
        except Exception as e:
            print(f"[WARN] 직전 파일을 못 읽어 급감 검사를 건너뛴다: {e}", flush=True)
    m.to_csv(OUT_MC, index=False)
    print(f"→ {OUT_MC}  ({len(m):,}종)", flush=True)
    for lo, lab in [(2e9, "$2B+"), (1e9, "$1B+"), (3e8, "$300M+"), (1.5e8, "$150M+")]:
        print(f"    {lab:<8} {(m.marketcap >= lo).sum():>5}종")


def universe_syms(all_tickers=False):
    """대상 심볼. 가격 캐시가 기준이고, 없으면 커밋된 산출물로 폴백한다.

    ⚠️ 2026-09-07 — 여기서 19일짜리 조용한 고장이 났다.
       data/leaders_cache 는 .gitignore 라 **CI 러너에는 디렉토리 자체가 없다.**
       os.listdir(CACHE) 가 FileNotFoundError 로 즉시 죽었고,
         · daily-refresh   `build --net-price`  → continue-on-error 로 삼켜짐
         · weekly-profile  `shares`             → 단계는 ✓ 인데 산출물은 그대로
       us_marketcap.csv 는 08-18 이후 20일간, us_shares.csv 도 같이 멈췄다.
       로컬에는 캐시가 있어서 재현이 안 됐다 — 그래서 오래 안 보였다.

       폴백은 저장소에 커밋돼 있는 us_shares.csv → us_marketcap.csv 순서다.
       깨지는 지점: 폴백은 지난번 대상 목록이라, 캐시가 없는 환경에서는 신규
       상장 종목이 영영 안 들어온다. 새 종목 편입은 캐시가 있는 로컬 주간
       사이클이나 --all-tickers 실행이 담당한다.
    """
    if all_tickers:
        return sorted(cikmap())
    # ⚠️ 2026-10-10 — SEC float 유니버스를 1순위로 둔다.
    #   아래 '가격 캐시를 대상 목록으로 쓰는' 경로가 순환의 원인이었다:
    #   캐시에 있는 것만 시총이 계산되고 → 그 시총으로 수집 대상이 정해지고
    #   → 캐시가 그대로인 고리. 실측으로 universe 가 2,429 → 242종까지
    #   무너진 채 스스로 복구하지 못했다.
    #   sec_float 는 SEC frames 로 분기당 1콜씩 8콜(6.3초)에 전체를 받아
    #   $150M+ 2,888종을 준다. 가격 캐시와 무관한 **독립 원천**이라 고리가 끊긴다.
    try:
        import sec_float
        _fs = sec_float.load()
        if len(_fs) >= 500:
            print(f"[유니버스] SEC public float 기준 {len(_fs):,}종", flush=True)
            return _fs
    except Exception as _e:
        print(f"[WARN] sec_float 로드 실패 — 캐시 기반으로 폴백: {str(_e)[:80]}", flush=True)
    # 2026-10-10: px_ 디렉터리 스캔 → prices 테이블. 이 경로 자체가 순환의
    #   한 축이었으므로(가진 것이 곧 대상이 된다) 위의 sec_float 가 1순위다.
    #   여기는 sec_float 가 없을 때의 폴백으로만 남는다.
    try:
        import price_store
        syms = sorted(price_store.last_date('US'))
        if syms:
            return syms
    except Exception:
        pass
    for path, col in ((OUT_SH, "Symbol"), (OUT_MC, "Symbol")):
        if os.path.exists(path):
            try:
                d = pd.read_csv(path)
                if col in d.columns:
                    syms = sorted({str(x) for x in d[col].dropna()})
                    if syms:
                        print(f"[폴백] 가격 캐시가 없어 {os.path.basename(path)} 에서 "
                              f"{len(syms):,}종을 대상으로 삼는다", flush=True)
                        return syms
            except Exception as e:
                print(f"[WARN] {os.path.basename(path)} 읽기 실패: {e}", flush=True)
    print("[ERROR] 대상 심볼을 못 구했다 — 가격 캐시도 커밋된 산출물도 없다", flush=True)
    return []


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    fl = {x for x in sys.argv[1:] if x.startswith("--")}
    cmd = a[0] if a else "all"
    syms = universe_syms("--all-tickers" in fl)
    if cmd in ("frames", "all"):
        cmd_frames()
    if cmd in ("shares", "all"):
        cmd_shares(syms, force="--force" in fl)
    if cmd in ("splits", "all"):
        cmd_splits(syms)
    if cmd in ("domicile", "all"):
        cmd_domicile(sorted(load_shares_series()) or syms)
    if cmd in ("build", "all"):
        cmd_build(net_price="--net-price" in fl)
