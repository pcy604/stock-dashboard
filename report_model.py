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

VERSION = '2026-12-23b'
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


def _size(c, row, sym, kr):
    """같은 시장에서 시총이 절반~2배인 회사들의 PER·PSR."""
    mc, same = num(row.get('_mc_usd')), c[c['시장'] == ('KR' if kr else 'US')]
    g = same[(same['_mc_usd'] >= mc / 2) & (same['_mc_usd'] <= mc * 2) & (same.index != sym)]
    with open(os.path.join(ROOT, 'results', 'fund_snapshot.json'), encoding='utf-8') as f:
        fs = json.load(f)['stocks']
    ps = {i: r['_mc_local'] / fs[i]['ttm_rev'] for i, r in g.iterrows() if (fs.get(i) or {}).get('ttm_rev')}
    return {'pe': [[str(r['종목']), num(r['PER(배)'])] for _, r in g.iterrows() if num(r['PER(배)'])], 'ps': [[str(g.loc[i, '종목']), num(v)] for i, v in ps.items() if v > 0]}


def _extra(L, ctx, sym, kr, row, q, name):
    """종목 화면에 있던 나머지 재료. 하나가 실패해도 나머지는 모으고, 실패는 'fail' 에 남긴다."""
    import analysis_checks as ac
    import report_events as ev
    out, fail = {}, {}

    def put(k, fn):
        try:
            out[k] = fn()
        except Exception as x:
            out[k], fail[k] = None, f'{type(x).__name__}: {str(x)[:80]}'
    cl = L.get('_cl')
    cl = _naive(pd.to_numeric(cl if cl is not None and len(cl) else L['hist']['Close'], errors='coerce').dropna())
    cl = cl[cl > 0]

    def cycle():
        ix = ctx['index_hist']('KS11' if kr else 'SPY', 7400)
        ix = _naive(pd.to_numeric(ix.iloc[:, 0], errors='coerce').dropna()) if ix is not None and len(ix) else pd.Series(dtype=float)
        rows = [{'end': i.strftime('%Y-%m-%d'), **{k: num(v) for k, v in r.items()}} for i, r in q.iterrows()]
        lg = ev.facts(ev.legs(cl), cl, ix, rows)
        out['news'] = ev.news(name, kr, ev.biggest(lg))
        return lg
    put('cycle', cycle)
    put('px_l', lambda: _series(cl.resample('W-FRI').last()))

    put('size', lambda: _size(ctx['CMB'], row, sym, kr))
    put('stm', lambda: [{k: num(r.get(k)) if k != 'period' else r.get(k) for k in ('period', 'revenue', 'gross', 'op_income', 'net_income', 'op_cf', 'capex')} for r in (ctx['statements'](sym, kr, 'quarter') or [])[:8]])
    put('stm_a', lambda: [{k: num(r.get(k)) if k != 'period' else r.get(k) for k in ('period', 'revenue', 'net_income', 'op_cf', 'capex')} for r in (ctx['statements'](sym, kr, 'annual') or [])[:5]])
    ed = L.get('_ed') or {}
    put('eps_trend', lambda: json.loads(ed['eps_trend'].to_json(orient='index')) if ed.get('eps_trend') is not None else None)
    put('eps_rev', lambda: json.loads(ed['eps_revisions'].to_json(orient='index')) if ed.get('eps_revisions') is not None else None)
    put('profile', lambda: {k: v for k, v in (ctx['profile'](sym, kr) or {}).items() if k in ('website', 'edgar_url', 'form4_url', 'dart_url')})

    def people():
        import report_people as P
        return P.kr(sym) if kr else P.us(sym, (ctx['profile'](sym, kr) or {}).get('officers'))
    put('people', people)

    def places():
        with open(os.path.join(ROOT, 'results', 'fund_snapshot.json'), encoding='utf-8') as f:
            fs = json.load(f)
        mc = float(cl.iloc[-1]) * num(L['_shn']) if num(L.get('_shn')) else None
        return dict(ranks(ctx['CMB'], fs['stocks'], sym, 'KR' if kr else 'US', mc), date=fs['date'])
    put('ranks', places)
    put('debt', lambda: num((L.get('info') or {}).get('totalDebt')))
    put('cash', lambda: num((L.get('info') or {}).get('totalCash')))
    if kr:
        def flow():
            d = ctx['krx_flow']()
            d = d[d['sym'] == sym]
            return {k: [[str(a), num(b)] for a, b in zip(x['date'], x['value'])] for k, x in d.sort_values('date').groupby('kind')}
        put('krx', flow)
        put('inv', lambda: ctx['kr_inv'](sym))
        put('dil', lambda: {k: v for k, v in ac.summarize_dilution(ctx['dilution'](sym)['terms'], shares_out=num(L.get('_shn')), price=float(cl.iloc[-1])).items() if k != 'rows'})

    def insider():
        rows = ctx['insiders'](sym) if kr else ctx['form4'](sym)
        cut = (cl.index[-1] - pd.Timedelta(days=365)).strftime('%Y-%m-%d')
        g = {'n': len(rows or []), 'buy': 0.0, 'sell': 0.0, 'plan': 0.0, 'buyers': set(), 'sellers': set(), 'asof': None}
        for x in rows or []:
            d = str(x.get('date') or '')
            d = f'{d[:4]}-{d[4:6]}-{d[6:8]}' if re.fullmatch(r'\d{8}', d) else d[:10]
            if d < cut:
                continue
            if kr:
                ch, who = num(x.get('change')), x.get('name')
                side, amt = ('buy' if (ch or 0) > 0 else 'sell' if (ch or 0) < 0 else None), abs(ch or 0) * (ev._at(cl, d) or 0)
            else:
                side, who = {'P': 'buy', 'S': 'sell'}.get(x.get('code')), x.get('owner')
                amt = (num(x.get('shares')) or 0) * (num(x.get('price')) or 0)
            if side:
                g[side] += amt
                g[side + 'ers'].add(who)
                g['plan'] += amt if side == 'sell' and x.get('plan_10b5_1') else 0
                g['asof'] = max(g['asof'] or d, d)
        return dict(g, buyers=len(g['buyers']), sellers=len(g['sellers']))
    put('insider', insider)

    def tech():
        """차트 위치 — 50·200일 평균과의 거리, 최근 5일 거래량이 그 앞 60일 평균의 몇 배인가."""
        v = pd.to_numeric(L['hist'].get('Volume'), errors='coerce').dropna() if L['hist'].get('Volume') is not None else []
        ma = lambda n: (float(cl.iloc[-1]) / float(cl.iloc[-n:].mean()) - 1) * 100 if len(cl) >= n else None
        return {'d50': ma(50), 'd200': ma(200), 'vol': float(v.iloc[-5:].mean() / v.iloc[-65:-5].mean()) if len(v) >= 65 and v.iloc[-65:-5].mean() > 0 else None}
    put('tech', tech)

    def weekly():
        with open(os.path.join(ROOT, 'results', 'weekly_top.json'), encoding='utf-8') as f:
            w = json.load(f)
        g = w['KR' if kr else 'US']
        return {'asof': w['weeks'][-1], 'weeks': len(w['weeks']), 'n': g['n'], 'v': g['stocks'].get(sym), 'top20': [d for d, x in g['top20'].items() if sym in x]}
    put('weekly', weekly)

    def payback():
        """최근 4개 분기에 자사주 매입과 배당으로 쓴 돈. 4개 분기가 다 있는 항목만."""
        import yfinance as yf
        d = yf.Ticker((L.get('info') or {}).get('symbol') or (sym + '.KS' if kr else sym)).quarterly_cashflow
        g = lambda *ks: next((float(-d.loc[k].iloc[:4].sum()) for k in ks if k in d.index and d.loc[k].iloc[:4].notna().sum() == 4), None)
        return {'buy': g('Repurchase Of Capital Stock'), 'div': g('Cash Dividends Paid', 'Common Stock Dividend Paid'), 'end': str(d.columns[0])[:10]}
    put('payback', payback)
    return dict(out, fail=fail)


AXES = (('size', '덩치', '큰 순'), ('grow', '매출 성장', '빠른 순'), ('margin', '영업이익률', '높은 순'), ('cheap', '가격', '싼 순'), ('rs', '주가 힘', '강한 순'))


