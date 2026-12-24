# -*- coding: utf-8 -*-
"""KRX 상장 종목 목록 — fdr.StockListing('KRX') 의 고장에 견디는 단일 진입점.

왜 만들었나 (2026-10-14)
  2026-10-12 부터 CI 에서 fdr.StockListing('KRX') 가 실패했다. FDR 0.9.202 는
  ① data.krx.co.kr 에 '최신 영업일'을 묻고 ② 그 날짜의 CSV 를 GitHub 캐시
  (FinanceData/fdr_krx_data_cache)에서 받는다. ①이 막히면(해외 IP 차단·KRX 로그인
  변경·FDR 이슈 #286/#288/#292) ②의 멀쩡한 데이터까지 못 받는다.
  이 함수 하나에 9개 파일이 매달려 있었고, 실패는 continue-on-error 로 '성공' 처리됐다.
  → 결과: 🔥상승상위·주봉스크리너의 KR 종목 692→0, CANSLIM KR·가치발굴 정지.

순서
  1) KRX 공식 로그인(pykrx · KRX_ID·KRX_PW)   — 2026-12-05 추가. **당일** 등락률을 주는 유일한 원천
  2) fdr.StockListing(market)                — 무인증. 2026-12-02 부터 끊겼다
  3) GitHub 캐시 CSV 를 날짜를 거슬러 직접 받기 — ①을 건너뛴다. 공휴일 파일은 가격이 '-' 라 검증에서 걸러진다
  4) data/krx_listing_last.csv (마지막 정상본) — 1~3 이 성공할 때마다 갱신, 커밋된다
  셋 다 실패하면 예외를 던진다. **빈 목록을 조용히 돌려주지 않는다.**

반환 DataFrame 의 attrs['source'] / attrs['asof'] 로 어디서 왔는지 남긴다.
"""
import io
import os
import time
from datetime import date, timedelta

import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(BASE, "data", "krx_listing_last.csv")
CACHE_URL = ("https://raw.githubusercontent.com/FinanceData/fdr_krx_data_cache/"
             "refs/heads/master/data/listing/{kind}/{d}.csv")
_MKT = {"KRX": None, "KRX-MARCAP": None, "KOSPI": "STK", "KOSDAQ": "KSQ", "KONEX": "KNX"}
_memo = {}
# 당일 집계를 기다리는 한도 — 120초 × 4회 = 최대 8분.
KRX_TODAY_TRIES = int(os.environ.get("KRX_TODAY_TRIES", "5"))
KRX_TODAY_WAIT = int(os.environ.get("KRX_TODAY_WAIT", "120"))


def _valid(df) -> bool:
    """정상 목록인가 — 종목 2,000개 이상, 시총이 90% 이상 숫자, 코스피·코스닥 둘 다 존재."""
    if df is None or len(df) < 2000 or "Marcap" not in df or "Code" not in df:
        return False
    mc = pd.to_numeric(df["Marcap"], errors="coerce")
    if mc.notna().mean() < 0.9 or (mc >= 3e11).sum() < 300:
        return False
    if "MarketId" in df:
        ids = set(df["MarketId"].astype(str))
        if not {"STK", "KSQ"} <= ids:
            return False
    return True


def _clean(df):
    df = df.copy()
    df["Code"] = df["Code"].astype(str).str.zfill(6)
    for c in ("Marcap", "Close", "Stocks", "Amount", "Volume"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["Marcap"])
    df["Marcap"] = df["Marcap"].astype("int64")
    return df.reset_index(drop=True)


