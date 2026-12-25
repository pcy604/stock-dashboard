# -*- coding: utf-8 -*-
"""실전 시범 — 다음 주 매매 계획표 (live/PREREG_2026-11.md 규칙 그대로)

입력: 교집합 후보(대시보드와 같은 정의: common_metrics RS ≥ 80 × [미국 이익가속 or 흑자전환 / 한국 흑자전환·시총 1,000억+])
      · 현재가 perf_latest.json(금요일 종가) · 지수 200일선 results/trade_idx.parquet · 원장 live/ledger.json
출력: live/plan_latest.json · live/plan_latest.md (+ 텔레그램, TELEGRAM_TOKEN/CHAT_ID 가 있으면)
주문은 하지 않는다 — 계획표만 만든다. 실제 주문은 차니(첫 3~4주) → 이후 차니가 켜는 토스 봉.
"""
import json
import math
import os
import sys
from datetime import date, timedelta

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, 'live'))
import v19_pause as PAUSE  # noqa: E402
LEDGER = os.path.join(ROOT, 'live', 'ledger.json')
OUT_J = os.path.join(ROOT, 'live', 'plan_latest.json')
OUT_M = os.path.join(ROOT, 'live', 'plan_latest.md')

RULE = dict(slots=10, first=0.50, add_steps=[[0.10, 0.25], [0.20, 0.25]], rs_exit=70, cap=0.30, stop=0.20, kr_min_mc=1e11, us_min_mc=3e8, rs_min=80, kr_ix_weeks=5,
            ma_days=50, ma_weeks=5)   # v1.9(2026-11-08): 보유 10 · 첫 50% → +10%·+20%에 25%씩 · RS 70 아래로 떨어지면 매도 / v1.3(2026-11-01): 주봉 종가 > 5주선 — 10주(50일)선은 4개 검증 중 2개에서 악화, 5주선만 4/4 낙폭 개선(live/CHANGES.md)
START = {'US': 0, 'KR': 300_000}                  # v1.7(2026-11-04): 한국 단독 — 첫 입금 30만 · 2026-12부터 매달 100만 전부 한국
SLEEVES = ('KR',)                                  # v1.7: 미국 슬리브 중단(환전·세금 단순화). 다시 열면 ('US', 'KR')


def _j(p):
    try:
        return json.load(open(os.path.join(ROOT, p), encoding='utf-8'))
    except Exception:
        return {}


def ledger():
    if os.path.exists(LEDGER):
        return json.load(open(LEDGER, encoding='utf-8'))
    return {'US': {'cash_krw': START['US'], 'positions': {}, 'deposits': [[str(date.today()), START['US']]]},
            'KR': {'cash_krw': START['KR'], 'positions': {}, 'deposits': [[str(date.today()), START['KR']]]},
            'fx_note': '미국 슬리브는 원화로 장부를 두고 체결 때 환율을 기록'}


def usdkrw():
    try:
        s = pd.read_parquet(os.path.join(ROOT, 'data', 'research', 'macro_long_px.parquet'))['USDKRW'].dropna()
        return float(s.iloc[-1]), str(s.index[-1])[:10]
    except Exception:
        return 1350.0, '가정'


def _index_px():
    """지수 일봉 — **더 최신인 쪽**(2026-12-20). 전에는 results/trade_idx.parquet 만 읽었는데, 그걸 만드는
    research-ratchet 이 12-19 실패해 12-11 에 멈췄고, 12-20 계획표는 한 주 전 주봉으로 '코스피 5주선 아래'라
    판정했다(12-18 종가는 5주선 +2.02% 위). 매일 갱신되는 data/research/macro_long_px.parquet 를 먼저 본다."""
    cands = []
    for rel in (('data', 'research', 'macro_long_px.parquet'), ('results', 'trade_idx.parquet')):
        try:
            d = pd.read_parquet(os.path.join(ROOT, *rel))
            d.index = pd.to_datetime(d.index)
            d = d[[c for c in ('SPX', 'KOSPI', 'KOSDAQ') if c in d.columns]]
            if {'SPX', 'KOSPI', 'KOSDAQ'} <= set(d.columns):
                cands.append(d)
        except Exception:
            pass
    if not cands:
        raise FileNotFoundError('지수 일봉 없음')
    best = max(cands, key=lambda d: min(d[c].dropna().index.max() for c in d.columns)).copy()
    return _live_kr(_official_kr(best))


