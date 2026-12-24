# -*- coding: utf-8 -*-
"""종목 분석 '8칸' — 산업 · 산업 내 위치 · 펀더멘털과 밸류에이션의 과거·현재·미래.

고칠 곳(자세히는 docs/8칸_수정법.md)
  문구·순서·기준값·칸 켜고 끄기 → data/report_eight/_config.json (코드를 고치지 않는다)
  종목 하나의 글·사진·출처     → data/report_eight/{종목}.json
  새 칸                      → 아래에 @cell('이름') 함수 하나 + 설정의 rows·cells 에 이름

판단을 돕는 정리이지 검증된 매매 신호가 아니다. '미래' 칸은 증권사 기대이고 사실이 아니다.
과거 배수는 '얼마나 변했나'에만 쓴다 — 덩치가 달라진 회사에 옛 배수를 정답으로 대지 않는다.
"""
from __future__ import annotations

import json
import os

import report_model as M

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, 'data', 'report_eight')
CELLS, _CFG = {}, {}


def cfg() -> dict:
    """설정 — 파일이 바뀌면 다시 읽는다(배포 뒤 옛 값이 남지 않게)."""
    p = os.path.join(DIR, '_config.json')
    t = os.path.getmtime(p)
    if _CFG.get('t') != t:
        with open(p, encoding='utf-8') as f:
            _CFG.update(c=json.load(f), t=t)
    return _CFG['c']


L = lambda k: cfg()['limits'][k]
W = lambda k, /, **v: cfg()['words'][k].format(**v)


def cell(name):
    def deco(fn):
        CELLS[name] = fn
        return fn
    return deco


def written(sym: str) -> dict:
    try:
        with open(os.path.join(DIR, f'{sym}.json'), encoding='utf-8') as f:
            return json.load(f).get('eight') or {}
    except (OSError, ValueError):
        return {}


def load(raw: dict, cm=None, fund=None) -> dict:
    """글 파일의 `eight` + 고른 경쟁사의 배수·증가율(common_metrics·재무 스냅샷에서 계산)."""
    w = dict(written(raw['sym']))
    if w.get('peers') and cm is not None:
        if fund is None:
            with open(os.path.join(ROOT, 'results', 'fund_snapshot.json'), encoding='utf-8') as f:
                fund = json.load(f)['stocks']
        out = []
        for c, n in w['peers']:
            f = fund.get(c) or {}
            mc, rv = M.num(cm.loc[c, '_mc_local']) if c in cm.index else None, M.num(f.get('ttm_rev'))
            out.append({'c': c, 'n': n, 'ps': mc / rv if mc and rv and rv > 0 else None, 'g': M.num(f.get('rev_yoy')), 'op': M.num(f.get('ttm_op')), 'end': f.get('q_end')})
        w['rivals'] = out
    return w


def brief(raw: dict, w: dict | None = None) -> dict:
    """머리글에 쓰는 값만."""
    n, w = M.notes(raw['sym']) or {}, w or {}
    import report_events as EV
    one = EV.written(raw['sym']).get('one') or n.get('business') or (raw.get('card') or {}).get('definition') or raw.get('one') or ''
    return {'sym': raw['sym'], 'kr': raw['kr'], 'name': w.get('name') or n.get('name') or raw['name'], 'sector': w.get('sector') or n.get('sector') or raw.get('sector') or '-', 'price': raw['price'], 'date': raw['price_date'],
            'date_lab': M.date_label(raw), 'chg': _g(raw['price'], M.num(raw.get('prev'))), 'mcap': raw.get('mcap'), 'next_earn': str(((raw.get('snap') or {}).get('events') or {}).get('next_earnings') or '-'), 'one': one}


def _g(a, b):
    return (a / b - 1) * 100 if a is not None and b and b > 0 else None


def _pos(v):
    v = M.num(v)
    return v if v and v > 0 else None                        # 전망이 없는 종목은 0 으로 들어온다


