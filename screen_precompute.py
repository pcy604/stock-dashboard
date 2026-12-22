"""
계절성 + MDD 사전계산 → results/seasonality.json, results/mdd.json
─────────────────────────────────────────────────────────────────
종목명·시가총액 보강(#1,#5) + 장기 히스토리 옵션(#2).

기본(빠름):   캐시(2021~, 5년) 사용 → python screen_precompute.py
장기(권장):   직접 다운로드 → python screen_precompute.py --start 2008-01-01
              (수십 년 표본으로 계절성 신뢰도 ↑, 단 30~60분 소요)

계절성: 종목별 캘린더 월별 평균수익·승률 (표본 많을수록 신뢰)
MDD:    역대/1년 최대낙폭 · 현재 고점대비 낙폭
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import json
import argparse
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from backtest_engine import CACHE_DIR

SEASON_OUT = Path('results/seasonality.json')
MDD_OUT = Path('results/mdd.json')


def _enrich_maps():
    """sym → (name, marcap) 보강: JSON + FDR 리스팅."""
    names, caps = {}, {}
    for f in ['perf_latest', 'screener_latest']:
        p = Path(f'results/{f}.json')
        if p.exists():
            try:
                for s in json.loads(p.read_text(encoding='utf-8')).get('stocks', []):
                    if s.get('name'): names.setdefault(s['sym'], s['name'])
                    if s.get('marcap'): caps.setdefault(s['sym'], s['marcap'])
            except Exception:
                pass
    try:
        import FinanceDataReader as fdr
        import krx_listing
        krx = krx_listing.stock_listing('KRX', tradable=True)
        for _, r in krx.iterrows():
            code = str(r.get('Code', '')).zfill(6) if r.get('Code') else ''
            if code:
                if r.get('Name'): names.setdefault(code, str(r['Name']))
                # 2026-11-27 — 상장목록(오늘) 시총이 우선. 예전엔 perf_latest(며칠 묵을 수 있음) 값이 먼저 잡혀
                #   returns.json 시총이 같은 실행의 종가와 11% 어긋났다(삼성전자 정답 점검 실패 · 시총 1,000억 모수 경계 흔들림).
                if r.get('Marcap'): caps[code] = int(r['Marcap'])
        sp = fdr.StockListing('S&P500')
        for _, r in sp.iterrows():
            if r.get('Symbol') and r.get('Name'):
                names.setdefault(str(r['Symbol']), str(r['Name']))
    except Exception as e:
        print(f"  (FDR 리스팅 보강 실패: {e})")
    return names, caps


def _mdd(close):
    peak = close.cummax()
    return float(((close / peak - 1) * 100).min())


LONG_CACHE = Path('data/longcache')


def _is_kr(sym: str) -> bool:
    """한국 종목코드인가. 6자리이고 앞 5자리가 숫자면 KR.

    우선주·전환우선주는 끝자리가 영문이다(00088K, 02826K). isdigit() 로만
    걸러내면 이것들이 US 로 새어 나간다.
    """
    s = str(sym)
    return len(s) == 6 and s[:5].isdigit()

def _series_for(sym, mkt, init_start):
    """증분 캐시: 기존 데이터는 두고 '새로 생긴 날짜'만 받아 붙인다.
       data/longcache/{sym}.parquet 에 장기 종가 저장.
       - 캐시 없으면: init_start(예 2008)부터 전체 다운로드 (최초 1회만 느림)
       - 캐시 있으면: 마지막 날짜 이후만 받아 append (매번 빠름)
    """
    from datetime import timedelta
    LONG_CACHE.mkdir(parents=True, exist_ok=True)
    cp = LONG_CACHE / f"{sym}.parquet"
    fsym = sym if mkt == 'KR' else sym
    try:
        import kr_price
        if cp.exists():
            old = pd.read_parquet(cp)
            last = old.index.max()
            fstart = (last - timedelta(days=7)).strftime('%Y-%m-%d')   # 7일 겹쳐 받아 누락 방지
            if mkt == 'KR':      # 2026-12-22 — 캐시에 쌓인 시간외 종가(9-14~)를 매번 정규장 값으로 덮는다
                fstart = min(fstart, str(kr_price.SINCE.date()))
            new = kr_price.daily(fsym, fstart, bulk=True)
            # 2026-08-15: 거래량도 함께 보존한다. 종가만 캐싱해 온 탓에 KR 규칙에
            # 유동성 컷을 못 걸었고, 백테스트에 '실제로는 못 사는' 신호가 섞였다.
            _cols = [c for c in ('Close', 'Volume') if c in getattr(new, 'columns', [])]
            _keep = [c for c in ('Close', 'Volume') if c in old.columns]
            if new is not None and not new.empty and _cols:
                comb = pd.concat([old[_keep], new[_cols]])
                comb = comb[~comb.index.duplicated(keep='last')].sort_index()
            else:
                comb = old[_keep]
        else:
            df = kr_price.daily(fsym, init_start, bulk=True)
            if df is None or df.empty:
                return None
            comb = df[[c for c in ('Close', 'Volume') if c in df.columns]]
        comb.to_parquet(cp)
        return comb['Close'].dropna()
    except Exception:
        if cp.exists():
            try:
                return pd.read_parquet(cp)['Close'].dropna()
            except Exception:
                pass
        return None


def _universe():
    """종목 목록 = **공통 커버 기준**(한국 1,000억+ · 미국 $3억+, universe.py) ∪ 캐시·커밋된 JSON.

    2026-10-19 — 전에는 '캐시에 있거나 다른 결과 파일에 있던 종목'만 모았다. 그래서 커버율이
    미국 $3억+ 54% · 한국 1,000억+ 53% 였다(정답 점검 · 사용자 지적). 기준 명단을 먼저 깐다."""
    syms = set()
    try:
        import universe as _u
        syms |= {c for c, _, _ in _u.kr_cover()}
        syms |= {c for c, _, _ in _u.us_cover()}
    except Exception as e:
        print(f"::warning title=커버 기준 명단 실패::{e} — 캐시·JSON 만으로 진행")
    syms |= set(f.stem for f in CACHE_DIR.glob('*.parquet') if not f.stem.startswith('_benchmark'))
    syms |= set(f.stem for f in LONG_CACHE.glob('*.parquet')) if LONG_CACHE.exists() else set()
    for f in ['perf_latest', 'screener_latest']:
        p = Path(f'results/{f}.json')
        if p.exists():
            try:
                for s in json.loads(p.read_text(encoding='utf-8')).get('stocks', []):
                    if s.get('sym'):
                        syms.add(s['sym'])
            except Exception:
                pass
    return sorted(syms)


def _px_basis(rets, kr_ok=None) -> dict:
    """시장별 가격 기준일과 그 날짜까지 시세가 들어온 종목 비율(%). 'date' 는 실행일이라, 시세를 못 받아
    옛 캐시로 계산해도 오늘 날짜가 찍힌다(2026-12-22) — tools/check_rs_fresh.py 가 이 값을 본다."""
    out = {}
    for m in ('KR', 'US'):
        d = [r.get('_last') for r in rets if r['market'] == m and r.get('_last')]
        if d:
            top = max(set(d), key=d.count)
            out[m] = {'date': top, 'pct': round(sum(x >= top for x in d) / len(d) * 100, 1)}
    if 'KR' in out and kr_ok is not None:
        out['KR']['regular_pct'] = kr_ok      # 모든 봉이 정규장 값인 종목 비율(2026-12-22)
    for r in rets:
        r.pop('_last', None)
    return out


def run(start=None):
    init_start = start or '2008-01-01'
    names, caps = _enrich_maps()
    syms = _universe()
    _seeded = LONG_CACHE.exists() and any(LONG_CACHE.glob('*.parquet'))
    print(f"  대상 {len(syms)}종목 · 모드: {'증분 갱신(빠름)' if _seeded else f'최초 다운로드 {init_start}~ (느림, 1회만)'}")

    season, mdd, rets = [], [], []
    _cy = datetime.now().year

    def _one(sym):
        # ⚠️ 2026-09-10 — `sym.isdigit()` 만 보면 **끝에 영문이 붙은 한국 우선주**를
        #   놓친다. 00088K(한화3우B) · 00104K(CJ4우) · 00680K(미래에셋증권2우B) ·
        #   02826K(삼성물산우B) 네 종이 US 로 분류돼 **미국 상승 상위에 섞여 있었다.**
        #   시총도 원화를 달러로 읽어 $612,749M(612조)로 표시됐다.
        #   한국 종목코드는 6자리이고 마지막 한 자리만 영문일 수 있다(우선주·전환).
        mkt = 'KR' if _is_kr(sym) else 'US'
        close = _series_for(sym, mkt, init_start)
        if close is None or len(close) < 30:
            return None
        name = names.get(sym, sym)
        marcap = caps.get(sym)
        # 기간 수익률 (1·3·6·12개월 + YTD)
        def _p(nd):
            return round((close.iloc[-1] / close.iloc[-nd] - 1) * 100, 1) if len(close) > nd else None
        _cyc = close[close.index >= f'{_cy}-01-01']
        _ytd = round((close.iloc[-1] / _cyc.iloc[0] - 1) * 100, 1) if len(_cyc) > 1 else None
        r_entry = {'sym': sym, 'name': name, 'market': mkt, 'marcap': marcap,
                   'ret_1m': _p(21), 'ret_3m': _p(63), 'ret_6m': _p(126), 'ret_9m': _p(189),   # 9개월 = RS 가중(13·26·39·52주)용
                   'ret_12m': _p(252), 'ret_ytd': _ytd,
                   '_last': str(close.index[-1])[:10]}
        if len(close) < 250:
            return None, None, r_entry
        # 계절성
        mclose = close.resample('ME').last().dropna()
        mret = mclose.pct_change().dropna() * 100
        s_entry = None
        if len(mret) >= 24:
            bym = {}
            for mo in range(1, 13):
                v = mret[mret.index.month == mo]
                if len(v) >= 2:
                    bym[mo] = {'ret': round(float(v.mean()), 1),
                               'wr': round(float((v > 0).mean() * 100), 0), 'n': int(len(v))}
            if bym:
                s_entry = {'sym': sym, 'name': name, 'market': mkt, 'marcap': marcap, 'months': bym}
        # MDD
        cur = float(close.iloc[-1]); peak = float(close.cummax().iloc[-1])
        m_entry = {'sym': sym, 'name': name, 'market': mkt, 'marcap': marcap,
                   'mdd_all': round(_mdd(close), 1), 'mdd_1y': round(_mdd(close.tail(252)), 1),
                   'cur_dd': round((cur / peak - 1) * 100, 1), 'price': round(cur, 2),
                   'years': round(len(close) / 252, 1)}
        return s_entry, m_entry, r_entry

    done = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(_one, s) for s in syms]):
            done += 1
            if done % 200 == 0: print(f"\r  {done}/{len(syms)}", end='', flush=True)
            r = fut.result()
            if r:
                if r[0]: season.append(r[0])
                if r[1]: mdd.append(r[1])
                if r[2]: rets.append(r[2])
    print()

    SEASON_OUT.write_text(json.dumps({'date': datetime.now().strftime('%Y-%m-%d'),
        'history': f'{init_start}~', 'stocks': season}, ensure_ascii=False), encoding='utf-8')
    MDD_OUT.write_text(json.dumps({'date': datetime.now().strftime('%Y-%m-%d'),
        'stocks': mdd}, ensure_ascii=False), encoding='utf-8')
    Path('results/returns.json').write_text(json.dumps({'date': datetime.now().strftime('%Y-%m-%d'),
        'px': _px_basis(rets, __import__('kr_price').report()), 'stocks': rets}, ensure_ascii=False), encoding='utf-8')
    print(f"  ✅ 계절성 {len(season)} · MDD {len(mdd)} · 수익률 {len(rets)}종목 저장")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', default=None, help='장기 다운로드 시작일 (예: 2008-01-01)')
    args = ap.parse_args()
    run(args.start)
