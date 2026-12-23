# -*- coding: utf-8 -*-
"""산업 지도 — 단계별 숫자 신호와 병목 등급 (2026-12-23 차니: "산업 내 실제 병목은 어디인지").

  python tools/industry_map.py            # 숫자 신호 계산 → results/industry/<산업>.json (매주, quant-panel 뒤)
  python tools/industry_map.py --verify   # 근거·연결의 인용문이 SEC 원문에 글자 그대로 있는지 확인

입력  data/industry/<산업>.json = 사람이 공시를 읽고 쓴 단계·회사·제품·연결·근거(전부 출처 링크). AI 가 즉석에서 짓지 않는다.
등급  🔴 = 숫자 신호 둘 다 + 그 단계 물건이 모자란다고 말한 회사 2곳 이상(그중 **사 가는 쪽** 1곳 이상)
      🟡 = 한쪽만 · ⚪ = 둘 다 아님 · 계산할 회사가 3곳 미만이면 숫자 신호 없음
  ⚠️ 수주잔고는 근거로 치지 않는다 — 델의 AI 수주잔고는 사상 최대지만, 정작 메모리가 모자라 막힌 쪽이다.
숫자 신호 ① 단계 중앙 매출 증가율 > 지도 전체 중앙 ② 영업이익률이 자기 지난 2년 평균보다 높은 회사가 과반."""
import json
import os
import re
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANEL = os.environ.get('QP_DIR') or os.path.join(ROOT, 'results')
STALE_DAYS, MIN_CO, MIN_PAST = 180, 3, 4


def margins_us(syms) -> dict:
    """{종목: (최근 영업이익률, [지난 2년 값들])} — 패널의 최근 분기 이익률을 13주 간격으로 되짚는다."""
    d = pd.read_parquet(os.path.join(PANEL, 'quant_panel_US.parquet'), columns=['date', 'sym', 'opm'], filters=[('sym', 'in', list(syms))])
    out = {}
    for s, g in d.dropna(subset=['opm']).groupby('sym'):
        g = g.set_index('date')['opm'].astype(float).sort_index()
        past = [g[g.index <= g.index[-1] - pd.DateOffset(weeks=13 * i)] for i in range(1, 9)]
        past = [float(x.iloc[-1]) for x in past if len(x)]
        out[s] = (float(g.iloc[-1]), past)
    return out


def margins_kr(syms) -> dict:
    sys.path.insert(0, ROOT)
    from research.quant_panel import kr_quarterize
    d = pd.read_parquet(os.path.join(ROOT, 'data/kr_fundamentals_q.parquet'))
    q = kr_quarterize(d[d['sym'].isin(syms)].copy())
    out = {}
    for s, g in q.sort_values(['sym', 'year', 'q']).groupby('sym'):
        op, rv = g['op_income'].rolling(4).sum(), g['revenue'].rolling(4).sum()      # 미국 패널과 같은 '최근 4분기 합' 기준
        m = (op / rv * 100).where(rv > 0).dropna().tolist()
        if m:
            out[s] = (m[-1], m[-9:-1])
    return out


def shortage(ev: list, today) -> dict:
    """근거 → 살아 있는 것만 회사 단위로. {n, buyers}"""
    live = [e for e in ev if (pd.Timestamp(today) - pd.Timestamp(e['date'])).days <= STALE_DAYS]
    return dict(n=len({e['co'] for e in live}), buyers=len({e['co'] for e in live if e['side'] == 'buyer'}))


def grade(num: bool | None, sh: dict) -> str:
    """'red' · 'numbers'(숫자만) · 'filings'(공시만) · 'none' · 'unknown'(숫자를 못 재고 공시도 없음)"""
    doc = sh['n'] >= 2 and sh['buyers'] >= 1
    if num and doc:
        return 'red'
    return 'filings' if doc else 'numbers' if num else 'unknown' if num is None else 'none'


