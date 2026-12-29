"""종목별 일봉 표 — 종합 탭의 '지수별·날짜별' 보기 (2026-12-22 차니).

조합(지수 × 날짜 × 일·주·월)마다 미리 만들어 두지 않고, 약 2년 반 치 일봉 한 장에서 고른 조건대로 계산한다.
· 만드는 쪽 `build()` = 시황 리포트(market_internals)가 쓰는 입력을 **그대로 가로채** 저장한다 — 종목 집합·업종·테마 정의가 두 벌이 되지 않게.
· 쓰는 쪽 `view()` = 리포트와 같은 함수(_common·_view·_trend·_hilo_hist)로 계산한다. 최신 날짜·전체로 고르면 리포트 값과 같아야 한다(테스트).
· 파일은 저장소에 커밋하지 않는다(매일 수십 MB) — Release `price-panel`.
· 과거 날짜의 테마·업종 묶음은 그날 분류(data/class_hist.json · 2026-10-27~, 그 전은 첫 기록), 시총은 현재 시총 × 주가 비율(그 사이 증자·감자는 반영 못 함).
⚠️ **종목 목록과 지수 구성은 현재 기준**이다(그 사이 상장폐지된 종목은 없다)."""
from __future__ import annotations

import io
import json
import os

import numpy as np
import pandas as pd

import market_internals as MI

VERSION = '2026-12-23a'
URL = 'https://github.com/pcy604/stock-dashboard/releases/download/price-panel/panel_{m}.npz'
VIEW_URL = 'https://github.com/pcy604/stock-dashboard/releases/download/price-panel/view_{m}.json'
SP500 = 'https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv'
DAYS = 900                       # 달력 일수 — 앞 252거래일은 52주 고저 계산에만 쓰고, 그 뒤를 고를 수 있다
WARM = 252
F = ('Close', 'High', 'Low', 'Volume')
KNOWN = {'KR': [('005930', '코스피'), ('000660', '코스피'), ('247540', '코스닥')],
         'US': [('AAPL', 'S&P500'), ('AAPL', '나스닥'), ('TSLA', '나스닥'), ('JPM', 'S&P500'), ('WMT', 'S&P500')]}
GROUPS = {'KR': ['전체', '코스피', '코스닥'], 'US': ['전체', 'S&P500', '나스닥']}


# ── 만드는 쪽(CI) ──────────────────────────────────────────────────────
def capture(market: str) -> dict:
    """리포트 계산 함수의 입력을 가로챈다. 받지 못했으면 {}."""
    got = {}

    def grab(c, h, v, meta, big, amt_fmt, mc_div, sec_of, n_hist, hm_of=None, themes_of=None, lo=None, min_theme=5, lim=None):
        got.update(c=c, h=h, v=v, lo=lo, meta=meta, sec=sec_of, hm=hm_of, th=themes_of)
        return {}

    dl, pack = MI._dl, MI._pack
    try:
        MI._dl = lambda syms, days=DAYS, batch=100: dl(syms, days=DAYS, batch=batch)
        MI._pack = grab
        MI.kr_internals() if market == 'KR' else MI.us_internals()
    finally:
        MI._dl, MI._pack = dl, pack
    return got


def sp500(get=None) -> set:
    """S&P500 구성 종목(공개 목록). 숫자가 이상하면 빈 집합 — 부르는 쪽이 지난번 것을 쓴다."""
    import csv
    import requests
    try:
        t = get() if get else requests.get(SP500, timeout=20).text
        s = {r['Symbol'].strip().upper().replace('.', '-') for r in csv.DictReader(io.StringIO(t))}
        return s if 480 <= len(s) <= 520 else set()
    except Exception as e:
        print('  S&P500 구성 실패:', str(e)[:80])
        return set()


