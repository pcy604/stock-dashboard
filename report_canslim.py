# -*- coding: utf-8 -*-
"""CANSLIM 점수(C + A + N) — 체슬리투자자문 공개 리포트의 배점을 역산한 식. buza-bot decks/canslim.py 와 같은 식이다(값이 갈리면 테스트가 막는다).

C = 최근 분기 영업이익 증가율 − 5 (0~25) · A = 최근 3개 연도 영업이익 연평균 증가율 − 5 (0~25)
N = 업계 위치(0~10) + 20% 넘게 클 햇수 × 2 + 경쟁사 수(3곳 이상 −2) + 지배구조 개편(0~5) + 새 시장 성장률 ÷ 2 (0~25)
근거가 없는 N 항목은 0점으로 세되 '확인 못 함'으로 드러낸다 — 0점과 모름을 섞지 않는다. 점수 뒤의 수익률은 검증하지 않았다."""
from __future__ import annotations

CAP, HURDLE = 25.0, 5.0
clamp = lambda v, lo=0.0, hi=CAP: max(lo, min(hi, v))


def growth(cur, prior):
    return None if cur is None or not prior else (cur - prior) / abs(prior) * 100


def cagr(first, last, years):
    """시작이나 끝이 적자면 연평균 증가율을 정의할 수 없어 0 으로 둔다(원 리포트의 처리 그대로)."""
    if first is None or last is None or years <= 0:
        return None
    return 0.0 if first <= 0 or last <= 0 else ((last / first) ** (1 / years) - 1) * 100


def n_score(top=None, years=None, rivals=None, gov=None, market=None):
    """항목별 점수. None = 확인 못 함."""
    return {'업계 위치': top, '20% 넘게 클 햇수': None if years is None else years * 2, '경쟁사 수': None if rivals is None else (0 if rivals <= 2 else -2),
            '지배구조 개편': gov, '새 시장 성장률': None if market is None else round(clamp(market / 2))}


