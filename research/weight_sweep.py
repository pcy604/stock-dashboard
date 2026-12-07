# -*- coding: utf-8 -*-
"""S6 집중도·불타기 — "최대비중 20% 는 반드시" 를 증거로 답한다 (2026-12-07 차니)

차니: *"워런 버핏도 그렇고 대부분의 대가들이 확실한 종목에 크게 베팅하는 게 중요하다고 하는데,
최대비중종목 비중이 20% 는 반드시 되어야 함. **20% × 5종목이 아니라, 최대비중 종목이 2~3개
있고 나머지 종목은 더 낮은 비중으로 운영하는 거지.** 그리고 불타기를 언제 해야 할지 이런
것도 잘 정해야 하고."*

## 12-07 아침 내가 틀린 것

`max_w=0.20` 만 올려 보고 "집중은 손해" 라고 적었다. 그건 차니가 말한 설계가 아니다 —
한도를 20% 로 올리면 10칸 × 20% = 200% 가 되어 **현금이 먼저 마른다**(노출 제한에 걸려
뒤에 오는 종목을 못 산다). 집중이 나쁜 게 아니라 **내 구현이 틀렸다.**

그래서 엔진에 `weight='tier'` 를 넣었다 — 순위 상위 n 종목에 w 씩, **남은 몫을 나머지가 나눈다.**
    tier(n=3, w=0.20) · max_pos 10  →  20·20·20 · 5.7×7  (합 100%)
    tier(n=2, w=0.25) · max_pos 10  →  25·25 · 6.25×8
한도(`max_w`)는 **덜어내는 천장**이고, tier 의 w 는 **사서 도달하는 목표**다. 둘은 다르다.

## 집중을 만드는 세 가지 길 — 이게 S6a 다

"최대비중 20%" 는 하나의 설계가 아니라 **세 갈래**다. 어느 길로 가느냐가 성적을 가른다.

  길① 불타기로 키운다   equal 목표 10% · 계단을 길게 → **이긴 종목만** 20% 에 닿는다.
                        누가 큰 비중을 가질지 **시장이 정한다.** 진 종목은 5% 에 머문다.
  길② 순위로 미리 준다   tier(n,w) · 상위 n 칸에 w 씩 → 누가 큰 비중을 가질지 **내가 정한다.**
                        by = arrive(먼저 산 순, 대조군) · rank(후보 순위) · gain(보유 수익률)
  길③ 종목 수를 줄인다   max_pos 5 → equal 목표가 저절로 20%. 단 이건 차니가 **아니라고 한**
                        "20% × 5종목" 이다. 그래도 재서 비교한다.

12-07 1차 실측(KR)에서 길②의 주간 재배치는 **노출을 0.62 → 0.77 로 밀어올렸다** — 매주 모든
칸을 목표까지 채워 사기 때문이다. 그래서 MDD 가 -29.7% → -47% 가 됐다. 집중이 나쁜 게 아니라
**노출 정책이 달라진 것**이다. 비교할 때 이걸 같이 적는다(`노출`).

## S6b 불타기 조건

`entry.on` — gain(현행, 진입가 대비) · last(직전 매수가 대비) · nh(그 주 52주 신고가) ·
rs_hold(RS 가 살 때보다 안 떨어짐) · ma(N주선 위). 뒤 셋은 **"오르는 중"을 확인하고 더 산다**.
계단(ladder)은 S6a 의 길① 과 같은 목록을 쓴다.

판정은 S3 와 같다 — **두 레짐(횡보·하락 17~22 / 폭등·붕괴 23~) Calmar 중 나쁜 쪽**, 그리고
CSCV/PBO. 한 레짐에서만 좋은 건 안 고른다.

실행:  python research/weight_sweep.py --market KR
       python research/weight_sweep.py --market KR --stage b
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod(name):
    sp = importlib.util.spec_from_file_location(f'_{name}_ws', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ── 길① 불타기 계단 — (이름, init, [(수익률%, 단위배수)…]) ────────────
#   단위 = 그 종목의 목표 비중(equal·max_pos 10 → 10%). 배수 0.5 = 5pp 추가.
#   합이 2.0 이면 "이긴 종목은 목표의 2배(=20%)까지 사서 올린다" 는 뜻이다.
#   max_w(덜어내는 천장) 30% 는 그대로 — 20% 까지는 **사서**, 그 위는 **주가가** 올린다.
LADDERS = [
    ('현행 5→10%',      0.5, [[10, 0.25], [20, 0.25]]),
    ('5→15%',           0.5, [[10, 0.5], [20, 0.5]]),
    ('5→20%',           0.5, [[10, 0.5], [20, 0.5], [35, 0.5]]),
    ('5→20% 빨리',      0.5, [[5, 0.5], [12, 0.5], [20, 0.5]]),
    ('5→20% 늦게',      0.5, [[15, 0.5], [30, 0.5], [50, 0.5]]),
    ('5→25%',           0.5, [[10, 0.5], [20, 0.5], [35, 0.5], [50, 0.5]]),
    ('5→30% 6단',       0.5, [[8, 0.5], [16, 0.5], [25, 0.5], [40, 0.5], [60, 0.5]]),
    ('10→20% 2단',      1.0, [[15, 0.5], [30, 0.5]]),
    ('10→30% 4단',      1.0, [[10, 0.5], [20, 0.5], [35, 0.5], [50, 0.5]]),
    ('불타기 없음 10%', 1.0, []),
]

# ── 길② tier ───────────────────────────────────────────────────────
TIER_N = [1, 2, 3, 5]
TIER_W = [0.15, 0.20, 0.25, 0.30]
TIER_BY = ['arrive', 'rank', 'gain']

# ── 길③ 종목 수 ────────────────────────────────────────────────────
POSN = [3, 5, 7, 10, 15]

BASELINES = ['equal', 'rank', 'mcap', 'inv_vol']

# ── S6b 불타기 조건 ────────────────────────────────────────────────
ONS = ['gain', 'last', 'nh', 'rs_hold', 'ma']
ONS_LADDERS = ['5→20%', '5→20% 빨리', '5→25%', '현행 5→10%']
MA_N = 10          # on='ma' 일 때 기준 주선


def _spec(base, **kw):
    s = copy.deepcopy(base)
    for k, v in kw.items():
        if k in ('on', 'ma', 'init', 'pyramid'):
            s.setdefault('entry', {})
            s['entry'] = dict(s.get('entry') or {})
            s['entry'][k] = v
        else:
            s[k] = v
    return s


def _profile(n, w, max_pos):
    """tier 프로파일을 사람 읽을 문장으로 — 보고서에 그대로 쓴다."""
    rest = max(0.0, 1.0 - w * min(n, max_pos)) / max(1, max_pos - n)
    return f'{w * 100:.0f}%x{min(n, max_pos)} + {rest * 100:.1f}%x{max(0, max_pos - n)}'


def _ladder_top(init, pyr, tgt):
    """그 계단으로 **사서** 도달하는 최대 비중(%). 주가 상승분은 뺀 순수 매수분."""
    return round((init + sum(x[1] for x in pyr)) * tgt * 100, 1)


def run(market='KR', preset='v19', stage='all', start=None, end=None, tag=None) -> dict:
    S, FS = _mod('sweep'), _mod('factor_search')
    QS, _UQ = S._mods()
    tag = tag or f's6_{market}'
    split = 'none(CSCV)'
    n_a = (len(LADDERS) + len(TIER_N) * len(TIER_W) * len(TIER_BY) + len(POSN) + len(BASELINES)) \
        if stage in ('all', 'a') else 0
    n_b = len(ONS) * len(ONS_LADDERS) if stage in ('all', 'b') else 0
    base, _idx, _P, runner, t0, _ = S._prep(market, preset, split, start, end, max(1, (n_a + n_b) // 2))
    fam = S._fam(market, preset, split, {})
    run_id = time.strftime('%Y%m%dT%H%M%S')
    max_pos = int(base.get('max_pos') or 10)
    tgt0 = 1.0 / max_pos                     # equal 목표 비중

    b_row, b_wk = FS._eval(market, '출발 v1.9', base, {}, runner, S, QS)
    res = dict(run=run_id, tag=tag, kind='s6', market=market, preset=preset, max_pos=max_pos,
               eval='full-period + regime split + CSCV/PBO',
               prereg='docs/research/2026-12-07_S6_집중도_불타기_사전등록.md',
               base=b_row, 길1_불타기=[], 길2_tier=[], 길3_종목수=[], 기준=[], 불타기조건=[])
    mats = {'base|v1.9': b_wk}
    led = []
    _last = {}

    def runner2(spec):
        r = runner(spec)
        _last['r'] = r
        return r

    def go(name, spec, meta, kind):
        row, wk = FS._eval(market, name, spec, meta, runner2, S, QS)
        mats[f'{kind}|{name}'] = wk
        led.append(dict(fam=fam, run=run_id, tag=f'{tag}:{kind}', market=market, preset=preset,
                        split=split, combo=dict(이름=name, **{k: v for k, v in meta.items() if k != '노출'}),
                        spec_id=S._spec_id(spec),
                        sharpe=(float(QS._overfit().sharpe(np.asarray(wk, float))) if len(wk) > 2 else None),
                        CAGR=row['CAGR'], MDD=row['MDD'], Calmar=row['Calmar'],
                        최소레짐_Calmar=row['최소레짐_Calmar'], 매도=row['매도']))
        return row

    def go2(name, spec, meta, kind):
        """노출(평균)까지 같이 재서 '집중 때문인가 노출 때문인가' 를 구분할 수 있게.
        한 번만 돌린다 — runner2 가 방금 돌린 원 결과를 _last 에 남긴다."""
        row = go(name, spec, meta, kind)
        ex = (_last.get('r') or {}).get('exposure')
        row['노출'] = round(float(ex.mean()), 2) if ex is not None and len(ex) else None
        return row

    def srt(rows):
        rows.sort(key=lambda r: -(r['최소레짐_Calmar'] if r['최소레짐_Calmar'] is not None else -9))
        return rows

    if stage in ('all', 'a'):
        for nm, init, pyr in LADDERS:
            sp = _spec(base, weight='equal', init=init, pyramid=copy.deepcopy(pyr))
            res['길1_불타기'].append(go2(f'계단 {nm}', sp,
                                       dict(계단=nm, 매수상한=_ladder_top(init, pyr, tgt0), 단=len(pyr)), 'a1'))
        srt(res['길1_불타기'])
        print(f"  길① 1위 {res['길1_불타기'][0]['이름']} — 최소레짐 {res['길1_불타기'][0]['최소레짐_Calmar']}", flush=True)

        for by in TIER_BY:
            for n in TIER_N:
                for w in TIER_W:
                    sp = _spec(base, weight='tier', tier={'n': n, 'w': w, 'by': by})
                    res['길2_tier'].append(go2(f'tier {by} n{n} w{w * 100:.0f}', sp,
                                             dict(by=by, n=n, w=w, 분포=_profile(n, w, max_pos)), 'a2'))
        srt(res['길2_tier'])
        print(f"  길② 1위 {res['길2_tier'][0]['이름']} — 최소레짐 {res['길2_tier'][0]['최소레짐_Calmar']}", flush=True)

        for n in POSN:
            sp = _spec(base, weight='equal', max_pos=n)
            res['길3_종목수'].append(go2(f'max_pos {n} (목표 {100 / n:.0f}%)', sp,
                                      dict(max_pos=n, 목표=round(100 / n, 1)), 'a3'))
        srt(res['길3_종목수'])

        for wname in BASELINES:
            res['기준'].append(go2(f'기준 {wname}', _spec(base, weight=wname), dict(종류=wname), 'a0'))
        srt(res['기준'])

    if stage in ('all', 'b'):
        lad = {nm: (init, pyr) for nm, init, pyr in LADDERS}
        for on in ONS:
            for lname in ONS_LADDERS:
                init, pyr = lad[lname]
                sp = _spec(base, weight='equal', on=on, ma=MA_N, init=init, pyramid=copy.deepcopy(pyr))
                res['불타기조건'].append(go2(f'{on} · {lname}', sp, dict(조건=on, 계단=lname), 'b'))
        srt(res['불타기조건'])
        print(f"  S6b 1위 {res['불타기조건'][0]['이름']} — 최소레짐 {res['불타기조건'][0]['최소레짐_Calmar']}", flush=True)

    S.ledger_append(led)
    res['시도'] = len(led)
    res['pbo'] = FS._pbo_of(mats, QS)
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'weight_{tag}.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def _tbl(rows, cols, n=12):
    out = []
    w = [max(len(str(c)), *(len(f"{r.get(c)}") for r in rows[:n])) for c in cols]
    out.append(' · '.join(str(c).ljust(w[i]) for i, c in enumerate(cols)))
    for r in rows[:n]:
        out.append(' · '.join(f"{r.get(c)}".ljust(w[i]) for i, c in enumerate(cols)))
    return '\n'.join(out)


def report(res: dict) -> str:
    b = res['base']
    L = [f"## S6 집중도·불타기 — {res['market']} {res['preset']} ({res['시도']}시도)",
         f"출발 v1.9: CAGR {b['CAGR']}% · MDD {b['MDD']}% · Calmar {b['Calmar']} · "
         f"**최소레짐 {b['최소레짐_Calmar']}** · 매도 {b['매도']}건",
         '',
         '판정 = 두 레짐 Calmar 중 **나쁜 쪽**. `노출` 은 평균 투자 비율 — 집중 때문인지 '
         '노출 때문인지 구분하려고 같이 적는다.']
    C = ['이름', '최소레짐_Calmar', 'CAGR', 'MDD', 'Calmar', '노출', '매도']
    for key, head, extra in [
            ('길1_불타기', '### 길① 불타기로 키운다 (equal 10% 목표 · 이긴 종목만 커진다)', ['매수상한']),
            ('길2_tier', '### 길② 순위로 미리 준다 (tier)', ['분포']),
            ('길3_종목수', '### 길③ 종목 수를 줄인다 (= "20%×5종목", 차니가 아니라고 한 것)', ['목표']),
            ('기준', '### 기준 비중 방식', []),
            ('불타기조건', '### S6b 불타기 조건 × 계단', ['조건', '계단'])]:
        rows = res.get(key) or []
        if rows:
            L += ['', head, _tbl(rows, C[:1] + extra + C[1:], 16)]
    p = res.get('pbo') or res.get('PBO') or {}
    if p.get('pbo') is not None:
        d = p.get('dsr_in_run') or {}
        L += ['', f"**PBO {p['pbo']}** — IS 최고를 고르면 OOS 중앙값 이하로 떨어질 확률 "
                  f"(분할 {p.get('splits')}가지 · 전략 {p.get('n')}개 · 주 {p.get('weeks')})",
              f"**IS→OOS 기울기 {p.get('is_oos_slope')}** — 1=그대로 · 0=무관 · **음수=역행**",
              f"이 런 안 DSR {d.get('dsr')} (SR {d.get('sr')} vs 운으로 나오는 최대 SR0 {d.get('sr0')})",
              f"IS 최고 = {p.get('best')}"]
    elif p.get('note'):
        L += ['', f"PBO: {p['note']}"]
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--stage', default='all', choices=['all', 'a', 'b'])
    ap.add_argument('--start')
    ap.add_argument('--end')
    ap.add_argument('--tag')
    a = ap.parse_args()
    r = run(a.market, a.preset, a.stage, a.start, a.end, a.tag)
    print()
    print(report(r))


if __name__ == '__main__':
    main()