def _from_krx_login(today=None):
    """KRX 공식(data.krx.co.kr) — 2025년부터 로그인 필수. KRX_ID·KRX_PW 환경변수.

    2026-12-02 사고: FDR 의 무인증 경로가 끊겨 '오늘자' 등락률이 사라졌고,
    폴백인 GitHub 캐시는 하루 이틀 늦어 market_report.kr_today_facts 가
    'KRX 오늘자 미반영' 으로 종목 등락을 통째로 버렸다(12-02·03·04 3일 연속).
    당일 등락률을 제때 주는 원천은 지금 이것 하나다.
    반환: (df, asof, 실패이유) — 성공하면 이유는 빈 문자열."""
    if not (os.environ.get("KRX_ID") and os.environ.get("KRX_PW")):
        return None, None, "krx로그인: KRX_ID·KRX_PW 미설정"
    try:
        from pykrx import stock
    except Exception as e:
        return None, None, f"krx로그인: pykrx 없음({str(e)[:50]})"

    d0 = date.fromisoformat(today) if today else date.today()
    nm = {}
    if os.path.exists(SNAP):
        try:
            s = pd.read_csv(SNAP, dtype={"Code": str})
            nm = dict(zip(s["Code"].astype(str).str.zfill(6), s["Name"].astype(str)))
        except Exception:
            pass

    trace = []           # 날짜별로 왜 건너뛰었는지 — '오늘자가 왜 없나'는 이 줄로만 답할 수 있다
    # 주말에는 기다리지 않는다 — 일요일 실행에서 오지 않을 집계를 8분 기다리게 된다.
    is_today = (d0 == date.today() and d0.weekday() < 5)
    for back in range(5):
        ds = (d0 - timedelta(days=back)).strftime("%Y%m%d")
        # 당일분은 짧게 기다렸다 다시 묻는다 (2026-12-06).
        #   리포트는 15:50 에 도는데 KRX 일별 집계는 그보다 늦게 끝날 때가 있다.
        #   기다리지 않으면 조용히 어제 것으로 내려가 12-02~04 사고와 똑같아진다.
        #   15:50 + 최대 8분 = 15:58 — 차니가 못박은 16:25 한참 안쪽이다.
        tries = (KRX_TODAY_TRIES if (back == 0 and is_today) else 1)
        ohlcv = cap = amt = None
        for t in range(tries):
            if t:
                print(f"  [krx_listing] {ds} 아직 집계 전 — {KRX_TODAY_WAIT}초 뒤 다시 묻는다"
                      f" ({t}/{tries - 1})", flush=True)
                time.sleep(KRX_TODAY_WAIT)
            try:
                ohlcv = stock.get_market_ohlcv(ds, market="ALL")
                cap = stock.get_market_cap(ds, market="ALL")
            except Exception as e:
                trace.append(f"{ds}:오류({str(e)[:40]})")
                ohlcv = cap = None
                break
            if ohlcv is None or cap is None or not len(ohlcv) or not len(cap):
                continue
            amt = pd.to_numeric(cap.get("거래대금"), errors="coerce")
            if amt is not None and (amt > 0).mean() >= 0.5:
                break
        if ohlcv is None or cap is None or not len(ohlcv) or not len(cap):
            if not (trace and trace[-1].startswith(f"{ds}:오류")):
                trace.append(f"{ds}:빈값(ohlcv={0 if ohlcv is None else len(ohlcv)}·cap={0 if cap is None else len(cap)})")
            if trace and trace[-1].startswith(f"{ds}:오류"):
                break
            continue
        if amt is None or (amt > 0).mean() < 0.5:    # 휴장일·장중 미공시 — 거래가 선 날만 쓴다
            trace.append(f"{ds}:거래대금0({0 if amt is None else round(float((amt > 0).mean()), 2)})")
            continue
        df = pd.DataFrame({
            "Code":        [str(t).zfill(6) for t in cap.index],
            "Close":       pd.to_numeric(cap.get("종가"), errors="coerce").values,
            "Marcap":      pd.to_numeric(cap.get("시가총액"), errors="coerce").values,
            "Stocks":      pd.to_numeric(cap.get("상장주식수"), errors="coerce").values,
            "Amount":      amt.values,
            "Volume":      pd.to_numeric(cap.get("거래량"), errors="coerce").values,
        })
        rate = pd.to_numeric(ohlcv.get("등락률"), errors="coerce")
        rate.index = [str(t).zfill(6) for t in ohlcv.index]
        df["ChagesRatio"] = df["Code"].map(rate)
        mid = {}
        for mk, tag in (("KOSPI", "STK"), ("KOSDAQ", "KSQ"), ("KONEX", "KNX")):
            try:
                for t in stock.get_market_ticker_list(ds, market=mk):
                    mid[str(t).zfill(6)] = tag
            except Exception:
                pass
        if not mid:
            return None, None, "krx로그인: 시장 구분(KOSPI/KOSDAQ) 목록 실패"
        df["MarketId"] = df["Code"].map(mid)
        df = df[df["MarketId"].notna()]
        df["Market"] = df["MarketId"].map({"STK": "KOSPI", "KSQ": "KOSDAQ", "KNX": "KONEX"})
        df["Name"] = [nm.get(c) or c for c in df["Code"]]
        if not _valid(df):
            trace.append(f"{ds}:검증실패({len(df)}행)")
            continue
        if trace:
            print(f"  [krx_listing] KRX 로그인 — {ds} 채택 · 건너뜀: {' · '.join(trace)}", flush=True)
        return df, (d0 - timedelta(days=back)).isoformat(), ""
    return None, None, "krx로그인: 쓸 날짜 없음 · " + (' · '.join(trace) or "5일 모두 빈값")


