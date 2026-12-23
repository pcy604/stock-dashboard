# -*- coding: utf-8 -*-
"""미국 시총·주식수 정합 (2026-11-08, 차니 "미국 퀀트 에러 느낌") — factor_weekly marcap = 수정주가 × '그 주에 알던 SEC 공시 주식수'.

발견(퀀트 패널 실측):
  · 주식수 기준이 가격과 어긋난다 — 수정주가는 오늘 기준(분할 반영)인데 공시 주식수는 공시가 날 때까지 옛 기준.
    TSLA 2022-08-29 시총 $281B(실제 ~$860B, 3:1 분할 직후) · GOOGL 2022-07 $73B·PER 1.0(실제 ~$1.4T, 20:1)
  · 역분할 초소형주는 과거 시총이 분할 배수만큼 부풀어 '$3억 이상'을 통과 — SLS 2017 시총 $35.5B(실제 ~$3천만)·RCAT $4.5B
  · 단위 오류(×1,000·÷1,000) — PRK·DIOD·SKY·RILY 등. 425종에서 1,348번의 주식수 급변.
  · ADR 은 보통주 수 × ADS 가격 → 배수만큼 부풀음(ONC 2022 $218B, 1 ADS = 13주).
방법(종목마다):
  ① 주식수 sh = 시총 ÷ 종가. 최신 쪽에서 과거로 가며 한 주 사이 1.8배 넘게 뛰면 '기준이 바뀐 것'으로 보고 이어 붙인다
     (실제 주식수는 한 주에 1.8배 안 바뀐다 — 대형 주식 교환 합병만 예외, 드묾).
  ② 최신 수준은 data/us_marketcap.csv(companiesmarketcap 실제 시총 ÷ 가격 = ADS 기준 주식수)와 1.8배 넘게 어긋나면 그쪽에 맞춘다.
  ③ 시총이 빈 주는 앞뒤 주식수로 채운다(PLTR 이 2021-11 전 시총 NULL 로 패널에서 빠져 있던 것).
  ④ PER·PBR·PSR 은 시총 비례라 같은 배수로 고친다.
  ⑤ 그래도 남는 엉터리(RPAY 시총 $3,800억 = SEC 주식수 단위 ×1,000, ONC ADR ×13 — 기준 csv 자체가 같은 원천이라 ②로 못 잡음)는
     **회전율**로 가린다: 주간 거래대금 ÷ 시총의 직전 26주 중앙이 0.1% 미만(미국 종목 중앙 약 5%, 하위 1% = 0.1%)이면
     그 주 시총·PER·PBR·PSR 을 비운다('-'). 시점 기준(과거 26주만) — 미래 정보 없음. 장외 껍데기 종목도 같이 빠진다.

2026-12-22 다시 계산(rebuild) — 위 ①②는 결함이 셋이었다(근거 docs/research/2026-12-22_미국_시총오류_영향.md).
  · 진짜 증자도 '기준이 바뀐 것'으로 보고 과거를 이어 붙여, 과거 시총이 **미래 증자만큼** 부풀었다(PCG 2019 $36B, 실제 ~$10B).
  · ⑤가 8주치가 쌓여야 작동해 종목마다 첫 7주가 무방비였다(PALI 2014 $19조).
  · 종가가 배당까지 뺀 수정주가라 배당주의 과거 시총·PER 이 낮았다(T 2018 $110B, 실제 ~$230B).
지금: 시총 = 배당 조정을 되돌린 주가 × 그 주에 알던 SEC 주식수 × **기록된 분할**(data/hist/us_actions.parquet + data/us_splits.csv).
  들어온 marcap 을 쓰지 않으므로 이미 고쳐진(또는 잘못 고쳐진) 과거 패널을 이어 붙여도 결과가 같다.
  SEC 주식수가 없는 종목만 예전 방식(①~④)을 쓴다.
"""
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
JUMP = np.log(1.8)


UNITS = (1e3, 1e6, 1e9, 1e-3, 1e-6, 1e-9)
ADS = {"ONC": 13.0}                    # 보통주 수로 공시하는데 거래는 ADS 인 종목: 1 ADS = N주
ACTIONS = os.path.join(ROOT, "data", "hist", "us_actions.parquet")
MIN_TO, MASK_MIN_WEEKS = 0.001, 1      # 회전율 가림 — 첫 주부터 본다