def ranks(base, fund: dict, sym: str, market: str, mcap=None) -> dict:
    """같은 시장의 회사를 100곳으로 줄였을 때 몇 등인가(1 = 가장 앞). 값이 없는 회사는 그 항목에서 뺀다.
    mcap = 리포트에 적은 가격 × 주식수 — 시총과 PER 등수를 본문 숫자와 같은 값으로 매긴다."""
    d = base[base['시장'] == market]
    fr = pd.DataFrame({k: [num((fund.get(i) or {}).get(k)) for i in d.index] for k in ('ttm_rev', 'ttm_op', 'ttm_ni')}, index=d.index, dtype=float)
    mc = pd.to_numeric(d['_mc_local'], errors='coerce').astype(float)
    if mcap and sym in mc.index:
        mc[sym] = mcap
    val = {'size': mc, 'grow': d['매출YoY(%)'], 'margin': (fr['ttm_op'] / fr['ttm_rev'] * 100).where(fr['ttm_rev'] > 0), 'cheap': (mc / fr['ttm_ni']).where(fr['ttm_ni'] > 0), 'rs': d['RS']}
    out = {}
    for k, s in val.items():
        s = pd.to_numeric(s, errors='coerce').dropna()
        v = num(s.get(sym))
        ahead = None if v is None else int((s < v).sum() if k == 'cheap' else (s > v).sum())
        out[k] = {'v': v, 'n': len(s), 'place': None if v is None else math.ceil((ahead + 1) / len(s) * 100)}
    return out


def collect(L: dict, ctx: dict, snap: dict, extra: bool = True) -> dict:
    """extra=False 는 화면의 8칸용 — 따로 접속하는 재료(수급·공시·경영진…)를 모으지 않는다."""
    import stock_snapshot
    import stock_extras as sx
    sym, kr, info = L['sym8_clean'], bool(L['is_kr_sym']), L.get('info') or {}
    CMB = ctx['CMB']
    row = CMB.loc[sym] if CMB is not None and len(CMB) and sym in CMB.index else {}
    cl = _naive(pd.to_numeric(L['hist']['Close'], errors='coerce').dropna())
    rows, src = ctx['q_rows_long'](sym, kr)
    q = sx.quarterly_frame(rows)
    shares = num(L.get('_shn')) or num(info.get('sharesOutstanding'))
    qb = q.copy()
    if 'equity' in qb:                                      # 옛 자본은 연말 값만 있다 — 다음 값이 나올 때까지(최대 1년) 마지막으로 알려진 값을 쓴다
        qb['equity'] = qb['equity'].ffill(limit=4)
    bands = sx.multiple_band(cl, shares, qb, 5) if shares else None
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
    if extra:
        raw['ex'] = _extra(L, ctx, sym, kr, row, q, raw['name'])
    else:
        try:
            raw['ex'] = {'size': _size(ctx['CMB'], row, sym, kr)}
        except Exception:
            raw['ex'] = {}
    return json.loads(json.dumps(stock_snapshot._jsonable(raw), ensure_ascii=False, default=str))


def save(raw: dict, folder: str | None = None) -> str:
    folder = folder or os.path.join(ROOT, 'results', 'report')
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, f"{raw['sym']}.json")
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(raw, f, ensure_ascii=False)
    return p


# ── 2) 가격표 — 이익 × 배수 ─────────────────────────────────────────────────
MIN_MONTHS, MIN_SIZE, CUT = 36, 5, .7
_MUL = {'pe': 'PER', 'pb': 'PBR', 'ps': 'PSR'}


def ttm(raw, k, back=0):
    """최근 4개 분기 합(back 분기 전 기준). 하나라도 비면 None."""
    q = raw.get('q') or []
    v = [num(r.get(k)) for r in (q[-4 - back:-back] if back else q[-4:])]
    return sum(v) if len(v) == 4 and None not in v else None


def hist_kind(raw):
    """자기 과거와 비교할 배수 — 경기순환은 PBR, 흑자는 PER, 적자는 PSR."""
    b, ni = raw.get('bands') or {}, ttm(raw, 'net_income')
    cyc = bool(((raw.get('snap') or {}).get('type') or {}).get('cyclical'))
    k = 'pb' if cyc and b.get('pb') else 'pe' if (ni or 0) > 0 and not cyc else 'ps'
    return k if (b.get(k) or {}).get('n') else None


def size_mult(raw, kind):
    """같은 시장에서 시총이 절반~2배인 회사들의 배수 중간값. 5곳이 안 되면 값을 내지 않는다."""
    x = [[n, v] for n, v in (((raw.get('ex') or {}).get('size') or {}).get(kind) or []) if num(v)]
    v = sorted(b for _, b in x)
    n = len(v)
    return {'n': n, 'names': [short_name(a) for a, _ in x], 'med': None if n < MIN_SIZE else v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2}


def grid(raw: dict) -> dict:
    """'이익이 이만큼이고 시장이 이 배수를 주면 주가는 얼마' — 어느 칸이 맞다고 말하지 않는다. 자기 과거 배수는 쓰지 않는다."""
    price, vb = num(raw.get('price')), raw.get('vb') or {}
    ni, rv, sh = ttm(raw, 'net_income'), ttm(raw, 'revenue'), num(raw.get('shares'))
    if not price or not sh or ni is None:
        return {'ok': False, 'why': '최근 4개 분기 실적이 다 있지 않음'}
    kind = 'pe' if ni > 0 else 'ps'
    base = (ni if kind == 'pe' else rv or 0) / sh
    if base <= 0:
        return {'ok': False, 'why': '최근 1년 매출이 없어 계산할 수 없음', 'kind': kind}
    f = raw.get('fest') or {}
    fwd = num(vb.get('eps_12mf')) if kind == 'pe' else (num(f.get('revenue_1y')) or 0) / sh or None
    fwd = fwd if fwd and fwd > 0 else None
    now, sz, word = price / base, size_mult(raw, kind), '이익' if kind == 'pe' else '매출'
    # 매출 배수(PSR)는 이익률이 다른 업종끼리 견줄 수 없어 가격으로 바꾸지 않는다(문장으로만 보여 준다)
    cols = [{'k': '지금보다 30% 낮게', 'm': now * CUT}, {'k': '지금 그대로', 'm': now}, {'k': '비슷한 덩치 중간값', 'm': sz['med'] if kind == 'pe' else None}]
    rows = [{'k': f'{word}이 지금의 절반', 'base': base / 2}, {'k': f'{word}이 지금 그대로', 'base': base}, {'k': '증권사 전망대로', 'base': fwd}]
    for x in rows:
        x['cells'] = [x['base'] * c['m'] if x['base'] and c['m'] else None for c in cols]
    rows[1]['cells'][1] = price
    return {'ok': True, 'kind': kind, 'mult': _MUL[kind], 'word': word, 'cols': cols, 'rows': rows, 'now': now, 'size': sz,
            'why': '흑자 기업이라 이익과 PER로 계산' if kind == 'pe' else '최근 1년이 적자라 이익 대신 매출과 PSR로 계산'}


def split_move(raw):
    """1년 주가 변화 = 이익(적자면 매출) 변화 × 배수 변화. 그 날짜에 이미 알려진 실적만 쓴다(분기 끝 45일 뒤)."""
    s, q = raw.get('px_w') or [], raw.get('q') or []
    if len(s) < 53 or len(q) < 5:
        return None
    d0, p0 = s[-53]
    known = lambda d: [r for r in q if pd.Timestamp(r['end']) + pd.Timedelta(days=45) <= pd.Timestamp(d)]
    for k, lab in (('net_income', '이익'), ('revenue', '매출')):
        a, b = ttm({'q': known(d0)}, k), ttm(raw, k)
        if a and b and a > 0 and b > 0:
            pr, er = raw['price'] / p0, b / a
            return {'k': k, 'lab': lab, 'px': (pr - 1) * 100, 'e': (er - 1) * 100, 'm': (pr / er - 1) * 100, 'since': d0, 'mult': 'PER' if k == 'net_income' else 'PSR'}
    return None


def move_words(px_chg, e_chg):
    """주가 변화와 이익 변화를 견줘 한 문장."""
    m = ((1 + px_chg / 100) / (1 + e_chg / 100) - 1) * 100
    flat = abs(e_chg) < 5
    if px_chg >= 0:
        return '이익은 거의 그대로인데 기대가 커졌다' if flat else '이익은 줄었는데 기대가 커졌다' if e_chg < 0 else '이익이 늘고 기대도 커졌다' if m > 10 else '이익이 는 만큼 올랐다' if m >= -10 else '이익이 는 것보다 덜 올랐다'
    return '이익은 거의 그대로인데 기대가 꺾였다' if flat else '이익은 늘었는데 기대가 꺾였다' if e_chg > 0 else '이익도 기대도 함께 내렸다' if m < -10 else '이익이 준 만큼 내렸다' if m <= 10 else '이익이 준 것보다 덜 내렸다'