def _from_cache(days_back=14):
    import requests
    for k in range(days_back):
        d = (date.today() - timedelta(days=k)).isoformat()
        try:
            r = requests.get(CACHE_URL.format(kind="krx", d=d), timeout=20)
            if r.status_code != 200:
                continue
            df = pd.read_csv(io.StringIO(r.text), index_col=0,
                             dtype={"Code": str, "MarketId": str, "Dept": str, "ChangeCode": str})
            # 2026-10-26 — 주말·휴장일 파일은 종목 목록은 멀쩡한데 거래량이 전부 0 이다.
            #   그 파일을 쓰면 tradable 필터(거래량>0)가 한국 종목을 **전부** 지워
            #   토요일 weekly-accel 의 흑자전환 KR 이 0종이 됐다(10-24·10-26). 거래일 파일까지 거슬러 간다.
            if _valid(df) and _traded(df):
                return df, d
        except Exception:
            continue
    return None, None


def _traded(df) -> bool:
    """거래일 파일인가 — 거래량이 0보다 큰 종목이 절반 이상."""
    if "Volume" not in df:
        return True
    v = pd.to_numeric(df["Volume"], errors="coerce").fillna(0)
    return (v > 0).mean() >= 0.5


def _filter(df, market):
    mkt = _MKT.get(market)
    if mkt and "MarketId" in df:
        df = df[df["MarketId"].astype(str) == mkt].reset_index(drop=True)
    return df


def _tradable(df):
    """스크리너 유니버스용 — 코넥스와 그날 거래가 없던 종목(거래정지 등)을 뺀다.

    2026-10-14 — CANSLIM KR 후보에 '본시스템즈'(코넥스, 고가 0원·거래 0)가 끼어 있었다.
    가격이 없는 종목은 52주 고가·RS 계산이 무의미하고, 코넥스는 개인 매매 제약이 있다."""
    if "MarketId" in df:
        df = df[df["MarketId"].astype(str) != "KNX"]
    # 거래량이 대부분 0 인 목록(휴장일 스냅샷)이면 거래량으로 거르지 않는다 — 전부 지워진다(2026-10-26)
    if "Volume" in df and _traded(df):
        v = pd.to_numeric(df["Volume"], errors="coerce")
        df = df[v.fillna(0) > 0]
    return df.reset_index(drop=True)


