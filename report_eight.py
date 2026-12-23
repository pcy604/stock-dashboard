# -*- coding: utf-8 -*-
"""종목 리포트 첫 쪽 — 8칸(산업 · 산업 내 위치 · 펀더멘털과 밸류에이션의 과거·현재·미래).

판단을 돕는 정리이지 검증된 매매 신호가 아니다. '미래' 칸은 증권사 기대이고 사실이 아니다.
과거 배수는 '얼마나 변했나'에만 쓴다 — 덩치가 달라진 회사에 옛 배수를 정답으로 대지 않는다.
사람이 읽고 쓴 산업·위치 글은 data/report_eight/{종목}.json 의 `eight`(출처 필수). 없으면 업종 숫자만 채운다.
"""
from __future__ import annotations



import json
import os

import report_model as M

ROOT = os.path.dirname(os.path.abspath(__file__))


def written(sym: str) -> dict:
    try:
        with open(os.path.join(ROOT, 'data', 'report_eight', f'{sym}.json'), encoding='utf-8') as f:
            return json.load(f).get('eight') or {}
    except (OSError, ValueError):
        return {}


def load(raw: dict, cm=None, fund=None) -> dict:
    """글 파일의 `eight` + 고른 경쟁사의 배수·증가율(common_metrics·재무 스냅샷에서 계산, 기준일 포함)."""
    w = dict(written(raw['sym']))
    if w.get('peers') and cm is not None and fund:
        out = []
        for c, n in w['peers']:
            f = fund.get(c) or {}
            mc, rv = M.num(cm.loc[c, '_mc_local']) if c in cm.index else None, M.num(f.get('ttm_rev'))
            out.append({'c': c, 'n': n, 'ps': mc / rv if mc and rv and rv > 0 else None, 'g': M.num(f.get('rev_yoy')), 'op': M.num(f.get('ttm_op')), 'end': f.get('q_end')})
        w['rivals'] = out
    return w


FLAT, SMALL_KR, SMALL_US, MIN_PEER = 15, 1e10, 1e7, 5       # ±15% 안은 '제자리' · 1년 전 분기 매출이 이보다 작으면 %가 아니라 금액으로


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
        out.update(px=sp['px'], e=sp['e'], m=(m - 1) * 100, dil=(dil - 1) * 100, past=out['now'] / m, since=sp['since'])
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
    if min(v) < 0 < max(v) and min(d) < -FLAT and max(d) > FLAT:
        return '들쭉날쭉'
    return '빨라짐' if d[-1] > 5 else '느려짐' if d[-1] < -2 else '비슷'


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
    if p and p.get('업종중앙') and (p.get('비교수') or 0) >= MIN_PEER:
        return {'pe': p['업종중앙'], 'n': p['비교수'], 'who': '같은 업종', 'rows': r}
    s = M.size_mult(raw, 'pe')
    return {'pe': s['med'], 'n': s['n'], 'who': '비슷한 덩치', 'rows': r}


def times(x: float) -> str:
    return f'{x:.1f}배' if x < 10 else f'{x:.0f}배'


def moved(b: dict) -> str:
    """배수가 왜 움직였나 — 주가와 실적 중 무엇이 더 움직였는지만 말한다."""
    n, m, px, x = b['lab'], b['m'], b['px'], b['e']
    s = M._josa(n, '이', '가')
    if abs(m) < FLAT:
        t = f"주가와 {s} 비슷하게 움직였다."
    elif m > 0:
        t = f"{s} 거의 그대로인데 주가만 올랐다." if abs(x) < FLAT and px > 0 else f"주가가 {n}보다 더 올랐다." if px > 0 and x > 0 else f"{M._josa(n, '은', '는')} 줄었는데 주가는 올랐다." if px > 0 else f"{s} 주가보다 더 많이 줄었다."
    else:
        t = f"{s} 주가보다 더 많이 늘었다." if px > 0 else f"{M._josa(n, '은', '는')} 늘었는데 주가는 내렸다." if x > 0 else f"주가가 {n}보다 더 많이 내렸다."
    return t + (f" 주식 수는 {b['dil']:.0f}% 늘었다." if b['dil'] >= 3 else f" 주식 수는 {-b['dil']:.0f}% 줄었다." if b['dil'] <= -3 else '')