def compute(D: dict, fund: dict, mg: dict, today) -> dict:
    co = {}
    for c in D['companies']:
        f, (now, past), fl = fund.get(c['sym']) or {}, mg.get(c['sym']) or (None, []), c.get('filed') or {}
        if len(past) < MIN_PAST:                        # 상장이 짧으면 공시의 과거 이익률로 채운다(출처는 자료 파일에)
            past = past + (fl.get('opm_past') or [])
        yy = f.get('rev_yoy') if f.get('rev_yoy') is not None else fl.get('rev_yoy')
        co[c['sym']] = dict(rev_yoy=yy, q_end=f.get('q_end') or fl.get('q_end'), opm=None if now is None else round(now, 1),
                            opm_avg=round(sum(past) / len(past), 1) if len(past) >= MIN_PAST else None)
    pure = [c for c in D['companies'] if c['pure']]
    yo = lambda cs: [co[c['sym']]['rev_yoy'] for c in cs if co[c['sym']]['rev_yoy'] is not None]
    allmed = float(pd.Series(yo(pure)).median())
    st = {}
    for s in D['stages']:
        cs = [c for c in pure if c['stage'] == s['id']]
        y, m = yo(cs), [co[c['sym']] for c in cs if co[c['sym']]['opm'] is not None and co[c['sym']]['opm_avg'] is not None]
        ok = len(y) >= MIN_CO and len(m) >= MIN_CO
        a = float(pd.Series(y).median()) if ok else None
        up = sum(x['opm'] > x['opm_avg'] for x in m)
        sh = shortage([e for e in D['evidence'] if e['stage'] == s['id']], today)
        n1, n2 = (a > allmed, up * 2 > len(m)) if ok else (None, None)
        st[s['id']] = dict(n=len(cs), rev_yoy=a, opm=float(pd.Series([x['opm'] for x in m]).median()) if ok else None, up=up, n_margin=len(m),
                           grow=n1, margin_up=n2, shortage=sh, grade=grade(bool(n1 and n2) if ok else None, sh) if s['ready'] else 'todo')
    return dict(asof=str(today)[:10], all_rev_yoy=allmed, companies=co, stages=st)


def quotes(D: dict):
    for x in D['evidence'] + D['relief'] + D['links'] + [c['src'] for c in D['companies']] + [c['filed'] for c in D['companies'] if c.get('filed')]:
        yield x['url'], x['quote']


def _norm(t: str) -> str:
    return re.sub(r'\s+', '', t).replace('’', "'").replace('“', '"').replace('”', '"')


def verify(D: dict) -> list:
    """인용문이 원문에 없는 것들. SEC 는 연락처 헤더가 필요하다(없으면 예외)."""
    import html
    import time

    import requests
    ua = os.environ.get('SEC_CONTACT')
    if not ua:
        raise RuntimeError('SEC_CONTACT 없음')
    bad, txt = [], {}
    for u, q in quotes(D):
        if u not in txt:
            r = requests.get(u, headers={'User-Agent': f'industry-map {ua}'}, timeout=40)
            r.raise_for_status()
            txt[u] = _norm(html.unescape(re.sub(r'<[^>]+>', '', r.text)))
            time.sleep(.3)
        if _norm(q) not in txt[u]:
            bad.append((u, q))
    return bad


def main(argv) -> int:
    d = os.path.join(ROOT, 'data/industry')
    for fn in sorted(os.listdir(d)):
        with open(os.path.join(d, fn), encoding='utf-8') as f:
            D = json.load(f)
        if '--verify' in argv:
            bad = verify(D)
            print(D['name'], '인용', len(list(quotes(D))), '건 · 원문에 없음', bad)
            if bad:
                return 1
            continue
        with open(os.path.join(ROOT, 'results/fund_snapshot.json'), encoding='utf-8') as f:
            fund = json.load(f)['stocks']
        syms = [c['sym'] for c in D['companies']]
        kr = [s for s in syms if s[:1].isdigit()]
        R = compute(D, fund, {**margins_us([s for s in syms if s not in kr]), **margins_kr(kr)}, pd.Timestamp.today().normalize())
        os.makedirs(os.path.join(ROOT, 'results/industry'), exist_ok=True)
        with open(os.path.join(ROOT, 'results/industry', fn), 'w', encoding='utf-8') as f:
            json.dump(R, f, ensure_ascii=False, indent=1)
        for s in D['stages']:
            if s['ready']:
                print(s['name'], R['stages'][s['id']])
        print('전체 중앙', R['all_rev_yoy'], {k: (v['rev_yoy'], v['opm'], v['opm_avg']) for k, v in R['companies'].items()})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