KR_SRC = {'KOSPI': ('KOSPI', '%5EKS11'), 'KOSDAQ': ('KOSDAQ', '%5EKQ11')}
LIVE_TRIES, LIVE_WAIT = 3, 5            # 출처마다 세 번, 5·10초 쉬고 다시


def _live_fetch(src: str, k: str):
    """네이버·야후 지수 일봉(실사이트 점검기와 같은 함수)."""
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import site_check as _sc
    return _sc._naver(KR_SRC[k][0]) if src == 'naver' else _sc._yahoo(KR_SRC[k][1])


def _live_kr(d):
    """2026-12-23 — 계획표를 만드는 순간 네이버·야후에서 **직접** 받아 파일 값을 덮는다. 파일만 믿으면 GitHub 예약이 밀린 주에
    금요일 종가가 없다. 받은 결과를 attrs['kr_src'] 에 남기고, 그 주 종가를 확인했는지는 kr_unconfirmed 가 판정한다."""
    import time
    now, info, d = _now_kst(), {}, d.copy()
    for k in KR_SRC:
        got = {}
        for src in ('naver', 'yahoo'):
            for i in range(LIVE_TRIES):
                try:
                    x = _live_fetch(src, k)
                    if (now.hour, now.minute) < (15, 45):          # 장중 값은 종가가 아니다
                        x = x[x.index < now.normalize()]
                    if len(x) >= 30:
                        got[src] = x; break
                except Exception as e:
                    print(f'  [지수] {k} {src} {i + 1}회 실패: {type(e).__name__}')
                if i < LIVE_TRIES - 1:
                    time.sleep(LIVE_WAIT * (i + 1))
        base = got.get('naver', got.get('yahoo'))
        gap = 0.0
        if len(got) == 2:
            c = got['naver'].index.intersection(got['yahoo'].index)[-30:]
            base = got['naver'].combine_first(got['yahoo'])          # 네이버에 빠진 날은 야후로
            gap = float(((got['naver'][c] / got['yahoo'][c] - 1).abs() * 100).max()) if len(c) else 0.0
        if base is not None:
            d = d.reindex(d.index.union(base.index))
            d.loc[base.index, k] = base.values
        info[k] = dict(src='+'.join(got), gap=round(gap, 3))
    d = d.sort_index()
    d.attrs['kr_src'] = info
    return d


def kr_unconfirmed(ix, k: str, now=None) -> str:
    """그 주 마지막 종가를 확인하지 못한 이유('' = 확인됨).
    네이버를 직접 받았으면 마지막 봉이 곧 마지막 거래일이다(금요일 휴장 포함). 아니면 금요일 봉이 실제로 있어야 한다 —
    주봉 이름표는 늘 금요일이라, 월요일까지만 있는 자료도 '금요일 주봉'으로 보인다."""
    info = (ix.attrs.get('kr_src') or {}).get(k) or {}
    if 'naver' in info.get('src', ''):
        return ''
    fri = last_week(now)
    if fri in ix[k].dropna().index:
        return ''
    last = ix[k].dropna().index
    last = last[last <= fri]
    return f"{fri:%m-%d} 종가 없음(자료 끝 {last.max():%m-%d})" if len(last) else '자료 없음'


def kr_split(ix, k: str, last: float, ma: float) -> str:
    """두 출처 값이 다르고, 그 차이가 판정을 뒤집을 만큼 크면 이유를 돌려준다."""
    gap = ((ix.attrs.get('kr_src') or {}).get(k) or {}).get('gap') or 0
    return f'네이버·야후 값이 {gap:.2f}% 다름' if gap > 0.05 and abs(last / ma - 1) * 100 <= gap else ''