def verdict(b: dict, o: dict | None, p: str | None) -> str:
    """맨 위 결론 — 실적이 움직인 크기와 가격이 움직인 크기를 나란히. 상태만 말한다."""
    if b.get('past') is None:
        return '실적과 가격을 견줄 1년 기록이 부족하다'
    e, m, px = b['e'], b['m'], b['px']
    big = lambda v, w, j: f"{w}{M._josa(w, '은', '는')[len(w):]} 1년 새 " + (f'{1 + v / 100:.1f}배가 {j[0]}' if v >= 100 else '거의 제자리' + j[2] if abs(v) < FLAT else f"{abs(v):.0f}% " + (j[1] if v > 0 else j[3]))
    a = big(e, b['lab'], ('됐는데', '늘었는데', '인데', '줄었는데') if (e < FLAT) != (px < FLAT) or abs(px - e) > 50 else ('됐고', '늘었고', '이고', '줄었고'))
    c = f'주가는 {1 + px / 100:.1f}배가 됐다' if px >= 100 else '주가는 거의 그대로다' if abs(px) < FLAT else f"주가는 {abs(px):.0f}% {'올랐다' if px > 0 else '내렸다'}"
    return f'{a} {c}'


def sub(b: dict, o: dict | None, p: str | None) -> str:
    if b.get('past') is None:
        return ''
    g0, g1 = (o or {}).get('g0'), (o or {}).get('g1')
    if b['m'] >= 50 and g1 and g1 > FLAT:
        return f"내년 매출이 {g1:.0f}% 늘 거라는 기대가 가격에 먼저 담긴 모습이다"
    if b['m'] <= -FLAT and g0 is not None and g1 is not None and g1 < g0 - 5:
        return f"증권사는 매출 증가율이 올해 {g0:.0f}%에서 내년 {g1:.0f}%로 낮아질 것으로 본다"
    return f"시장이 주는 배수는 {b['past']:.0f}배에서 {b['now']:.0f}배로 {'올랐다' if b['m'] > 0 else '내렸다'}"