def base(raw: dict) -> dict:
    """배수 계산에 쓰는 값 하나로 통일. 주식 종류가 둘 이상이면 글 파일의 shares(공시)를 쓴다."""
    w = (raw.get('_w') or {})
    sh, sh0 = M.num(w.get('shares')) or M.num(raw.get('shares')), M.num(w.get('shares_1y'))
    ni, rv, sp = M.ttm(raw, 'net_income'), M.ttm(raw, 'revenue'), M.split_move(raw)
    k = 'net_income' if (ni or 0) > 0 and not (sp and sp['k'] == 'revenue') else 'revenue'
    b = ni if k == 'net_income' else rv
    cap = raw['price'] * sh if sh else None
    out = {'k': k, 'lab': '이익' if k == 'net_income' else '매출', 'mult': 'PER' if k == 'net_income' else 'PSR', 'cap': cap, 'now': cap / b if cap and b and b > 0 else None, 'past': None}
    if sp and sp['k'] == k and out['now']:
        dil = sh / sh0 if sh0 else 1
        m = (1 + sp['px'] / 100) * dil / (1 + sp['e'] / 100)
        out.update(px=sp['px'], e=sp['e'], m=(m - 1) * 100, dil=(dil - 1) * 100, past=out['now'] / m, since=sp['since'], p0=raw['price'] / (1 + sp['px'] / 100))
    return out


def growth(raw: dict, n=5) -> list:
    """최근 분기들의 매출 증가율(1년 전 같은 분기 대비). 분기가 빠져 있으면 그 칸은 비운다."""
    q = raw.get('q') or []
    out = []
    for i in range(max(4, len(q) - n), len(q)):
        gap = (M.pd.Timestamp(q[i]['end']) - M.pd.Timestamp(q[i - 4]['end'])).days
        out.append({'end': q[i]['end'], 'v': _g(M.num(q[i].get('revenue')), M.num(q[i - 4].get('revenue'))) if 330 < gap < 400 else None})
    return out


def pace(g: list) -> str | None:
    """속도 — 빨라짐 / 느려짐 / 들쭉날쭉 / 비슷. 최근 네 분기가 다 있을 때만."""
    v = [x['v'] for x in g][-4:]
    if len(v) < 4 or None in v:
        return None
    d = [b - a for a, b in zip(v, v[1:])]
    if min(v) < 0 < max(v) and min(d) < -L('flat') and max(d) > L('flat'):
        return '들쭉날쭉'
    return '빨라짐' if d[-1] > L('faster') else '느려짐' if d[-1] < -L('slower') else '비슷'


def outlook(raw: dict) -> dict | None:
    """올해·내년 매출 전망과 증가율. 직전 연도 실적이 있어야 한다."""
    f, a = raw.get('fest') or {}, [x for x in (raw.get('annual') or []) if M.num(x.get('revenue'))]
    a = sorted(a, key=lambda x: str(x['period']))
    r0, r1 = _pos(f.get('revenue_0y')), _pos(f.get('revenue_1y'))
    if not a or not r0:
        return None
    last = M.num(a[-1]['revenue'])
    return {'last': last, 'r0': r0, 'r1': r1, 'g0': _g(r0, last), 'g1': _g(r1, r0) if r1 else None}


def need(raw: dict, o: dict | None) -> dict | None:
    """올해 전망을 맞추려면 남은 한 분기에 매출이 얼마여야 하나 — 세 분기가 나온 때만."""
    a = sorted(str(x['period']) for x in (raw.get('annual') or []) if M.num(x.get('revenue')))
    q = raw.get('q') or []
    if not o or not a or len(q) < 7:
        return None
    s = 0
    for i in range(1, 5):                                                        # 직전 연도 합과 같아지는 자리를 찾아 올해 분기만 센다
        v = [M.num(x.get('revenue')) for x in q[-4 - i:len(q) - i]]
        if None not in v and len(v) == 4 and abs(sum(v) / o['last'] - 1) < .005:
            s = i
            break
    if s != 3:
        return None
    left = o['r0'] - sum(M.num(x['revenue']) for x in q[-3:])
    b = M.num(q[-4].get('revenue'))
    return {'v': left, 'x': left / b} if left > 0 and b and b > 0 else None


def peers(raw: dict) -> dict:
    """비교 배수 — 같은 업종 중간값, 5곳이 안 되면 비슷한 덩치. PSR 은 이익률이 다른 업종끼리 못 견주므로 고른 경쟁사만."""
    r = {x['지표']: x for x in raw.get('peer_rows') or []}
    p = r.get('PER(배)')
    if p and p.get('업종중앙') and (p.get('비교수') or 0) >= L('min_peer'):
        return {'pe': p['업종중앙'], 'n': p['비교수'], 'who': '같은 업종', 'rows': r}
    s = M.size_mult(raw, 'pe')
    return {'pe': s['med'], 'n': s['n'], 'who': '비슷한 덩치', 'rows': r}