def _official_kr(d):
    """2026-12-21 — macro_long_px 가 **장중(14:34 KST)에 받은 값**을 그날 종가로 들고 있었다(12-18 코스피 5,160.37,
    실제 종가 5,150.48). 시황 리포트(한국 장 마감 15:50 KST 실행, 네이버 일봉)의 종가로 같은 날짜 칸을 덮는다.
    리포트에 없는 날짜·지수는 건드리지 않는다."""
    try:
        rep = json.load(open(os.path.join(ROOT, 'results', 'market_report.json'), encoding='utf-8'))
    except Exception:
        return d
    names = {'코스피': 'KOSPI', '코스닥': 'KOSDAQ'}
    for k in ('latest_kr', 'latest_daily'):
        for x in (((rep.get(k) or {}).get('facts') or {}).get('indices') or []):
            col, dt_, c = names.get(x.get('name')), x.get('date'), x.get('close')
            if col in d.columns and dt_ and c:
                d.loc[pd.Timestamp(dt_), col] = float(c)
    return d.sort_index()


def _now_kst():
    return pd.Timestamp.now(tz='Asia/Seoul').tz_localize(None)


def last_week(now=None, m='KR'):
    """이미 끝난 주 중 가장 최근 것의 W-FRI 라벨(금요일). now = KST 시각(시간대 없이).
    경계 = 그 시장의 금요일 정규장 마감: 한국 15:30 KST(verdict.weekly_gate · tools/site_check.allowed_weeks 와 같음) · 미국 16:00 뉴욕."""
    t, close = pd.Timestamp(now) if now is not None else _now_kst(), pd.Timedelta(hours=15, minutes=30)
    if m == 'US':
        t, close = t.tz_localize('Asia/Seoul').tz_convert('America/New_York').tz_localize(None), pd.Timedelta(hours=16)
    fri = (t - pd.Timedelta(days=(t.weekday() - 4) % 7)).normalize()
    return fri if t >= fri + close else fri - pd.Timedelta(days=7)


def weekly_close(s, now=None, m='KR'):
    """일봉 → **끝난 주만** 남긴 주봉 종가(W-FRI). 2026-12-22 — 평일(화)에 계획표가 다시 만들어지자 진행 중인 주의
    월요일 종가가 '12-25 주봉'으로 지수 게이트·종목 5주선에 들어갔다. 규칙(PREREG)은 금요일 종가다."""
    w = s.resample('W-FRI').last().dropna()
    return w[w.index.tz_localize(None) <= last_week(now, m)]


def index_stale(out: dict, now=None) -> list:
    """주봉 판정의 기준일이 직전 끝난 주보다 앞이면 그 시장 이름 — 계획표에 경고로 싣는다(있는 척하지 않는다)."""
    fri = last_week(now)
    return [m for m in ('KR', 'KQ') if (out.get(m) or {}).get('date') and pd.Timestamp(out[m]['date']) < fri - pd.Timedelta(days=3)]


def index_ok(now=None):
    """S&P500·코스피가 200일선 위인가 (위면 신규 매수 가능)."""
    out = {}

    def hold(m, why):     # 확인하지 못했으면 사지 않는다. 손절·RS 탈락 매도는 이 값을 보지 않는다
        out[m] = dict(ok=False, stale=True, lbl='200일선' if m == 'US' else f"{RULE['kr_ix_weeks']}주선",
                      note=f'⚠️ 지수 확인 못 함({why}) — 판정 불가, 신규·불타기 보류')
    try:
        ix, err = _index_px(), None
    except Exception as e:
        ix, err = {}, type(e).__name__
    # v1.2(2026-11-01 차니): 한국은 종목이 속한 시장 지수로 — 코스닥 종목은 코스닥 200일선, 코스피 종목은 코스피 200일선
    for m, k in (('US', 'SPX'), ('KR', 'KOSPI'), ('KQ', 'KOSDAQ')):
        if err:
            hold(m, err); continue
        try:
            s = ix[k].dropna()
            why = kr_unconfirmed(ix, k, now) if m != 'US' else ''
            if why:
                hold(m, why)
                if len(s) and len(w := weekly_close(s, now)):
                    out[m]['date'] = str(w.index[-1])[:10]          # 한 주 넘게 멈췄으면 index_stale 이 그 날짜를 경고에 싣는다
                continue
            if m == 'US':
                ma, lbl = s.rolling(200).mean(), '200일선'
            else:   # v1.4(2026-11-01 차니): 한국 지수 게이트 = 주봉 5주선(백테스트 수익÷낙폭 0.58→0.67)
                s = weekly_close(s, now); ma, lbl = s.rolling(RULE['kr_ix_weeks']).mean(), f"{RULE['kr_ix_weeks']}주선"
            if pd.isna(ma.iloc[-1]):
                hold(m, '기간 부족'); continue
            why = kr_split(ix, k, float(s.iloc[-1]), float(ma.iloc[-1])) if m != 'US' else ''
            if why:
                hold(m, why); continue
            out[m] = dict(ok=bool(s.iloc[-1] > ma.iloc[-1]), last=round(float(s.iloc[-1]), 1), ma200=round(float(ma.iloc[-1]), 1),
                          lbl=lbl, date=str(s.index[-1])[:10])
        except Exception as e:
            hold(m, type(e).__name__)
    return out