def surprise(raw):
    """최근 4번의 실적 발표가 증권사 예상보다 좋았나."""
    x = [r for r in (raw.get('eq') or [])[:4] if r.get('판정') in ('상회', '하회', '부합')]
    if not x:
        return None
    return {'n': len(x), 'beat': sum(r['판정'] == '상회' for r in x), 'last': num(x[0].get('EPS 차이(%)')), 'last_q': x[0].get('분기'),
            'rows': [{'q': r['분기'], 'eps': num(r.get('EPS')), 'est': num(r.get('EPS 컨센서스')), 'gap': num(r.get('EPS 차이(%)')), 'rev': num(r.get('매출 차이(%)'))} for r in x]}


def cash(raw):
    """영업으로 번 현금 − 설비투자 = 남는 현금(최근 4개 분기, 분기가 비면 최근 연도). 마이너스면 가진 현금으로 몇 년 버티나."""
    ex = raw.get('ex') or {}
    qs = [r for r in (ex.get('stm') or [])[:4]]
    src, x = '최근 4개 분기', None
    if len(qs) == 4 and all(num(r.get('op_cf')) is not None and num(r.get('capex')) is not None for r in qs):
        x = [sum(num(r.get(k)) or 0 for r in qs) for k in ('op_cf', 'capex', 'net_income', 'revenue')]
    else:
        a = next((r for r in ex.get('stm_a') or [] if num(r.get('op_cf')) is not None and num(r.get('capex')) is not None), None)
        if not a:
            return None
        src, x = f"{a['period']} 연간", [num(a.get(k)) for k in ('op_cf', 'capex', 'net_income', 'revenue')]
    op, cx, ni, rev = x
    cx = -abs(cx)
    free, have = op + cx, num(ex.get('cash'))
    return {'src': src, 'op': op, 'capex': cx, 'free': free, 'ni': ni, 'rev': rev, 'have': have, 'years': have / -free if have and free < 0 else None}


# ── 3) 숫자 → 문장 ─────────────────────────────────────────────────────────
def won(v, kr, d=1):
    v = num(v)
    if v is None:
        return '-'
    s, a = ('-' if v < 0 else ''), abs(v)
    if kr:
        return f"{s}{a / 1e12:,.{d}f}조원" if a >= 1e12 else f"{s}{a / 1e8:,.0f}억원"
    return f"{s}{a / 1e8:,.0f}억달러" if a >= 1e10 else f"{s}{a / 1e8:,.1f}억달러" if a >= 1e8 else f"{s}{a / 1e4:,.0f}만달러"


def px(v, kr):
    v = num(v)
    return '-' if v is None else (f"{v:,.0f}원" if kr else f"${v:,.2f}")


def pct(v, d=0, sign=True):
    v = num(v)
    return '-' if v is None else f"{v:{'+' if sign else ''},.{d}f}%"


def _yoy(a, b):
    return (a / b - 1) * 100 if a is not None and b and b > 0 else None


def _josa(word, a, b):
    """받침 있으면 a, 없으면 b."""
    c = str(word)[-1]
    return word + (a if '가' <= c <= '힣' and (ord(c) - 0xAC00) % 28 else b)


def quarters(raw, n=8):
    q = raw.get('q') or []
    out = []
    for i, r in enumerate(q):
        rev, op = num(r.get('revenue')), num(r.get('op_income'))
        p = q[i - 4] if i >= 4 else {}
        same = i >= 4 and 350 <= (pd.Timestamp(r['end']) - pd.Timestamp(p['end'])).days <= 380
        d = pd.Timestamp(r['end'])
        out.append({'lab': f"{d.year % 100}.{(d.month - 1) // 3 + 1}Q" if raw['kr'] else f"{d.year % 100}.{d.month:02d}", 'end': r['end'], 'rev': rev, 'op': op,
                    'ni': num(r.get('net_income')), 'opm': op / rev * 100 if op is not None and rev else None,
                    'rev_yoy': _yoy(rev, num(p.get('revenue'))) if same else None, 'op_yoy': _yoy(op, num(p.get('op_income'))) if same else None,
                    'opm_prev': (num(p.get('op_income')) / num(p.get('revenue')) * 100) if same and num(p.get('revenue')) and num(p.get('op_income')) is not None else None})
    return out[-n:]


def ni_gap(raw):
    """최근 분기 순이익이 영업이익과 크게 다르면 알린다 — 영업 밖 손익이 크면 PER 이 흔들린다."""
    l = (quarters(raw) or [{}])[-1]
    op, ni = l.get('op'), l.get('ni')
    if not op or op <= 0 or ni is None or .55 <= ni / op <= 1.1:
        return None
    return f"최근 분기 순이익은 {won(ni, raw['kr'])}으로 영업이익({won(op, raw['kr'])})과 차이가 크다. 영업 밖 손익이나 세금이 크다는 뜻이라 PER은 조심해서 읽어야 한다."


def ret_1y(raw):
    s, i = raw.get('px_w') or [], raw.get('ix_w') or []
    f = lambda x: (x[-1][1] / x[-53][1] - 1) * 100 if len(x) >= 53 else None
    return f(s), f(i)


def outlook(raw):
    """올해·내년 전망(이익) — 미국은 순이익(주당), 한국은 영업이익 우선."""
    f, kr = raw.get('fest') or {}, raw['kr']
    for k, lab in (('op_income', '영업이익'), ('net_income', '순이익'), ('eps', '주당 이익')) if kr else (('eps', '주당 이익'), ('net_income', '순이익')):
        a, b = num(f.get(f'{k}_0y')), num(f.get(f'{k}_1y'))
        if a is not None and b is not None:
            return {'k': k, 'lab': lab, 'y0': a, 'y1': b, 'g': _yoy(b, a)}
    return None


def revision(raw):
    """내년 추정치가 얼마나 움직였나 — 스냅샷 '내년 추정치 흐름' 카드의 선."""
    try:
        sp = raw['snap']['blocks']['이익 방향']['cards'][1]['spark']
        y = [v for v in sp['y'] if v is not None]
        return {'y': sp['y'], 'x': sp.get('x'), 'chg': _yoy(y[-1], y[0]), 'n': len(y)} if len(y) >= 3 else None
    except (KeyError, IndexError, TypeError):
        return None