def nasdaq(get=None) -> set:
    """나스닥 상장 티커(SEC company_tickers_exchange)."""
    import requests
    try:
        if get:
            j = get()
        else:
            import marketcap_refresh as MR
            r = requests.get('https://www.sec.gov/files/company_tickers_exchange.json', headers=MR._sua(), timeout=20)
            r.raise_for_status()
            j = r.json()
        i, k = j['fields'].index('ticker'), j['fields'].index('exchange')
        s = {str(r[i]).upper().replace('.', '-') for r in j['data'] if r[k] == 'Nasdaq'}
        return s if len(s) > 1500 else set()
    except Exception as e:
        print('  나스닥 상장 목록 실패:', str(e)[:80])
        return set()


def settled(c, now=None):
    """한국은 16:10 KST 전이면 오늘 줄을 뺀다 — 야후는 약 20분 늦어 15:46 에 받은 '오늘 종가'는 마감 동시호가 전 값이다
    (2026-12-22: 상승 524종으로 나갔는데 확정 종가로는 566종). 미국은 _drop_live_bar 가 이미 뺀다."""
    now = now or pd.Timestamp.now(tz='Asia/Seoul').tz_localize(None)
    return c.iloc[:-1] if len(c) and c.index[-1].date() == now.date() and (now.hour, now.minute) < (16, 10) else c


def sparse_tail(c, frac=0.5):
    """마지막 줄들 중 종가가 있는 종목이 전 종목의 frac 미만이면 뺀다(2026-12-29).
    미국 야후가 12-28 봉을 일부 종목에만 줘서 '오늘·전날 종가가 다 있는 종목'이 50종 아래로 떨어지고
    최신 보기가 통째로 비어 일봉 표가 세 번 연속 실패했다. 반쪽짜리 날을 '오늘'로 쓰지 않는다."""
    n = c.shape[1]
    while len(c) and n and c.iloc[-1].notna().sum() < frac * n:
        print(f"::warning::{c.index[-1].date()} 종가가 {int(c.iloc[-1].notna().sum())}/{n}종뿐 — 그날은 빼고 만든다", flush=True)
        c = c.iloc[:-1]
    return c


def classes(market: str, hist: dict, syms) -> dict:
    """{종목: [[날짜, 업종, 히트맵 묶음, 테마], ...]} — 분류가 한 번이라도 바뀐 종목과 테마. None = 지금 값을 그대로 쓴다."""
    out = {}
    if market == 'KR':
        from market_report import _hm_group
        for s in syms:
            v = hist['kr'].get(s) or []
            g = [_hm_group(r[1]) if r[1] else None for r in v]
            if v:
                out[s] = [[r[0], None, x if len(set(g)) > 1 else None, r[2]] for r, x in zip(v, g)]
    else:
        for s in syms:
            v = hist['us'].get(s) or []
            if len(v) > 1:
                out[s] = [[d, MI.IND_KO.get(a, a), MI.SEC_KO.get(b, b), None] for d, a, b in v]
    return out


