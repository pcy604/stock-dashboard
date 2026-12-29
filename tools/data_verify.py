# -*- coding: utf-8 -*-
"""데이터 전 종목 대조 (2026-12-24 차니 — "검증할 게 너무 많고 불일치가 계속 난다").

왜 — 이미 점검이 많은데도 또 새던 자리 셋
  ① 정답 점검(known_answers)은 **대표 종목 몇 개**를 본다. 나머지 수천 종의 한 칸은 아무도 안 봤다.
  ② 같은 사실을 여러 파일이 따로 갖고 있는데 **서로 같은지** 보는 곳이 없었다.
  ③ 점검은 돌았는데 **결과를 아무도 안 읽었다** — 두산밥캣이 네이버와 1,412배 다르다는 사실은
     results/kr_fin_mismatch.json 에 이미 적혀 있었다. reconcile_kr 은 원천이 사라져 12-12 부터 매일 죽고 있었다.

무엇
  scan      저장소 파일만 읽어(네트워크·AI 없음) 전 종목을 서로 대조 → results/data_verify.json(대장).
            대장은 '언제부터 열려 있나'를 기억하고, 운영 일보가 읽어 점검마다 한 줄로 올린다.
  trace 종목  한 종목의 같은 값이 파일마다 얼마로 적혀 있는지 나란히 보여 준다 + 원문 링크.

원칙
  · **고치지 않는다.** 어긋난 곳을 가리키기만 한다. 판정·수리는 data-verify 스킬 절차를 따른다.
  · 비교할 수 없으면 통과가 아니라 '비교 못 함'이다.
  · 카나리: 매번 점검마다 일부러 틀린 값을 하나 넣어 잡는지 본다. 못 잡으면 그 점검은 고장이다.
  · 정상으로 확인한 예외는 data/data_verify_known.json 에 **이유와 만료일**을 적는다. 기준을 늘려 끄지 않는다.

실행: python tools/data_verify.py [scan [--no-write]] | trace 005930
"""
import copy
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'results/data_verify.json'
KNOWN = ROOT / 'data/data_verify_known.json'
KST = timezone(timedelta(hours=9))
SHOW = 30                     # 대장에 싣는 종목 수(점검마다). 전체 건수는 n 에 따로 적는다

# 불일치 원인 — 스킬 문서의 표와 같은 이름을 쓴다
UNIT, FIELD, TIME, STALE, HOLE, SPLIT, DEAD = ('단위·통화', '다른 항목을 읽음', '기준 시각', '묵은 값', '구멍',
                                               '따로 받은 같은 값', '점검기 정지')


class Skip(Exception):
    """비교할 수 없음 — 통과로 세지 않는다."""


