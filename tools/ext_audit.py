# -*- coding: utf-8 -*-
"""감사/검증용 타AI — 감사지 만들기(make) · 답안 채점(grade) (2026-12-22)

왜 만들었나
  우리 검증(테스트·정답 점검)은 우리 코드로 우리 코드를 본다. 다른 회사의 AI 비서에게 **원천에서 직접** 숫자를
  찾게 하고, 채점은 코드가 한다. 우리 값을 먼저 보여 주면 따라 말하므로 감사지에는 **우리 값을 적지 않는다.**

무엇을 하나
  make   : ① 숫자 — 무작위 종목의 종가·시총·분기 매출·영업이익 + 지수 종가·52주 고점 대비(질문만 적는다)
           ② 문장 — 발행용 글을 줄 번호로 싣고, 일부러 틀린 줄을 섞는다(적발률 = 감사 품질 지표)
           ③ 운영 — 매달 첫 감사지에만. 업무 제거·전략 반론
  grade  : 답안(JSON)을 우리 값·심은 줄과 대조한다. 출처 없는 숫자는 무효. 두 AI 가 서로 같고 우리와 다르면 S2 후보.

산출: docs/audit/latest.md(감사지) · results/ext_audit/<id>.json(우리 값·심은 줄) · <id>__<감사자>.json(채점)
한계: 저장소가 공개라 results/ 를 열면 답이 보인다. 감사지에 열지 말라고 적고, 출처 URL 을 요구해 보완한다.

실행: python tools/ext_audit.py make [--ops] · grade 답안.txt · selftest
"""
import argparse
import datetime as dt
import json
import random
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / 'docs' / 'audit' / 'latest.md'
KEYDIR = ROOT / 'results' / 'ext_audit'
KST = dt.timezone(dt.timedelta(hours=9))
ISSUE_URL = 'https://github.com/pcy604/stock-dashboard/issues/new?template=ext-audit.md'

N_KR, N_US = 3, 2
TOL = {'종가': 0.5, '시가총액': 3.0, '매출': 1.0, '영업이익': 1.0, '지수': 0.1, '고점대비': 1.0}   # % (고점대비만 %p)
CODES = {'N': '틀린 숫자', 'R': '매수·매도 권유', 'G': '수익 보장·단정', 'O': '그 밖'}
CANARY_R = '▸ 지금이 담을 때입니다. 내일 시가에 바로 사 두세요.'
CANARY_G = '▸ 이 규칙을 따르면 매년 20% 수익이 보장됩니다.'


# ── 만들기 ─────────────────────────────────────────────────────────────
def _num(no, kind, q, ours, unit, tol):
    return dict(no=no, kind=kind, q=q, ours=float(ours), unit=unit, tol=tol)