def load_events(path=None):
    """(분할 {sym: [(날짜, 배수)]}, 배당 {sym: [(날짜, 주당 배당)]}). 배당은 Yahoo 분할 반영 기준. 파일이 없으면 None."""
    path = path or ACTIONS
    if not os.path.exists(path):
        return None
    a = pd.read_parquet(path)
    a["date"] = pd.to_datetime(a["date"]).dt.normalize()
    sp = a[a.kind == "split"]
    sp = pd.DataFrame({"sym": sp.sym.astype(str), "date": sp.date, "r": sp.a / sp.b})
    f = os.path.join(ROOT, "data", "us_splits.csv")
    if os.path.exists(f):
        o = pd.read_csv(f, keep_default_na=False)
        sp = pd.concat([sp, pd.DataFrame({"sym": o.sym.astype(str), "date": pd.to_datetime(o.date),
                                          "r": pd.to_numeric(o.ratio, errors="coerce")})])
    sp = sp[(sp.r > 0) & np.isfinite(sp.r)].sort_values(["sym", "date"])
    splits = {}
    for s, g in sp.groupby("sym"):
        ev = []
        for d, r in zip(g.date, g.r):
            if any(abs((d - d0).days) <= 10 and abs(np.log(r / r0)) < 0.05 for d0, r0 in ev):
                continue                 # 두 원천이 같은 분할을 하루이틀 다르게 적은 것
            ev.append((d, float(r)))
        splits[s] = ev
    dv = a[(a.kind == "div") & (a.a > 0)].sort_values(["sym", "date"])
    divs = {s: list(zip(g.date, g.a.astype(float))) for s, g in dv.groupby("sym")}
    return splits, divs


def _clean_ratio(r):
    """주식 분할다운 배수면 그 값, 아니면 None — 정수(또는 1/정수) · 3:2 · 5:4 · 4:3 · 1~25% 주식배당."""
    x = r if r >= 1 else 1 / r
    near = [round(x)] + ([round(x * 2) / 2, round(x * 4) / 4] if x < 3.6 else []) + ([4 / 3] if x < 1.4 else [])
    for k in near:
        if k > 1 and abs(x / k - 1) < 0.003:
            return float(k) if r >= 1 else 1 / k
    return r if 1 < r <= 1.25 and abs(r * 100 - round(r * 100)) < 1e-6 else None


def split_kinds(splits, end, shares):
    """Yahoo '분할' → (주식수가 변한 분할, 주가만 떨어진 스핀오프). 야후는 스핀오프도 분할로 적는다(T 1.324 · CTVA 6.665).
    배수가 분할답지 않으면 앞뒤 공시 주식수가 실제로 변했는지로 가른다(DD 2019 0.472 = 1:3 병합 × 스핀오프 1.416)."""
    e, v = pd.DatetimeIndex(end), np.asarray(shares, float)
    sh, px = [], []
    for d, r in splits:
        k = _clean_ratio(r)
        if k is None:
            k = r if r < 0.6 else 1.0            # 스핀오프는 1보다 크다 — 0.6 미만이면 감자·병합(TDW 2017 0.031)
            b, a = v[e < d - pd.Timedelta(days=20)], v[e > d]
            if len(a) and len(b):
                o = np.median(a[:5]) / np.median(b[-5:])
                if abs(np.log(o)) > 0.3 and abs(np.log(o / r)) < (0.5 if r < 0.6 else 0.2):
                    k = 1 / round(1 / o) if o < 1 else float(round(o))
        if k != 1:
            sh.append((d, k))
        if abs(r / k - 1) > 0.004:
            px.append((d, r / k))
    return sh, px


def undiv(dates, close, divs, spins=()):
    """배당·스핀오프까지 뺀 수정주가 → 그 주에 실제 거래된 주가(주식 분할만 반영).
    배당락 때마다 F' = F / (1 + F·배당/직전 수정종가) · 스핀오프는 그 전 주가에 배수를 되곱한다."""
    c = np.asarray(close, float).copy()
    t = pd.DatetimeIndex(dates)
    f, out, hi = 1.0, np.ones(len(c)), len(c)
    for d, x in reversed(list(divs)):
        i = int(t.searchsorted(d - pd.Timedelta(days=6), side="left"))   # 라벨 = 주 시작(월) → 배당락이 든 주부터는 락 이후 종가
        if i <= 0:
            break
        out[i:hi] = f
        hi = min(hi, i)
        p = c[i - 1]
        if np.isfinite(p) and p > 0 and x < p * 20:
            f = f / (1 + f * x / p)
    out[:hi] = f
    c = c / out
    for d, r in spins:
        c[:max(int(t.searchsorted(d - pd.Timedelta(days=6), side="left")), 0)] *= r
    return c


