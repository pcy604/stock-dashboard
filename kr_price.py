# -*- coding: utf-8 -*-
"""한국 종목 일봉 — **정규장(15:30) 가격**으로 통일하는 단일 진입점 (2026-12-22).

왜: FinanceDataReader 의 한국 일봉은 네이버(fchart)다. 거래소 애프터마켓이 열린 2026-09-14 부터 네이버의 종가·고가·저가에
  20시까지의 시간외 가격이 들어온다(표본 60종 종가 일치율 9-11 98% → 9-14 7%, 차이 중앙 0.5%). 백테스트·주문 봇·시총은
  거래소 정규장 종가라 화면·RS·52주 신고가만 다른 값을 쓰고 있었다.
무엇: 긴 과거와 수정주가는 네이버를 그대로 쓰고, 2026-09-14 이후 시·고·저·종가만 정규장 값으로 덮는다.
  · bulk=True  (전 종목 배치) 우리 KRX 원본 Release `kr-bulk/px-YYYY.parquet` 한 파일 + 아직 없는 날은 거래소 일별 목록
  · bulk=False (화면의 한 종목·ETF) 야후 차트(정규장 가격)
  · 오늘 장중처럼 정규장 값이 아직 없는 날은 네이버 값을 두고 attrs['kr_unfixed'] 에 날짜 수를 남긴다(있는 척하지 않는다).
    단 배치(bulk=True)는 정규장 원본 마지막 날 뒤의 봉을 뺀다(2026-12-28).
수정주가: 정규장 원가격은 분할·병합 미반영이다. **시가는 시간외의 영향을 받지 않으므로** 네이버 시가 ÷ 정규장 시가가 곧 수정 계수다.
"""
import io
import os
import threading
import time
from datetime import date

import pandas as pd

SINCE = pd.Timestamp('2026-09-14')              # 거래소 애프터마켓 개장일
OHLC = ['Open', 'High', 'Low', 'Close']
BASE = os.path.dirname(os.path.abspath(__file__))
PX_URL = 'https://github.com/pcy604/stock-dashboard/releases/download/kr-bulk/px-{y}.parquet'
_TTL = 6 * 3600
_lock = threading.Lock()
_mem = {}                                       # {'at': 시각, 'tab': {코드: DataFrame}}
STATS = {'fixed': 0, 'unfixed': 0}              # 배치 결과 — 정규장 값으로 끝난 종목 수 / 마지막 봉을 못 고친 종목 수


def is_kr(sym) -> bool:
    """한국 종목코드(우선주는 끝자리가 영문)."""
    s = str(sym)
    return len(s) == 6 and s[:5].isdigit()


# ── 정규장 원천 ─────────────────────────────────────────────────────────
def _listing_day(d) -> pd.DataFrame | None:
    """거래소 일별 목록(FinanceData 캐시) 하루치. 휴장일·없는 날은 None."""
    import requests
    import krx_listing as K
    try:
        r = requests.get(K.CACHE_URL.format(kind='krx', d=str(d.date())), timeout=20)
        if r.status_code != 200:
            return None
        x = pd.read_csv(io.StringIO(r.text), index_col=0, dtype={'Code': str})
        if not K._traded(x):
            return None
        x['Date'] = d
        x[OHLC] = x[OHLC].apply(pd.to_numeric, errors='coerce')
        return x[['Code', 'Date'] + OHLC]
    except Exception:
        return None