def times(x: float) -> str:
    return f'{x:.1f}배' if x < 10 else f'{x:.0f}배'


def moved(b: dict) -> str:
    """배수가 왜 움직였나 — 주가와 실적 중 무엇이 더 움직였는지만 말한다."""
    m, px, x, flat = b['m'], b['px'], b['e'], L('flat')
    if abs(m) < flat:
        k = 'v0_same'
    elif m > 0:
        k = 'v0_only_price' if abs(x) < flat and px > 0 else 'v0_price_more' if px > 0 and x > 0 else 'v0_price_up' if px > 0 else 'v0_earn_drop'
    else:
        k = 'v0_earn_more' if px > 0 else 'v0_price_down' if x > 0 else 'v0_price_drop'
    d = b['dil']
    return W(k, lab=b['lab']) + (W('v0_more_shares', n=f'{d:.0f}') if d >= L('dilution') else W('v0_less_shares', n=f'{-d:.0f}') if d <= -L('dilution') else '')


def verdict(b: dict) -> str:
    """맨 위 결론 — 실적이 움직인 크기와 가격이 움직인 크기를 나란히. 상태만 말한다."""
    if b.get('past') is None:
        return W('head_none')
    e, px, flat = b['e'], b['px'], L('flat')
    j = 'but' if (e < flat) != (px < flat) or abs(px - e) > 50 else 'and'
    kind = lambda v: 'x' if v >= 100 else 'flat' if abs(v) < flat else 'up' if v > 0 else 'down'
    v = lambda z: {'x': f'{1 + z / 100:.1f}', 'n': f'{abs(z):.0f}'}
    return W(f'head_{kind(e)}_{j}', lab=b['lab'], **v(e)) + ' ' + W(f'price_{kind(px)}', **v(px))


def sub(b: dict, o: dict | None) -> str:
    if b.get('past') is None:
        return ''
    g0, g1 = (o or {}).get('g0'), (o or {}).get('g1')
    if b['m'] >= L('priced_in') and g1 and g1 > L('flat'):
        return W('sub_priced', next=f'{g1:.0f}')
    if b['m'] <= -L('flat') and g0 is not None and g1 is not None and g1 < g0 - 5:
        return W('sub_slow', this=f'{g0:.0f}', next=f'{g1:.0f}')
    return W('sub_up' if b['m'] > 0 else 'sub_down', past=f"{b['past']:.0f}", now=f"{b['now']:.0f}")


# ── 칸 ─ 각 함수는 X(재료 한 묶음)를 받아 칸 하나를 돌려준다 ─────────────────────────
def _c(big, line, u='', fig=None, src=None, **k):
    return dict(k, big=big, line=line, u=u, fig=fig, src=src or [])


def _bar(lab, v, f, **k):
    return dict(k, t='bar', lab=lab, v=v, f=f)


@cell('ind')
def _ind(X):
    raw, i, r, rv = X['raw'], X['w'].get('ind') or {}, X['peer']['rows'].get('매출YoY(%)') or {}, X['rivals']
    ops = [M.ttm(raw, 'op_income')] + [x['op'] for x in rv]
    if rv and None not in ops and i:
        k, n = sum(x < 0 for x in ops), len(ops)
        rows = [x for x in [(X['w'].get('short') or raw['name'], X['g'][-1]['v'] if X['g'] else None)] + [(x['n'], x['g']) for x in rv] if x[1] is not None]
        return _c(W('ind_all_loss') if k == n else W('ind_some_loss', n=n, k=k) if k else W('ind_no_loss'), i['line'], W('ind_loss_unit', who=i['who'], n=n),
                  _bar([a for a, _ in rows], [b for _, b in rows], 'pct', cap='최근 분기 매출 증가율', hl=0), i.get('src'))
    if (r.get('비교수') or 0) < L('min_peer'):
        return _c(None, W('ind_none', min=L('min_peer')))
    who = raw.get('peer_label') or raw.get('sector') or '같은 업종'
    fig = _bar(['업종 중간값', '이 회사'], [r['업종중앙'], r['값']], 'pct', cap='최근 분기 매출 증가율', hl=1) if r.get('값') is not None else None
    return _c(M.pct(r['업종중앙']), i.get('line') or W('ind_line', who=who, n=r['비교수']), W('ind_unit', who=who, n=r['비교수']), fig, i.get('src'))