def eight(raw: dict, written: dict | None = None, one: str | None = None) -> dict:
    """8칸. 큰 숫자 하나 + 문장 한두 줄 + 작은 그림 재료. 값이 없으면 비우고 이유를 적는다."""
    w = written or {}
    raw = dict(raw, _w=w)
    kr = raw['kr']
    won = lambda v: M.won(v, kr)
    b, g, o, pr = base(raw), growth(raw), outlook(raw), peers(raw)
    p, q = pace(g), raw.get('q') or []
    l, y = q[-1] if q else {}, q[-5] if len(q) > 4 else {}
    out = {}

    def put(no, k, t, big, line, fig=None, u='', src=None):
        out[k] = {'no': no, 't': t, 'big': big, 'u': u, 'line': line, 'fig': fig, 'src': src or []}

    # 1 산업
    i = w.get('ind') or {}
    r = pr['rows'].get('매출YoY(%)') or {}
    rv = [x for x in (w.get('rivals') or [])]
    me = g[-1]['v'] if g else None
    ops = [M.ttm(raw, 'op_income')] + [x['op'] for x in rv]
    if rv and None not in ops and i:
        k, n = sum(x < 0 for x in ops), len(ops)
        rows = [(w.get('short') or raw['name'], me)] + [(x['n'], x['g']) for x in rv]
        rows = [x for x in rows if x[1] is not None]
        put(1, 'ind', '산업', '모두 적자' if k == n else f'{n}곳 중 {k}곳 적자' if k else '모두 흑자', i['line'], {'t': 'bar', 'lab': [a for a, _ in rows], 'v': [b_ for _, b_ in rows], 'f': 'pct', 'cap': '최근 분기 매출 증가율', 'hl': 0}, f"{i['who']} {n}곳, 최근 1년 영업손익", i.get('src'))
    elif (r.get('비교수') or 0) >= MIN_PEER:
        put(1, 'ind', '산업', M.pct(r['업종중앙']), i.get('line') or f"{raw.get('peer_label') or raw.get('sector')} {r['비교수']}곳의 매출이 1년 새 이만큼 늘었다(중간값).", {'t': 'bar', 'lab': ['업종 중간값', '이 회사'], 'v': [r['업종중앙'], r['값']], 'f': 'pct', 'cap': '최근 분기 매출 증가율', 'hl': 1} if r.get('값') is not None else None, f"{raw.get('peer_label') or '같은 업종'} {r['비교수']}곳 매출 증가율 중간값", i.get('src'))
    else:
        put(1, 'ind', '산업', '-', '같은 업종으로 견줄 회사가 5곳이 안 된다.', None, '자료 부족')
    # 2 위치
    s = w.get('pos') or {}
    put(2, 'pos', '산업 내 위치', s.get('big') or (f"{r['비교수']}곳 중 {r['순위']}등" if r.get('순위') else '-'), s.get('line') or (one if one and M.re.search('[가-힣]', one) and '한글 요약 실패' not in one else None) or '사업 설명 원문을 아직 읽지 않았다.', s.get('fig'), s.get('u') or '매출 증가율 순위', s.get('src'))
    out['pos'].update(good=s.get('good'), bad=s.get('bad'), photo=s.get('photo'))
    # 3 펀더멘털 과거 — 연간 3년
    a = sorted([x for x in (raw.get('annual') or []) if M.num(x.get('revenue'))], key=lambda x: str(x['period']))[-3:]
    if len(a) == 3:
        v = [M.num(x['revenue']) for x in a]
        g1, g2 = _g(v[1], v[0]), _g(v[2], v[1])
        say = '두 해 연속 늘었다' if min(g1, g2) >= FLAT else '크게 뛴 뒤 한 해 쉬었다' if g1 >= FLAT and abs(g2) < FLAT else '늘었다가 줄었다' if g1 >= FLAT and g2 <= -FLAT else '줄었다가 다시 늘었다' if g1 <= -FLAT and g2 >= FLAT else '큰 변화가 없었다' if abs(g1) < FLAT and abs(g2) < FLAT else f'최근 한 해 {M.pct(g2)}'
        op = [M.num(x.get('op_income')) for x in a]
        tail = f" 영업이익률 {op[0] / v[0] * 100:.0f}% → {op[2] / v[2] * 100:.0f}%." if None not in (op[0], op[2]) else ''
        x = v[2] / v[0]
        put(3, 'f0', '과거', times(x) if x >= 1.15 else M.pct((x - 1) * 100), f"{say}.{tail}", {'t': 'bar', 'lab': [str(z['period'])[:4] for z in a], 'v': v, 'f': 'won'}, '연매출, 2년 전 대비')
    else:
        put(3, 'f0', '과거', '-', '3년치 연간 실적이 없다.', None, '자료 부족')
    # 4 펀더멘털 현재
    yoy, opm = g[-1]['v'] if g else None, None
    if M.num(l.get('revenue')) and M.num(l.get('op_income')) is not None:
        opm = l['op_income'] / l['revenue'] * 100
    if yoy is None:
        put(4, 'f1', '현재', '-', '1년 전 분기 실적이 없어 비교할 수 없다.', None, '자료 부족')
    else:
        small = M.num(y.get('revenue')) < (SMALL_KR if kr else SMALL_US)
        pw = {'빨라짐': '증가 속도가 빨라졌다', '느려짐': '증가 속도가 느려졌다', '들쭉날쭉': '분기마다 크게 들쭉날쭉하다', '비슷': '증가 속도는 비슷하다', None: ''}[p]
        c = '원' if kr else '달러'
        m = f"100{c}어치 팔면 {abs(opm):.0f}{c}{'을' if kr else '를'} {'남긴다' if opm >= 0 else '손해 본다'}." if opm is not None else ''
        put(4, 'f1', '현재', times(1 + yoy / 100) if small and yoy >= 100 else M.pct(yoy), (f"{won(y['revenue'])} → {won(l['revenue'])}. " if small else f'{pw}. ' if pw else '') + m,
            {'t': 'bar', 'lab': [x['end'][2:7].replace('-', '.') for x in g], 'v': [x['v'] for x in g], 'f': 'pct'}, '최근 분기 매출, 1년 전 대비')
    # 5 펀더멘털 미래
    if o and o['g1'] is not None:
        g0 = o['g0']
        d = '더 빨라진다' if o['g1'] > o['g0'] + 5 else '느려진다' if o['g1'] < o['g0'] - 5 else ''
        put(5, 'f2', '미래(기대)', M.pct(o['g1']), f"{f'올해 {M.pct(g0)}보다 {d}는' if d else f'올해({M.pct(g0)})와 비슷하다는'} 기대다. {w.get('fut') or ''}".strip(), {'t': 'bar', 'lab': ['작년', '올해', '내년'], 'v': [o['last'], o['r0'], o['r1']], 'f': 'won', 'est': 2}, '내년 매출 전망, 증권사 평균', w.get('fut_src'))
    else:
        put(5, 'f2', '미래(기대)', '전망 없음', '내년까지의 증권사 전망이 없다.', None, '')
    # 6 밸류에이션 과거
    if b['past']:
        put(6, 'v0', '과거', f"{b['past']:.0f}배 → {b['now']:.0f}배", moved(b), {'t': 'bar', 'lab': ['주가', b['lab'], '배수'], 'v': [b['px'], b['e'], b['m']], 'f': 'pct', 'cap': '1년 새 변화', 'hl': 2}, f"{b['mult']}, 1년 전과 지금")
    else:
        put(6, 'v0', '과거', '-', '1년 전 배수를 계산할 기록이 없다.', None, '자료 부족')
    # 7 밸류에이션 현재
    rv = [(x['n'], x['ps']) for x in rv if x['ps']]
    why = ('적자라 이익 대신 매출로 잰다. ' if (M.ttm(raw, 'net_income') or 0) <= 0 else '1년 전이 적자라 이익 대신 매출로 잰다. ') if b['k'] == 'revenue' else ''
    if b['now'] is None:
        put(7, 'v1', '현재', '-', '최근 1년 실적이 다 있지 않다.', None, '자료 부족')
    elif b['k'] == 'net_income' and pr['pe']:
        put(7, 'v1', '현재', f"{b['now']:.0f}배", f"{pr['who']} {pr['n']}곳 중간값은 {pr['pe']:.0f}배. {w.get('now') or ''}".strip(), {'t': 'bar', 'lab': ['이 회사', pr['who']], 'v': [b['now'], pr['pe']], 'f': 'x', 'hl': 0}, 'PER(주가 ÷ 1년 이익)')
    elif b['k'] == 'revenue' and rv:
        put(7, 'v1', '현재', f"{b['now']:.0f}배", f"{why}{', '.join(f'{n} {x:.0f}배' for n, x in rv)}.", {'t': 'bar', 'lab': [w.get('short') or '이 회사'] + [n for n, _ in rv], 'v': [b['now']] + [x for _, x in rv], 'f': 'x', 'hl': 0}, 'PSR(시가총액 ÷ 1년 매출)')
    else:
        put(7, 'v1', '현재', f"{b['now']:.0f}배", why + '견줄 만한 회사가 부족하다.', None, b['mult'])
    # 8 밸류에이션 미래
    fw = _pos((raw.get('vb') or {}).get('per_12mf')) if b['k'] == 'net_income' else b['cap'] / o['r1'] if o and o['r1'] and b['cap'] else None
    if fw and b['now']:
        if b['k'] == 'net_income' and pr['pe']:
            z = (b['now'] / pr['pe'] - 1) * 100
            t = f"이익이 {z:.0f}% 늘어야 {M._josa(pr['who'], '과', '와')} 같은 배수다." if z >= 5 else f"이익이 {abs(1 - pr['pe'] / b['now']) * 100 if pr['pe'] < b['now'] else (1 - b['now'] / pr['pe']) * 100:.0f}% 줄어야 {M._josa(pr['who'], '과', '와')} 같은 배수다." if z <= -5 else f"{M._josa(pr['who'], '과', '와')} 비슷한 배수다."
        else:
            t = f"{'이익' if b['k'] == 'net_income' else '매출'} 전망이 맞으면 이 배수가 된다."
        put(8, 'v2', '미래(기대)', f'{fw:.0f}배', f"{t} {w.get('fv') or ''}".strip(), {'t': 'bar', 'lab': ['지금', '전망대로면'], 'v': [b['now'], fw], 'f': 'x', 'est': 1}, f"{b['mult']}, {'앞으로 1년 이익' if b['k'] == 'net_income' else '내년 매출'} 전망 기준", w.get('fv_src'))
    else:
        put(8, 'v2', '미래(기대)', '전망 없음', '전망이 없어 계산하지 않았다.', None, '')
    if b['now'] and b['k'] == 'net_income' and (not pr['pe'] or b['now'] < pr['pe']) and ((raw.get('snap') or {}).get('type') or {}).get('cyclical'):
        out['v1']['line'] += ' 경기를 타는 업종은 이익이 가장 좋을 때 PER이 가장 낮다.'
    n = need(raw, o)
    chk = f"올해 전망을 맞추려면 남은 분기 매출이 {won(n['v'])}, 1년 전의 {times(n['x'])}여야 한다." if n else ''
    return {'head': verdict(b, o, p), 'sub': sub(b, o, p), 'cells': out, 'check': chk, 'base': b, 'pace': p, 'cap': b['cap'], 'also': w.get('also')}