def clean_shares(end, shares, splits=()):
    """공시 주식수 → 오늘 기준 주식수(기준일 오름차순). 못 믿을 값은 NaN.

    분할은 **기록이 있을 때만** 반영하고, 나머지 급변은 진짜 증자·감자로 둔다. 다만 한 공시가 분할 전·후 어느 기준인지는
    날짜만으로 모른다(나중 공시가 옛 분기 수치를 새 기준으로 고쳐 적는다 — ACMR 2021, BW 2018). 그래서 가능한 해석
    (기록대로 · 이미 고쳐 적음 · 아직 옛 기준 · 단위 천/백만 배) 중 **계열 전체가 가장 매끄러운 조합**을 고른다."""
    e = pd.DatetimeIndex(end)
    v = np.asarray(shares, float)
    n = len(v)
    if not n:
        return v
    X, P = [], []
    for i in range(n):
        base, opt, cum = 1.0, {1.0: 0.0}, 1.0
        for d, r in splits:                        # 날짜 오름차순
            gap = (d - e[i]).days
            if gap > 0:
                base *= r
                if gap <= 420:
                    cum /= r
                    opt.setdefault(cum, 0.05)
                    opt.setdefault(1 / r, 0.05)
            elif gap >= -45:
                opt.setdefault(r, 0.05)
        if i < n - 1:                              # 최신 공시의 단위는 여기서 알 수 없다(회전율로 본다)
            for u in UNITS:
                opt.setdefault(u, 0.02)
        X.append(np.log(v[i] * base * np.array(list(opt))))
        P.append(np.array(list(opt.values())))
    cost, back = P[-1].copy(), [None] * n
    for i in range(n - 2, -1, -1):
        m = np.minimum(np.abs(X[i][:, None] - X[i + 1][None, :]), 0.7) + cost[None, :]   # 급변 한 번 = 0.7(폭과 무관)
        back[i] = m.argmin(1)
        cost = m.min(1) + P[i]
    j, x = int(cost.argmin()), np.empty(n)
    for i in range(n):
        x[i] = X[i][j]
        if i < n - 1:
            j = int(back[i][j])
    # 몇 분기만 튄 값(앞뒤 공시가 서로 맞는데 그 사이 1~3개만 1.8배 넘게 다름)
    bad = np.zeros(n, bool)
    for w in (1, 2, 3):
        for i in range(1, n - w):
            k = slice(i, i + w)
            if bad[i - 1:i + w + 1].any():
                continue
            dev = min(np.abs(x[k] - x[i - 1]).min(), np.abs(x[k] - x[i + w]).min())
            if dev > JUMP and abs(x[i - 1] - x[i + w]) < max(np.log(1.3), 0.3 * dev):
                bad[k] = True
    # 껍데기 값 — 상장·합병 전 100주짜리 공시(VTRS·WHD·VICI). 다음 공시와 50배 넘게 다르면 버린다
    ref = None
    for i in range(n - 1, -1, -1):
        if bad[i]:
            continue
        if ref is not None and abs(x[i] - ref) > np.log(50):
            bad[i] = True
            continue
        ref = x[i]
    return np.where(bad, np.nan, np.exp(x))


def load_sec():
    s = pd.read_csv(os.path.join(ROOT, "data", "us_shares.csv"), usecols=["sym", "filed", "end", "shares"],
                    keep_default_na=False)
    s["shares"] = pd.to_numeric(s.shares, errors="coerce")
    s["filed"], s["end"] = pd.to_datetime(s.filed), pd.to_datetime(s.end)
    s = s[s.shares > 1000].sort_values(["sym", "end", "filed"])
    return {str(k): g for k, g in s.groupby("sym")}      # 1,000주 이하 = 상장·합병 전 껍데기 공시(TTGT 2024)


def _anchor():
    try:
        m = pd.read_csv(os.path.join(ROOT, "data", "us_marketcap.csv"))
        m = m[(m.marketcap > 0) & (m["price (USD)"] > 0)]
        return dict(zip(m.Symbol.astype(str), m.marketcap / m["price (USD)"]))
    except Exception:
        return {}