def _j(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8'))


def _by_sym(rel):
    return {x['sym']: x for x in _j(rel).get('stocks') or []}


def _num(x):
    try:
        x = float(x)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def load():
    """대조에 쓰는 파일. 하나가 없으면 그 파일을 쓰는 점검만 '비교 못 함'이 된다."""
    k = lambda: pd.read_csv(ROOT / 'data/krx_listing_last.csv', dtype={'Code': str}).drop_duplicates('Code').set_index('Code').to_dict('index')
    u = lambda: pd.read_csv(ROOT / 'data/us_marketcap.csv').drop_duplicates('Symbol').set_index('Symbol').to_dict('index')

    def fq():
        return pd.read_parquet(ROOT / 'data/kr_fundamentals_q.parquet', columns=['sym', 'year', 'q', 'revenue', 'fs_div'])

    def watch():
        packs = sorted(p.stem for p in (ROOT / 'results/ext_audit').glob('*.json') if '__' not in p.stem)
        return {'정답 점검': (_j('results/known_answers.json').get('generated'), 3),
                '한국 원천 대조': (_j('results/reconcile_kr.json').get('generated'), 4),
                '운영 일보': ((_j('results/ops_report.json').get('daily') or {}).get('date'), 4),
                '외부 감사지': (packs[-1] if packs else None, 9)}

    src = dict(perf=lambda: _by_sym('results/perf_latest.json'), perf_date=lambda: _j('results/perf_latest.json').get('date'),
               returns=lambda: _by_sym('results/returns.json'), mdd=lambda: _by_sym('results/mdd.json'),
               value=lambda: _by_sym('results/value_kr.json'), fund=lambda: _j('results/fund_snapshot.json')['stocks'],
               krx=k, krx_date=lambda: (ROOT / 'data/krx_listing_last.csv.asof').read_text().strip()[:10],
               uscap=u, fq=fq, mismatch=lambda: _j('results/kr_fin_mismatch.json'), watch=watch,
               today=lambda: datetime.now(KST).date())
    out = {}
    for name, fn in src.items():
        try:
            out[name] = fn()
        except Exception as e:
            out[name] = Skip(f'{name} 읽기 실패: {type(e).__name__}: {str(e)[:80]}')
    return out


class Data(dict):
    def __getitem__(self, k):
        v = super().__getitem__(k)
        if isinstance(v, Skip):
            raise v
        return v


CHECKS = []


def check(cid, cause, title, poison):
    """poison(D) = 일부러 틀리게 만들고 '잡혀야 할 종목'을 돌려준다(카나리)."""
    def deco(fn):
        CHECKS.append(dict(id=cid, cause=cause, title=title, fn=fn, poison=poison))
        return fn
    return deco


def _off(a, b, tol):
    a, b = _num(a), _num(b)
    return a is not None and b is not None and b != 0 and abs(a / b - 1) > tol


def _need(n, floor, what):
    if n < floor:
        raise Skip(f'{what} 비교 대상 {n}종 — 너무 적다(기대 {floor}+)')


def _set(D, name, sym, **kw):
    D[name][sym] = {**D[name][sym], **kw}
    return sym


def _pick(D, market, *also):
    """카나리로 망가뜨릴 종목 — 관련 파일에 다 있는 첫 대형주."""
    for s, x in sorted(D['perf'].items(), key=lambda t: -(_num(t[1].get('marcap')) or 0)):
        if x['market'] == market and all(s in D[a] for a in also):
            return s
    raise Skip('카나리로 쓸 종목 없음')


def _money(x):
    """어긋난 두 값 표시용(통화 기호 없음 — 한국 종목은 원, 미국 종목은 달러)."""
    v = _num(x)
    if v is None:
        return '-'
    for d, u in ((1e12, '조'), (1e8, '억')):
        if abs(v) >= d:
            return f'{v / d:,.1f}{u}'
    return f'{v:,.4g}' if abs(v) < 1000 else f'{v:,.0f}'


def _pairs(rows, floor, what, tol, la, lb):
    rows = [(s, a, b) for s, a, b in rows if _num(a) is not None and _num(b)]
    _need(len(rows), floor, what)
    return [(s, f'{la} {_money(a)} · {lb} {_money(b)}') for s, a, b in rows if _off(a, b, tol)]


def _kr_same_day(D, mine, krx, what, tol):
    """화면 ↔ 거래소. 화면 파일의 날짜는 거래일이 아니라 **만든 날**이라 주말·휴장일에는 늘 다르다(2026-12-26).
    날짜가 달라도 값이 80% 넘게 같으면 같은 거래일이다. 그보다 많이 어긋나면 다른 날일 수 있어 판정하지 않는다."""
    rows = [(s, x.get(mine), D['krx'][s][krx]) for s, x in D['perf'].items() if x['market'] == 'KR' and s in D['krx']]
    bad = _pairs(rows, 1000, what, tol, '화면', '거래소')
    if D['perf_date'] != D['krx_date'] and len(bad) > 0.2 * len(rows):
        raise Skip(f"기준일이 다르고 {len(bad):,}/{len(rows):,}종이 어긋난다 — 화면 {D['perf_date']} · 거래소 {D['krx_date']}")
    return bad


# ───────── 가격·시총 — 같은 사실, 다른 파일 ─────────
@check('kr_close', TIME, '한국 화면 현재가가 거래소 정규장 종가와 다르다(0.5%↑)',
       lambda D: _set(D, 'perf', (s := _pick(D, 'KR', 'krx')), curr_price=D['krx'][s]['Close'] * 1.05))
def _(D):
    return _kr_same_day(D, 'curr_price', 'Close', '한국 종가', 0.005)


@check('kr_cap', SPLIT, '한국 화면 시총이 거래소 시총과 다르다(2%↑)',
       lambda D: _set(D, 'perf', (s := _pick(D, 'KR', 'krx')), marcap=D['krx'][s]['Marcap'] * 1.3))
def _(D):
    return _kr_same_day(D, 'marcap', 'Marcap', '한국 시총', 0.02)


@check('us_cap_px', STALE, '미국 시총에 쓴 주가가 화면 현재가와 다르다(5%↑ — 며칠 묵은 주가로 시총을 계산)',
       lambda D: _set(D, 'uscap', (s := _pick(D, 'US', 'uscap')), **{'price (USD)': D['perf'][s]['curr_price'] * 1.2}))
def _(D):
    bad = _pairs([(s, x.get('curr_price'), D['uscap'][s]['price (USD)']) for s, x in D['perf'].items()
                  if x['market'] == 'US' and s in D['uscap']], 1500, '미국 주가', 0.05, '화면 주가', '시총 계산 주가')
    return [(s, f"{t}({D['uscap'][s]['px_date']})") for s, t in bad]


@check('shares', SPLIT, '두 화면의 시총이 서로 다른 주식 수로 계산됐다(10%↑ — 기간 수익률 ↔ 월간 성과)',
       lambda D: _set(D, 'returns', (s := _pick(D, 'US', 'returns', 'mdd')), marcap=D['returns'][s]['marcap'] * 2))
def _(D):
    rows = []
    for s, x in D['perf'].items():
        r, m = D['returns'].get(s), D['mdd'].get(s)
        v = [_num(z) for z in ((r or {}).get('marcap'), (m or {}).get('price'), x.get('marcap'), x.get('curr_price'))]
        if not all(v):
            continue
        if x['market'] == 'KR':
            # 한국 시총은 둘 다 거래소 목록에서 온다. 기간 수익률의 주가는 정규장 원본 때문에 시총보다 하루 늦을 수 있어
            #   (kr_price 12-28) 그 주가로 나누면 하루 등락이 '주식 수 차이'로 보였다(12-30 오탐 49건) → 시총끼리 견준다
            rows.append((s, v[0] / v[3], v[2] / v[3]))
        else:
            rows.append((s, v[0] / v[1], v[2] / v[3]))      # 주가가 다른 날이어도 주식 수로 되돌리면 비교된다
    return _pairs(rows, 2500, '주식 수', 0.10, '기간 수익률 쪽 주식 수', '월간 성과 쪽')


# ───────── 재무 — 있을 수 없는 값 ─────────
def _latest(D):
    f = D['fq']
    y = int(f.year.max())
    return f[f.year >= y - 1], y


@check('kr_rev_neg', FIELD, '한국 분기 매출이 음수다(최근 2년)',
       lambda D: _fq_put(D, lambda r: -abs(r)))
def _(D):
    f, _y = _latest(D)
    _need(f.sym.nunique(), 1500, '한국 분기 매출')
    return [(r.sym, f'{r.year}년 {r.q}분기 {_money(r.revenue)}') for r in f[f.revenue < 0].itertuples()]


@check('kr_rev_jump', UNIT, '한국 한 분기 매출이 그 종목 평소의 100배↑ 또는 1/100↓(최근 2년)',
       lambda D: _fq_put(D, lambda r: abs(r) * 1000))
def _(D):
    f, y = _latest(D)
    f = f[(f.q != 4) & (f.revenue > 0)]                      # q=4 는 연간 합계(CLAUDE.md)
    g = f.groupby('sym').revenue
    r = f.revenue / g.transform('median')
    _need(f.sym.nunique(), 1500, '한국 분기 매출')
    z = f[(g.transform('size') >= 4) & ((r > 100) | (r < 0.01))]
    return [(x.sym, f'{x.year}년 {x.q}분기 {_money(x.revenue)}(평소의 {r[x.Index]:.3g}배)') for x in z.itertuples()]


@check('kr_rev_sum', FIELD, '한국 1~3분기 매출 합이 연간 매출의 1.5배를 넘는다(최근 3년)',
       lambda D: _fq_put(D, lambda r: abs(r) * 50, full=True))
def _(D):
    f = D['fq']
    p = f[f.year >= int(f.year.max()) - 3].pivot_table(index=['sym', 'year'], columns='q', values='revenue').dropna()
    _need(len(p), 3000, '한국 연간 매출')
    p = p[p[4] > 0]
    r = (p[1] + p[2] + p[3]) / p[4]
    return [(s, f'{y}년 1~3분기 합이 연간의 {v:.1f}배') for (s, y), v in r[r > 1.5].items()]


def _fq_put(D, fn, full=False):
    """최근 분기 한 칸을 망가뜨린다. full = 네 분기가 다 있는 해를 고른다."""
    f = D['fq'] = D['fq'].copy()
    c = f[(f.revenue > 0) & (f.q == 3) & (f.year == int(f.year.max()) - (1 if full else 0))]
    n = f[(f.year >= int(f.year.max()) - 1) & (f.q != 4) & (f.revenue > 0)].groupby('sym').size()
    c = c[c.sym.map(n).fillna(0) >= 5]
    if full:
        c = c[c.sym.isin(f[(f.q == 4) & (f.year == int(f.year.max()) - 1) & (f.revenue > 0)].sym)
              & c.sym.isin(f[(f.q == 1) & (f.year == int(f.year.max()) - 1)].dropna().sym)
              & c.sym.isin(f[(f.q == 2) & (f.year == int(f.year.max()) - 1)].dropna().sym)]
    if c.empty:
        raise Skip('카나리로 쓸 분기 없음')
    med = c.revenue.median()                                 # 평소 규모가 중간인 종목으로 시험
    i = (c.revenue - med).abs().idxmin()
    f.loc[i, 'revenue'] = fn(f.loc[i, 'revenue'])
    return f.loc[i, 'sym']


@check('kr_vs_naver', SPLIT, '한국 분기 매출이 공시와 네이버에서 2배 넘게 다르다(최근 2년)',
       lambda D: (D['mismatch'].append(dict(sym='005930', year=(l := _samsung(D))[0], q=l[1], revenue=l[2], revenue_n=l[2] * 5)), '005930')[1])
def _(D):
    f, y = _latest(D)
    cur = {(r.sym, int(r.year), int(r.q)): r.revenue for r in f.itertuples()}
    out = []
    for m in D['mismatch']:
        a, b = _num(m.get('revenue')), _num(m.get('revenue_n'))
        now = _num(cur.get((m['sym'], int(m['year']), int(m['q']))))
        if not a or not b or now is None or _off(now, a, 0.01):
            continue                                         # 그 뒤 고쳐졌거나 비운 칸
        if a * b < 0 or not 0.5 <= a / b <= 2:
            out.append((m['sym'], f"{m['year']}년 {m['q']}분기 공시 {_money(a)} · 네이버 {_money(b)}"))
    return out


def _samsung(D):
    f = D['fq']
    r = f[(f.sym == '005930') & f.revenue.notna()].sort_values(['year', 'q']).iloc[-1]
    return int(r.year), int(r.q), float(r.revenue)


@check('rev_field', FIELD, '최근 4분기 매출이 음수이거나 영업이익이 매출보다 크다(매출이 아닌 항목을 읽었을 가능성)',
       lambda D: _set(D, 'fund', _pick(D, 'US', 'fund'), ttm_rev=1e6, ttm_op=9e9))
def _(D):
    rows = [(s, f, _num(f.get('ttm_rev')), _num(f.get('ttm_op'))) for s, f in D['fund'].items() if s in D['perf']]
    rows = [r for r in rows if r[2] is not None]
    _need(len(rows), 2500, '최근 4분기 매출')
    return [(s, f"매출 {_money(v)} · 영업이익 {_money(o)} · {f.get('q_end')}") for s, f, v, o in rows if v < 0 or (o or 0) > max(v, 0)]


@check('psr_two', SPLIT, '같은 종목의 매출 배수(PSR)가 두 화면에서 5배 넘게 다르다(가치 발굴 ↔ 공통 지표)',
       lambda D: _set(D, 'value', _pick(D, 'KR', 'value', 'fund'), psr=9999))
def _(D):
    rows = [(s, _num(v.get('psr')), _num(D['fund'][s].get('ttm_rev')), _num(D['perf'][s].get('marcap')))
            for s, v in D['value'].items() if s in D['fund'] and s in D['perf']]
    rows = [(s, a, m / r) for s, a, r, m in rows if a and r and r > 0 and m]
    _need(len(rows), 150, 'PSR')
    return [(s, f'가치 발굴 {a:,.1f}배 · 공통 지표 {b:,.1f}배') for s, a, b in rows if not 0.2 <= a / b <= 5]


@check('big_nofund', HOLE, '시총 상위 300위 안인데 최근 재무가 비어 있다',
       lambda D: (s := _pick(D, 'KR', 'fund'), D['fund'].pop(s))[0])
def _(D):
    out = []
    for m in ('KR', 'US'):
        top = sorted((x for x in D['perf'].values() if x['market'] == m), key=lambda x: -(_num(x.get('marcap')) or 0))[:300]
        _need(len(top), 300, f'{m} 시총 상위')
        out += [(x['sym'], f"{'한국' if m == 'KR' else '미국'} 시총 {i + 1}위") for i, x in enumerate(top) if x['sym'] not in D['fund']]
    return out


@check('watchers', DEAD, '점검기 자신이 멈췄다(결과 파일이 제때 새로 써지지 않음)',
       lambda D: (D['watch'].__setitem__('카나리', ('2000-01-01', 1)), '카나리')[1])
def _(D):
    out = []
    for name, (at, lim) in D['watch'].items():
        d = pd.to_datetime(str(at)[:10], errors='coerce') if at else pd.NaT
        age = None if pd.isna(d) else (D['today'] - d.date()).days
        if age is None or age > lim:
            out.append((name, f"마지막 {d.date() if age is not None else '기록 없음'} · 허용 {lim}일"))
    return out


# ───────── 실행 · 대장 ─────────
def live_syms():
    """실전 보유·계획 종목(공개본). 여기 걸리면 먼저 본다."""
    out = set()
    for rel, keys in (('live/public_perf.json', ('positions',)), ('live/plan_public.json', ('buys', 'adds', 'sells', 'holds'))):
        try:
            for s in (_j(rel).get('sleeves') or {}).values():
                out |= {x['sym'] for k in keys for x in s.get(k) or [] if isinstance(x, dict) and x.get('sym')}
        except Exception as e:
            print(f'실전 종목 읽기 실패({rel}): {type(e).__name__}')
    return out


def known(today):
    try:
        k = json.loads(KNOWN.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    return {x: v for x, v in k.items() if not x.startswith('_') and v.get('why') and str(v.get('until', '')) >= today.isoformat()}


def canary(D, c):
    """일부러 틀린 값을 잡는가. (성공?, 설명)"""
    try:
        P = Data(copy.deepcopy(dict(D)))
        want = c['poison'](P)
        return want in {s for s, _t in c['fn'](P)}, f'{want} 을 틀리게 했는데 못 잡음'
    except Skip as e:
        return None, str(e)
    except Exception as e:
        return False, f'{type(e).__name__}: {str(e)[:120]}'


def scan(D, prev=None, today=None, live=None, ok=None):
    today = today or datetime.now(KST).date()
    live, ok = live_syms() if live is None else live, known(today) if ok is None else ok
    names = {}
    for src, col in (('krx', 'Name'), ('perf', 'name')):
        v = dict.get(D, src)
        if isinstance(v, dict):
            names.update({s: x.get(col) for s, x in v.items() if x.get(col)})
    old = {c['id']: c for c in (prev or {}).get('checks') or []}
    res = []
    for c in CHECKS:
        was = old.get(c['id']) or {}
        row = dict(id=c['id'], cause=c['cause'], title=c['title'])
        try:
            hit = c['fn'](D)
            good, why = canary(D, c)
            if good is False:
                raise RuntimeError('카나리 실패 — ' + why)
        except Skip as e:                                    # 못 본 것은 해소가 아니다 → 지난 목록을 이어 간다
            res.append({**was, **row, 'state': '비교 못 함', 'why': str(e)})
            continue
        except Exception as e:
            res.append({**was, **row, 'state': '점검 고장', 'why': f'{type(e).__name__}: {str(e)[:160]}'})
            continue
        since = was.get('since') or {}
        by = {}
        for s, t in hit:
            by.setdefault(s, []).append(t)
        muted = sorted(s for s in by if f"{c['id']}:{s}" in ok)
        by = {s: t for s, t in by.items() if s not in muted}
        order = sorted(by, key=lambda s: (s not in live, since.get(s, today.isoformat()), s))
        res.append(dict(row, state='불일치' if by else '일치', n=len(by), muted=len(muted),
                        new=sorted(s for s in by if s not in since) if was.get('since') is not None else [],
                        solved=sorted(s for s in since if s not in by and s not in muted),
                        live=[s for s in order if s in live],
                        since={s: since.get(s, today.isoformat()) for s in order},
                        items=[dict(sym=s, name=names.get(s) or s, live=s in live, detail=' / '.join(by[s][:3])) for s in order[:SHOW]]))
    return dict(generated=datetime.now(KST).strftime('%Y-%m-%d %H:%M'), checks=res,
                n_bad=sum(r.get('n', 0) for r in res if r['state'] == '불일치'),
                n_blind=sum(r['state'] in ('비교 못 함', '점검 고장') for r in res))


def trace(D, sym):
    """한 종목의 같은 값을 파일별로 나란히."""
    def g(name, *ks):
        try:
            x = D[name].get(sym)
            return '없음' if x is None else ' · '.join(f'{k} {_money(x.get(k)) if _num(x.get(k)) is not None else x.get(k)}' for k in ks)
        except Skip as e:
            return str(e)
    kr = sym[:1].isdigit()
    L = [('화면 월간 성과', g('perf', 'name', 'curr_price', 'marcap')), ('기간 수익률', g('returns', 'marcap')),
         ('낙폭 표', g('mdd', 'price', 'marcap')), ('공통 재무(4분기 합)', g('fund', 'q_end', 'ttm_rev', 'ttm_op', 'ttm_ni', 'rev_yoy')),
         *([('거래소 목록', g('krx', 'Close', 'Marcap', 'Stocks')), ('가치 발굴', g('value', 'per_basis', 'per', 'psr', 'pbr'))] if kr
           else [('시총 원본', g('uscap', 'price (USD)', 'marketcap', 'shares', 'px_date'))])]
    for a, b in L:
        print(f'{a:16} {b}')
    if kr:
        try:
            f = pd.read_parquet(ROOT / 'data/kr_fundamentals_q.parquet')
            print(f[f.sym == sym].sort_values(['year', 'q']).tail(9).to_string(index=False))
        except Exception as e:
            print('분기 재무 읽기 실패:', e)
        print(f'원문  https://finance.naver.com/item/main.naver?code={sym} · https://dart.fss.or.kr/dsab007/main.do (회사명 검색)')
    else:
        print(f'원문  https://finance.yahoo.com/quote/{sym} · https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={sym}&type=10-Q')
    for c in CHECKS:
        try:
            for s, t in c['fn'](D):
                if s == sym:
                    print(f"⚠️ [{c['cause']}] {c['title']} — {t}")
        except Skip:
            pass


def main(argv):
    D = Data(load())
    if argv[:1] == ['trace']:
        if len(argv) < 2:
            sys.exit('종목 코드를 적는다: trace 005930')
        return trace(D, argv[1].upper())
    try:
        prev = json.loads(OUT.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        prev = {}
    r = scan(D, prev)
    for c in r['checks']:
        dot = {'일치': '✅', '불일치': '❌'}.get(c['state'], '⚪')
        print(f"{dot} [{c['cause']}] {c['title']} — " + (c['why'] if 'why' in c else f"{c['n']}종 · 새로 {len(c['new'])} · 확인된 예외 {c['muted']}"))
        for x in c.get('items', [])[:8] if c['state'] == '불일치' else []:
            print(f"     {'💰' if x['live'] else '  '}{x['name']}({x['sym']}) {x['detail']}")
    print(f"\n전 종목 대조: 불일치 {r['n_bad']}건 · 비교 못 함·고장 {r['n_blind']}개")
    if '--no-write' not in argv:
        OUT.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1:])