def gate_override(today=None):
    """live/switch.json 의 gate_override_until(YYYY-MM-DD) 까지 한국 지수 5주선 게이트를 끈다 — 기간·이유는 CHANGES.md 에.
    종목별 5주선(trend_ok)·손절·불타기 규칙은 그대로."""
    try:
        sw = json.load(open(os.path.join(ROOT, 'live', 'switch.json'), encoding='utf-8'))
        until = sw.get('gate_override_until')
        if until and (today or date.today()) <= date.fromisoformat(until):
            return f"오버라이드 ~{until}: {sw.get('gate_override_why', '')}"
    except Exception:
        pass
    return None


def kr_board():
    """코드 → 'KR'(코스피) | 'KQ'(코스닥). data/krx_listing_last.csv(매일 갱신)"""
    try:
        d = pd.read_csv(os.path.join(ROOT, 'data', 'krx_listing_last.csv'), dtype={'Code': str}, usecols=['Code', 'MarketId'])
        return {c.zfill(6): ('KQ' if mi == 'KSQ' else 'KR') for c, mi in zip(d.Code, d.MarketId)}
    except Exception:
        return {}


RS_ALL = {}


def candidates(fx):
    import common_metrics as cm
    cmb, _ = cm.build(fx)
    global RS_ALL
    RS_ALL = {str(k): float(v) for k, v in cmb['RS'].dropna().items()}     # v1.9: 보유 종목 RS(주도주 탈락 판정)
    acc = {r['sym'] for r in (_j('results/leaders_accel.json').get('acc_now') or [])}
    ta = {r['sym'] for r in (_j('results/turnaround_latest.json').get('stocks') or []) if r.get('status') == '흑자전환완료'}
    perf = {str(r['sym']): r for r in (_j('results/perf_latest.json').get('stocks') or [])}
    out = {'US': [], 'KR': []}
    for sym, r in cmb[cmb.RS >= RULE['rs_min']].iterrows():
        m = r['시장']
        why = [w for w, ok in (('이익가속', sym in acc and m == 'US'), ('흑자전환', sym in ta)) if ok]
        if not why or m not in out:
            continue
        if not (r.get('_mc_local') or 0) >= RULE['kr_min_mc' if m == 'KR' else 'us_min_mc']:   # v1.4: 미국도 시총 $3억↑(백테스트와 동일)
            continue
        px = (perf.get(sym) or {}).get('curr_price')
        if not px:
            continue
        out[m].append(dict(sym=sym, name=r['종목'], rs=float(r['RS']), why='+'.join(why), price=float(px),
                           n=len(why), dist52=(perf.get(sym) or {}).get('dist52')))
    for m in out:
        out[m].sort(key=lambda x: (-x['n'], -x['rs'], x['sym']))   # 12-20 동점은 종목코드 순(입력 순서 의존 제거)
        out[m] = trend_ok(out[m][:40], m)
    return out


def _hist(sym, m):
    import yfinance as yf
    for t in ([sym] if m == 'US' else [f'{sym}.KS', f'{sym}.KQ']):
        try:
            h = yf.Ticker(t).history(period='1y', auto_adjust=True)['Close'].dropna()
            if len(h) >= RULE['ma_days']:
                return h
        except Exception:
            pass
    return None