def points(raw):
    """핵심 포인트 최대 3개 = 실적 · 전망 · 가격. 재료가 없는 자리는 주가 흐름으로 채우고, 그것도 없으면 비운다."""
    kr, out = raw['kr'], []
    qs = quarters(raw)
    l = qs[-1] if qs else None
    if l and l['rev'] is not None:
        if l['rev_yoy'] is not None:
            up = l['rev_yoy'] >= 0
            t = '매출이 1년 전과 비슷하다' if abs(l['rev_yoy']) < 1 else f"매출이 1년 전보다 {abs(l['rev_yoy']):,.0f}% {'늘었다' if up else '줄었다'}"
        else:
            t = f"최근 분기 매출은 {won(l['rev'], kr)}이다"
        d = f"최근 분기({l['lab']}) 매출 {won(l['rev'], kr)}"
        if l['op'] is not None:
            d += f", {'영업이익' if l['op'] >= 0 else '영업손실'} {won(abs(l['op']), kr)}"
            if l['opm'] is not None and l['opm_prev'] is not None and abs(l['opm_prev']) < 200:
                d += f". 영업이익률은 1년 전 {l['opm_prev']:.1f}%에서 {l['opm']:.1f}%로 {'올랐다' if l['opm'] >= l['opm_prev'] else '내렸다'}"
            elif l['opm'] is not None:
                d += f". 영업이익률은 {l['opm']:.1f}%다"
        out.append({'k': '실적', 't': t, 'd': d + '.'})
    o, rv = outlook(raw), revision(raw)
    if o and o['g'] is not None:
        val = (lambda v: won(v, kr)) if o['k'] != 'eps' else (lambda v: px(v, kr))
        t = f"증권사들은 내년 {o['lab']}이 {abs(o['g']):,.0f}% {'늘' if o['g'] >= 0 else '줄'} 것으로 본다".replace('줄 것', '줄어들 것').replace('늘 것', '늘어날 것')
        d = f"올해 {val(o['y0'])} → 내년 {val(o['y1'])}"
        if rv and rv['chg'] is not None:
            d += f". 내년 추정치는 최근 {'90일' if not kr else '기록 구간'} 동안 {pct(rv['chg'], 1)} 움직였다"
        out.append({'k': '전망', 't': t, 'd': d + '.'})
    sp = split_move(raw)
    if sp:
        t = f"주가는 1년 새 {abs(sp['px']):,.0f}% {'올랐다' if sp['px'] >= 0 else '내렸다'}. {move_words(sp['px'], sp['e']).replace('이익', sp['lab'])}"
        out.append({'k': '가격', 't': t, 'd': f"주가 {pct(sp['px'])} = {sp['lab']} {pct(sp['e'])} × {sp['mult']} {pct(sp['m'])}. {sp['lab']}은 그때 공시된 최근 1년 합계로 비교했다."})
    a, i = ret_1y(raw)
    if len(out) < 3 and a is not None:
        d = f"52주 최고가보다 {abs((raw['price'] / raw['hi52'] - 1) * 100):.0f}% 낮고, 최저가보다 {(raw['price'] / raw['lo52'] - 1) * 100:,.0f}% 높다"
        t = f"주가는 1년 새 {abs(a):,.0f}% {'올랐다' if a >= 0 else '내렸다'}" + (f"({raw['ix_name'].split(' ')[0]} {pct(i)})" if i is not None else '')
        if sp:                                             # 바로 위 문장이 이미 1년 등락을 말했다 — 되풀이하지 않는다
            t = f"52주 최고가보다 {abs((raw['price'] / raw['hi52'] - 1) * 100):.0f}% 낮다"
            d = f"최저가보다는 {(raw['price'] / raw['lo52'] - 1) * 100:,.0f}% 높다" + (f". 같은 1년 동안 {raw['ix_name'].split(' ')[0]}는 {pct(i)}였다" if i is not None else '')
        out.append({'k': '주가', 't': t, 'd': d + '.'})
    return out[:3]


def sides(raw):
    """좋게 보는 이유 / 나쁘게 보는 이유 — 기준을 넘은 숫자만. (무게, 제목, 근거)"""
    kr, g, b = raw['kr'], [], []
    qs = quarters(raw, 12)
    l = qs[-1] if qs else {}
    if l.get('opm') is not None and len([x for x in qs if x['opm'] is not None]) >= 6:
        avg = sum(x['opm'] for x in qs[:-1] if x['opm'] is not None) / len([x for x in qs[:-1] if x['opm'] is not None])
        if l['opm'] - avg >= 3 and l['opm'] > 0:
            g.append((l['opm'] - avg, '남기는 돈이 늘고 있다', f"영업이익률 {l['opm']:.1f}%"))
        elif avg - l['opm'] >= 3:
            b.append((avg - l['opm'], '이익률이 예전만 못하다', f"영업이익률 {l['opm']:.1f}%, 지난 분기들 평균 {avg:.1f}%"))
        if avg < -20 < l['opm'] and l['opm'] - avg >= 3:
            g[-1:] = [(l['opm'] - avg, '적자 구간을 벗어나고 있다', f"최근 분기 영업이익률 {l['opm']:.1f}%")] if l['opm'] > 0 else g[-1:]
    ni4 = [x['ni'] for x in qs[-4:]]
    if len(ni4) == 4 and None not in ni4 and sum(ni4) <= 0:
        b.append((60, '1년을 합치면 아직 적자다', f"최근 4개 분기 순손실 {won(abs(sum(ni4)), kr)}"))
    revs = [x['rev'] for x in qs[-4:]]
    if len(revs) == 4 and None not in revs and min(revs) > 0 and max(revs) / min(revs) >= 3:
        b.append((55, '분기마다 매출이 크게 출렁인다', f"최근 4개 분기 중 가장 큰 매출이 가장 작은 매출의 {max(revs) / min(revs):.0f}배"))
    rs, rv, peg = num(raw.get('rs')), revision(raw), num(raw.get('peg'))
    if rs is not None and rs >= 80:
        g.append((rs - 60, '주가 힘이 시장 상위권이다', f"RS {rs:.0f}(시장 종목의 {rs:.0f}%보다 강함)"))
    elif rs is not None and rs <= 40:
        b.append((60 - rs, '주가 힘이 약하다', f"RS {rs:.0f}(시장 종목의 {100 - rs:.0f}%보다 약함)"))
    if rv and rv['chg'] is not None and abs(rv['chg']) >= 3:
        (g if rv['chg'] > 0 else b).append((20 + abs(rv['chg']), f"이익 추정치가 {'올라가고' if rv['chg'] > 0 else '내려가고'} 있다", f"내년 추정치 {pct(rv['chg'], 1)}"))
    if peg and 0 < peg < 1:
        g.append((25, '성장에 비해 배수가 낮다', f"PEG {peg:.2f}(1보다 낮으면 성장 대비 싼 편)"))
    elif peg and peg > 2:
        b.append((25, '성장에 비해 배수가 높다', f"PEG {peg:.2f}"))
    vol = num(raw.get('vol'))
    if vol and vol >= 60:
        b.append((vol / 3, '하루하루 움직임이 크다', f"연 변동성 {vol:.0f}%"))
    ma = num(raw.get('ma200'))
    if ma and raw['price'] / ma >= 1.6:
        b.append((24, '짧은 기간에 많이 올랐다', f"200일 평균보다 {pct((raw['price'] / ma - 1) * 100)}"))
    for r in (((raw['snap'].get('blocks') or {}).get('깨지는 조건·촉매') or {}).get('detail') or []):
        if r.get('state') == 'warn' and r.get('grp') == '보유 리스크' and r['name'] in ('부채 부담', '잠재 희석', '사업 집중'):
            b.append((30, {'부채 부담': '빚이 많다', '잠재 희석': '주식 수가 늘어날 수 있다', '사업 집중': '한 사업에 기대고 있다'}[r['name']], r['detail']))
    pick = lambda xs: [{'t': t, 'd': d + '.'} for _, t, d in sorted(xs, key=lambda x: -x[0])[:3]]
    return pick(g), pick(b)


def annual(raw):
    f, kr = raw.get('fest') or {}, raw['kr']
    a = [r for r in (raw.get('annual') or []) if num(r.get('revenue'))][:3][::-1]
    cols, est = [str(r['period']).replace('.12', '') for r in a], []
    rows = {'매출': [num(r['revenue']) for r in a], '영업이익': [num(r.get('op_income')) for r in a], '순이익': [num(r.get('net_income')) for r in a]}
    for k, lab in (('0y', '올해 전망'), ('1y', '내년 전망')):
        v = [num(f.get(f'{x}_{k}')) or None for x in ('revenue', 'op_income', 'net_income')]        # 전망 0 = 자료 없음
        if any(v):
            cols.append(lab)
            est.append(len(cols) - 1)
            for key, x in zip(rows, v):
                rows[key].append(x)
    opm = [o / r * 100 if o is not None and r else None for o, r in zip(rows['영업이익'], rows['매출'])]
    return {'cols': cols, 'est': est, 'rows': rows, 'opm': opm}


BREAKS = {'RS 70': '주가 힘(RS)이 70 아래로 내려감', '52주 고점': '52주 최고가보다 20% 넘게 떨어짐', '컨센서스': '증권사 이익 추정치가 내려감', '소속 지수': '시장 지수가 5주 평균 아래로 내려감'}


def _break(r):
    return dict(r, name=next((v for k, v in BREAKS.items() if r['name'].startswith(k)), r['name']), detail=str(r.get('detail') or '').removeprefix('지금 '))


def date_label(raw):
    """장이 끝나기 전에 만든 리포트의 가격을 '종가'라고 적지 않는다(한국 15:30 · 미국 16시 마감, 여유 있게 UTC 7시·21시)."""
    d, made = raw['price_date'], str(raw.get('made') or '')
    live = made[:10] == d and int(made[11:13] or 0) < (7 if raw['kr'] else 21)
    return f"{d} {'장중 가격' if live else '종가'} 기준"