def build(market: str, prev: dict | None = None) -> dict:
    """→ {dates, syms, F..., meta}. 못 받았으면 예외(빈 파일로 덮지 않는다)."""
    g = capture(market)
    if not g or len(g['c']) < WARM + 60:
        raise RuntimeError(f"{market} 일봉 {0 if not g else len(g['c'])}일 — 저장하지 않음")
    c = g['c'] = settled(g['c']) if market == 'KR' else g['c']
    c = g['c'] = sparse_tail(c)
    syms = [s for s in c.columns if s in g['meta']]
    if len(syms) < (800 if market == 'KR' else 1800):
        raise RuntimeError(f'{market} {len(syms)}종 — 저장하지 않음')
    if market == 'KR':
        df = pd.read_csv(os.path.join(MI.BASE, 'data', 'krx_listing_last.csv'), dtype={'Code': str})
        mk = dict(zip(df['Code'].str.zfill(6), df['MarketId']))
        sets = {'코스피': {s for s in syms if mk.get(s) == 'STK'}, '코스닥': {s for s in syms if mk.get(s) == 'KSQ'}}
    else:
        old = {s: set(r['grp']) for s, r in ((prev or {}).get('meta') or {}).items()}
        sets = {'S&P500': sp500(), '나스닥': nasdaq()}
        for k, v in sets.items():
            if not v:                                      # 이번에 못 받았으면 지난번 구성
                sets[k] = {s for s, a in old.items() if k in a}
            if not sets[k]:
                raise RuntimeError(f'{k} 구성 종목이 없음')
    meta = {s: dict(name=g['meta'][s][0], mc=float(g['meta'][s][1]), ind=g['sec'](s), hm=g['hm'](s) if g['hm'] else None,
                    th=list((g['th'](s) if g['th'] else None) or []), grp=[k for k, v in sets.items() if s in v]) for s in syms}
    hist = MI._j('data/class_hist.json')
    if not hist:
        raise RuntimeError('분류 기록(data/class_hist.json)이 없음')
    for s, v in classes(market, hist, syms).items():
        meta[s]['cls'] = v
    miss = [f'{s}({k})' for s, k in KNOWN[market] if k not in (meta.get(s) or {}).get('grp', []) or c[s].iloc[-5:].isna().all()]
    if miss:                                               # 정답 점검 — 알려진 종목이 빠졌으면 자료나 구성이 틀린 것이다
        raise RuntimeError('있어야 할 종목이 없음: ' + ', '.join(miss))
    fr = dict(Close=g['c'], High=g['h'], Low=g['lo'], Volume=g['v'])
    out = dict(dates=[str(d.date()) for d in c.index], syms=syms, meta=meta, market=market)
    for k in F:
        out[k] = fr[k].reindex(index=c.index, columns=syms).to_numpy('float32')
    return out


def dump(p: dict, path: str) -> None:
    np.savez_compressed(path, info=np.frombuffer(json.dumps(dict(dates=p['dates'], syms=p['syms'], meta=p['meta'], market=p['market']),
                                                            ensure_ascii=False).encode(), dtype='uint8'), **{k: p[k] for k in F})