def trend_ok(cands, m, now=None):
    """v1.3 — 최근 추세 확인: 주봉 종가 > 5주 이평(백테스트와 같은 정의). 가격을 못 받으면 '확인 불가'로 빼고 건너뜀 목록에 남긴다(있는 척하지 않는다)."""
    keep = []
    for c in cands:
        h = _hist(c['sym'], m)
        if h is None:
            c['trend'] = '확인 불가'; continue
        w = weekly_close(h, now, m)
        ma = float(w.rolling(RULE['ma_weeks']).mean().iloc[-1]); last = float(w.iloc[-1])
        c['ma5w'] = round(ma, 2); c['gap50'] = round((last / ma - 1) * 100, 1)
        c['trend'] = 'OK' if last > ma else '5주선 아래'
        keep.append(c)
    return [c if c['trend'] == 'OK' else dict(c, _excluded=True) for c in keep]   # 순서 유지 → 매수 자리를 뺏길 뻔한 종목만 건너뜀에 뜬다


SNAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rs_snap.jsonl')


def rs_shadow(C, today: str) -> dict:
    """그림자 기록(2026-11-06) — 'RS 상승 중만' 필터는 사전 기준 불합격이라 규칙에 넣지 않는다.
    대신 매주 후보 RS 를 쌓고, 4주(±3일) 전 기록이 있으면 변화를 표시만 한다(포워드 관찰용). 실패는 계획에 영향 없음."""
    try:
        rows = [dict(date=today, m=m, sym=c['sym'], rs=round(c['rs'], 1)) for m in C for c in C[m]]
        old = []
        if os.path.exists(SNAP):
            old = [json.loads(x) for x in open(SNAP, encoding='utf-8') if x.strip()]
        old = [r for r in old if r.get('date') != today] + rows
        cut = str(date.fromisoformat(today) - timedelta(days=200))
        old = [r for r in old if r['date'] >= cut]
        with open(SNAP, 'w', encoding='utf-8') as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in old)
        t = date.fromisoformat(today)
        prev = [r for r in old if 25 <= (t - date.fromisoformat(r['date'])).days <= 31]
        if not prev:
            return {}
        d0 = max(r['date'] for r in prev)
        base = {(r['m'], r['sym']): r['rs'] for r in prev if r['date'] == d0}
        return {(r['m'], r['sym']): round(r['rs'] - base[(r['m'], r['sym'])], 1) for r in rows if (r['m'], r['sym']) in base}
    except Exception as e:
        print(f'rs_shadow 실패(계획 영향 없음): {type(e).__name__}: {e}')
        return {}


