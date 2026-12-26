"""한국 2014년 이전 매출 — DART 공시 원문 파싱 (2026-12-16 차니: "2014 이전 매출 가져올 방법 없나").

DART API 재무 엔드포인트는 2015 사업연도부터라(2011~2014 '조회된 데이타 없음' 확인), 그 전은 원문(document.xml)에서
손익계산서 표를 읽는다. 원문 = 그때 제출된 보고서 그대로 → 상폐 회사·공시 시점이 살아 있다.

  python tools/dart_hist.py validate [N]   2015~16 보고서 N건을 원문 파싱 → DART API 값(multi_acnt)과 대조해 정확도를 잰다
  python tools/dart_hist.py index          1999~2016 정기보고서 목록(유가·코스닥, 3개월 창) → data/dart_hist/index.parquet
  python tools/dart_hist.py full           목록의 보고서 원문을 받아 매출·영업이익·순이익 파싱(증분, 일일 한도까지)
  python tools/dart_hist.py delisted       상장폐지 회사의 목록 + 원문 파싱 → **별도 파일** delisted_index·delisted_parsed.parquet

2026-12-24 — index 는 corp_cls Y·K(지금 유가·코스닥)로만 물어 **상폐 회사가 0사**였다(DART 는 상폐되면 구분을 E 로 바꾼다).
delisted 가 고유번호로 하나씩 물어 메운다. 패널(quant-panel)이 읽는 parsed.parquet 과 섞지 않는다 —
반쯤 모인 재무가 주간 패널에 들어가 백테스트가 매주 달라지는 것을 막는다. 합치는 것은 다시 잰 뒤에 정한다.

정확도(validate)가 기준에 못 미치면 full 을 돌리지 않는다 — 틀린 매출로 백테스트하느니 빈칸이 낫다.
"""
import io
import json
import os
import re
import sys
import time
import zipfile

import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "dart_hist")
DOCS = os.path.join(OUT, "docs")
API = "https://opendart.fss.or.kr/api"
KEY = os.environ.get("DART_KEY", "")

# 매출 행 이름(공백·로마숫자·번호 제거 후) — 앞에 있을수록 우선
REV_LABELS = ["매출액", "수익(매출액)", "매출", "영업수익", "수익", "매출및지분법손익", "순영업수익", "영업수익(매출액)"]
OP_LABELS = ["영업이익", "영업이익(손실)", "영업손익", "영업손실"]
NI_LABELS = ["당기순이익", "당기순이익(손실)", "당기순손익", "분기순이익", "분기순이익(손실)", "반기순이익", "반기순이익(손실)",
             "당기순손실", "분기순손실", "반기순손실", "연결당기순이익", "연결분기순이익", "연결반기순이익"]
UNIT = {"원": 1, "천원": 1_000, "백만원": 1_000_000, "십억원": 1_000_000_000, "억원": 100_000_000}


def _norm(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"&nbsp;|&#160;|\s", "", s)
    s = re.sub(r"^[\(\[]?([IVXⅠ-Ⅹ0-9]+|[가-하])[\.\)\]]", "", s)      # Ⅰ. / 1. / 가. 번호
    s = re.sub(r"^[IVXⅠ-Ⅹ]+", "", s)
    s = re.sub(r"\(주[0-9,]*\)|\(주석[0-9,\s]*\)|\(註[0-9,]*\)", "", s)        # (주1) 주석 표시
    return s.strip(".:·")


def _num(s):
    s = re.sub(r"<[^>]+>|&nbsp;|&#160;|\s", "", s).replace(",", "")
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-") or s.startswith("△") or s.startswith("▲")
    s = s.strip("()-△▲")
    if not re.fullmatch(r"\d+(\.\d+)?", s):
        return None
    v = float(s)
    return -v if neg else v