# ── 쓰는 쪽(화면) ──────────────────────────────────────────────────────
def parse(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        p = json.loads(z['info'].tobytes().decode())
        ix = pd.DatetimeIndex(p['dates'])
        for k in F:
            p[k] = pd.DataFrame(z[k], index=ix, columns=p['syms'])
    return p


def fetch(market: str) -> dict:
    d = os.environ.get('PANEL_DIR')                        # 로컬 시험용
    if d:
        with open(os.path.join(d, f'panel_{market}.npz'), 'rb') as f:
            return parse(f.read())
    import requests
    r = requests.get(URL.format(m=market), timeout=(6, 40))
    r.raise_for_status()
    return parse(r.content)


def span(p: dict) -> tuple:
    """고를 수 있는 (첫날, 마지막날) — 첫날도 직전 252거래일이 온전하다."""
    ix = p['Close'].index
    return ix[WARM].date(), ix[-1].date()


def _lim(k: int, kr: bool) -> float:
    """기간 수익률 상한(%) — 리포트의 1·5·21일 상한을 잇는다. 더 길면 시세 오류와 진짜 급등을 가를 수 없어 넉넉히 둔다."""
    t = MI._LIM_KR if kr else MI._LIM
    return t[1] if k == 1 else t[5] if k <= 5 else t[21] if k <= 21 else 1000


def _hilo_bucket(c, h, lo, period: str) -> dict:
    """주·월 칸별 신고가·신저가 종목 수 — 그 기간에 직전 252거래일 고가·저가를 한 번이라도 넘은 종목(종목당 1회)."""
    import ui_home as U
    pm, pl = h.rolling(WARM, min_periods=30).max().shift(1), lo.rolling(WARM, min_periods=30).min().shift(1)
    nh, nl = (h >= pm).iloc[WARM:], (lo <= pl).iloc[WARM:]
    key = [U.bucket(str(d.date()), period) for d in nh.index]
    a, b = nh.groupby(key).any().sum(axis=1), nl.groupby(key).any().sum(axis=1)
    return {k: (int(a[k]), int(b[k])) for k in a.index}


def _meta_at(r: dict, day: str, ratio: float) -> dict:
    """그날의 분류와 시총. ratio = 그날 종가 ÷ 마지막 종가(수정주가끼리)."""
    out = dict(r, mc=r['mc'] * ratio if ratio == ratio else r['mc'])
    v = r.get('cls')
    if v:
        x = next((q for q in reversed(v) if q[0] <= day), v[0])
        out.update({k: a for k, a in zip(('ind', 'hm', 'th'), x[1:]) if a is not None})
    return out


def view(p: dict, group: str = '전체', end=None, period: str = 'd1', start=None) -> dict:
    """고른 조건의 시장 내부. start 를 주면 시작~종료(시작일 **전날 종가** 대비 종료일 종가), 아니면 end 까지의 일·주·월.
    → {m: 리포트와 같은 모양, breadth, hilo, hilo_asof, axis: 차트 눈금 단위, n: 칸 수, since, asof, k}. 자료가 없으면 {}."""
    kr = p['market'] == 'KR'
    meta = p['meta']
    cols = [s for s in p['syms'] if group == '전체' or group in meta[s]['grp']]
    c = p['Close'][cols]
    if end is not None:
        c = c.loc[:pd.Timestamp(end)]
    if len(c) < WARM + 1 or not cols:
        return {}
    c = c.astype('float64')                                # 저장은 float32, 나눗셈은 리포트와 같은 자리수로
    if start is None:
        k, axis, n = dict(MI.PERIODS)[period], period, {'d1': 30, 'w1': 26, 'm1': 12}[period]
        c = c[MI._common(c, MI._LIM_KR if kr else None)]
    else:
        k = max(1, int((c.index >= pd.Timestamp(start)).sum()))     # 휴장일 하루만 고르면 직전 거래일
        if len(c) < WARM + k:
            return {}
        axis = 'd1' if k <= 60 else 'w1' if k <= 260 else 'm1'
        n = max(30, k) if axis == 'd1' else max(12, k // 5 + 2) if axis == 'w1' else 40
        c = c.loc[:, c.iloc[[-1, -1 - k]].notna().all()]
        if len(c) >= 22:                                   # 멈춘 시세는 기간 보기에서도 뺀다(리포트와 같은 그물)
            fz = (c.iloc[-1 - MI._FROZEN_N:-1].nunique() == 1) & (((c.iloc[-1] / c.iloc[-2] - 1) * 100).abs() >= MI._FROZEN_JUMP)
            c = c.loc[:, ~fz]
    ix = c.index
    h, lo, v = (p[x].loc[ix, c.columns] for x in ('High', 'Low', 'Volume'))
    day, last = str(ix[-1].date()), p['Close'][c.columns].astype('float64').ffill().iloc[-1]
    meta = {s: _meta_at(meta[s], day, 1.0 if ix[-1] == p['Close'].index[-1] else float(c[s].iloc[-1] / last[s])) for s in c.columns}
    mm = {s: (meta[s]['name'], meta[s]['mc']) for s in c.columns}
    fmt = ((lambda a: f"{a / 1e12:,.1f}조" if a >= 1e12 else f"{a / 1e8:,.0f}억") if kr else (lambda a: f"${a / 1e9:,.1f}B"))
    m = MI._view(c, h, v, mm, k, set(c.columns), fmt, 1e12 if kr else 1e9, lambda s: meta[s]['ind'], hm_of=lambda s: meta[s]['hm'],
                 themes_of=lambda s: meta[s]['th'], lo=lo, min_theme=5 if kr else 3, lim={k: _lim(k, kr)})
    if not m:
        return {}
    asof = str(ix[-1].date())
    if axis == 'd1':
        br, hl = MI._trend(c, n), {x['date']: (x['hi'], x['lo']) for x in MI._hilo_hist(c, h, lo, n)}
    else:
        br, hl = MI._trend_res(c, {'w1': 'W-FRI', 'm1': 'ME'}[axis], n), _hilo_bucket(c, h, lo, axis)
    return dict(m=m, breadth=br, hilo=hl, hilo_asof=asof, axis=axis, n=n, k=k, since=str(ix[-1 - k].date()), asof=asof,
                first=str(ix[-k].date()))


def index_facts(p: dict, group: str, full: dict | None = None) -> dict:
    """지수 화면용 — 상위 10종 비중 · 오른/내린 종목 · 52주 신고가/신저가(확정 종가). 비중 분모 = full(거래소 전 종목 시총)이 있으면 그것, 없으면 우리 표."""
    v = view(p, group)
    if not v:
        return {}
    meta = {s: r for s, r in p['meta'].items() if group in r['grp']}
    cap = full or {s: r['mc'] for s, r in meta.items()}
    tot, name = sum(cap.values()), lambda s: (p['meta'].get(s) or {}).get('name') or s
    top = [[s, name(s), round(cap[s] / tot * 100, 2)] for s in sorted(cap, key=lambda s: -cap[s])[:10]] if tot > 0 else []
    b, hi, lo = v['m']['breadth_all'], v['m']['new_high_52w'], v['m']['new_low_52w']
    return dict(asof=v['asof'], n=len(meta), up=b['up'], down=b['down'], flat=b['flat'], hi=hi['n'], lo=lo['n'], top=top)


def _listing_cap() -> dict:
    """{지수: {종목: 시총}} — 한국거래소 상장 전 종목(우리 일봉 표는 코스닥 시총의 약 89%만 담아 비중이 부푼다)."""
    d = pd.read_csv(os.path.join(MI.BASE, 'data', 'krx_listing_last.csv'), dtype={'Code': str})
    d = d[d['Marcap'] > 0]
    return {g: dict(zip(d.loc[d['MarketId'] == m, 'Code'].str.zfill(6), d.loc[d['MarketId'] == m, 'Marcap'].astype(float)))
            for g, m in (('코스피', 'STK'), ('코스닥', 'KSQ'))}


def _diag_latest(p: dict, out: dict) -> None:
    """최신 보기가 빈 까닭을 로그로 남긴다(값은 바꾸지 않는다)."""
    try:
        kr = p['market'] == 'KR'
        c = p['Close'].astype('float64')
        print(f"  [진단] 빈 보기 {[k for k, v in out.items() if not v]} · 표 {c.shape[0]}일 × {c.shape[1]}종 · WARM {WARM}", flush=True)
        print('  [진단] 날짜별 종가 있는 종목 ' + ' '.join(f"{d.date()}:{int(n)}" for d, n in c.notna().sum(axis=1).iloc[-25:].items()),
              flush=True)
        lim = MI._LIM_KR if kr else None
        keep = MI._common(c, lim)
        ok = c.iloc[[-1, -2, -6, -22]].notna().all()
        print(f"  [진단] _common 통과 {len(keep)}종 · (오늘·1·5·21일 전 종가 다 있음 {int(ok.sum())}종)", flush=True)
        if keep:
            cc = c[keep]
            r = (cc.iloc[-1] / cc.iloc[-2] - 1) * 100
            in_meta = sum(1 for s in r.index if s in p['meta'])
            print(f"  [진단] meta 에 있는 종목 {in_meta}종(50 미만이면 _view 가 빈다)", flush=True)
    except Exception as e:
        print(f'  [진단] 실패 {type(e).__name__}: {e}', flush=True)


def latest(p: dict) -> dict:
    """'전체·최신' 화면이 바로 읽는 일·주·월 값 — 확정 종가. 16:12(한국)·미국 마감 뒤에 만든다."""
    out = {k: view(p, '전체', None, k) for k in ('d1', 'w1', 'm1')}
    if not all(out.values()):
        _diag_latest(p, out)                       # 2026-12-29 — 원인을 못 봐 두 번 헛짚었다. 계산은 그대로, 로그만
        raise RuntimeError('최신 보기 계산 실패')
    full = _listing_cap() if p['market'] == 'KR' else {}
    return dict(out, asof=out['d1']['asof'], market=p['market'], idx={g: index_facts(p, g, full.get(g)) for g in GROUPS[p['market']][1:]})


def check_close(v: dict) -> None:
    """한국 — 대형주 가중 등락이 코스피 지수와 맞아야 확정 종가다(리포트의 마감 점검과 같은 식). 어긋나면 올리지 않는다."""
    import sys as _s
    _s.path.insert(0, os.path.join(MI.BASE, 'tools'))
    import kr_index
    from market_report import kr_close_check
    ser = kr_index.series('^KS11')
    ser = ser[ser.index <= pd.Timestamp(v['asof'])]
    if str(ser.index[-1].date()) != v['asof']:
        raise RuntimeError(f"코스피 일봉에 {v['asof']} 이 없음")
    r = kr_close_check(v['d1']['m'], [dict(sym='^KS11', d1=(float(ser.iloc[-1]) / float(ser.iloc[-2]) - 1) * 100)])
    print('  마감 점검', r)
    if not r['ok']:
        raise RuntimeError(f'종가가 지수와 어긋남: {r}')


def fetch_latest(market: str) -> dict:
    d = os.environ.get('PANEL_DIR')
    if d:
        with open(os.path.join(d, f'view_{market}.json'), encoding='utf-8') as f:
            return json.load(f)
    import requests
    r = requests.get(VIEW_URL.format(m=market), timeout=(4, 10))
    r.raise_for_status()
    return r.json()


if __name__ == '__main__':
    import sys
    bad = 0
    for mk in sys.argv[1:] or ['KR', 'US']:
        try:
            try:
                old = fetch(mk)
            except Exception:
                old = None
            p = build(mk, old)
            if old and p['dates'][-1] < old['dates'][-1]:
                # 야후가 하루 전까지만 줄 때가 있다(2026-12-23 10:13 KST 미국) — 옛 값으로 덮지 않고 이미 가진 표로 화면 파일을 만든다
                print(f"::warning::{mk} 받은 마지막 날 {p['dates'][-1]} < 이전 {old['dates'][-1]} — 이전 표를 그대로 쓴다")
                p = old
            dump(p, f'panel_{mk}.tmp.npz')
            with open(f'panel_{mk}.tmp.npz', 'rb') as f:
                v = latest(parse(f.read()))                # 화면이 읽을 파일 그대로에서 계산 — 두 화면의 값이 갈리지 않게
            if mk == 'KR':
                check_close(v)
            with open(f'view_{mk}.json', 'w', encoding='utf-8') as f:
                json.dump(v, f, ensure_ascii=False, separators=(',', ':'), default=float)
            os.replace(f'panel_{mk}.tmp.npz', f'panel_{mk}.npz')   # 점검을 통과한 것만 올라간다
            cnt = {g: sum(g in r['grp'] for r in p['meta'].values()) for g in GROUPS[mk][1:]}
            print(mk, p['dates'][0], '~', p['dates'][-1], len(p['syms']), '종', cnt, f"{os.path.getsize(f'panel_{mk}.npz') / 1e6:.1f}MB")
        except Exception as e:
            bad += 1
            print(f'::error::{mk} 일봉 표 실패 — {type(e).__name__}: {str(e)[:150]}')
    sys.exit(1 if bad else 0)
