# -*- coding: utf-8 -*-
"""S3 팩터 선택 탐색 — '무엇을 살지' 자체를 바꾼다 (2026-12-07, 차니 "될성부른 떡잎인지 어캐 알아")

사전 등록: docs/research/2026-12-07_S3_팩터선택_사전등록.md

S1·S2 는 **팩터를 v1.9 그대로 고정한 채 숫자만** 흔들었다(1,847조합). 팩터 자체 —
어느 조건을 몇 개, 각 임계값을 얼마로 — 는 한 점도 안 흔들었다. S3 가 그것이다.

  S3a  다른 필터를 전부 떼고 조건 하나만 (모수 + 순위 rs 고정)        47개
  S3b  필터는 v1.9 그대로, 순위 필드만                              15개
  S3c  S3a 상위 8(필드 중복 제거) 2·3개 조합 × S3b 상위 3            ≤300개

⚠️ **검증 방식 (2026-12-07 차니 지적으로 전면 교체)**
한 번 자르는 학습/검증(2023-01-01 분할)은 **못 쓴다.** 코스피 학습 구간(2017-06~2022-12)은
5.6년 CAGR −1.1% 의 횡보·하락장이고, 검증 구간(2023-01~)은 3.9년 CAGR +23.7% 에
2026년 한 번의 −46% 붕괴가 들어간 완전히 다른 장이다. 그 분할로는 '검증에서 밀렸다' 가
과적합인지 '다른 레짐'인지 구분할 수 없고, 검증 구간은 사실상 **에피소드 하나(N=1)** 다.
→ 각 조합을 **전 구간 한 번** 돌리고
   ① **연도별·레짐별**로 성적을 갈라 적는다(한 해만 잘한 것을 걸러낸다),
   ② 다음 단계로 넘길 조합은 **두 레짐의 Calmar 중 작은 쪽**(min)으로 고른다,
   ③ 최종 판정은 **PBO(CSCV — 기간을 16조각, C(16,8)=12,870 가지 분할 전부)** + 가족 누적 DSR,
   ④ 진짜 외표본은 시간이 아니라 **다른 시장(US 패널)** 이다.

실행:  python research/factor_search.py --market KR --stage all
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import itertools
import json
import os
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 레짐 — 코스피 실측으로 가른다(사전 등록). 날짜는 결과를 보고 고르지 않았다.
REGIMES = {
    'KR': [('횡보·하락 17-06~22', '2017-06-01', '2022-12-31'),
           ('폭등·붕괴 23~',      '2023-01-01', None)],
    # US 는 KR 과 같은 창(2017-06~)으로 돌려 비교한다 — 시장만 바꾼 외표본이 되게.
    'US': [('17-06~22', '2017-06-01', '2022-12-31'),
           ('23~',      '2023-01-01', None)],
}


def _sweep():
    p = os.path.join(ROOT, 'research', 'sweep.py')
    sp = importlib.util.spec_from_file_location('_sweep_mod', p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ── 후보 조건 (사전 등록 — 결과를 보기 전에 정했다) ─────────────────────────
#   임계값은 '뜻이 있는 자리'(흑자 0 · PBR 1배 · RS 상위 30/20/10%)다.
#   커버리지 0% 인 gpm(한국 매출총이익률)은 뺀다.
CONDS: list[tuple[str, str, str, float]] = [
    *[('가치', 'per', '<=', v) for v in (10, 15, 25)],
    *[('가치', 'pbr', '<=', v) for v in (1.0, 1.5, 3.0)],
    *[('가치', 'psr', '<=', v) for v in (1, 2, 5)],
    *[('성장', 'rev_yoy', '>=', v) for v in (0, 10, 20)],
    *[('성장', 'op_yoy', '>=', v) for v in (0, 20, 50)],
    *[('성장', 'ni_yoy', '>=', v) for v in (0, 20)],
    *[('성장', 'rev_qoq', '>=', v) for v in (0, 5)],
    *[('질', 'roe', '>=', v) for v in (5, 10, 15)],
    *[('질', 'opm', '>=', v) for v in (5, 10)],
    *[('질', 'debt', '<=', v) for v in (100, 200)],
    ('전환', 'op_turn', '==', 1),
    ('전환', 'acc', '==', 1),
    *[('전환', 'oi_g', '>=', v) for v in (0, 3)],
    *[('모멘텀', 'rs', '>=', v) for v in (70, 80, 90)],
    ('모멘텀', 'rs_chg:13', '>=', 0),
    ('모멘텀', 'ma_gap:5', '>', 0),
    ('모멘텀', 'ma_gap:20', '>', 0),
    ('모멘텀', 'ma_x:10-40', '>', 0),
    *[('모멘텀', 'dist_hi:52', '>=', v) for v in (-10, -25)],
    ('모멘텀', 'nh:52', '==', 1),
    *[('모멘텀', 'ret:13', '>=', v) for v in (0, 10)],
    ('모멘텀', 'rsi:14', '>=', 50),
    ('모멘텀', 'macd_hist', '>', 0),
    ('모멘텀', 'vol_x:4', '>=', 1.5),
    *[('위험', 'vol:26', '<=', v) for v in (40, 60)],
]

# 순위 필드 후보 — (필드, 큰 값이 위인가)
RANKS: list[tuple[str, bool]] = [
    ('rs', True), ('rs_vec:13', True), ('rs_chg:13', True), ('ret:13', True),
    ('oi_g', True), ('op_yoy', True), ('rev_yoy', True), ('roe', True), ('opm', True),
    ('ma_gap:5', True), ('dist_hi:52', True), ('marcap', True),
    ('per', False), ('pbr', False), ('psr', False),
]

MAX_C = 300            # S3c 상한 (사전 등록)

# ── S4 양 시장 교집합 (사전 등록: docs/research/2026-12-07_S4_양시장교집합_사전등록.md) ──
#   S3 의 한국·미국 결과에서 **둘 다 상위 1/3** 에 든 것만. 손으로 베끼지 않고 결과 파일에서 읽는다.
S4_RANKS = [('psr', False), ('rs', True)]      # 교집합 순위 필드 + 현행
S4_K = (2, 3)                                  # 2~3개 조합 → C(6,2)+C(6,3) = 35


def cross_market(stage='a', key='조건', frac=3.0):
    """S3 결과 두 개를 읽어 '양 시장 모두 상위 1/frac' 인 항목을 돌려준다."""
    out = {}
    for mk in ('KR', 'US'):
        p = os.path.join(ROOT, 'results', f'factor_s3_{mk}_v19.json')
        if not os.path.exists(p):
            raise SystemExit(f'S3 결과가 없습니다: {p} — 먼저 --market {mk} --stage all 을 돌리십시오')
        with open(p, encoding='utf-8') as f:
            d = json.load(f)
        out[mk] = {r[key]: r.get('최소레짐_Calmar') for r in d[stage]}
    ks = [k for k in out['KR'] if k in out['US']
          and out['KR'][k] is not None and out['US'][k] is not None]
    cut = max(1, int(len(ks) / frac))
    rk = {m: {k: i for i, k in enumerate(sorted(ks, key=lambda x: -out[m][x]))} for m in out}
    both = [k for k in ks if rk['KR'][k] < cut and rk['US'][k] < cut]
    return both, {k: (out['KR'][k], out['US'][k]) for k in both}, cut, len(ks)

TOP_COND, TOP_RANK = 8, 3


def _ckey(c) -> str:
    _g, f, op, v = c
    return f'{f}{op}{v:g}' if isinstance(v, (int, float)) else f'{f}{op}{v}'


def _liq_filter(base: dict) -> list[dict]:
    """모수(시총 하한)만 남긴다 — 절대 안 건드린다."""
    return [f for f in base.get('filters', []) if f.get('field') == 'marcap']


def _spec_with(base: dict, conds: list, rank: tuple | None = None) -> dict:
    s = copy.deepcopy(base)
    s['filters'] = _liq_filter(base) + [dict(field=f, op=op, value=v) for _g, f, op, v in conds]
    s['logic'] = ''
    if rank:
        s['rank'] = dict(field=rank[0], desc=bool(rank[1]))
    return s


def _v19_conds(base: dict) -> list:
    """v1.9 의 필터(모수 제외) — S3b 는 필터를 그대로 두고 순위만 바꾼다."""
    return [('v19', f['field'], f['op'], f['value'])
            for f in base.get('filters', []) if f.get('field') != 'marcap']


# ── 성적 계산 (구간을 잘라 직접 — 레짐별로 보려면 필요하다) ──────────────
def _seg(eq: pd.Series, a=None, b=None) -> dict:
    """자본곡선 조각의 CAGR·MDD·Calmar. 조각이 짧으면 None."""
    if eq is None or len(eq) < 3:
        return dict(CAGR=None, MDD=None, Calmar=None, weeks=0)
    x = eq
    if a is not None:
        x = x[x.index >= pd.Timestamp(a)]
    if b is not None:
        x = x[x.index <= pd.Timestamp(b)]
    if len(x) < 3 or x.iloc[0] <= 0:
        return dict(CAGR=None, MDD=None, Calmar=None, weeks=len(x))
    yrs = max((x.index[-1] - x.index[0]).days / 365.25, 1e-6)
    cagr = ((x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1) * 100
    mdd = float((x / x.cummax() - 1).min()) * 100
    cal = (cagr / abs(mdd)) if mdd < -1e-9 else None
    return dict(CAGR=round(float(cagr), 2), MDD=round(mdd, 2),
                Calmar=(round(float(cal), 3) if cal is not None else None), weeks=len(x))


def _years(eq: pd.Series) -> dict:
    out = {}
    if eq is None or len(eq) < 3:
        return out
    for y, x in eq.groupby(eq.index.year):
        if len(x) > 5:
            out[int(y)] = round(float(x.iloc[-1] / x.iloc[0] - 1) * 100, 1)
    return out


def _eval(market, name, spec, meta, runner, S, QS):
    """한 조합을 **전 구간 한 번** 돌리고 전체·레짐별·연도별로 쪼개 적는다."""
    r = runner(copy.deepcopy(spec))
    eq = r.get('equity')
    st = QS._row(r.get('stats'))
    wk = QS._wk(eq)
    whole = _seg(eq)
    regs = [(nm, _seg(eq, a, b)) for nm, a, b in REGIMES.get(market, REGIMES['KR'])]
    cals = [g['Calmar'] for _nm, g in regs if g['Calmar'] is not None]
    row = dict(이름=name, **meta,
               CAGR=whole['CAGR'], MDD=whole['MDD'], Calmar=whole['Calmar'],
               Sharpe=S._py(st.get('Sharpe')), BM=S._py(st.get('BM')), 매도=S._py(st.get('n')),
               레짐={nm: g for nm, g in regs},
               최소레짐_Calmar=(round(min(cals), 3) if len(cals) == len(regs) else None),
               연도=_years(eq))
    return row, wk


def run_s3(market='KR', preset='v19', start=None, end=None, stage='all', tag=None) -> dict:
    S = _sweep()
    QS, UQ = S._mods()
    tag = tag or f's3_{market}_{preset}'
    split = 'none(CSCV)'
    n_guess = (len(CONDS) if stage in ('all', 'a') else 0) + (len(RANKS) if stage in ('all', 'b') else 0) \
        + (MAX_C if stage in ('all', 'c') else 0)
    # 전 구간 1회씩이므로 _prep 의 '1조합 = 2회' 를 반으로
    base, _idx, _P, runner, t0, _tot = S._prep(market, preset, split, start, end, max(1, n_guess // 2))
    fam = S._fam(market, preset, split, {})
    run_id = time.strftime('%Y%m%dT%H%M%S')

    b_row, b_wk = _eval(market, '출발 v1.9', base, {}, runner, S, QS)
    res = dict(run=run_id, tag=tag, kind='s3', market=market, preset=preset,
               eval='full-period + regime split + CSCV/PBO (2026-12-07 교체)',
               prereg='docs/research/2026-12-07_S3_팩터선택_사전등록.md',
               base=b_row)
    mats: dict[str, pd.Series] = {}

    def stage_run(items, kind):
        rows = []
        led = []
        for name, spec, meta in items:
            row, wk = _eval(market, name, spec, meta, runner, S, QS)
            rows.append(row)
            mats[f'{kind}|{name}'] = wk
            led.append(dict(fam=fam, run=run_id, tag=f'{tag}:{kind}', market=market, preset=preset,
                            split=split, combo={'이름': name}, spec_id=S._spec_id(spec),
                            sharpe=(float(QS._overfit().sharpe(np.asarray(wk, float))) if len(wk) > 2 else None),
                            CAGR=row['CAGR'], MDD=row['MDD'], Calmar=row['Calmar'],
                            최소레짐_Calmar=row['최소레짐_Calmar'], 매도=row['매도']))
        S.ledger_append(led)
        return rows

    if stage in ('all', 'a'):
        res['a'] = stage_run([(f'{c[0]}·{_ckey(c)}', _spec_with(base, [c]),
                               dict(묶음=c[0], 필드=c[1], 조건=_ckey(c))) for c in CONDS], 'a')
    if stage in ('all', 'b'):
        res['b'] = stage_run([(f'순위·{f}{"↓" if d else "↑"}', _spec_with(base, _v19_conds(base), (f, d)),
                               dict(순위필드=f, 큰값이위=bool(d))) for f, d in RANKS], 'b')
    if stage == 's4':
        conds, scores, cut, tot = cross_market('a')
        by = {_ckey(c): c for c in CONDS}
        miss = [k for k in conds if k not in by]
        if miss:
            raise SystemExit(f'교집합 조건 이름이 CONDS 와 안 맞습니다: {miss}')
        res['s4_intersection'] = dict(조건=conds, 점수=scores, 상위컷=f'{cut}/{tot}',
                                      순위필드=[list(r) for r in S4_RANKS])
        items = []
        for k in S4_K:
            for combo in itertools.combinations(conds, k):
                for rf in S4_RANKS:
                    items.append((' + '.join(combo) + f' | 순위 {rf[0]}',
                                  _spec_with(base, [by[x] for x in combo], rf),
                                  dict(조건들=list(combo), 순위필드=rf[0], 개수=k)))
        res['s4'] = stage_run(items, 's4')
    if stage in ('all', 'c') and res.get('a') and res.get('b'):
        picks = _pick_for_c(res['a'], res['b'], b_row)
        res['c_picks'] = picks
        by = {_ckey(c): c for c in CONDS}
        items = []
        for k in (2, 3):
            for combo in itertools.combinations(picks['conds'], k):
                for rf in picks['ranks']:
                    items.append((' + '.join(combo) + f' | 순위 {rf[0]}',
                                  _spec_with(base, [by[x] for x in combo], tuple(rf)),
                                  dict(조건들=list(combo), 순위필드=rf[0], 개수=k)))
        res['c'] = stage_run(items[:MAX_C], 'c')

    # ── 판정: PBO(CSCV) — 한 번 자르는 분할이 아니라 12,870 가지 분할 전부
    res['pbo'] = _pbo_of(mats, QS)
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'factor_{tag}.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def _pbo_of(mats: dict, QS) -> dict:
    """같은 주 인덱스로 맞춘 (T × N) 행렬에 CSCV 를 돌린다."""
    ks = [k for k, v in mats.items() if v is not None and len(v) > 50]
    if len(ks) < 4:
        return dict(n=len(ks), note='조합이 적어 PBO 생략')
    df = pd.concat([mats[k].rename(k) for k in ks], axis=1).dropna()
    if len(df) < 64:
        return dict(n=len(ks), weeks=len(df), note='주 수가 적어 PBO 생략')
    O = QS._overfit()
    m = df.to_numpy(float)
    sr = O.sharpe(m)
    best = int(np.argmax(sr))
    out = dict(n=m.shape[1], weeks=int(m.shape[0]), best=ks[best], **O.pbo(m))
    out['dsr_in_run'] = O.dsr(m[:, best], sr)
    return out


def _pick_for_c(a_rows, b_rows, b_row) -> dict:
    """사전 등록(12-07 교체) — **두 레짐 Calmar 중 작은 쪽**으로 줄 세운다.
    한 레짐만 잘한 조합을 다음 단계로 올리지 않기 위한 것이다. 같은 필드는 최상위 하나만."""
    def key(r):
        v = r.get('최소레짐_Calmar')
        return -1e9 if v is None or not np.isfinite(v) else v
    thin = max(10, (b_row.get('매도') or 0) / 3)
    seen, conds = set(), []
    for r in sorted(a_rows, key=key, reverse=True):
        if r['필드'] in seen or (r.get('매도') or 0) < thin:
            continue                     # 거래가 출발 전략의 1/3 미만 = 표본 부족(사전 등록 함정 1)
        seen.add(r['필드'])
        conds.append(r['조건'])
        if len(conds) >= TOP_COND:
            break
    ranks = [[r['순위필드'], bool(r['큰값이위'])] for r in sorted(b_rows, key=key, reverse=True)[:TOP_RANK]]
    return dict(conds=conds, ranks=ranks, 기준='두 레짐 Calmar 중 작은 쪽')


def report(res: dict):
    b = res['base']
    print(f"\n[{res['tag']}] {res['market']} · {res['preset']} · {res['elapsed_s']}s")
    print(f"  검증 방식: {res['eval']}")
    print(f"  사전 등록: {res.get('prereg')}")
    print(f"\n  출발 v1.9  전체 CAGR {b['CAGR']}% · MDD {b['MDD']}% · Calmar {b['Calmar']} · 매도 {b['매도']:.0f}건")
    for nm, g in b['레짐'].items():
        print(f"      {nm:22s} CAGR {g['CAGR']}% · MDD {g['MDD']}% · Calmar {g['Calmar']}")
    print(f"      연도별 {b['연도']}")
    thin = max(10, (b.get('매도') or 0) / 3)
    if res.get('s4_intersection'):
        x = res['s4_intersection']
        print(f"\n  S4 — 양 시장 모두 상위 {x['상위컷']} 에 든 조건: {', '.join(x['조건'])}")
        print(f"       순위 필드: {', '.join(f[0] for f in x['순위필드'])}")
    for kind, title in (('a', 'S3a 조건 하나씩'), ('b', 'S3b 순위 필드'), ('c', 'S3c 조합'),
                        ('s4', 'S4 양 시장 교집합')):
        rows = res.get(kind)
        if not rows:
            continue
        print(f"\n  ── {title} ({len(rows)}개) — **두 레짐 Calmar 중 작은 쪽** 상위 12")
        print(f"  {'':34s}{'최소레짐':>9}{'전체CAGR':>9}{'전체MDD':>8}{'레짐1':>8}{'레짐2':>8}{'매도':>6}")
        rs = sorted(rows, key=lambda r: -(r.get('최소레짐_Calmar') if r.get('최소레짐_Calmar') is not None else -1e9))
        for r in rs[:12]:
            g = list(r['레짐'].values())
            print(f"  {r['이름'][:32]:34s}{(r.get('최소레짐_Calmar') or 0):>9.2f}{(r['CAGR'] or 0):>8.1f}%"
                  f"{(r['MDD'] or 0):>7.1f}%{(g[0]['CAGR'] or 0):>7.1f}%{(g[1]['CAGR'] or 0):>7.1f}%"
                  f"{(r['매도'] or 0):>6.0f}" + ('  ⚠️표본부족' if (r.get('매도') or 0) < thin else ''))
    if res.get('c_picks'):
        print(f"\n  S3c 에 넣은 조건({res['c_picks']['기준']}, 필드 중복 제거): {', '.join(res['c_picks']['conds'])}")
        print(f"  S3c 순위 필드: {', '.join(f[0] for f in res['c_picks']['ranks'])}")
    p = res.get('pbo') or {}
    if p.get('pbo') is not None:
        O = _sweep()._mods()[0]._overfit()
        d = p.get('dsr_in_run') or {}
        print(f"\n  ── 판정 (CSCV — 기간 {p['blocks']}조각 · 분할 {p['splits']:,}가지 · 조합 {p['n']}개 · {p['weeks']}주)")
        print(f"     PBO {p['pbo']}  (IS 최고를 고르면 OOS 중앙값 이하로 떨어질 확률)")
        print(f"     IS→OOS 기울기 {p['is_oos_slope']}  (1=그대로 · ≤0=무관하거나 역행)")
        print(f"     OOS 샤프 중앙값 {p['oos_sr_best_median']} · 음수 비율 {p['oos_sr_best_neg']}")
        print(f"     이번 실행 최고 {p['best']} → DSR {d.get('dsr')} (SR {d.get('sr')} vs 운 SR0 {d.get('sr0')})")
        print(f"     → {O.verdict(d.get('dsr') or 0, p['pbo'])}")
    else:
        print(f"\n  PBO: {p.get('note')}")
    print("\n  ⚠️ 시간 외표본은 레짐 차이와 섞인다. 진짜 외표본은 **US 패널**이다 — --market US 로 같은 걸 돌려야 끝난다.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR', choices=['KR', 'US'])
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--start', default=None)
    ap.add_argument('--end', default=None)
    ap.add_argument('--stage', default='all', choices=['all', 'a', 'b', 'c', 's4'])
    ap.add_argument('--tag', default=None)
    a = ap.parse_args()
    report(run_s3(a.market, a.preset, a.start, a.end, a.stage, a.tag))


if __name__ == '__main__':
    main()