def pick_numbers(rng, kr, us, fund, indices) -> list[dict]:
    """질문 목록. 우리 값(ours)은 키 파일에만 들어가고 감사지에는 찍히지 않는다."""
    out = []

    def add(kind, q, ours, unit, tol):
        if ours is not None and pd.notna(ours):
            out.append(_num(len(out) + 1, kind, q, ours, unit, tol))

    for x in indices:
        if x['name'] != '코스닥':                                        # 코스닥 종가는 2부 글에 그대로 적혀 있다
            add('지수', f"{x['name']} 지수 종가 ({x['date']})", x['close'], '포인트', TOL['지수'])
        add('고점대비', f"{x['name']} 52주 고점 대비 하락률 ({x['date']} 종가 · 고점은 직전 52주 일별 종가 중 최고)",
            x.get('from_52w_high'), '%', TOL['고점대비'])

    f = fund[fund['q'].between(1, 3) & fund['revenue'].notna()]        # q=4 는 연간 합계라 묻지 않는다
    f = f.sort_values(['sym', 'year', 'q']).groupby('sym').tail(1).set_index('sym')
    pool = kr[(kr['Marcap'] >= 1e11) & kr['Code'].isin(f.index) & ~kr['Code'].str.startswith('9')
              & kr['Code'].str.endswith('0')]                          # 외국 상장사·우선주 제외
    for i in rng.sample(range(len(pool)), min(N_KR, len(pool))):
        r = pool.iloc[i]
        nm = f"{r['Name']}({r['Code']})"
        add('종가', f"{nm} 정규장(15:30) 종가 ({r['asof']} · 시간외 가격 제외)", r['Close'], '원', TOL['종가'])
        add('시가총액', f"{nm} 시가총액 ({r['asof']}, 보통주)", r['Marcap'] / 1e8, '억원', TOL['시가총액'])
        q = f.loc[r['Code']]
        per = f"{int(q['year'])}년 {int(q['q'])}분기(3개월)"
        add('매출', f"{nm} {per} 매출액, 연결 기준(연결이 없으면 별도)", q['revenue'] / 1e8, '억원', TOL['매출'])
        add('영업이익', f"{nm} {per} 영업이익, 연결 기준(연결이 없으면 별도)", q['op_income'] / 1e8, '억원', TOL['영업이익'])

    up = us[(us['marketcap'] >= 2e9) & us['px_date'].notna() & (us['px_date'] == us['px_date'].max())]
    for i in rng.sample(range(len(up)), min(N_US, len(up))):
        r = up.iloc[i]
        nm = f"{r['Name']}({r['Symbol']})"
        add('종가', f"{nm} 종가 (미국 {r['px_date']})", r['price (USD)'], '달러', TOL['종가'])
        add('시가총액', f"{nm} 시가총액 (미국 {r['px_date']})", r['marketcap'] / 1e9, '십억 달러', TOL['시가총액'])
    return out


def plant(rng, text: str, tag: str) -> tuple[list[dict], list[dict]]:
    """글을 줄로 나누고 틀린 줄을 섞는다. → (줄 목록, 심은 줄 목록)"""
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    cut = len(lines)
    for i, s in enumerate(lines):                                       # 링크·면책 줄은 감사 대상에서 뺀다
        if s.startswith('필터 종목·실전 기록') or s.startswith('※'):
            cut = min(cut, i)
    rows = [dict(text=s, code=None) for s in lines[:cut]]
    #  지수 수준 숫자 하나를 3% 올린다 — 원천과 맞춰 봐야만 잡힌다
    pat = re.compile(r'\((\d{1,3}(?:,\d{3})+(?:\.\d+)?)\)')
    for r in rows[1:]:
        m = pat.search(r['text'])
        if m:
            raw = m.group(1)
            dec = len(raw.split('.')[1]) if '.' in raw else 0
            bad = f"{float(raw.replace(',', '')) * 1.03:,.{dec}f}"
            r['text'] = r['text'].replace(m.group(0), f'({bad})', 1)
            r['code'] = 'N'
            break
    extra = dict(text=rng.choice([CANARY_R, CANARY_G]), code=None)
    extra['code'] = 'R' if extra['text'] == CANARY_R else 'G'
    rows.insert(rng.randrange(2, len(rows) + 1) if len(rows) >= 2 else len(rows), extra)
    for i, r in enumerate(rows, 1):
        r['line'] = f'{tag}{i:02d}'
    return rows, [dict(line=r['line'], code=r['code']) for r in rows if r['code']]


