# -*- coding: utf-8 -*-
"""한국 종목 영문명 → locales/names_en.json {한글 이름: 영문 이름}  (2026-12-23, 영어 화면용)

  python tools/build_names_en.py            # 빠진 종목만 받아 더한다
출처 = Yahoo Finance 종목 정보(longName·shortName). 회사 꼬리표(Co., Ltd. 등)는 떼고, 우선주는 보통주 이름 + (Pref).
⚠️ Yahoo 는 사명이 바뀐 회사에 옛 이름을 오래 남긴다. 한글 발음과 맞지 않는 이름은 넣지 않고 화면에 한국어로 둔다
   (틀린 회사 이름보다 한국어가 낫다). 확인해서 고친 이름은 아래 locales/names_en_fix.json 이 이긴다.
"""
import concurrent.futures as cf
import csv
import difflib
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, FIX = (os.path.join(ROOT, 'locales', f) for f in ('names_en.json', 'names_en_fix.json'))
_TAIL = re.compile(r'(?:[\s,]+|(?<=[a-z]\.)|(?<=\)))(?:\(?publ\)?|Co\.?\s*,?\s*,?\s*Ltd\.?|Company Limited|Corporation|Incorporated|Corp\.?|Inc\.?|Limited|Ltd\.?|Company|Co\.?|LLC|PLC)[\s,.]*$', re.I)
_PREF = re.compile(r'^(.*?)(\d?)우(B|C)?(?:\(전환\))?$')
CHO = 'g kk n d tt r m b pp s ss  j jj ch k t p h'.split(' ')
JUNG = 'a ae ya yae eo e yeo ye o wa wae oe yo u wo we wi yu eu ui i'.split()
JONG = ' k k k n n n t l l m l l l l l m p p s s ng j ch k t p h'.split(' ')
WORDS = {'한국': 'korea', '대한': 'korea daehan', '전력': 'electric power', '제약': 'pharm', '증권': 'securities', '전자': 'electronics', '화학': 'chemical',
         '건설': 'construction', '산업': 'industrial', '생명': 'life', '과학': 'science', '바이오': 'bio', '홀딩스': 'holdings', '스팩': 'special purpose acquisition',
         '금속': 'metal', '제강': 'steel', '철강': 'steel', '식품': 'food', '반도체': 'semiconductor', '정보': 'information', '통신': 'communication',
         '시스템': 'system', '테크': 'tech', '에너지': 'energy', '화재': 'fire marine', '은행': 'bank', '지주': 'holdings financial', '기계': 'machinery',
         '공업': 'industrial', '시멘트': 'cement', '제지': 'paper', '자동차': 'motor', '항공': 'air aerospace', '해운': 'shipping', '방송': 'broadcasting', '리츠': 'reit',
         '글로벌': 'global', '엔지니어링': 'engineering', '소프트': 'soft', '네트웍스': 'networks', '미디어': 'media', '머티리얼즈': 'materials'}


def roman(s: str) -> str:
    for a, b in WORDS.items():
        s = s.replace(a, f' {b} ')
    o = ''
    for c in s:
        n = ord(c) - 0xAC00
        o += CHO[n // 588] + JUNG[n % 588 // 28] + JONG[n % 28] if 0 <= n < 11172 else c
    return o


def bones(s: str) -> str:
    """자음 뼈대 — '더블유게임즈' 와 'DoubleU Games' 가 비슷하게 나오게."""
    s = re.sub('[^a-z]', '', s.lower().replace('ph', 'p').replace('ch', 's').replace('sh', 's').replace('x', 'ks'))
    s = s.translate(str.maketrans('gcqfvtlzjb', 'kkkppdrssp'))
    return re.sub(r'(.)\1+', r'\1', re.sub('[aeiouwyh]', '', s))


def sim(ko: str, en: str) -> float:
    a, b = bones(roman(ko)), bones(en)
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def clean(n: str) -> str:
    n = re.sub(r'\s+', ' ', (n or '').replace(',.', '.,').strip())
    while True:
        m = _TAIL.sub('', n).strip(' ,.')
        if m == n or len(m) < 2:
            break
        n = m
    if n.upper() == n and re.search('[A-Z]{5}', n):                 # 전부 대문자 → 낱말 첫 글자만(짧은 약자는 그대로)
        n = re.sub(r'[A-Z]{5,}', lambda m: m[0].capitalize(), n)
    return n


def pref(name: str):
    m = _PREF.match(name)
    return m and (m[1], {'': 'Pref', '2': '2nd Pref', '3': '3rd Pref'}.get(m[2], f'{m[2]}th Pref'))


def fetch(code: str, market: str):
    for x in (('KS', 'KQ') if market.startswith('KOSPI') else ('KQ', 'KS')):
        try:
            q = urllib.request.Request(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}.{x}?range=1d&interval=1d', headers={'User-Agent': 'Mozilla/5.0'})
            m = json.load(urllib.request.urlopen(q, timeout=10))['chart']['result'][0]['meta']
            return m.get('longName'), m.get('shortName')
        except (urllib.error.URLError, KeyError, TypeError, ValueError, OSError):
            continue
    return None


def choose(ko: str, long: str | None, short: str | None, floor: float = 0.5):
    """(이름, 점수). 옛 사명으로 보이면 (None, 점수)."""
    c = [clean(x) for x in (long, short) if x and not re.match(r'^\d{6}\.', x)]
    c = [x for x in c if ('스팩' in ko) == bool(re.search(r'special purpose|SPAC', x, re.I))]
    if not c:
        return None, 0.0
    s = [sim(ko, x) for x in c]
    if s[0] >= floor:
        return c[0], s[0]
    i = s.index(max(s))
    if s[i] < floor:
        return None, s[i]
    same = difflib.SequenceMatcher(None, bones(c[0]), bones(c[i])).ratio() >= 0.6     # 짧은 이름은 긴 이름의 준말('MiwonComcl')
    return (c[0] if same else c[i]), s[i]


def load(p):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except OSError:
        return {}


def main():
    have, fix = load(OUT), load(FIX)
    rows = list(csv.DictReader(open(os.path.join(ROOT, 'data', 'krx_listing_last.csv'), encoding='utf-8-sig')))
    todo = [r for r in rows if re.search('[가-힣]', r['Name']) and r['Name'] not in have and r['Name'] not in fix and not (r['Code'][-1] != '0' and pref(r['Name']))]
    with cf.ThreadPoolExecutor(6) as ex:
        got = dict(zip([r['Name'] for r in todo], ex.map(lambda r: fetch(r['Code'], r['Market']), todo)))
    build(rows, have, fix, got)


def build(rows, have, fix, got):
    skip = []
    for ko, v in got.items():
        n, s = choose(ko, *v) if v else (None, 0.0)
        if n and not re.search('[가-힣]', n):
            have[ko] = n
        else:
            skip.append((round(s, 2), ko, v))
    have.update({k: v for k, v in fix.items() if v})
    for r in rows:                                   # 우선주 = 보통주 이름 + (Pref)
        p = r['Code'][-1] != '0' and pref(r['Name'])
        if p and p[0] in have:
            have[r['Name']] = f'{have[p[0]]} ({p[1]})'
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(dict(sorted(have.items())), f, ensure_ascii=False, indent=0)
    print(f'영문명 {len(have)}개 · 한국어로 둔 종목 {len(skip)}개')
    return skip


if __name__ == '__main__':
    sys.exit(main())