def headline(raw):
    """쓴 글이 없는 종목의 결론 한 줄 — 실적과 주가가 같은 방향인지 엇갈리는지."""
    qs, (r1, _) = quarters(raw), ret_1y(raw)
    l = qs[-1] if qs else {}
    y, dd = l.get('rev_yoy'), (raw['price'] / raw['hi52'] - 1) * 100
    ni = [x['ni'] for x in qs[-4:]]
    loss = len(ni) == 4 and None not in ni and sum(ni) <= 0
    if loss:
        return '영업이익은 흑자로 돌아섰지만 1년을 합치면 아직 적자' if (l.get('op') or 0) > 0 else '아직 적자, 매출이 비용을 따라잡는지가 관건'
    if y is None:
        return f"52주 최고가보다 {abs(dd):.0f}% 낮은 자리, 실적 비교 자료는 부족" if dd <= -5 else '52주 최고가 근처, 실적 비교 자료는 부족'
    if dd <= -20:
        return f"매출은 {y:,.0f}% 늘었는데 주가는 최고가보다 {abs(dd):.0f}% 낮다" if y >= 5 else f"매출은 제자리이거나 줄고, 주가는 최고가보다 {abs(dd):.0f}% 낮다"
    if y >= 5:
        return '실적과 주가가 같이 오르고 있다' if (r1 or 0) > 0 else '매출은 늘었는데 주가는 1년 전보다 낮다'
    return '매출은 제자리이거나 줄었는데 주가는 올랐다' if (r1 or 0) > 10 else '실적도 주가도 큰 변화가 없다'


def axes(raw, cards, sc):
    """판정 3칸 — 이익 방향·수급은 종목 화면의 판정 그대로, 가격 수준은 자기 과거와 비슷한 덩치 회사 둘 다와 비교."""
    if len(cards) < 4:
        return []
    qs, out = quarters(raw), []
    l = qs[-1] if qs else {}
    peak = '천장권' in str(cards[0].get('sub'))
    rv = revision(raw)
    d = ('이익률이 자기 기록에서 가장 높은 구간. 더 오를 수 있는지가 관건' if peak else
         f"내년 이익 추정치 {pct(rv['chg'], 1)}" if rv and rv['chg'] is not None else f"최근 분기 매출 {pct(l.get('rev_yoy'))}, 1년 전 대비" if l.get('rev_yoy') is not None else '판단할 숫자가 부족')
    out.append({'l': '이익 방향', 'v': cards[0]['value'] if cards[0]['value'] != '-' else '판단 불가', 'd': d, 'tone': cards[0]['tone']})
    k, mine, near, why = hist_kind(raw), None, None, []
    b = (raw.get('bands') or {}).get(k) or {}
    lv = lambda lo, hi: 0 if lo else 2 if hi else 1
    if (b.get('n') or 0) >= MIN_MONTHS:
        mine = lv(b['rank'] <= 25, b['rank'] >= 75)
        why.append(f"{_MUL[k]} {b['now']:.1f}배, 지난 {round(b['n'] / 12)}년의 {b['rank']:.0f}%보다 비쌈")
    if sc.get('ok') and sc['size']['med']:
        r = sc['now'] / sc['size']['med']
        near = lv(r <= .8, r >= 1.25)
        why.append(f"비슷한 덩치 중간값은 {sc['mult']} {sc['size']['med']:.1f}배" + ('' if k == sc['kind'] and mine is not None else f"(이 회사 {sc['now']:.1f}배)"))
    got = [x for x in (mine, near) if x is not None]
    if got:
        lab = '엇갈림' if len(set(got)) > 1 else ('낮은 편', '중간', '높은 편')[got[0]]
        out.append({'l': '가격 수준', 'v': lab, 'd': ', '.join(why), 'tone': 'mid' if len(set(got)) > 1 else ('good', 'mid', 'bad')[got[0]]})
    else:
        out.append({'l': '가격 수준', 'v': '판단 불가', 'd': '비교할 과거 기록이 3년이 안 되고, 비슷한 덩치 회사도 부족', 'tone': 'na'})
    s, i, rs = raw.get('px_w') or [], raw.get('ix_w') or [], num(raw.get('rs'))
    f = lambda x: x[-1][1] / x[-14][1] - 1
    rel = ((1 + f(s)) / (1 + f(i)) - 1) * 100 if len(s) >= 14 and len(i) >= 14 else None
    out.append({'l': '수급 (주가 힘)', 'v': cards[3]['value'] if cards[3]['value'] != '-' else '판단 불가', 'tone': cards[3]['tone'],
                'd': ', '.join(x for x in (f"RS {rs:.0f}" if rs is not None else '', f"최근 13주 지수 대비 {rel:+.0f}%" if rel is not None else '') if x) or '판단할 숫자가 부족'})
    return out


def proof(raw):
    """이야기를 숫자가 따라오고 있나 / 아직 안 풀린 숫자는 — 있는 자료로 확인되는 것만."""
    kr, ok, op = raw['kr'], [], []
    l, c, sp, ni = (quarters(raw) or [{}])[-1], cash(raw), surprise(raw), ttm(raw, 'net_income')
    if l.get('rev_yoy') is not None:
        (ok if l['rev_yoy'] >= 10 else op).append(('매출', f"최근 분기 {pct(l['rev_yoy'])}, 1년 전 대비"))
    if l.get('opm') is not None and l.get('opm_prev') is not None and abs(l['opm_prev']) < 200:
        (ok if l['opm'] > l['opm_prev'] and l['opm'] > 0 else op).append(('영업이익률', f"{l['opm_prev']:.1f}% → {l['opm']:.1f}%"))
    if c:
        t = f"{c['src']} {won(c['free'], kr)} (영업으로 번 현금 {won(c['op'], kr)}, 설비투자 {won(abs(c['capex']), kr)})"
        (ok if c['free'] > 0 else op).append(('설비투자 뒤 남는 현금', t))
        if c['ni'] and c['ni'] > 0 and c['op'] / c['ni'] < .7:
            op.append(('이익이 현금으로 덜 들어온다', f"순이익 {won(c['ni'], kr)} 중 영업 현금은 {won(c['op'], kr)}"))
        if c['years'] is not None:
            op.append(('버틸 수 있는 기간', f"가진 현금 {won(c['have'], kr)}, 지금처럼 쓰면 약 {c['years']:.1f}년" if c['years'] < 30 else f"가진 현금 {won(c['have'], kr)}, 쓰는 속도에 비해 넉넉"))
    if ni is not None and ni <= 0:
        op.append(('1년을 합치면 아직 적자', f"최근 4개 분기 순손실 {won(abs(ni), kr)}"))
    if sp:
        (ok if sp['beat'] >= 3 and (sp['last'] or 0) >= 0 else op).append(('증권사 예상과 비교', f"최근 {sp['n']}번 중 {sp['beat']}번 예상보다 좋음" + (f", 가장 최근은 주당 이익이 {pct(sp['last'])}" if sp['last'] is not None else '')))
    d = (raw.get('ex') or {}).get('dil') or {}
    if num(d.get('pot_pct')) and d['pot_pct'] >= 3:
        op.append(('늘어날 수 있는 주식', f"지금 주식의 {d['pot_pct']:.1f}%, 주가가 내려 전환가격이 낮아지면 최대 {d['max_pct']:.1f}%"))
    f = lambda xs: [{'t': a, 'd': b} for a, b in xs]
    return f(ok), f(op)


def cycle(raw):
    """상승·하락 구간 통계 + 번호를 단 큰 구간 + 사람이 확인해 적은 사건."""
    import report_events as ev
    lg = (raw.get('ex') or {}).get('cycle') or []
    if not lg:
        return None
    lg, w = [dict(g) for g in lg], ev.written(raw['sym']).get('legs') or {}
    big = ev.biggest(lg)
    pick = big[-2:] + [max(x, key=lambda g: abs(math.log(max(1e-6, 1 + g['ret'] / 100))) + 10 * bool(w.get(g['start']))) for x in ([g for g in big[:-2] if g['dir'] == k] for k in ('down', 'up')) if x]
    no = {g['start']: i for i, g in enumerate(sorted(pick, key=lambda g: g['start']), 1)}     # 번호는 4쪽에 메모를 싣는 구간에만(최대 4개)
    for g in big:
        a, b = (g.get('net_income') or [None, None])
        c, d = (g.get('revenue') or [None, None])
        g['no'], g['e'] = no.get(g['start']), _yoy(b, a) if a and b and a > 0 and b > 0 else None
        g['r'] = _yoy(d, c) if c and d else None
        g['loss'] = a is not None and b is not None and g['e'] is None
        g['still'] = bool(a is not None and [a, c] == [b, d])                    # 그 사이 새 실적이 없었다
        g['say'] = '새 실적이 나오기 전에 움직였다' if g['still'] else move_words(g['ret'], g['e']) if g['e'] is not None else '적자가 낀 구간이라 이익으로는 설명할 수 없다' if g['loss'] else '그때의 실적 기록이 없다'
        g['w'] = w.get(g['start'])
    st, lv, top = ev.stats(lg), lg[-1], max(max(g['p0'], g['p1'], g.get('hi') or 0) for g in lg)
    now = raw['price']
    return {'legs': lg, 'big': big, 'st': st, 'since': lg[0]['start'], 'off': min(0.0, (now / top - 1) * 100), 'back': (now / lv['hi'] - 1) * 100 if lv['dir'] == 'up' and lv['live'] else 0.0}


