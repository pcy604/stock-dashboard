# -*- coding: utf-8 -*-
"""종목 유형 6가지 — 텔레그램 봇 리포트(decks/lynch.py classify)와 같은 규칙. 유형마다 봐야 할 것이 다르다.
'언제 팔라'는 문장은 옮기지 않았다(권유로 읽힌다)."""
from __future__ import annotations

CYCLICAL = ('energy', 'oil', 'gas', 'basic materials', 'materials', 'steel', 'chemical', 'mining', 'metal', 'auto', 'airline', 'semiconductor', 'memory', 'shipping', '반도체', '메모리',
            '전자', '디스플레이', '조선', '석유화학', '배터리 소재', 'homebuild', 'construction', 'paper', 'forest', 'aluminum', 'copper',
            '에너지', '소재', '철강', '화학', '자동차', '항공', '해운', '건설', '정유', '비철')
TYPES = {
    'turnaround': ('회생주', '적자에서 살아나는 중인 회사. 살아나면 크게 오르고 못 살아나면 크게 잃는다.', ['버틸 현금이 있나', '빚 갚을 날이 언제인가', '좋아지는 이유가 분명한가']),
    'asset': ('자산주', '가진 현금이나 자산에 비해 값이 싼 회사.', ['자산이 시총의 얼마인가', '그 자산을 까먹고 있지 않나', '값이 드러날 계기가 있나']),
    'cyclical': ('경기순환주', '업황에 따라 이익이 크게 오르내리는 회사.', ['지금이 업황의 어디쯤인가', '이익이 최고일 때 PER이 가장 낮아 싸 보일 수 있다', '불황을 버틸 현금이 있나']),
    'fast': ('고성장주', '매출이 해마다 20% 넘게 크는 회사.', ['더 클 곳이 남아 있나', '성장 속도가 유지되나', '성장보다 값이 앞서지 않았나']),
    'stalwart': ('대형우량주', '한 해 10% 안팎으로 꾸준히 크는 큰 회사.', ['성장률이 10% 아래로 내려오지 않나', '본업이 흔들리지 않나', '값이 예전보다 비싸지 않나']),
    'slow': ('저성장주', '경제가 크는 만큼만 크는 회사.', ['배당을 꾸준히 주나', '배당이 감당할 만한가', '점유율을 잃고 있지 않나'])}


def classify(annual: list, q_op: list, mcap=None, cash=None, debt=None, equity=None, sector='', money=str) -> dict:
    """annual = [{'period','revenue','op_income'}] · q_op = 분기 영업이익(오래된 것부터) · money = 금액을 글자로 바꾸는 함수."""
    pts = lambda k, n: sorted((int(str(r['period'])[:4]), r[k]) for r in annual if r.get(k) is not None)[-n:]
    rev, op, q = pts('revenue', 4), pts('op_income', 5), [v for v in q_op if v is not None]
    n = rev[-1][0] - rev[0][0] if len(rev) >= 2 else 0
    g = ((rev[-1][1] / rev[0][1]) ** (1 / n) - 1) * 100 if n > 0 and rev[0][1] > 0 and rev[-1][1] > 0 else None

    def out(k, why, **kw):
        ko, what, check = TYPES[k]
        also = f'최근 {n}년 매출이 해마다 평균 {g:.0f}% 늘어 고성장주 성격도 함께 있다.' if k == 'cyclical' and (g or 0) >= 20 else ''
        return dict({'k': k, 'ko': ko, 'what': what, 'check': check, 'why': why, 'also': also}, **kw)
    if len(q) >= 4 and sum(q[-4:]) < 0:
        return out('turnaround', f'최근 1년 영업손실 {money(abs(sum(q[-4:])))}')
    if len(q) >= 5 and any(v < 0 for v in q[-5:-1]) and q[-1] > 0:
        return out('turnaround', '최근 1년 안에 영업이익이 흑자로 돌아섬')
    if mcap:
        if cash is not None and debt is not None and cash - debt >= .5 * mcap:
            return out('asset', f'빚을 뺀 현금 {money(cash - debt)}, 시총의 {(cash - debt) / mcap * 100:.0f}%')
        if equity and equity > 0 and mcap / equity < 1:
            return out('asset', f'시총이 회사 자본의 {mcap / equity:.2f}배')
    if any(k in (sector or '').lower() for k in CYCLICAL) and len(op) >= 4:
        v = [x for _, x in op]
        flip, mean = any(a * b < 0 for a, b in zip(v, v[1:])), sum(v) / len(v)
        swing = (max(v) - min(v)) / abs(mean) if mean else 99
        if flip or swing > 1:
            return out('cyclical', f'최근 {len(v)}년 동안 ' + ('흑자와 적자를 오감' if flip else f'영업이익이 {money(min(v))}에서 {money(max(v))} 사이로 크게 움직임'))
    if g is None:
        return {'k': None, 'ko': '분류하지 못함', 'what': '매출 기록이 짧아 성장 속도를 잴 수 없다.', 'check': [], 'why': '', 'also': ''}
    why = f'최근 {n}년 매출이 해마다 평균 {g:.0f}% 변함' if g < 0 else f'최근 {n}년 매출이 해마다 평균 {g:.0f}% 늘어남'
    if g >= 20 or g >= 8 and not (mcap and mcap >= (13.9e12 if money(1e12).endswith('원') else 10e9)):
        return out('fast', why)
    return out('stalwart' if g >= 8 else 'slow', why)
