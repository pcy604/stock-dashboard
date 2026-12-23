# -*- coding: utf-8 -*-
"""종목 리포트 내용 — 화면·PDF 가 함께 읽는 단 하나의 묶음.

collect(L, ctx, snap) : 종목 화면이 이미 계산한 값을 JSON 으로 모은다(새로 추정하지 않는다).
build(raw)            : 그 값에서 판정·시나리오 가격·규칙 문장을 만든다. 네트워크·화면 의존이 없다(테스트가 그대로 부른다).
그리기는 ui_report.py. 값이 없으면 문장도 만들지 않는다. 매수·매도 권유 문구는 BANNED 로 막는다."""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re

import pandas as pd

VERSION = '2026-12-23a'
ROOT = os.path.dirname(os.path.abspath(__file__))
BANNED = re.compile(r'(매수|매도)\s*(하세요|하십시오|추천|권유|의견|기회|적기|타이밍)|사야\s*(한다|합니다)|팔아야\s*(한다|합니다)|강력\s*매수|목표가\s*제시')


def num(v):
    try:
        v = float(v)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


# ── 1) 모으기 ─────────────────────────────────────────────────────────────
def _series(s, n=None):
    s = pd.to_numeric(s, errors='coerce').dropna()
    s = s.tail(n) if n else s
    return [[pd.Timestamp(d).strftime('%Y-%m-%d'), float(v)] for d, v in s.items()]


def _naive(s):
    s = s.copy()
    s.index = pd.to_datetime(s.index)
    if s.index.tz is not None:
        s.index = s.index.tz_localize(None)
    return s


def _frame(d):
    return json.loads(d.to_json(orient='records', force_ascii=False)) if isinstance(d, pd.DataFrame) and len(d) else []


def collect(L: dict, ctx: dict, snap: dict) -> dict:
    import stock_snapshot
    import stock_extras as sx
    sym, kr, info = L['sym8_clean'], bool(L['is_kr_sym']), L.get('info') or {}
    CMB = ctx['CMB']
    row = CMB.loc[sym] if CMB is not None and len(CMB) and sym in CMB.index else {}
    cl = _naive(pd.to_numeric(L['hist']['Close'], errors='coerce').dropna())
    rows, src = ctx['q_rows_long'](sym, kr)
    q = sx.quarterly_frame(rows)
    shares = num(L.get('_shn')) or num(info.get('sharesOutstanding'))
    bands = sx.multiple_band(cl, shares, q, 5) if shares else None
    ix = ctx['index_hist']('KS11' if kr else 'SPY', 400)
    ix = _naive(pd.to_numeric(ix.iloc[:, 0], errors='coerce').dropna()) if ix is not None and len(ix) else pd.Series(dtype=float)
    peers = []
    pr = ((snap.get('blocks') or {}).get('가격') or {}).get('peer_rank') or {}
    for c in list(dict.fromkeys([sym] + list(pr.get('peers') or [])[:7])):
        if CMB is not None and c in CMB.index:
            r = CMB.loc[c]
            peers.append({'sym': c, 'name': str(r.get('종목') or c), 'mcap_usd': num(r.get('_mc_usd')),
                          **{k: num(r.get(k)) for k in ('RS', '1개월(%)', '매출YoY(%)', '영업익YoY(%)', 'PER(배)')}})
    ret = cl.pct_change().tail(252).std()
    raw = {
        'v': VERSION, 'made': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'sym': sym, 'kr': kr,
        'name': str(row.get('종목') or snap.get('name') or sym), 'sector': str(row.get('_업종full') or row.get('업종') or info.get('industry') or ''),
        'price': float(cl.iloc[-1]), 'prev': float(cl.iloc[-2]) if len(cl) > 1 else None, 'price_date': cl.index[-1].strftime('%Y-%m-%d'),
        'hi52': float(cl.tail(252).max()), 'lo52': float(cl.tail(252).min()), 'ma200': float(cl.tail(200).mean()) if len(cl) >= 200 else None,
        'mcap': num(info.get('marketCap')), 'shares': shares, 'rs': num(row.get('RS')), 'vol': num(ret * 252 ** .5 * 100),
        'px_w': _series(cl.resample('W-FRI').last(), 262), 'ix_w': _series(ix.resample('W-FRI').last(), 54) if len(ix) else [],
        'ix_name': '코스피' if kr else 'S&P500 (SPY)', 'q_src': src,
        'q': [{'end': i.strftime('%Y-%m-%d'), **{k: num(v) for k, v in r.items()}} for i, r in q.iterrows()],
        'annual': [{k: r.get(k) for k in ('period', 'revenue', 'op_income', 'net_income', 'equity')} for r in (ctx['statements'](sym, kr, 'annual') or [])],
        'fest': L.get('_fest'), 'vb': L.get('_vb'), 'cons': L.get('_cons'), 'peg': num(L.get('_peg')),
        'bands': {k: {'kind': b['kind'], 'pct': b['pct'], 'now': b['now'], 'rank': b['rank'], 'n': b['n'], 'series': _series(b['series'])}
                  for k, b in (bands or {}).items() if k in ('pe', 'ps', 'pb')},
        'segs': _frame(L.get('_segdf')), 'seg_meta': L.get('_seg_meta'), 'one': L.get('_one'), 'card': L.get('_ai_card'),
        'eq': _frame(pd.DataFrame((L.get('_eq') or {}).get('rows') or [])), 'peers': peers, 'peer_label': pr.get('sector'), 'peer_n': pr.get('n'),
        'peer_rows': pr.get('rows'), 'snap': snap,
    }
    return json.loads(json.dumps(stock_snapshot._jsonable(raw), ensure_ascii=False, default=str))


def save(raw: dict, folder: str | None = None) -> str:
    folder = folder or os.path.join(ROOT, 'results', 'report')
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, f"{raw['sym']}.json")
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(raw, f, ensure_ascii=False)
    return p