def stock_listing(market: str = "KRX", verbose: bool = True, tradable: bool = False) -> pd.DataFrame:
    """fdr.StockListing('KRX'|'KOSPI'|'KOSDAQ'|'KONEX') 대체. 실패하면 예외.
    tradable=True 면 코넥스·당일 거래 없는 종목을 뺀다(스크리너 유니버스용)."""
    if tradable:
        return _tradable(stock_listing(market, verbose=verbose))
    if market not in _MKT:
        raise ValueError(f"market={market} 는 지원하지 않는다 (KRX/KOSPI/KOSDAQ/KONEX)")
    if "ALL" in _memo:
        return _filter(_memo["ALL"], market)

    df, src, asof, errs = None, None, None, []
    kdf, kasof, kerr = _from_krx_login()          # 1) KRX 공식 로그인 — 당일 등락률은 여기서만 제때 나온다
    if kdf is not None:
        df, src, asof = kdf, "krx_login", kasof
    elif kerr:
        errs.append(kerr)

    if df is None:
        try:
            import FinanceDataReader as fdr
            live = fdr.StockListing("KRX")
            if _valid(live):
                df, src, asof = live, "fdr", date.today().isoformat()
            else:
                errs.append(f"fdr: 검증 실패({len(live)}행)")
        except Exception as e:
            errs.append(f"fdr: {str(e)[:120]}")

    if df is None:
        df, asof = _from_cache()
        if df is not None:
            src = "fdr_krx_data_cache"
        else:
            errs.append("github cache: 14일 내 유효 파일 없음")

    if df is None and os.path.exists(SNAP):
        snap = pd.read_csv(SNAP, dtype={"Code": str, "MarketId": str})
        if _valid(snap):
            df, src = snap, "snapshot"
            asof = str(snap.attrs.get("asof") or "") or _snap_date()

    if df is None:
        raise RuntimeError("KRX 종목 목록을 어디서도 받지 못했다 — " + " | ".join(errs))

    df = _clean(df)
    if src != "snapshot":
        try:
            keep = [c for c in ("Code", "Name", "Market", "MarketId", "Close", "Marcap",
                                "Stocks", "Amount", "Volume") if c in df]
            df[keep].to_csv(SNAP, index=False, encoding="utf-8")
            with open(SNAP + ".asof", "w") as f:
                f.write(asof or "")
        except Exception:
            pass
    df.attrs = {"source": src, "asof": asof, "errors": errs}
    if src != "krx_login":
        # 당일 원천(krx_login)이 아니면 이유를 반드시 남긴다 — verbose=False 로 삼켜져
        # 2026-12-02~04 사흘간 '왜 실패했는지'가 로그에 한 줄도 없었다.
        print(f"  [krx_listing] 당일 원천 실패 → {src} ({asof}) 사용 · {' | '.join(errs)}", flush=True)
    _memo["ALL"] = df
    return _filter(df, market)


def _desc_ok(d) -> bool:
    """행 수만 보면 안 된다 — 2026-12-23 밤 원천이 2천여 행을 주면서 업종(Industry)만 비워 보내 KR 업종이 0종이 됐다."""
    return d is not None and len(d) > 2000 and 'Industry' in d and int(d['Industry'].notna().sum()) >= 2000


def desc_listing() -> pd.DataFrame:
    """fdr.StockListing('KRX-DESC') 대체 — 업종(Sector)·산업. 캐시 CSV 를 직접 받는다.
    2026-10-14: KRX-DESC 도 같은 이유로 실패해 data/sectors.json 의 KR 섹터가 0종이었다."""
    try:
        import FinanceDataReader as fdr
        d = fdr.StockListing("KRX-DESC")
        if _desc_ok(d):
            d.attrs = {"source": "fdr"}
            return d
    except Exception:
        pass
    import requests
    for k in range(14):
        dd = (date.today() - timedelta(days=k)).isoformat()
        try:
            r = requests.get(CACHE_URL.format(kind="desc", d=dd), timeout=20)
            if r.status_code != 200:
                continue
            d = pd.read_csv(io.StringIO(r.text), index_col=0, dtype={"Code": str})
            if _desc_ok(d):                     # 업종이 빈 날은 건너뛰고 그 전날 파일로
                d["Code"] = d["Code"].astype(str).str.zfill(6)
                d.attrs = {"source": "fdr_krx_data_cache", "asof": dd}
                return d.reset_index(drop=True)
        except Exception:
            continue
    raise RuntimeError("KRX-DESC 를 받지 못했다")


def _snap_date():
    try:
        return open(SNAP + ".asof").read().strip()
    except Exception:
        return ""


def kr_pairs(min_marcap: int = 300_000_000_000):
    """(code, name, marcap) 시총 큰 순 — 여러 스크립트에 흩어져 있던 같은 코드의 공용판."""
    krx = stock_listing("KRX")
    f = krx[krx["Marcap"] >= min_marcap].sort_values("Marcap", ascending=False)
    return list(zip(f["Code"], f["Name"].astype(str), f["Marcap"].astype(int)))


if __name__ == "__main__":
    d = stock_listing("KRX")
    print(d.attrs, len(d), "3000억+", (d.Marcap >= 3e11).sum())
