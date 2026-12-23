# -*- coding: utf-8 -*-
"""누가 이끌고, 누가 가지고 있나 — 미국은 SEC 위임장(DEF 14A) 지분 표, 한국은 DART 최대주주 현황.
표를 확실히 읽지 못하면 값을 만들지 않고 빈 채로 돌려준다(이유는 'why')."""
from __future__ import annotations

import datetime as dt
import html
import re

GROUP = re.compile(r'(?i)(directors|officers).{0,60}(directors|officers).{0,60}group|(directors|officers).{0,60}as a group')
PCT = re.compile(r'(\d{1,3}(?:\.\d+)?)\s*%?$')


def _rows(seg):
    for r in re.findall(r'(?is)<tr[^>]*>(.*?)</tr>', seg):
        c = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip() for x in re.findall(r'(?is)<t[dh][^>]*>(.*?)</t[dh]>', r)]
        c = [x for x in c if x not in ('', '$', '%', '(', ')') and not re.fullmatch(r'\(\d+\)%?', x)]       # 각주 번호는 값이 아니다
        if c:
            yield c


def parse_proxy(doc: str) -> dict:
    """'임원·이사 전체' 행이 있는 표에서 1% 넘게 가진 사람·기관. 주식이 두 종류 이상이면 지분율과 의결권이 달라 읽지 않는다."""
    for t in re.findall(r'(?is)<table.*?</table>', doc):
        rs = list(_rows(t))
        g = next((c for c in rs if GROUP.search(c[0]) and len(c) > 2), None)
        if not g:
            continue
        head = ' '.join(' '.join(c) for c in rs[:4])
        if len(set(re.findall(r'(?i)class\s+([A-C])\b', head))) > 1:
            return {'why': '주식 종류가 둘 이상이라 지분율을 한 값으로 적을 수 없음'}

        def pct(c):
            m = PCT.search(c[-1])
            v = float(m[1]) if m and ('%' in c[-1] or '.' in c[-1]) else None
            return v if v is not None and v <= 100 else None
        out = [{'name': re.sub(r'\s*\(\d+\)', '', c[0]).strip(), 'pct': pct(c)} for c in rs if c is not g and len(c) > 2 and pct(c) and pct(c) >= 1]
        if pct(g) is None and not out:
            continue
        return {'holders': sorted(out, key=lambda x: -x['pct'])[:5], 'group': pct(g)}
    return {'why': '위임장에서 지분 표를 찾지 못함'}


def us(sym: str, officers: list) -> dict:
    import edgar_client as E
    off = [{'name': o.get('name'), 'title': o.get('title')} for o in officers or []][:5]
    f = E.filings(sym, form='DEF 14A', limit=1)
    if not f:
        return {'officers': off, 'why': '위임장 공시가 없음'}
    return dict(parse_proxy(E._get(f[0]['url']).text), officers=off, url=f[0]['url'], asof=str(f[0].get('date') or '')[:10], src='SEC 위임장(DEF 14A)')


def parse_major(rows: list) -> dict:
    """DART hyslrSttus — 보통주만, 기말 기준. '계' 행은 합계로만 쓴다."""
    out, total = [], None
    f = lambda v: float(re.sub(r'[^\d.]', '', str(v)) or 'nan')
    for x in rows or []:
        k, nm, p = str(x.get('stock_knd') or ''), str(x.get('nm') or '').strip(), f(x.get('trmend_posesn_stock_qota_rt'))
        if k and '보통' not in k and '의결권 있는' not in k:
            continue
        if nm in ('계', '합계', '소계'):
            total = p if total is None and p == p else total
        elif nm and p == p:
            out.append({'name': nm, 'pct': p, 'relate': str(x.get('relate') or '').strip()})
    out.sort(key=lambda x: -x['pct'])
    return {'holders': [x for x in out if x['pct'] >= 1][:5], 'group': total if total is not None else round(sum(x['pct'] for x in out), 2) if out else None}


def kr(sym: str) -> dict:
    import dart_client as D
    cc = D.corp_map().get(sym)
    if not cc:
        return {'why': 'DART 회사 번호를 찾지 못함'}
    ceo = (D._get(f'{D.BASE}/company.json', {'crtfc_key': D._key(), 'corp_code': cc}).json() or {}).get('ceo_nm')
    out = {'officers': [{'name': n.strip(), 'title': '대표이사'} for n in str(ceo or '').split(',') if n.strip()][:3]}
    y = dt.date.today().year
    for yr in (y, y - 1):
        for rc, nm in (('11014', '3분기'), ('11012', '반기'), ('11013', '1분기'), ('11011', '연간')):
            j = D._get(f'{D.BASE}/hyslrSttus.json', {'crtfc_key': D._key(), 'corp_code': cc, 'bsns_year': str(yr), 'reprt_code': rc}).json()
            if j.get('status') == '000' and (p := parse_major(j.get('list'))).get('holders'):
                return dict(out, **p, asof=f'{yr}년 {nm} 보고서', src='DART 최대주주 현황', url=f'https://dart.fss.or.kr/dsab007/main.do?textCrpNm={sym}')
    return dict(out, why='DART 최대주주 표를 받지 못함')