def grade(raw: dict, note: dict | None = None) -> dict | None:
    """리포트 재료 → 점수·근거. note['canslim'] = {rivals:[이름…], market:%, gov:점수, *_src:출처} 는 사람이 원문을 읽고 채운 값."""
    q, a, c = raw.get('q') or [], raw.get('annual') or [], (note or {}).get('canslim') or {}
    op = [r.get('op_income') for r in q]
    cur, prior = (op[-1], op[-5]) if len(op) >= 5 else (None, None)
    cg = growth(cur, prior)
    ya = [r.get('op_income') for r in a[:3]]
    ag = cagr(ya[2], ya[0], 2) if len(ya) == 3 else None
    if cg is None and ag is None:
        return None
    turn = cur is not None and prior is not None and prior <= 0 < cur
    C, A = None if cg is None else clamp(cg - HURDLE), None if ag is None else clamp(ag - HURDLE)
    if turn and C and raw.get('mcap') and cur * 4 / raw['mcap'] < .005:
        cn = '적자에서 막 흑자로 돌아서 만점이 나왔다. 이익 금액은 아직 작다'
    elif turn:
        cn = '적자에서 흑자로 돌아서 만점이 나왔다'
    else:
        cn = '두 분기 모두 적자다' if cur is not None and cur <= 0 else ''
    an = ('' if ag is None or (ya[0] > 0 and ya[2] > 0) else '3년 전이 적자라 증가율을 계산할 수 없어 규칙상 0점이다. 지금 이익이 약하다는 뜻이 아니다' if ya[0] > 0 else '최근 연도가 적자다')
    # N — 숫자로 확인되는 두 항목은 계산, 나머지는 노트가 있을 때만
    row = next((r for r in raw.get('peer_rows') or [] if r.get('지표') == '시총'), {})
    rk, n = row.get('순위'), row.get('비교수') or 0
    top = None if not rk or n < 3 else 10 if rk == 1 else 3 if rk == n else 5
    f, rev = raw.get('fest') or {}, [r.get('revenue') for r in a[:3]]
    base, yrs, bits = (rev[0] if rev else None), 0, []
    known = bool(base and f.get('revenue_0y'))
    for k, lab in (('0y', '올해'), ('1y', '내년')):
        e = f.get(f'revenue_{k}')
        if base and e:
            g = (e / base - 1) * 100
            bits.append(f'{lab} 전망 {g:+.0f}%')
            yrs += g >= 20
            base = e
    if len(rev) == 3 and rev[2] and rev[0] and rev[2] > 0:
        g = ((rev[0] / rev[2]) ** .5 - 1) * 100
        bits.append(f'최근 3년 연평균 {g:+.0f}%')
        yrs += g >= 20
        known = True
    riv = c.get('rivals')
    pts = n_score(top, min(3, yrs) if known else None, len(riv) if riv is not None else None, c.get('gov'), c.get('market'))
    why = {'업계 위치': f"{raw.get('peer_label') or '같은 업종'} {n}곳 중 시총 {rk}위" if top is not None else '비교할 회사가 부족',
           '20% 넘게 클 햇수': ', '.join(bits) or '매출 전망 없음', '경쟁사 수': f"{', '.join(riv)}{c.get('rivals_note') or ''}" if riv is not None else '공시를 아직 읽지 않음',
           '지배구조 개편': c.get('gov_why') or '공시를 아직 읽지 않음', '새 시장 성장률': c.get('market_why') or '믿을 만한 전망 자료 없음'}
    rows = [{'k': k, 'pt': v, 'why': why[k], 'src': c.get({'경쟁사 수': 'rivals_src', '지배구조 개편': 'gov_src', '새 시장 성장률': 'market_src'}.get(k, ''))} for k, v in pts.items()]
    N = sum(v for v in pts.values() if v is not None)
    r0 = lambda v: 0 if v is None else int(v + .5)
    return {'C': None if C is None else r0(C), 'A': None if A is None else r0(A), 'N': N, 'total': r0(C) + r0(A) + N, 'c_g': cg, 'a_g': ag, 'c_note': cn, 'a_note': an, 'turn': turn,
            'rows': rows, 'known': sum(x['pt'] is not None for x in rows), 'op': [prior, cur], 'years': [str(x.get('period')) for x in a[:3]][::-1], 'ops': ya[::-1]}


def letters(raw: dict, ex: dict) -> list:
    """점수에 섞지 않는 나머지 글자 — 충족(ok)·미충족(warn)·자료 없음(na)."""
    out, rs, m = [], raw.get('rs'), raw.get('ix_w') or []
    out.append({'name': 'L 주가 힘 (RS 80 이상)', 'state': 'na' if rs is None else 'ok' if rs >= 80 else 'warn', 'detail': '자료 없음' if rs is None else f'RS {rs:.0f}'})
    inv, ins = ex.get('inv') or {}, ex.get('insider') or {}
    if inv.get('frgn') is not None and inv.get('inst') is not None:
        t = inv['frgn'] + inv['inst']
        out.append({'name': 'S·I 수급 (외국인+기관, 20일)', 'state': 'ok' if t > 0 else 'warn', 'detail': f"{'순매수' if t > 0 else '순매도'} {abs(t):,.0f}억원"})
    else:
        out.append({'name': 'S·I 수급 (기관 매매)', 'state': 'na', 'detail': '자료를 받지 못함' if raw['kr'] else '미국은 하루 단위 무료 자료가 없음'})
    if len(m) >= 41:
        avg = sum(v for _, v in m[-40:]) / 40
        out.append({'name': 'M 시장 (지수가 40주 평균 위)', 'state': 'ok' if m[-1][1] > avg else 'warn', 'detail': f"{raw.get('ix_name', '').split(' ')[0]} {(m[-1][1] / avg - 1) * 100:+.0f}%"})
    else:
        out.append({'name': 'M 시장', 'state': 'na', 'detail': '자료 없음'})
    return out