@cell('pos')
def _pos_cell(X):
    s, one, r = X['w'].get('pos') or {}, X['one'], X['peer']['rows'].get('매출YoY(%)') or {}
    ko = one if one and M.re.search('[가-힣]', one) and '한글 요약 실패' not in one else None
    return _c(s.get('big') or (W('pos_rank', n=r['비교수'], rank=r['순위']) if r.get('순위') else None), s.get('line') or ko or W('pos_none'), s.get('u') or W('pos_unit'), None, s.get('src'),
              good=s.get('good'), bad=s.get('bad'), photo=s.get('photo'))


@cell('f0')
def _f0(X):
    a = sorted([x for x in (X['raw'].get('annual') or []) if M.num(x.get('revenue'))], key=lambda x: str(x['period']))[-3:]
    if len(a) < 3:
        return _c(None, W('f0_none'))
    v, op, F = [M.num(x['revenue']) for x in a], [M.num(x.get('op_income')) for x in a], L('flat')
    g1, g2, x = _g(v[1], v[0]), _g(v[2], v[1]), v[2] / v[0]
    k = 'up' if min(g1, g2) >= L('grow') and x >= 1 + F / 100 else 'rest' if g1 >= L('jump') and abs(g2) < F else 'updown' if g1 >= F and g2 <= -F else 'downup' if g1 <= -F and g2 >= F else 'flat' if max(abs(g1), abs(g2)) < F else 'else'
    tail = W('f0_margin', a=f'{op[0] / v[0] * 100:.0f}', b=f'{op[2] / v[2] * 100:.0f}') if None not in (op[0], op[2]) else ''
    return _c(times(x) if x >= 1.15 else M.pct((x - 1) * 100), W('f0_' + k, n=M.pct(g2)) + tail, W('f0_unit'), _bar([str(z['period'])[:4] for z in a], v, 'won'))


@cell('f1')
def _f1(X):
    q, g, kr = X['raw'].get('q') or [], X['g'], X['kr']
    yoy = g[-1]['v'] if g else None
    if yoy is None:
        return _c(None, W('f1_none'))
    l, y = q[-1], q[-5]
    opm = l['op_income'] / l['revenue'] * 100 if M.num(l.get('revenue')) and M.num(l.get('op_income')) is not None else None
    small = M.num(y.get('revenue')) < L('small_kr' if kr else 'small_us')
    p = {'빨라짐': 'f1_fast', '느려짐': 'f1_slow', '들쭉날쭉': 'f1_rough', '비슷': 'f1_same'}.get(X['pace'])
    t = W('f1_small', a=M.won(y['revenue'], kr), b=M.won(l['revenue'], kr)) if small else W(p) if p else ''
    if opm is not None:
        t += W(f"f1_{'gain' if opm >= 0 else 'loss'}_{'kr' if kr else 'us'}", n=f'{abs(opm):.0f}')
    return _c(times(1 + yoy / 100) if small and yoy >= 100 else M.pct(yoy), t.strip(), W('f1_unit'), _bar([x['end'][2:7].replace('-', '.') for x in g], [x['v'] for x in g], 'pct'))


@cell('f2')
def _f2(X):
    o, w = X['o'], X['w']
    if not o or o['g1'] is None:
        return _c(None, W('f2_none'), view=True)
    k = 'f2_fast' if o['g1'] > o['g0'] + 5 else 'f2_slow' if o['g1'] < o['g0'] - 5 else 'f2_same'
    return _c(M.pct(o['g1']), f"{W(k, this=M.pct(o['g0']))} {w.get('fut') or ''}".strip(), W('f2_unit'), _bar(['작년', '올해', '내년'], [o['last'], o['r0'], o['r1']], 'won', est=2), w.get('fut_src'))


@cell('v0')
def _v0(X):
    b = X['b']
    if not b['past']:
        return _c(None, W('v0_none'))
    return _c(f"{b['past']:.0f}배 → {b['now']:.0f}배", moved(b), W('v0_unit', mult=b['mult']), _bar(['주가', b['lab'], '배수'], [b['px'], b['e'], b['m']], 'pct', cap='1년 새 변화', hl=2))