def _text(zb):
    """ZIP 안 본문(가장 큰 파일) → 문자열."""
    z = zipfile.ZipFile(io.BytesIO(zb))
    n = max(z.namelist(), key=lambda x: z.getinfo(x).file_size)
    raw = z.read(n)
    for enc in ("utf-8", "euc-kr", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _tables_after(txt, pos, k=3):
    out, p = [], pos
    for _ in range(k):
        a = re.search(r"<TABLE", txt[p:], re.I)
        if not a:
            break
        s = p + a.start()
        b = re.search(r"</TABLE>", txt[s:], re.I)
        if not b:
            break
        out.append((s, txt[s:s + b.end()]))
        p = s + b.end()
    return out


def _rows(tbl):
    rows = []
    for tr in re.findall(r"(?is)<TR[^>]*>(.*?)</TR>", tbl):
        cells = re.findall(r"(?is)<(?:TD|TE|TU|TH)[^>]*>(.*?)</(?:TD|TE|TU|TH)>", tr)
        rows.append(cells)
    return rows


def _period_end(seg):
    """제목 뒤 기간 줄에서 첫 '…까지' 날짜 → 'YYYY.MM' (당기)."""
    t = re.sub(r"<[^>]+>|\s", "", seg)
    m = re.search(r"(\d{4})[\.년-](\d{1,2})[\.월-](\d{1,2})일?까지", t)
    return f"{m.group(1)}.{int(m.group(2)):02d}" if m else None


def parse_is(zb, period_end=None):
    """손익계산서에서 (매출, 영업이익, 순이익, 단위배수, 연결여부, 진단). 실패 칸은 None.

    · '손익계산서' 제목을 찾는다 — 연결(연결손익계산서·연결포괄손익계산서)과 개별을 각각 찾아 둘 다 돌려준다.
    · 그 뒤 첫 번째로 매출 행이 있는 표에서 첫 숫자 칸(당기·당분기 3개월) — 분기·반기 보고서는 '누적'이 둘째 칸.
    · 단위는 제목과 표 사이(또는 표 첫 줄)의 '(단위 : 백만원)'."""
    txt = _text(zb)
    res = {}
    for basis, pat in (("CFS", r"연\s*결\s*(?:포\s*괄\s*)?손\s*익\s*계\s*산\s*서"),
                       ("OFS", r"(?<!결)(?<!결\s)(?:포\s*괄\s*)?손\s*익\s*계\s*산\s*서")):
        for m in re.finditer(pat, txt):
            if basis == "OFS" and re.search(r"연\s*결\s*(?:포\s*괄\s*)?$", re.sub(r"<[^>]+>", "", txt[max(0, m.start() - 40):m.start()])):
                continue
            if period_end:                                # 보고서 기간과 다른 표(반기보고서 안의 전년 연간 표 등)는 건너뛴다
                pe = _period_end(txt[m.end():m.end() + 4000])
                if pe != period_end:
                    continue
            for s, tbl in _tables_after(txt, m.end(), 3):
                rows = _rows(tbl)
                got = {}
                for cells in rows:
                    if not cells:
                        continue
                    lab = _norm(cells[0])
                    nums = [v for v in (_num(c) for c in cells[1:]) if v is not None]
                    if not nums:
                        continue
                    for key, labs in (("rev", REV_LABELS), ("op", OP_LABELS), ("ni", NI_LABELS)):
                        base = re.sub(r"\(.*$", "", lab)          # '반기순이익(보통주당…)' → '반기순이익'
                        if key not in got and (lab in labs or base in labs):
                            got[key] = nums[0]
                if "rev" not in got and "op" not in got:
                    continue
                head = re.sub(r"<[^>]+>|\s", "", txt[m.end():s + min(len(tbl), 3000)])
                u = re.search(r"단위[:：]?(십억원|백만원|천원|억원|원)", head)
                mul = UNIT[u.group(1)] if u else None
                res[basis] = {"rev": got.get("rev"), "op": got.get("op"), "ni": got.get("ni"), "mul": mul,
                              "unit": u.group(1) if u else None}
                break
            if basis in res:
                break
    return res


def doc(rcept_no, s):
    p = os.path.join(DOCS, f"{rcept_no}.zip")
    if os.path.exists(p) and os.path.getsize(p) > 200:
        return open(p, "rb").read()
    r = s.get(f"{API}/document.xml", params={"crtfc_key": KEY, "rcept_no": rcept_no}, timeout=90)
    if r.status_code != 200 or r.content[:2] != b"PK":
        try:
            st = r.json().get("status") if r.headers.get("Content-Type", "").startswith("application/json") else None
        except Exception:
            st = None
        if r.content[:5] == b"<?xml":
            m = re.search(rb"<status>(\d+)</status>", r.content)
            st = m.group(1).decode() if m else st
        return st or f"http{r.status_code}"
    open(p, "wb").write(r.content)
    return r.content


# ───────────────────────── 정확도 검증 ─────────────────────────
def validate(n=300):
    os.makedirs(DOCS, exist_ok=True)
    m = pd.read_parquet(os.path.join(ROOT, "data", "kr_bulk", "dart", "multi_acnt.parquet"))
    m = m[m.account_nm.isin(["매출액", "영업이익", "당기순이익(손실)"]) & m.bsns_year.isin(["2015", "2016"])]
    m["v"] = pd.to_numeric(m.thstrm_amount.astype(str).str.replace(",", ""), errors="coerce")
    truth = m.pivot_table(index=["rcept_no", "reprt_code", "stock_code"], columns=["fs_div", "account_nm"], values="v", aggfunc="first")
    rcs = m[["rcept_no", "reprt_code", "stock_code"]].drop_duplicates("rcept_no")
    rcs = rcs[rcs.set_index(["rcept_no", "reprt_code", "stock_code"]).index.isin(truth.index)].sample(n, random_state=7)
    by = dict(zip(m.rcept_no, m.bsns_year))
    ip = os.path.join(OUT, "index.parquet")                 # 결산월이 12월이 아닌 회사 — 보고서 이름의 (YYYY.MM) 우선
    pnm = {}
    if os.path.exists(ip):
        ix = pd.read_parquet(ip, columns=["rcept_no", "report_nm"])
        for a, b in zip(ix.rcept_no, ix.report_nm):
            g = re.search(r"\((\d{4})\.(\d{2})\)", str(b))
            if g:
                pnm[a] = f"{g.group(1)}.{g.group(2)}"
    s = requests.Session()
    rows, bad = [], []
    for r in rcs.itertuples(index=False):
        zb = doc(r.rcept_no, s)
        time.sleep(0.3)
        if not isinstance(zb, bytes):
            rows.append({"rcept_no": r.rcept_no, "fetch": zb})
            continue
        mm = {"11013": "03", "11012": "06", "11014": "09", "11011": "12"}[r.reprt_code]
        yy = by.get(r.rcept_no)
        try:
            p = parse_is(zb, pnm.get(r.rcept_no) or (f"{yy}.{mm}" if yy else None))
        except Exception as e:
            p = {"error": str(e)[:80]}
        t = truth.loc[(r.rcept_no, r.reprt_code, r.stock_code)]
        t = t.iloc[0] if isinstance(t, pd.DataFrame) else t
        row = {"rcept_no": r.rcept_no, "reprt": r.reprt_code, "fetch": "ok"}
        for basis in ("CFS", "OFS"):
            q = p.get(basis) or {}
            for key, acc in (("rev", "매출액"), ("op", "영업이익"), ("ni", "당기순이익(손실)")):
                tv = t.get((basis, acc))
                pv = q.get(key)
                mul = q.get("mul")
                row[f"{basis}_{key}_ok"] = (None if tv is None or pd.isna(tv) else
                                            (pv is not None and mul is not None and abs(pv * mul - tv) <= max(abs(tv) * 0.005, 1e6)))
                row[f"{basis}_{key}_found"] = pv is not None
        rows.append(row)
        if (row.get("CFS_rev_ok") is False or row.get("OFS_rev_ok") is False) and len(bad) < 15:
            bad.append({"rcept_no": r.rcept_no, "parsed": p, "truth": {f"{a}|{b}": t.get((a, b)) for a in ("CFS", "OFS")
                                                                        for b in ("매출액", "영업이익")}})
    d = pd.DataFrame(rows)
    out = {"n": int(len(d)), "fetched": int((d.fetch == "ok").sum()), "fetch_fail": d.fetch[d.fetch != "ok"].value_counts().to_dict()}
    for c in [c for c in d.columns if c.endswith("_ok")]:
        x = d[c].dropna()
        out[c] = {"정답 있는 건": int(len(x)), "맞음%": round(float(x.astype(bool).mean() * 100), 1) if len(x) else None}
    # 연결/개별 상관없이 '매출이 하나라도 맞았나'(실제 쓰임새 — 회사마다 같은 기준으로만 이으면 된다)
    any_ok = d[[c for c in ("CFS_rev_ok", "OFS_rev_ok") if c in d]].apply(lambda r: any(bool(v) for v in r if v is not None and v == v), axis=1)
    has_t = d[[c for c in ("CFS_rev_ok", "OFS_rev_ok") if c in d]].notna().any(axis=1)
    out["매출 어느 기준이든 맞음%"] = round(float(any_ok[has_t].mean() * 100), 1) if has_t.any() else None
    out["틀린 예"] = bad
    with open(os.path.join(ROOT, "results", "dart_hist_validate.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != "틀린 예"}, ensure_ascii=False, default=str), flush=True)


# ───────────────────────── 2016 이전 정기보고서 목록 ─────────────────────────
def index():
    os.makedirs(OUT, exist_ok=True)
    fp = os.path.join(OUT, "index.parquet")
    old = pd.read_parquet(fp) if os.path.exists(fp) else pd.DataFrame()
    done = set(old["_win"].unique()) if len(old) else set()
    s = requests.Session()
    wins = []
    for y in range(1999, 2017):
        for a, b in (("0101", "0331"), ("0401", "0630"), ("0701", "0930"), ("1001", "1231")):
            for cls in ("Y", "K"):
                wins.append((f"{y}{a}", f"{y}{b}", cls))
    parts = []
    for bgn, end, cls in wins:
        w = f"{bgn}-{cls}"
        if w in done:
            continue
        page, total = 1, 1
        while page <= total:
            j = s.get(f"{API}/list.json", timeout=60, params={"crtfc_key": KEY, "bgn_de": bgn, "end_de": end, "corp_cls": cls,
                                                             "pblntf_ty": "A", "page_no": page, "page_count": 100}).json()
            if j.get("status") == "020":
                print("::notice::DART 일일 한도", flush=True)
                total = -1
                break
            if j.get("status") != "000":
                break
            total = int(j.get("total_page") or 1)
            x = pd.DataFrame(j.get("list") or [])
            x["_win"] = w
            parts.append(x)
            page += 1
            time.sleep(0.25)
        if total == -1:
            break
        print(f"  {w} {total}쪽", flush=True)
    d = pd.concat([old] + parts, ignore_index=True) if parts else old
    if len(d):
        d.astype(str).to_parquet(fp, index=False)
    per = d[d.report_nm.str.contains("사업보고서|반기보고서|분기보고서", na=False)] if len(d) else d
    out = {"windows_done": int(d["_win"].nunique()) if len(d) else 0, "windows_all": len(wins), "rows": int(len(d)),
           "periodic": int(len(per)), "corps": int(per.corp_code.nunique()) if len(per) else 0,
           "with_stock_code": int((per.stock_code.astype(str).str.len() == 6).sum()) if len(per) else 0,
           "by_year": per.rcept_dt.astype(str).str[:4].value_counts().sort_index().to_dict() if len(per) else {}}
    with open(os.path.join(ROOT, "results", "dart_hist_index.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps(out, ensure_ascii=False, default=str), flush=True)


# ───────────────────────── 전체 파싱 ─────────────────────────
def _check_accuracy():
    v = json.load(open(os.path.join(ROOT, "results", "dart_hist_validate.json")))
    acc = v.get("매출 어느 기준이든 맞음%") or 0
    if acc < 90:
        print(f"::error::원문 파싱 정확도 {acc}% < 90% — 전체 파싱을 하지 않는다(파서부터 고친다)", flush=True)
        sys.exit(1)


def full(budget=5 * 3600):
    _check_accuracy()
    _parse(pd.read_parquet(os.path.join(OUT, "index.parquet")), os.path.join(OUT, "parsed.parquet"), "dart_hist_full.json", budget)


def _parse(idx, fp, info, budget):
    """idx 의 정기보고서 원문 → fp 에 이어 붙인다. 요약은 results/<info>."""
    idx = idx[idx.report_nm.str.contains("사업보고서|반기보고서|분기보고서", na=False) & ~idx.report_nm.str.contains("첨부|정정", na=False)]
    idx = idx[idx.rcept_dt.astype(str) < "20170101"]
    old = pd.read_parquet(fp) if os.path.exists(fp) else pd.DataFrame(columns=["rcept_no"])
    todo = idx[~idx.rcept_no.isin(set(old.rcept_no))].sort_values("rcept_dt", ascending=False)
    print(f"[원문] 대상 {len(idx):,} · 남음 {len(todo):,}", flush=True)
    s, rows, t0, drop = requests.Session(), [], time.time(), 0
    for i, r in enumerate(todo.itertuples(index=False)):
        try:
            zb = doc(r.rcept_no, s)
            drop = 0
        except requests.RequestException as e:              # 끊김 — 기록하지 않는다(다음 실행이 다시 받는다)
            drop += 1
            print(f"::warning::원문 받기 끊김 {type(e).__name__}", flush=True)     # 예외 문구에는 키가 든 주소가 있다 — 이름만
            if drop >= 10:
                break
            time.sleep(5)
            continue
        if zb == "020":
            print("::notice::DART 일일 한도", flush=True)
            break
        row = {"rcept_no": r.rcept_no, "corp_code": r.corp_code, "corp_name": r.corp_name, "stock_code": r.stock_code,
               "report_nm": r.report_nm, "rcept_dt": r.rcept_dt}
        if isinstance(zb, bytes):
            try:
                pm = re.search(r"\((\d{4})\.(\d{2})\)", str(r.report_nm))
                p = parse_is(zb, f"{pm.group(1)}.{pm.group(2)}" if pm else None)
                for basis in ("CFS", "OFS"):
                    q = p.get(basis) or {}
                    for k in ("rev", "op", "ni", "mul"):
                        row[f"{basis}_{k}"] = q.get(k)
            except Exception as e:
                row["err"] = str(e)[:80]
            try:
                os.remove(os.path.join(DOCS, f"{r.rcept_no}.zip"))   # 원본은 지운다(용량) — 파싱 결과만 남긴다
            except OSError:
                pass
        else:
            row["err"] = f"fetch {zb}"
        rows.append(row)
        if len(rows) >= 300:
            old = pd.concat([old, pd.DataFrame(rows)], ignore_index=True); rows = []
            old.astype(str).to_parquet(fp, index=False)
            print(f"  {i + 1}/{len(todo)} · {time.time() - t0:.0f}s", flush=True)
        time.sleep(0.3)
        if time.time() - t0 > budget:
            break
    if rows:
        old = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
    old.astype(str).to_parquet(fp, index=False)
    ok = old[[c for c in ("CFS_rev", "OFS_rev") if c in old]].replace("None", None).notna().any(axis=1)
    out = {"parsed": int(len(old)), "left": int(len(idx) - len(old)), "rev_found%": round(float(ok.mean() * 100), 1)}
    with open(os.path.join(ROOT, "results", info), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(out, flush=True)


# ───────────────────────── 상장폐지 회사 ─────────────────────────
def delisted_index(limit=5000):
    """corp_codes.csv(종목코드가 있는 전 회사) 가운데 index 에 없는 회사를 고유번호로 하나씩 묻는다.
    고유번호를 주면 3개월 제한이 없어 회사당 1~2번이면 된다. 다 받은 회사만 기록하고, 도중에 막힌 회사는 다음에 다시 묻는다."""
    cc = pd.read_csv(os.path.join(ROOT, "data", "kr_bulk", "dart", "corp_codes.csv"), dtype=str)
    cc = cc[cc.stock_code.str.fullmatch(r"\d{6}", na=False)]
    have = set(pd.read_parquet(os.path.join(OUT, "index.parquet"), columns=["corp_code"]).corp_code)
    fp = os.path.join(OUT, "delisted_index.parquet")
    old = pd.read_parquet(fp) if os.path.exists(fp) else pd.DataFrame(columns=["corp_code", "rcept_no"])
    todo = cc[~cc.corp_code.isin(have | set(old.corp_code))]
    print(f"[상폐 목록] 물어볼 회사 {len(todo):,}", flush=True)
    s, parts, calls, asked = requests.Session(), [], 0, 0
    for r in todo.itertuples(index=False):
        got, page, total, ok = [], 1, 1, True
        while page <= total:
            try:
                j = s.get(f"{API}/list.json", timeout=60, params={"crtfc_key": KEY, "corp_code": r.corp_code, "bgn_de": "19990101",
                                                                 "end_de": "20161231", "pblntf_ty": "A", "page_no": page, "page_count": 100}).json()
            except (requests.RequestException, ValueError):
                j = {"status": "끊김"}
            calls += 1
            time.sleep(0.25)
            if j.get("status") == "013":                      # 조회된 데이터 없음 = 정상(그 기간 공시가 없다)
                break
            if j.get("status") != "000":
                ok = False
                break
            total = int(j.get("total_page") or 1)
            got += j.get("list") or []
            page += 1
        if not ok:
            print(f"::warning::상폐 목록 멈춤 — 상태 {j.get('status')}", flush=True)
            if j.get("status") != "끊김":                      # 한도(020)·키 오류는 계속 물어도 같다
                break
            continue
        asked += 1
        x = pd.DataFrame(got) if got else pd.DataFrame([{"rcept_no": "", "corp_cls": "", "report_nm": "", "rcept_dt": ""}])
        parts.append(x.assign(corp_code=r.corp_code, corp_name=r.corp_name, stock_code=r.stock_code))   # 상폐사는 응답에 종목코드가 빈다
        if calls >= limit:
            break
    d = pd.concat([old] + parts, ignore_index=True) if parts else old
    d = d.fillna("").astype(str)
    d.to_parquet(fp, index=False)
    e = d[d.corp_cls == "E"]
    per = e[e.report_nm.str.contains("사업보고서|반기보고서|분기보고서")]
    out = {"left_corps": int(len(todo) - asked), "corps_asked": int(d.corp_code.nunique()),
           "corps_by_cls": d.groupby("corp_cls").corp_code.nunique().to_dict(), "delisted_periodic": int(len(per)),
           "delisted_corps": int(per.corp_code.nunique()), "by_year": per.rcept_dt.str[:4].value_counts().sort_index().to_dict()}
    with open(os.path.join(ROOT, "results", "dart_hist_delisted_index.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(out, flush=True)
    return d


def delisted(budget=4.5 * 3600):
    """목록 → 파싱. 지금 상장된 회사(Y·K·N — 2017년 이후 상장 등)의 상장 전 보고서는 받지 않는다."""
    _check_accuracy()
    t0 = time.time()
    d = delisted_index()
    _parse(d[d.corp_cls == "E"], os.path.join(OUT, "delisted_parsed.parquet"), "dart_hist_delisted.json", budget - (time.time() - t0))


def dump():
    """원문 몇 건을 그대로 남긴다(파서 형식 확인용) — 2016·2010·2004 보고서 각 1건."""
    idx = pd.read_parquet(os.path.join(OUT, "index.parquet"))
    s = requests.Session()
    out = []
    for y, nm in (("2016", "분기보고서"), ("2010", "사업보고서"), ("2004", "반기보고서")):
        r = idx[(idx.rcept_dt.astype(str).str[:4] == y) & idx.report_nm.str.contains(nm, na=False)].iloc[0]
        zb = doc(r.rcept_no, s)
        out.append(r.rcept_no)
    print(out)


if __name__ == "__main__":
    os.makedirs(DOCS, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "validate":
        validate(int(sys.argv[2]) if len(sys.argv) > 2 else 300)
    else:
        {"index": index, "full": full, "delisted": delisted, "dump": dump}[cmd]()