def _cache_ok(x: pd.DataFrame, d) -> bool:
    """외부 캐시(FinanceData) 하루치가 정규장 값인지 — 같은 날의 KRX 로그인 목록(krx_listing_last.csv)과 종가를 대조.
    2026-12-24 캐시가 시간외 종가(삼성 183,400 · KRX 183,700, 일치 9.6%)로 올라와 화면 현재가가 틀렸다.
    대조할 같은 날 목록이 없으면 그대로 쓴다(전처럼). 맞지 않으면 그날은 버린다 → 'kr_unfixed' 로 정직하게 남는다."""
    try:
        snap = os.path.join(BASE, 'data', 'krx_listing_last.csv')
        if open(snap + '.asof').read().strip() != str(pd.Timestamp(d).date()):
            return True
        k = pd.read_csv(snap, dtype={'Code': str}, usecols=['Code', 'Close']).set_index('Code').Close
        c = x.set_index('Code').Close
        i = c.index.intersection(k.index)
        if len(i) < 500:
            return True
        r = float(((c[i] / k[i] - 1).abs() < 1e-3).mean())
    except Exception:
        return True
    if r < 0.95:
        print(f'::warning title=국내 정규장 종가::{pd.Timestamp(d).date()} 외부 캐시 종가가 KRX 목록과 {r:.0%} 만 일치 — 그날은 쓰지 않는다', flush=True)
        return False
    return True


def _load_bulk() -> dict:
    import requests
    parts = []
    for y in range(SINCE.year, date.today().year + 1):
        try:
            r = requests.get(PX_URL.format(y=y), timeout=120)
            r.raise_for_status()
            parts.append(pd.read_parquet(io.BytesIO(r.content), columns=['Code', 'Date'] + OHLC, filters=[('Date', '>=', SINCE)]))
        except Exception as e:                  # 새해 첫 며칠은 새 연도 파일이 아직 없다
            print(f'  [kr_price] px-{y} 못 받음: {type(e).__name__} {str(e)[:80]}', flush=True)
    last = max((p.Date.max() for p in parts if len(p)), default=SINCE - pd.Timedelta(days=1))
    now = pd.Timestamp.now(tz='Asia/Seoul').tz_localize(None)
    end = now.normalize() if (now.hour, now.minute) >= (15, 45) else now.normalize() - pd.Timedelta(days=1)
    for d in pd.bdate_range(last + pd.Timedelta(days=1), end)[-15:]:
        x = _listing_day(d)
        if x is not None and _cache_ok(x, d):
            parts.append(x)
    if not parts:
        return {}
    t = pd.concat(parts, ignore_index=True)
    t['Code'] = t.Code.astype(str).str.zfill(6)
    t['Date'] = pd.to_datetime(t.Date)
    t = t.drop_duplicates(['Code', 'Date'], keep='first')
    print(f'  [kr_price] 정규장 원본 {t.Date.min().date()}~{t.Date.max().date()} · {t.Code.nunique():,}종', flush=True)
    return {c: g.set_index('Date')[OHLC].astype(float).sort_index() for c, g in t.groupby('Code')}


def _bulk(sym):
    with _lock:
        if not _mem or time.time() - _mem['at'] > _TTL:
            tab = _load_bulk()
            if not tab:
                print('::warning title=국내 정규장 종가::KRX 원본을 못 받아 네이버(시간외 포함) 값을 그대로 쓴다', flush=True)
            _mem.update(at=time.time(), tab=tab)
    return _mem['tab'].get(sym)


def _board(sym):
    try:
        k = pd.read_csv(os.path.join(BASE, 'data', 'krx_listing_last.csv'), dtype={'Code': str}, usecols=['Code', 'MarketId'])
        return dict(zip(k.Code, k.MarketId)).get(sym)
    except Exception:
        return None


def _yahoo(sym):
    import requests
    b = _board(sym)
    for t in {'KSQ': ('.KQ',), 'STK': ('.KS',)}.get(b, ('.KS', '.KQ')):
        try:
            r = requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}{t}', timeout=6, headers={'User-Agent': 'Mozilla/5.0'},
                             params=dict(period1=int(SINCE.timestamp()) - 86400, period2=int(time.time()) + 86400, interval='1d'))
            j = r.json()['chart']['result'][0]
            q = j['indicators']['quote'][0]
            ix = pd.to_datetime(j['timestamp'], unit='s', utc=True).tz_convert('Asia/Seoul').tz_localize(None).normalize()
            d = pd.DataFrame({'Open': q['open'], 'High': q['high'], 'Low': q['low'], 'Close': q['close']}, index=ix).dropna()
            if len(d):
                return d[~d.index.duplicated(keep='last')].sort_index()
        except Exception:
            continue
    return None