def placed(raw) -> dict:
    """수집할 때 계산해 둔 등수. 없으면 빈칸으로 둔다."""
    r = (raw.get('ex') or {}).get('ranks') or {}
    return {k: dict(r.get(k) or {'v': None, 'n': 0, 'place': None}, k=k, name=n, order=o) for k, n, o in AXES}


def contrast(pl: dict) -> str | None:
    """1쪽 제목 — 네 축(덩치 제외) 가운데 가장 앞과 가장 뒤. 40등 넘게 벌어져야 '엇갈렸다'고 쓴다."""
    nm = {'grow': '매출 성장', 'margin': '이익률', 'cheap': '싼 순서로는', 'rs': '주가 힘'}
    x = [(pl[k]['place'], k) for k in nm if pl[k]['place'] is not None]
    if len(x) < 2:
        return None
    (a, i), (b, j) = min(x, key=lambda t: t[0]), max(x, key=lambda t: t[0])
    s = lambda k, v, p='': f"{nm[k]} {v}등" if not p or k == 'cheap' else f"{_josa(nm[k], p[0], p[1])} {v}등"
    if b - a >= 40:
        return f"상장사 100곳 중 {s(i, a)}, {s(j, b)}"
    if b <= 40:
        return f"상장사 100곳 중 {s(i, a)}, 가장 뒤처진 {s(j, b, '도도')}"
    if a >= 60:
        return f"상장사 100곳 중 모두 뒤쪽, 가장 나은 {s(i, a, '이가')}"
    return f"상장사 100곳 중 {s(i, a)}부터 {s(j, b)}까지 가운데에 모여 있다"


def verdicts(rep: dict, pl: dict) -> dict:
    """꼭지마다 결론 하나 — 1쪽과 본문이 이 문장을 그대로 함께 쓴다. 문장을 다른 곳에서 다시 만들지 않는다."""
    kr, out, P = rep['kr'], {}, lambda k: pl[k]['place']
    put = lambda k, t, page, big, sub, line, bars=(): out.update({k: {'k': k, 't': t, 'page': page, 'big': big, 'sub': sub, 'line': line.rstrip('.') + '.', 'bars': [pl[b] for b in bars]}})
    seg = sorted(((str(x.get('사업부문')), num(x.get('매출비중(%)'))) for x in rep['segs'] if num(x.get('매출비중(%)')) is not None), key=lambda x: -x[1])
    one = rep['one'] if '(영문 원문' not in rep['one'][:12] else ''
    if len(seg) > 1:
        put('biz', '회사', 2, f'{seg[0][1]:.0f}%', '가장 큰 사업의 매출 비중', f"매출의 {seg[0][1]:.0f}%가 {seg[0][0]}에서 나온다", ['size'])
    else:
        put('biz', '회사', 2, f"{P('size')}등" if P('size') else won(rep['mcap'], kr), '회사 덩치(시총)', one.split('. ')[0] or '사업 설명을 한글로 정리하지 못했다', ['size'])
    l, m = (rep['quarters'] or [{}])[-1], pl['margin']['v']
    y = l.get('rev_yoy')
    small = kr and y is not None and y > 300 and (l.get('rev') or 0) < 1e10      # 4억 → 39억을 '886% 늘었다'고만 쓰면 크게 들린다
    a = f"매출이 1년 새 {won(l['rev'] / (1 + y / 100), kr)}에서 {won(l['rev'], kr)}으로 늘었고" if small else '' if y is None else '매출은 1년 전과 비슷하고' if abs(y) < 1 else f"매출이 1년 새 {abs(y):,.0f}% {'늘었고' if y > 0 else '줄었고'}"
    b = '' if m is None else f"100원어치 팔면 영업이익이 {m:.0f}원 남는다" if m >= .5 else f"100원어치 팔면 {abs(m):,.0f}원을 손해 본다" if m <= -.5 else '팔아서 남는 돈은 거의 없다'
    put('earn', '실적', 3, f"{P('margin')}등" if P('margin') else '-', '영업이익률' if m is None else f'영업이익률 {m:.0f}%',
        ', '.join(x for x in (a, b) if x).replace('늘었고', '늘었고' if b else '늘었다').replace('줄었고', '줄었고' if b else '줄었다') or '최근 분기 실적을 비교할 자료가 없다', ['grow', 'margin'])
    g = rep['grid']
    if g['ok']:
        s, w = g['size'], g['word']
        t = f"주가는 1년 {_josa(w, '의', '의')} {g['now']:.{0 if g['now'] >= 10 else 1}f}배다" + (f". 비슷한 덩치 {s['n']}곳의 중간값은 {s['med']:.0f}배다" if s['med'] and g['kind'] == 'pe' else '. 1년 합계가 적자라 PER로는 등수를 매길 수 없다' if g['kind'] == 'ps' else '')
        put('val', '가격', 3, f"{P('cheap')}등" if P('cheap') else f"{g['now']:.0f}배", '싼 순서(PER)' if P('cheap') else f"{g['mult']}, 적자라 등수 없음" if g['kind'] == 'ps' else g['mult'], t, ['cheap'])
    else:
        put('val', '가격', 3, '-', '계산 불가', g['why'], ['cheap'])
    c = rep['cycle']
    if c:
        d, off = c['st']['down'], c['off']
        t = '주가가 역대 최고가 근처에 있다' if off > -5 else f"주가는 역대 최고가보다 {abs(off):.0f}% 낮다"
        put('px', '주가', 4, pct(off), '역대 최고가 대비', t + (f". 과거 크게 빠졌을 때의 중간값은 {pct(d['med'])}였다" if d['n'] else ''), ['rs'])
    else:
        off = (rep['price'] / rep['hi52'] - 1) * 100
        put('px', '주가', 4, pct(off), '52주 최고가 대비', f"52주 최고가보다 {abs(off):.0f}% 낮다", ['rs'])
    i, iv, w = rep['insider'], rep['inv'] or {}, lambda v: won(v, kr)
    sg = lambda v: ('+' if v > 0 else '') + w(v)
    if kr and iv.get('frgn') is not None:                      # 큰 숫자와 문장이 같은 이야기를 하게 — 한국은 외국인·기관, 미국은 내부자
        f, o = iv['frgn'] * 1e8, iv['inst'] * 1e8
        act = lambda v: '샀다' if v >= 0 else '팔았다'
        t = (f"최근 {iv['n']}거래일에 외국인이 {w(abs(f))}, 기관이 {w(abs(o))}어치 {act(f)}" if (f >= 0) == (o >= 0) else
             f"최근 {iv['n']}거래일에 외국인은 {w(abs(f))}어치 {'사고' if f >= 0 else '팔고'}, 기관은 {w(abs(o))}어치 {act(o)}")
        put('flow', '수급', 4, sg(f), f"외국인 {iv['n']}거래일 순매매", t)
    elif not kr and i and (i['buy'] or i['sell']):             # 최근 신고 30건까지만 본 값이라 기간을 '1년'이라고 쓰지 않는다
        t = '최근 보고에서 내부자가 시장에 ' + (f"{w(i['sell'])}어치를 팔았고, 산 사람은 없다" if not i['buy'] else f"나온 주식을 {w(i['buy'])}어치 샀고, 판 사람은 없다" if not i['sell'] else f"{w(i['sell'])}어치를 팔고 {w(i['buy'])}어치를 샀다")
        put('flow', '수급', 4, sg(i['buy'] - i['sell']), '내부자 순매매(최근 보고)', t)
    else:
        put('flow', '수급', 4, '-', '자료 없음', '최근 보고에 내부자가 시장에서 사고판 기록이 없다' if i and not kr else '누가 사고파는지 볼 자료를 받지 못했다')
    rs = rep['breaks'] + rep['risks']
    n, nx = sum(r['state'] == 'warn' for r in rs), rep['next_earn']
    dm = re.fullmatch(r'\d{4}-(\d\d)-(\d\d)', nx)
    sm = re.match(r'(\d+)월 (\d+)일', nx)
    put('next', '앞으로', 5, f'{int(dm[1])}/{int(dm[2])}' if dm else f'{int(sm[1])}/{int(sm[2])}' if sm else '미정', '다음 실적 발표' + (' (추정)' if '추정' in nx else ''),
        rep['plan'].get('ahead') or (f"점검한 {len(rs)}가지 중 {n}가지에 해당한다" if rs else '점검할 자료가 없다'))
    return out