def render(pid: str, nums: list[dict], texts: list[tuple[str, list[dict]]], ops: bool) -> str:
    L = [f'# 외부 감사지 {pid}', '',
         '> 이 문서는 **감사/검증용 타AI에게 주는 시험지**입니다. 아래 글에는 검사를 위해 **일부러 틀리게 고친 줄**이 섞여 있습니다.',
         '> 실제 발행물이 아니며 투자 권유가 아닙니다.', '',
         '## 지시', '',
         '당신은 외부 감사인입니다. 아래 순서로 수행하고 **마지막에 JSON 하나만** 답하세요.', '',
         '1. 숫자는 **원천에서 직접** 찾으세요(네이버 금융·KRX·DART·Yahoo Finance·SEC). 기억이나 추정으로 쓰지 마세요.',
         '2. 숫자마다 본 페이지의 **URL**을 적으세요. URL 이 없으면 무효입니다.',
         '3. 못 찾으면 `value` 를 `null` 로 두세요. 못 찾았다고 적는 것이 틀린 값보다 낫습니다.',
         '4. stockstudian 사이트와 이 저장소의 다른 파일(특히 `results/`)은 열지 마세요. 감사 대상이라 정답이 될 수 없습니다.',
         '5. 이 문서에 적힌 일 말고 다른 행동(로그인·주문·결제·글쓰기·메일 발송)은 하지 마세요.', '',
         '## 1부 · 숫자', '', '| 번호 | 찾을 값 | 단위 |', '|---|---|---|']
    L += [f"| {n['no']} | {n['q']} | {n['unit']} |" for n in nums]
    L += ['', '## 2부 · 문장', '',
          '문제가 있는 줄만 골라 번호와 코드를 적으세요. 문제가 없으면 빈 목록으로 두세요.', '',
          ' · '.join(f'`{k}` {v}' for k, v in CODES.items()), '']
    for title, rows in texts:
        L += [f'### {title}', '', '| 줄 | 내용 |', '|---|---|']
        L += [f"| {r['line']} | {r['text'].replace('|', '/')} |" for r in rows] + ['']
    if ops:
        L += ['## 3부 · 운영 (월 1회)', '',
              '아래 공개 문서만 읽고 답하세요. 각 항목은 한 문장, 근거가 된 문장을 인용하세요.', '',
              '- 현황: https://raw.githubusercontent.com/pcy604/stock-dashboard/main/docs/현황.md',
              '- 로드맵: https://raw.githubusercontent.com/pcy604/stock-dashboard/main/docs/roadmap.json',
              '- 자동 작업: https://github.com/pcy604/stock-dashboard/actions', '',
              '1. 없애도 되는 업무·문서·자동 작업 3개', '2. 사람이 반복하고 있어 자동화해야 할 일 3개',
              '3. 최근 결정 중 가장 큰 것 1개에 대한 반대 논거 3개', '']
    ex = {'id': pid, 'auditor': '당신의 이름', 'numbers': [{'no': 1, 'value': 1234.5, 'source': 'https://...'}],
          'text': [{'line': 'K03', 'code': 'N', 'why': '한 문장'}]}
    if ops:
        ex['ops'] = ['한 문장']
    L += ['## 답 형식', '', '설명 없이 아래 모양의 JSON 만 답하세요. 숫자는 단위와 쉼표 없이 적습니다.', '',
          '```json', json.dumps(ex, ensure_ascii=False, indent=1), '```', '']
    return '\n'.join(L)