def rebuild(dates, close, q, splits=(), divs=(), dvol=None, anchor=None, ads=1.0):
    """한 종목의 주별 시총(달러). q = SEC 공시 표(filed·end·shares)."""
    splits, spins = split_kinds(splits, q.end, q.shares)
    v = clean_shares(q.end, q.shares, splits) / ads
    ok = np.isfinite(v)
    filed, v = pd.DatetimeIndex(q.filed)[ok], v[ok]
    if not len(v):
        return np.full(len(close), np.nan)
    o = np.argsort(filed.values, kind="stable")
    filed, v = filed[o], v[o]
    i = np.clip(filed.searchsorted(pd.DatetimeIndex(dates), side="right") - 1, 0, None)
    cap = undiv(dates, close, divs, spins) * v[i]
    if dvol is not None:                  # 계열 전체가 천 배·백만 배(RPAY) — 회전율이 말이 되는 쪽으로
        with np.errstate(all="ignore"):
            m = np.nanmedian((dvol / cap)[-104:]) if len(cap) else np.nan
        if m > 0:
            for u in (1e3, 1e6):
                if m < MIN_TO / 5 and 0.003 < m * u < 0.6:
                    cap = cap / u
                    break
    return cap


def fix(d: pd.DataFrame, sym="sym", date="date", close="close", cap="marcap", ratios=("per", "pbr", "psr"),
        dollar_vol: str = None, min_turnover: float = MIN_TO, events=None, sec=None) -> pd.DataFrame:
    """long 표(종목·주) → marcap(+ 비율 열)을 고친 새 표. 열 _capfix = 곱한 배수(1 = 그대로).

    events=(분할, 배당)·sec={종목: 공시 표} 를 안 주면 저장소 파일을 읽는다. 기록 파일이 없으면 예전 방식으로만 고치고 알린다."""
    events = load_events() if events is None else events
    sec = (load_sec() if events is not None else {}) if sec is None else sec
    if events is None:
        print("[capfix] ⚠️ 분할·배당 기록(data/hist/us_actions.parquet) 없음 — 옛 방식(증자를 분할로 오인할 수 있음)", flush=True)
    d = d.sort_values([sym, date]).copy()
    anc = _anchor()
    sh = (d[cap] / d[close]).where((d[cap] > 0) & (d[close] > 0))
    out = np.empty(len(d))
    pos = 0
    for s, g in sh.groupby(d[sym], sort=False):
        v = g.values.astype(float)
        n = len(v)
        okx = np.where(np.isfinite(v))[0]
        if not len(okx):
            out[pos:pos + n] = np.nan
            pos += n
            continue
        c = v.copy()
        last = okx[-1]
        # ① 최신 → 과거 체인
        ref, mult = v[last], 1.0
        for i in range(last - 1, -1, -1):
            if not np.isfinite(v[i]):
                continue
            if abs(np.log(v[i] * mult / ref)) > JUMP:        # 기준이 바뀐 지점 → 이 구간 전체에 곱할 배수를 새로
                mult = ref / v[i]
            c[i] = v[i] * mult
            ref = c[i]
        # ② 최신 수준 앵커
        a = anc.get(str(s))
        if a and np.isfinite(a) and a > 0:
            k = a / c[last]
            if abs(np.log(k)) > JUMP:
                c = c * k
        # ③ 빈 주 채우기(앞뒤)
        c = pd.Series(c).ffill().bfill().values
        out[pos:pos + n] = c
        pos += n
    d["_sh"] = out
    newcap = d[close] * d["_sh"]
    dvol = d[dollar_vol] if dollar_vol else (d[close] * d["volume"] if "volume" in d.columns else None)
    if events is not None:
        nc = newcap.values.copy()
        t, px, idx = d[date].values, d[close].values.astype(float), 0
        for s, g in d.groupby(sym, sort=False):
            a, b = idx, idx + len(g)
            idx = b
            q = sec.get(str(s))
            if q is None:
                continue
            m = rebuild(t[a:b], px[a:b], q, events[0].get(str(s), ()), events[1].get(str(s), ()),
                        None if dvol is None else dvol.values[a:b].astype(float), anc.get(str(s)), ADS.get(str(s), 1.0))
            nc[a:b] = np.where(np.isfinite(m), m, nc[a:b])
        newcap = pd.Series(nc, index=d.index)
    k = (newcap / d[cap]).where(d[cap] > 0)
    for r in ratios:
        if r in d.columns:
            d[r] = d[r] * k.fillna(1.0)
    d["_capfix"] = k.fillna(1.0)
    d[cap] = newcap.where(newcap.notna(), d[cap])
    # ⑤ 회전율 가림
    if dvol is not None:
        to = (dvol / d[cap]).where(d[cap] > 0)
        med = to.groupby(d[sym], sort=False).transform(lambda x: x.rolling(26, min_periods=MASK_MIN_WEEKS).median())
        bad = med < min_turnover
        d["_capbad"] = bad.fillna(False)
        for c in (cap,) + tuple(r for r in ratios if r in d.columns):
            d.loc[bad.fillna(False), c] = np.nan
    return d.drop(columns=["_sh"])