def why(sp) -> str:
    """1쪽 부제목 — 제목의 엇갈림이 왜 생겼나. 1년 주가 = 이익(매출) 변화 × 배수 변화."""
    if not sp:
        return ''
    e_, m_, up = sp['e'], sp['m'], lambda v: v >= 0
    a = f"1년 새 {_josa(sp['lab'], '은', '는')} {abs(e_):,.0f}% " + (('늘었지만' if up(e_) else '줄었지만') if up(e_) != up(m_) else ('늘고' if up(e_) else '줄고'))
    return f"{a} 시장이 주는 배수가 {abs(m_):,.0f}% {'올라' if up(m_) else '내려'} 주가는 {abs(sp['px']):,.0f}% {'올랐다' if up(sp['px']) else '내렸다'}"


TRAP = {'cyclical': '이익이 최고일 때는 PER이 낮다. 싸 보인다는 이유만으로 바닥이라고 믿기 쉽다.', 'turnaround': '한 분기 흑자를 회복으로 믿기 쉽다. 1년 합계와 남은 현금을 함께 본다.', 'fast': '지금 성장률이 계속된다고 믿기 쉽다.',
        'asset': '자산이 많으면 언젠가 값이 오른다고 믿기 쉽다. 드러날 계기가 없으면 오래 싸게 남는다.', 'stalwart': '좋은 회사면 값은 상관없다고 믿기 쉽다.', 'slow': '배당이 계속된다고 믿기 쉽다.'}


def place_words(t) -> tuple | None:
    """차트 위치를 사실로만 적는다 — 좋고 나쁨이나 다음 방향을 뜻하지 않는다."""
    a, b = (t or {}).get('d50'), (t or {}).get('d200')
    if a is None or b is None:
        return None
    n = '단기간에 많이 오른 자리' if a >= 25 else '오름세 안' if a >= 0 and b >= 0 else '오름세 속 쉬는 자리' if b >= 0 else '내림세 속 반등' if a >= 0 else '내림세 안'
    return n, f"50일 평균보다 {pct(a)}, 200일 평균보다 {pct(b)}" + (f". 최근 5일 거래량은 평소의 {t['vol']:.1f}배" if t.get('vol') else '')


def signals(rep, raw) -> list:
    """4쪽 사실 세 칸 — 반복해서 오르나 · 차트의 어디인가 · 최근 누가 샀나."""
    out, w, kr = [], (raw.get('ex') or {}).get('weekly') or {}, rep['kr']
    if w.get('v'):
        ps = [p for p in rep['peers'] if p.get('RS') is not None and p['sym'] != rep['sym']]
        s = sum(p['RS'] >= 70 for p in ps)
        out.append({'t': f"{w['weeks']}주 중 {w['v'][1]}번 상위 20%", 'd': f"주간 상승률 기준. 우연이면 2~3번이다. 상위 20위 안에는 {w['v'][0]}번" + (f". 같은 업종 {len(ps)}곳 중 {s}곳이 강세(RS 70 이상)" if ps else '')})
    p = place_words((raw.get('ex') or {}).get('tech'))
    if p:
        out.append({'t': p[0], 'd': p[1]})
    iv = rep['inv'] or {}
    if kr and iv.get('frgn5') is not None:
        x = lambda n, v: f"{n} {'+' if v > 0 else ''}{won(v * 1e8, True)}"
        h = f". 외국인 지분율 {iv['hold_now']:.1f}% (20일 새 {iv['hold_chg']:+.1f}%p)" if iv.get('hold_chg') is not None else ''
        out.append({'t': '최근 5일 수급', 'd': f"{x('외국인', iv['frgn5'])}, {x('기관', iv['inst5'])}{h}"})
    return out


def margin_break(qs) -> dict | None:
    """실적이 꺾이는 조건 — 영업이익률이 두 분기 연속 내려갔나."""
    m = [x.get('opm') for x in qs][-3:]
    if len(m) < 3 or None in m:
        return None
    return {'grp': '매도 점검', 'name': '영업이익률이 2분기 연속 내려감', 'state': 'warn' if m[2] < m[1] < m[0] else 'ok', 'detail': ' → '.join(f'{v:.0f}%' for v in m)}


def payback(rep, raw) -> dict | None:
    p = rep['plan'].get('ret')
    if p:
        return p
    x = (raw.get('ex') or {}).get('payback') or {}
    b, d = x.get('buy'), x.get('div')
    a = [f"{n} {won(v, rep['kr'])}" for n, v in (('자사주', b), ('배당', d)) if v and v > 0]
    return {'t': f"최근 1년 {', '.join(a)}을 주주에게 돌려줬다", 'src': '현금흐름표(야후 파이낸스)', 'u': None} if a else None


LOG = os.path.join(ROOT, 'data', 'report_log')