def plan():
    fx, fx_date = usdkrw()
    L = ledger()
    C = candidates(fx)
    SH = rs_shadow(C, str(date.today()))
    IX = index_ok()
    _st = index_stale(IX)
    if _st:   # 12-20 — 낡은 주봉으로 판정하지 않는다: 경고를 계획표에 싣고, 그 시장 게이트는 '확인 불가'로
        for m in _st:
            IX[m] = dict(IX[m], ok=False, stale=True,
                         note=f"⚠️ 지수 주봉이 {IX[m].get('date')} 에 멈춤 — 판정 불가, 신규·불타기 보류")
    OV = gate_override()
    if OV:                                                        # 차니 오버라이드: 한국 지수 게이트를 이 기간만 무시(실행 검증 목적)
        for k in ('KR', 'KQ'):
            if k in IX and not IX[k].get('ok'):
                IX[k] = dict(IX[k], ok=True, override=OV)
    P = dict(made=str(date.today()), price_basis=_j('results/perf_latest.json').get('date'), rs_basis=_j('results/returns.json').get('date'),
             usdkrw=fx, usdkrw_date=fx_date, index=IX, rule=RULE, paused=PAUSE.why(), sleeves={})
    for m in SLEEVES:
        S = L[m]
        pos = S['positions']
        equity = S['cash_krw'] + sum(p['shares'] * p['last_px'] * (fx if m == 'US' else 1) for p in pos.values())
        target = equity / RULE['slots']
        buys, adds, stops, trims, skipped, exits = [], [], [], [], [], []
        cash = S['cash_krw']
        for sym, p in pos.items():                                    # 보유: 손절선 갱신 · 불타기 조건 · 상한 덜기
            peak = max(p.get('peak', p['avg']), p['last_px'])
            stop = max(p.get('stop', p['avg'] * (1 - RULE['stop'])), peak * (1 - RULE['stop']))
            stops.append(dict(sym=sym, name=p.get('name', sym), stop=round(stop, 2), peak=round(peak, 2)))
            w = p['shares'] * p['last_px'] * (fx if m == 'US' else 1) / equity
            rs = RS_ALL.get(str(sym))
            if rs is not None and rs < RULE['rs_exit']:               # v1.9 주도주 탈락 → 다음 장날 매도, 칸은 이번 주 신규로
                exits.append(dict(sym=sym, name=p.get('name', sym), rs=round(rs), shares=p['shares']))
                cash += p['shares'] * p['last_px'] * (fx if m == 'US' else 1) * 0.997
                continue
            k = int(p.get('adds', 1 if p.get('added') else 0))
            if k < len(RULE['add_steps']) and (IX['US']['ok'] if m == 'US' else IX[kr_board().get(sym, 'KR')]['ok']):
                at, f = RULE['add_steps'][k]
                adds.append(dict(sym=sym, name=p.get('name', sym), trigger=round(p['first_px'] * (1 + at), 2), krw=round(target * f), step=k + 1))
            if w > RULE['cap']:
                trims.append(dict(sym=sym, name=p.get('name', sym), now_w=round(w * 100, 1), to_w=RULE['cap'] * 100))
        free = RULE['slots'] - len(pos) + len(exits)
        BOARD = kr_board() if m == 'KR' else {}
        gate = (lambda sym: IX['US']['ok']) if m == 'US' else (lambda sym: IX[BOARD.get(sym, 'KR')]['ok'])
        if free > 0:
            for c in C[m]:
                if not gate(c['sym']):
                    bd = '코스닥' if BOARD.get(c['sym']) == 'KQ' else '코스피'
                    skipped.append(dict(sym=c['sym'], name=c['name'], why=f"{bd} 지수 판정 불가 — 신규 보류" if IX[BOARD.get(c['sym'], 'KR')].get('stale') else f"{bd} {IX[BOARD.get(c['sym'], 'KR')].get('lbl', '200일선')} 아래 — 신규 중지")); continue
                if c.get('_excluded') and not OV:                     # 오버라이드 주간엔 종목별 5주선도 무시(차니: 리스크 관리보다 실행 검증)
                    skipped.append(dict(sym=c['sym'], name=c['name'], why=f"5주선 아래({c.get('gap50')}%) — RS 는 높지만 최근 추세 꺾임")); continue
                if len(buys) >= free:
                    break
                if c['sym'] in pos:
                    continue
                krw = target * RULE['first']
                if krw > cash:
                    skipped.append(dict(sym=c['sym'], name=c['name'], why='현금 부족')); continue
                if m == 'US':
                    qty = round(krw / fx / c['price'], 4)                 # 토스 미국 소수점
                    amt_local = round(qty * c['price'], 2)
                else:
                    qty = math.floor(krw / c['price'])
                    amt_local = qty * c['price']
                    if qty < 1:
                        skipped.append(dict(sym=c['sym'], name=c['name'], why=f"1주 {c['price']:,.0f}원 > 배정 {krw:,.0f}원")); continue
                spent = amt_local * (fx if m == 'US' else 1)
                cash -= spent
                buys.append(dict(sym=c['sym'], name=c['name'], why=c['why'], rs=round(c['rs']), ref_px=c['price'], qty=qty,
                                 amount_local=amt_local, krw=round(spent), gap50=c.get('gap50'), add_trigger=round(c['price'] * (1 + RULE['add_steps'][0][0]), 2),
                                 stop=round(c['price'] * (1 - RULE['stop']), 2)))
        if P.get('paused'):                                           # 일시 중지 — 매수 목록만 비우고 매도·손절선은 그대로
            cash += sum(b['krw'] for b in buys)
            skipped = [dict(sym=b['sym'], name=b['name'], why='신규 매수 일시 중지') for b in buys] + skipped
            buys, adds = [], []
        P['sleeves'][m] = dict(equity_krw=round(equity), cash_krw=round(S['cash_krw']), cash_after_krw=round(cash), target_krw=round(target),
                               buys=buys, adds=adds, stops=stops, trims=trims, skipped=skipped, exits=exits,
                               candidates_top=[dict(sym=c['sym'], name=c['name'], rs=round(c['rs']), why=c['why'],
                                                   rs_chg4=SH.get((m, c['sym']))) for c in C[m][:10]])
    json.dump(P, open(OUT_J, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    md = render(P)
    open(OUT_M, 'w', encoding='utf-8').write(md)
    return P, md


def render(P):
    flag = {'US': '🇺🇸 미국', 'KR': '🇰🇷 한국'}
    L = [f"📋 다음 주 매매 계획 ({P['made']} 작성 · 가격 {P['price_basis']} 종가 · RS {P['rs_basis']} · 환율 {P['usdkrw']:,.0f})"]
    if P.get('paused'):
        L.append(f"⏸ v1.9 신규·추가 매수 일시 중지 — {P['paused']}. 손절·매도는 그대로.")
    for m, S in P['sleeves'].items():
        cur = '$' if m == 'US' else ''
        ix = P['index'][m]
        ixs = [('S&P500', P['index']['US'])] if m == 'US' else [('코스피', P['index']['KR']), ('코스닥', P['index'].get('KQ', {}))]
        L.append(f"\n{flag[m]} 슬리브 — 자산 {S['equity_krw']:,}원 · 종목당 목표 {S['target_krw']:,}원 · 첫 매수 50% → +10%·+20%에 25%씩")
        for nm, x in ixs:
            if x.get('stale'):
                L.append(f"  {x['note']}")
            L.append(f"  {nm} {x.get('lbl', '200일선')}: {('⚠️ 아래지만 ' + x['override'] + ' → 신규 허용') if x.get('override') else ('위 → 신규 가능' if x.get('ok') else '판정 불가 → 그 시장 종목 신규·불타기 보류' if x.get('stale') else '아래 → 그 시장 종목 신규·불타기 중지')}" + (f" ({x.get('last')} vs {x.get('ma200')}, {x.get('date')})" if 'last' in x else ''))
        if S['buys']:
            L.append("  🟢 월요일 시가 매수:")
            for b in S['buys']:
                q = f"{b['qty']}주" if m == 'US' else f"{b['qty']:,}주"
                L.append(f"   · {b['name']} ({b['sym']}) {q} ≈ {cur}{b['amount_local']:,.2f} ({b['krw']:,}원) · {b['why']} RS{b['rs']}"
                         f" · 5주선 {b.get('gap50'):+}%" + f" | 불타기 조건 {cur}{b['add_trigger']:,}↑ · 손절 스탑 {cur}{b['stop']:,}↓ (체결가 기준으로 다시 계산)")
        for x in S.get('exits', []):
            L.append(f"  🔻 주도주 탈락 매도: {x['name']} RS {x['rs']} < {RULE['rs_exit']} — 칸을 새 주도주에게")
        for a in S['adds']:
            L.append(f"  🔥 불타기 {a.get('step', 1)}차: {a['name']} {a['trigger']}↑ 닿으면 {a['krw']:,}원 추가")
        for s in S['stops']:
            L.append(f"  🛑 손절 스탑: {s['name']} {s['stop']} (보유 중 최고 {s['peak']})")
        for t in S['trims']:
            L.append(f"  ✂️ 상한 초과 덜기: {t['name']} {t['now_w']}% → {t['to_w']:.0f}%")
        for k in S['skipped'][:8]:
            L.append(f"  ⏭ 건너뜀: {k['name']} — {k['why']}")
        L.append(f"  남는 현금 ≈ {S['cash_after_krw']:,}원")
    L.append("\n규칙: live/PREREG_2026-11.md · 주문은 봇(live/bot.py)이 낸다 — 사람이 토스 앱에서 직접 매매하면 '규칙 밖 거래'로 기록된다.")
    return '\n'.join(L)


if __name__ == '__main__':
    P, md = plan()
    print(md)
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if tok and chat and '--send' in sys.argv:
        import telegram_notifier as T
        print('텔레그램:', T.send_message(tok, chat, md))