# ── 교정 ───────────────────────────────────────────────────────────────
def regular(df: pd.DataFrame, reg: pd.DataFrame | None) -> pd.DataFrame:
    """네이버 일봉 df 의 2026-09-14 이후 시·고·저·종가를 정규장 값 reg 로 덮는다(수정 계수 = 시가 비율). 순수 함수."""
    df = df.copy()
    due = df.index[df.index >= SINCE]
    if not len(due):
        df.attrs['kr_unfixed'] = 0
        return df
    if reg is None or not len(reg):
        df.attrs['kr_unfixed'] = len(due)
        return df
    ok = reg[(reg[OHLC] > 0).all(axis=1)]       # 거래정지일은 시·고·저가가 0 — 체결이 없으니 시간외 값도 없다
    halted = due.intersection(reg.index).difference(ok.index)
    ix = due.intersection(ok.index)
    f = (df.loc[ix, 'Open'] / ok.loc[ix, 'Open']).where(df.loc[ix, 'Open'] > 0)
    raw = f
    f = f.rolling(5, center=True, min_periods=1).median().fillna(1.0)      # 분할은 계단이라 중앙값이 경계를 지킨다
    # 끝의 이틀은 창이 잘려 권리락 전날 계수가 이긴다(12-29 고려제강 14,670 → 13,202). 그날 시가가 원가격이면 계수는 1
    f = f.mask(((raw - 1).abs() <= 0.02) & f.index.isin(f.index[-2:]), 1.0)
    f = f.where((f - 1).abs() > 0.02, 1.0)
    for c in OHLC:
        if c in df.columns:
            df[c] = df[c].astype(float)
            df.loc[ix, c] = (ok.loc[ix, c] * f).values
    if 'Change' in df.columns:
        df['Change'] = df['Close'].pct_change().where(df.index >= SINCE, df['Change'])
    df.attrs['kr_unfixed'] = len(due.difference(ix).difference(halted))
    return df


def daily(sym, start=None, end=None, bulk=False) -> pd.DataFrame:
    """fdr.DataReader(sym, start, end) 대체 — 한국 종목이면 정규장 가격으로 고쳐 준다. 그 밖(미국·지수)은 그대로."""
    import FinanceDataReader as fdr
    df = fdr.DataReader(sym, start, end)
    if not is_kr(sym) or df is None or not len(df):
        return df
    df.index = pd.to_datetime(df.index).tz_localize(None)
    if df.index[-1] < SINCE:
        return df
    reg = _bulk(str(sym)) if bulk else _yahoo(str(sym))
    out = regular(df, reg)
    if bulk and out.attrs['kr_unfixed'] and reg is not None and len(reg):
        # 2026-12-28 — 배치는 정규장 원본의 마지막 날 **뒤** 봉(장중·마감 직후라 아직 정규장 값이 없는 날)을 뺀다.
        #   그 봉은 네이버 장중·시간외 값이라 주간 RS(returns.json)가 한 주 내내 그 값으로 남았다(12-28 정규장 0%).
        #   하루 늦은 정규장 종가가 섞인 값보다 낫다. 중간 결손은 그대로 두고 'kr_unfixed' 로 센다.
        tail = out.index > reg.index.max()
        if tail.any():
            out = regular(df.loc[~tail], reg)
    if bulk:
        with _lock:
            STATS['unfixed' if out.attrs['kr_unfixed'] else 'fixed'] += 1
    return out


def report() -> float | None:
    """배치 끝에 한 번 — 모든 봉이 정규장 값인 한국 종목 비율(%). 95% 미만이면 경고."""
    n = STATS['fixed'] + STATS['unfixed']
    if not n:
        return None
    p = round(STATS['fixed'] / n * 100, 1)
    print(f"{'::warning title=국내 정규장 종가::' if p < 95 else '  [kr_price] '}정규장 값으로 맞춘 한국 종목 {p}% ({STATS['fixed']:,}/{n:,})", flush=True)
    return p