def log_read(sym) -> list:
    try:
        with open(os.path.join(LOG, f'{sym}.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def log_next(rows: list, rep: dict) -> list:
    """업데이트 기록 — 새 분기가 나왔거나 '이러면 틀린 것'의 상태가 바뀐 날에만 한 줄 쌓는다. 지난 줄은 고치지 않는다."""
    hit = sorted(r['name'] for r in rep['breaks'] if r['state'] == 'warn')
    x = {'d': rep['date'], 'px': rep['price'], 'q': (rep['quarters'] or [{}])[-1].get('lab'), 'hit': hit, 'n': len(rep['breaks'])}
    if not rows:
        return [dict(x, t='첫 작성')]
    p = rows[-1]
    say = ([f"{x['q']} 실적 반영"] if x['q'] != p['q'] else []) + [f'{k} 새로 해당' for k in hit if k not in p['hit']] + [f'{k} 벗어남' for k in p['hit'] if k not in hit]
    return rows + [dict(x, t=', '.join(say))] if say and x['d'] > p['d'] else rows


def schedule(rep: dict) -> list:
    """다음 실적 발표 + 공시·기사에서 확인해 적은 일정. 지난 일정은 뺀다."""
    nx, p = rep['next_earn'], rep['plan']
    m, sm = re.fullmatch(r'\d{4}-\d\d-\d\d', nx), re.match(r'(\d+)월 (\d+)일', nx)
    y = int(rep['date'][:4])
    key = nx if m else (f'{y}-{int(sm[1]):02d}-{int(sm[2]):02d}' if sm else '')
    if sm and key < rep['date']:
        key = f'{y + 1}{key[4:]}'
    out = [{'d': key, 'lab': key.replace('-', '.') + ('' if m else ' 무렵'), 't': '실적 발표', 'x': (p.get('earn') or {}).get('t', ''), 'u': (p.get('earn') or {}).get('u'), 'src': (p.get('earn') or {}).get('src')}] if key else []
    out += [dict(x, x=x.get('x', '')) for x in p.get('next') or [] if x['end'] >= rep['date'][:len(x['end'])]]
    return sorted(out, key=lambda x: x['d'])


def notes(sym):
    try:
        with open(os.path.join(ROOT, 'data', 'report_notes', f'{sym}.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def short_name(n):
    """'MICROSOFT CORP' → 'Microsoft' — 표에서 읽기 쉽게."""
    n = re.sub(r'(?i)[,.]?\s+(incorporated|corporation|corp|inc|co|ltd|plc|holdings?|platforms|company)\b\.?', '', str(n)).strip(' ,.')
    return ' '.join(w.title() if w.isascii() and w.isupper() and len(w) > 3 else w for w in n.split())


def same_basis(raw):
    """시총·PER·PBR 을 리포트에 적힌 가격 × 공시 주식수 하나로 다시 계산한다(야후 시총은 가격과 시점이 달라 5%쯤 어긋난 적이 있다)."""
    p, sh = num(raw.get('price')), num(raw.get('shares'))
    if not p or not sh:
        return raw
    vb, mc = dict(raw.get('vb') or {}), p * sh
    ni, eq, rv = (num(vb.get(k)) for k in ('ttm_net_income', 'equity', 'ttm_revenue'))
    if ni is not None:
        vb.update(eps_ttm=ni / sh, per_ttm=mc / ni if ni > 0 else None)
    if eq is not None:
        vb['pbr'] = mc / eq if eq > 0 else None
    if rv:
        vb['psr_ttm'] = mc / rv
    ps = raw.get('peers') or []
    me = next((num(x.get('mcap_usd')) for x in ps if x['sym'] == raw['sym']), None)
    fx = 1 if not raw['kr'] else mc / me if me else None                       # 비교표 시총은 달러로 저장돼 있다 → 한국은 원으로 되돌린다
    peers = [dict(x, mcap=mc, name=raw['name'], **{'PER(배)': vb.get('per_ttm')}) if x['sym'] == raw['sym'] else
             dict(x, mcap=x['mcap_usd'] * fx if fx and num(x.get('mcap_usd')) else None) for x in ps]
    return dict(raw, mcap=mc, vb=vb, peers=peers)


def build(raw: dict, note: dict | None = None) -> dict:
    kr, snap = raw['kr'], raw.get('snap') or {}
    note = note if note is not None else notes(raw['sym'])
    raw = same_basis(dict(raw, name=(note or {}).get('name') or raw['name']))
    qs = quarters(raw)
    v = (snap.get('verdict') or {}).get('cards') or []
    g, b = sides(raw)
    if note:
        g, b = note['bull'], note['bear']
    old = bool(note and qs and (pd.Timestamp(qs[-1]['end']) - pd.Timestamp(note['quarter_end'])).days > 45)
    vb, r1, sc = raw.get('vb') or {}, ret_1y(raw), grid(raw)
    import report_canslim as CL
    if (raw.get('peer_label') or '').isascii() and raw.get('sector'):           # 미국 업종은 한글 업종 이름으로
        raw = dict(raw, peer_label=(note or {}).get('sector') or raw['sector'])
    ex, cy = raw.get('ex') or {}, cycle(raw)
    can = CL.grade(raw, note)
    dn = cy['st']['down'] if cy else {}
    risks = [r for r in (((snap.get('blocks') or {}).get('깨지는 조건·촉매') or {}).get('detail') or [])]
    peers = raw.get('peers') or []
    rep = {
        'sym': raw['sym'], 'kr': kr, 'name': (note or {}).get('name') or raw['name'], 'sector': (note or {}).get('sector') or raw.get('sector') or '-', 'price': raw['price'], 'date': raw['price_date'],
        'chg': _yoy(raw['price'], num(raw.get('prev'))), 'mcap': raw.get('mcap'),
        'head': (note or {}).get('headline') or headline(raw), 'date_lab': date_label(raw), 'axes': axes(raw, v, sc),
        'points': points(raw), 'bull': g, 'bear': b, 'note': note, 'note_old': old, 'grid': sc, 'hist_kind': hist_kind(raw), 'canslim': can, 'letters': CL.letters(raw, ex), 'cycle': cy, 'px_l': ex.get('px_l') or raw['px_w'],
        'proof': (lambda a, b: (a, b or [{'t': x['t'], 'd': x['d']} for x in (note or {}).get('bear', [])[:2]]))(*proof(raw)), 'cash': cash(raw), 'surprise': surprise(raw), 'stm': (ex.get('stm') or [None])[0], 'stm_a': ex.get('stm_a') or [], 'eps_trend': ex.get('eps_trend'), 'eps_rev': ex.get('eps_rev'),
        'krx': ex.get('krx') or {}, 'inv': ex.get('inv'), 'dil': ex.get('dil'), 'insider': ex.get('insider'), 'links': ex.get('profile') or {}, 'fail': ex.get('fail') or {}, 'cons': raw.get('cons') or {},
        'annual': annual(raw), 'quarters': qs, 'outlook': outlook(raw), 'rev': revision(raw), 'r1': r1,
        'stats': [('시가총액', won(raw.get('mcap'), kr)), ('52주 최고 / 최저', f"{px(raw['hi52'], kr)} / {px(raw['lo52'], kr)}"),
                  ('1년 수익률', pct(r1[0])), ('PER 최근 1년', f"{vb['per_ttm']:.1f}배" if num(vb.get('per_ttm')) else '-'),
                  ('PER 앞으로 1년', f"{vb['per_12mf']:.1f}배" if num(vb.get('per_12mf')) else '-'), ('PBR', f"{vb['pbr']:.1f}배" if num(vb.get('pbr')) else '-'),
                  ('RS (시장 내 주가 힘)', f"{raw['rs']:.0f} / 100" if num(raw.get('rs')) is not None else '-'),
                  *([('최고가 대비 / 과거 하락 중간값', f"{pct(cy['off'])} / {pct(dn['med'])}")] if dn.get('n') else []),
                  *([('예상보다 좋았던 실적', f"{surprise(raw)['n']}번 중 {surprise(raw)['beat']}번")] if surprise(raw) else []),
                  ('다음 실적 발표', (snap.get('events') or {}).get('next_earnings') or '-')],
        'breaks': [_break(r) for r in risks if r.get('grp') == '매도 점검'], 'risks': [r for r in risks if r.get('grp') == '보유 리스크'],
        'checks': [r for r in risks if r.get('grp') == '데이터 점검'], 'peers': peers, 'peer_label': raw.get('peer_label'), 'peer_n': raw.get('peer_n'),
        'peer_rows': raw.get('peer_rows') or [], 'bands': raw.get('bands') or {}, 'px_w': raw['px_w'], 'ix_w': raw.get('ix_w') or [], 'ix_name': raw.get('ix_name'),
        'segs': raw.get('segs') or [], 'seg_meta': raw.get('seg_meta') or {}, 'one': (note or {}).get('business') or (raw.get('card') or {}).get('definition') or raw.get('one') or '',
        'card': raw.get('card') or {}, 'flow': ((snap.get('blocks') or {}).get('수급') or {}).get('cards') or [], 'q_src': raw.get('q_src'), 'made': raw.get('made'), 'ni_gap': ni_gap(raw), 'eq_q': [r.get('equity') for r in (raw.get('q') or [])[-20:]], 'ma200': raw.get('ma200'), 'hi52': raw['hi52'],
    }
    import report_events as ev
    import report_type as T
    seg_ko = (note or {}).get('seg_ko') or {}
    rep['segs'] = [dict(x, **{'사업부문': seg_ko.get(x.get('사업부문'), x.get('사업부문'))}) for x in rep['segs']]
    pl, rep['plan'] = placed(raw), ev.written(raw['sym'])
    rep['one'] = rep['plan'].get('one') or rep['one']
    rep['next_earn'] = str((snap.get('events') or {}).get('next_earnings') or '-')
    rep['ranks'], rep['head'], rep['sub'] = pl, contrast(pl) or rep['head'], why(split_move(raw)) or (rep['head'] if contrast(pl) else '')
    rep['inv'] = rep['inv'] or {}
    mb = margin_break(rep['quarters'])
    rep['breaks'] = rep['breaks'] + ([mb] if mb else [])
    rep['v'], rep['sched'], rep['people'], rep['split'] = verdicts(rep, pl), schedule(rep), ex.get('people') or {}, split_move(raw)
    rep['type'] = T.classify(raw.get('annual') or [], [r.get('op_income') for r in raw.get('q') or []], raw.get('mcap'), num(ex.get('cash')), num(ex.get('debt')), num(vb.get('equity')), f"{raw.get('sector')} {rep['sector']}", lambda v: won(v, kr))
    rep['signals'], rep['ret'], rep['trap'], rep['log'] = signals(rep, raw), payback(rep, raw), TRAP.get(rep['type']['k'], ''), log_next(log_read(raw['sym']), rep)
    bad = BANNED.search(json.dumps({k: rep[k] for k in ('head', 'sub', 'v', 'sched', 'type', 'plan', 'signals', 'ret', 'trap', 'points', 'bull', 'bear', 'one')}, ensure_ascii=False))
    if bad:
        raise ValueError(f'권유 문구: {bad.group(0)}')
    return rep