@cell('v1')
def _v1(X):
    b, pr, w, raw = X['b'], X['peer'], X['w'], X['raw']
    per, rv = b['k'] == 'net_income', [(x['n'], x['ps']) for x in X['rivals'] if x['ps']]
    if b['now'] is None:
        return _c(None, W('v1_none'))
    why = '' if per else W('v1_loss') if (M.ttm(raw, 'net_income') or 0) <= 0 else W('v1_was_loss')
    big, u, fig = f"{b['now']:.0f}배", W('v1_unit_per' if per else 'v1_unit_psr'), None
    if per and pr['pe']:
        t, fig = f"{W('v1_peer', who=pr['who'], n=pr['n'], x=f'{pr["pe"]:.0f}')} {w.get('now') or ''}".strip(), _bar(['이 회사', pr['who']], [b['now'], pr['pe']], 'x', hl=0)
    elif not per and rv:
        t, fig = f"{why}{', '.join(f'{n} {x:.0f}배' for n, x in rv)}.", _bar([w.get('short') or '이 회사'] + [n for n, _ in rv], [b['now']] + [x for _, x in rv], 'x', hl=0)
    else:
        t = why + W('v1_few')
    if per and (not pr['pe'] or b['now'] < pr['pe']) and ((raw.get('snap') or {}).get('type') or {}).get('cyclical'):
        t += W('v1_cycle')
    return _c(big, t, u, fig)


@cell('v2')
def _v2(X):
    b, o, pr, w = X['b'], X['o'], X['peer'], X['w']
    per = b['k'] == 'net_income'
    fw = _pos((X['raw'].get('vb') or {}).get('per_12mf')) if per else b['cap'] / o['r1'] if o and o['r1'] and b['cap'] else None
    if not fw or not b['now']:
        return _c(None, W('v2_none'), view=True)
    if per and pr['pe']:                                         # 가격이 그대로일 때 이익이 얼마나 변해야 비교 배수와 같아지나
        z = (b['now'] / pr['pe'] - 1) * 100
        t = W('v2_need_up', n=f'{z:.0f}', who=pr['who']) if z >= L('same') else W('v2_need_down', n=f'{-z:.0f}', who=pr['who']) if z <= -L('same') else W('v2_same', who=pr['who'])
    else:
        t = W('v2_if', lab=b['lab'])
    return _c(f'{fw:.0f}배', f"{t} {w.get('fv') or ''}".strip(), W('v2_unit_per' if per else 'v2_unit_psr'), _bar(['지금', '전망대로면'], [b['now'], fw], 'x', est=1), w.get('fv_src'))


def eight(raw: dict, written: dict | None = None, one: str | None = None) -> dict:
    """설정에 적힌 순서대로 칸을 만든다. 값이 없으면 비우고 이유를 적는다. 칸 하나가 실패해도 나머지는 나온다."""
    w, C = written or {}, cfg()
    raw = dict(raw, _w=w)
    g, o = growth(raw), outlook(raw)
    X = {'raw': raw, 'w': w, 'kr': raw['kr'], 'b': base(raw), 'g': g, 'o': o, 'peer': peers(raw), 'pace': pace(g), 'rivals': w.get('rivals') or [], 'one': one}
    out, rows, no, hide = {}, [], 0, w.get('hide') or []
    for r in C['rows']:
        ks = [k for k in r['cells'] if k not in hide]
        for k in ks:
            no += 1
            try:
                c = CELLS[k](X)
            except Exception as x:
                c = _c(None, f'계산하지 못했다({type(x).__name__}).', fail=f'{type(x).__name__}: {str(x)[:80]}')
            d = C['cells'][k]
            c['big'] = c['big'] or (W('big_no_view') if c.get('view') else W('big_none'))
            c['na'] = c['big'] in (W('big_no_view'), W('big_none'))
            c.update({z: v for z, v in ((w.get('cells') or {}).get(k) or {}).items() if z in ('line', 'u', 'src')})     # 종목별 문장 바꾸기(숫자는 못 바꾼다)
            out[k] = dict(c, no=no, t=d['title'], width=d.get('width', 1), fig=c['fig'] if d.get('chart', True) else None)
        if ks:
            rows.append({'title': r.get('title') or '', 'note': r.get('note') or '', 'cells': ks})
    n = need(raw, o)
    return {'head': verdict(X['b']), 'sub': sub(X['b'], o), 'cells': out, 'rows': rows, 'check': W('check', v=M.won(n['v'], raw['kr']), x=times(n['x'])) if n else '',
            'base': X['b'], 'pace': X['pace'], 'cap': X['b']['cap'], 'also': w.get('also'), 'w': w.get('written'), 'foot': C['foot']}