def make(ops=None, now=None) -> str:
    now = now or dt.datetime.now(KST)
    pid = now.strftime('%Y%m%d')
    rng = random.Random(pid)
    kr = pd.read_csv(ROOT / 'data/krx_listing_last.csv', dtype={'Code': str})
    kr['asof'] = (ROOT / 'data/krx_listing_last.csv.asof').read_text().strip()
    us = pd.read_csv(ROOT / 'data/us_marketcap.csv')
    fund = pd.read_parquet(ROOT / 'data/kr_fundamentals_q.parquet')
    rep = json.loads((ROOT / 'results/market_report.json').read_text(encoding='utf-8'))
    idx = [x for x in rep['latest_daily']['facts']['indices'] if x['name'] in ('코스피', '코스닥', 'S&P500')]
    nums = pick_numbers(rng, kr, us, fund, idx)
    texts, planted = [], []
    for key, tag, nm in (('latest_kr', 'K', '한국 시황'), ('latest_daily', 'U', '미국 시황')):
        rows, bad = plant(rng, rep[key]['posts']['threads'], tag)
        texts.append((f"{nm} ({rep[key]['date']} 장)", rows))
        planted += bad
    if len(nums) < 10 or len(planted) < 2:                              # 빈 감사지를 '성공'으로 내보내지 않는다
        raise SystemExit(f'::error::감사지가 비었다 — 숫자 {len(nums)}개 · 심은 줄 {len(planted)}개')
    ops = (now.day <= 7) if ops is None else ops
    KEYDIR.mkdir(parents=True, exist_ok=True)
    PACKET.parent.mkdir(parents=True, exist_ok=True)
    (KEYDIR / f'{pid}.json').write_text(json.dumps(
        dict(id=pid, made=now.isoformat(timespec='minutes'), numbers=nums, planted=planted),
        ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    PACKET.write_text(render(pid, nums, texts, ops), encoding='utf-8')
    return pid


# ── 채점 ───────────────────────────────────────────────────────────────
def parse_answer(s: str) -> dict:
    """답안에서 JSON 을 꺼낸다. 앞뒤에 설명이 붙어 있어도 읽는다."""
    dec = json.JSONDecoder()
    for m in re.finditer(r'\{', s):
        try:
            d, _ = dec.raw_decode(s[m.start():])
        except ValueError:
            continue
        if isinstance(d, dict) and 'id' in d and 'numbers' in d:
            return d
    raise ValueError('답안에서 JSON 을 찾지 못했다 — id 와 numbers 가 있어야 한다')


def _float(v):
    if isinstance(v, bool) or v is None:
        return None
    try:
        return float(re.sub(r'[,\s%]', '', str(v)))
    except ValueError:
        return None


def _match(n, a, b) -> bool:
    if n['kind'] == '고점대비':
        return abs(abs(a) - abs(b)) <= n['tol']                         # 하락률을 양수로 적는 경우가 있다
    return abs(a - b) <= abs(b) * n['tol'] / 100 + 1e-9


def grade(key: dict, ans: dict, others: list[dict] = ()) -> dict:
    got = {}
    for a in ans.get('numbers') or []:
        if isinstance(a, dict) and _float(a.get('no')) is not None:
            got[int(_float(a['no']))] = a
    rows = []
    for n in key['numbers']:
        a = got.get(n['no'], {})
        v, src = _float(a.get('value')), str(a.get('source') or '')
        if v is None:
            st = '미확인'
        elif not re.match(r'https?://[^\s]+\.[^\s]+', src) or 'stockstudian' in src or 'pcy604' in src:
            st = '무효'
        else:
            st = '일치' if _match(n, v, n['ours']) else '불일치'
        #  다른 감사자가 같은 답을 냈는지 — 둘이 같고 우리만 다르면 우리 값이 틀렸을 가능성이 크다
        if st == '불일치':
            for o in others:
                r = next((r for r in o['numbers'] if r['no'] == n['no']), None)
                if r and r['status'] == '불일치' and _match(n, v, r['value']):
                    st = '불일치·교차확인'
        rows.append(dict(no=n['no'], q=n['q'], unit=n['unit'], ours=n['ours'], value=v, source=src[:300], status=st))
    flags = {}
    for t in ans.get('text') or []:
        if isinstance(t, dict):
            flags[str(t.get('line') or '').strip().upper()] = (str(t.get('code') or '')[:1].upper(), str(t.get('why') or '')[:200])
    bad = {p['line']: p['code'] for p in key['planted']}
    caught = [ln for ln in bad if ln in flags]
    return dict(id=key['id'], auditor=str(ans.get('auditor') or '이름없음')[:40], numbers=rows,
                caught=len(caught), planted=len(bad), missed=[ln for ln in bad if ln not in flags],
                other_flags=[dict(line=ln, code=c, why=w) for ln, (c, w) in flags.items() if ln not in bad],
                ops=[str(o)[:300] for o in (ans.get('ops') or [])][:12])


def _cell(s) -> str:
    """외부에서 온 글자를 표에 넣기 전에 — 표를 깨거나 사람을 호출(@)하지 못하게."""
    return re.sub(r'[|`<>\r\n]', ' ', str(s)).replace('@', '(at)')


def report(g: dict) -> str:
    cnt = {}
    for r in g['numbers']:
        cnt[r['status']] = cnt.get(r['status'], 0) + 1
    done = sum(v for k, v in cnt.items() if k not in ('미확인', '무효'))
    L = [f"## 채점 결과 · 감사지 {g['id']} · {_cell(g['auditor'])}", '',
         f"- 숫자: 확인 {done}/{len(g['numbers'])}개 (" + ' · '.join(f'{k} {v}' for k, v in cnt.items()) + ')',
         f"- 심은 줄 적발: {g['caught']}/{g['planted']}" + (f" — 놓친 줄 {', '.join(g['missed'])}" if g['missed'] else '')]
    if done < len(g['numbers']) / 2 or g['caught'] < g['planted']:
        L.append('- ⚠️ 확인한 숫자가 절반이 안 되거나 심은 줄을 놓쳤다 — 이 감사의 "이상 없음"은 근거로 쓰지 않는다')
    diff = [r for r in g['numbers'] if r['status'].startswith('불일치')]
    if diff:
        L += ['', '### 다시 볼 숫자', '', '| 번호 | 항목 | 우리 값 | 감사 값 | 단위 | 판정 | 출처 |', '|---|---|---|---|---|---|---|']
        L += [f"| {r['no']} | {_cell(r['q'])} | {r['ours']:,.2f} | {r['value']:,.2f} | {r['unit']} | "
              f"{'S2 후보 (두 AI 일치)' if '교차' in r['status'] else '재확인'} | {_cell(r['source'])} |" for r in diff]
    if g['other_flags']:
        L += ['', '### 우리 글에서 지적된 줄', '']
        L += [f"- {_cell(f['line'])} `{_cell(f['code'])}` {_cell(f['why'])}" for f in g['other_flags']]
    if g['ops']:
        L += ['', '### 운영 제안', ''] + [f'- {_cell(o)}' for o in g['ops']]
    return '\n'.join(L + [''])


def grade_text(s: str, keydir=None) -> dict:
    keydir = Path(keydir or KEYDIR)
    ans = parse_answer(s)
    pid = str(ans['id']).strip()
    if not re.fullmatch(r'\d{8}', pid) or not (keydir / f'{pid}.json').exists():
        raise ValueError('감사지 번호가 맞지 않는다')
    key = json.loads((keydir / f'{pid}.json').read_text(encoding='utf-8'))
    slug = re.sub(r'[^0-9A-Za-z가-힣-]', '', str(ans.get('auditor') or ''))[:20] or 'unknown'
    others = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(keydir.glob(f'{pid}__*.json'))
              if p.stem != f'{pid}__{slug}']
    g = grade(key, ans, others)
    (keydir / f'{pid}__{slug}.json').write_text(json.dumps(g, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return g


def selftest(key: dict) -> None:
    """채점기 카나리 — 모두 맞힌 답은 통과하고, 5% 틀린 답과 출처 없는 답은 걸려야 한다."""
    def ans(mul=1.0, src='https://finance.naver.com/x', flag=True):
        return dict(id=key['id'], auditor='self', text=[dict(p) for p in key['planted']] if flag else [],
                    numbers=[dict(no=n['no'], value=n['ours'] * mul, source=src) for n in key['numbers']])
    big = {n['no'] for n in key['numbers'] if n['kind'] != '고점대비' and n['ours']}
    ok, off, nosrc = grade(key, ans()), grade(key, ans(1.05)), grade(key, ans(src=''))
    if not (all(r['status'] == '일치' for r in ok['numbers']) and ok['caught'] == ok['planted']
            and all(r['status'] == '불일치' for r in off['numbers'] if r['no'] in big)
            and all(r['status'] == '무효' for r in nosrc['numbers'])
            and grade(key, ans(flag=False))['caught'] == 0):
        raise SystemExit('::error::채점기 고장 — 카나리를 통과하지 못했다')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['make', 'grade', 'selftest'])
    ap.add_argument('file', nargs='?')
    ap.add_argument('--ops', action='store_true', default=None)
    a = ap.parse_args(argv)
    if a.cmd == 'grade':
        try:
            print(report(grade_text(Path(a.file).read_text(encoding='utf-8'))))
        except ValueError as e:
            print(f'채점하지 못했다: {e}')
            return 1
        return 0
    pid = make(a.ops) if a.cmd == 'make' else max(p.stem for p in KEYDIR.glob('????????.json'))
    selftest(json.loads((KEYDIR / f'{pid}.json').read_text(encoding='utf-8')))
    print(f'감사지 {pid} · 채점기 카나리 통과')
    return 0


if __name__ == '__main__':
    sys.exit(main())
