# -*- coding: utf-8 -*-
"""S5 팩터 곡선 — 임계값을 조밀하게 쓸어 **곡선의 모양**을 본다 (2026-12-07 차니 지적)

차니: *"팩터 1개만 사용한다 치면, 그 1개 팩터의 값을 최솟값부터 최댓값까지 조밀한 분해능으로
하나씩 백테스팅해서 트렌드를 확인하고, 2개면 두 팩터의 숫자 조합을 조밀하게 조합해서
수익률 곡선을 그려보고, 이렇게 하나씩 팩터를 늘려서 최적 조합을 찾아야지."*

**맞다. S3 는 그렇게 안 했다.** S3a 는 팩터마다 임계값을 2~3점만 찍었다(per ≤ 10·15·25).
점 세 개로는 곡선을 못 그린다. 그래서 "per ≤ 10 이 좋다" 가 **진짜 신호인지, 그 점 하나가 운
좋게 튄 것인지** 구분할 방법이 없었다. 12-07 아침 `cooldown 8주 = 26.4%` 와 똑같은 함정이다.

## 이 파일이 S3 와 다른 점

곡선을 그리는 목적은 **최고점을 찾는 게 아니라 모양을 보는 것**이다.

      수익률                      수익률
        │   ╭──────╮                │        ╷
        │  ╱        ╲               │    ╷  ╱│╲  ╷
        │ ╱          ╲              │ ╷ ╱ ╲╱ │ ╲╱ ╲
        └──────────────▶ 임계값     └──────────────▶ 임계값
         넓은 고원 = 신호            뾰족한 톱니 = 노이즈
      (임계값이 좀 틀려도 된다)     (그 값에서만 좋다 = 과적합)

그래서 아래 네 가지를 **점수와 같이** 낸다. 이 중 '최고점' 은 셋째로 중요하다.
  ① 고원폭   — 최고의 90% 이상을 지키는 **연속** 구간이 전체의 몇 %인가 (넓을수록 신호)
  ② 인접안정 — 최고점 바로 양옆 두 점의 평균 ÷ 최고점 (1 에 가까울수록 신호)
  ③ 톱니     — 이웃 간 부호가 몇 번 뒤집히는가 ÷ 가능한 횟수 (0 = 매끈, 1 = 톱니)
  ④ 추세     — 임계값을 조일수록 성적이 단조롭게 오르는가 (순위상관)

## ⚠️ 이 곡선이 재는 것 — `mode` (2026-12-07 오후 정정)

`mode='replace'`(기본): **유동성 하한(시총)만 남기고** 그 팩터 하나로 필터를 **갈아치운다.**
  → 질문 = "v1.9 의 세 조건(RS≥80·흑자전환·5주선 위)을 이 팩터 하나로 대체하면?"
`mode='add'`: v1.9 의 필터를 **그대로 두고** 그 팩터를 **하나 더 얹는다.**
  → 질문 = "v1.9 에 이 조건을 추가하면?"

**둘은 전혀 다른 질문이고, 섞어 읽으면 틀린다.** 12-07 오후에 내가 그렇게 틀렸다 —
replace 결과를 보고 "모멘텀 팩터를 **더해도** 안 좋아진다" 라고 적었는데, 실제로 돌린 것은
"모멘텀 팩터 하나로 **갈아치우면**" 이었다. 그래서 두 모드를 다 돌리고 표에 모드를 적는다.
(같은 이유로 `research/factor_search.py` S3·`factor_grid2.py` S7 도 replace 다.)

## 임계값 격자 — 값이 아니라 **분위수** 로 자른다

`per` 은 1분위 1.45, 99분위 650 이다. 값으로 균등하게 자르면 30점 중 29점이 'PER 20 이상'
이라는 같은 뜻이 되어 곡선이 안 그려진다. 그래서 **패널의 실제 분위수**로 자른다 — 한 칸
움직일 때 통과 종목이 비슷한 폭으로 변한다. 화면·보고서에는 **실제 임계값**을 적는다.

실행:  python research/factor_curve.py --market KR --fields per,rs,oi_g --points 30
       python research/factor_curve.py --market KR            (전 필드)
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
    sp = importlib.util.spec_from_file_location(f'_{name}_fc', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ── 쓸 필드 ──────────────────────────────────────────────────────────
#   op: 조건의 방향. '>=' = 값이 클수록 통과 / '<=' = 작을수록 통과.
#   같은 필드를 양방향으로 보는 것(PER 이 너무 낮아도 나쁠 수 있다)은 2팩터 격자에서 범위로 본다.
FIELDS = [
    ('가치', 'per', '<='), ('가치', 'psr', '<='),
    ('성장', 'rev_yoy', '>='), ('성장', 'op_yoy', '>='), ('성장', 'ni_yoy', '>='), ('성장', 'rev_qoq', '>='),
    ('질', 'opm', '>='), ('전환', 'oi_g', '>='),
    ('모멘텀', 'rs', '>='), ('모멘텀', 'rs_chg:13', '>='), ('모멘텀', 'ma_gap:5', '>='),
    ('모멘텀', 'ma_gap:20', '>='), ('모멘텀', 'ma_x:10-40', '>='), ('모멘텀', 'dist_hi:52', '>='),
    ('모멘텀', 'ret:13', '>='), ('모멘텀', 'rsi:14', '>='), ('모멘텀', 'macd_hist', '>='),
    ('모멘텀', 'vol_x:4', '>='), ('위험', 'vol:26', '<='),
]
# 커버리지가 얇아 '그 조건' 이 아니라 '그 기간' 을 고르게 되는 필드 — 돌리되 반드시 표시한다.
#   한국 재무상태표(DART)가 2021-04 부터라 전 구간 커버리지가 15% 대다.
THIN = {'pbr': '한국 2021-04~ (전 구간 커버리지 16%)', 'roe': '한국 2021-04~ (15%)',
        'debt': '한국 2021-04~ (16%)', 'ni_yoy': 'PER 역산이라 적자면 공백 (32%)',
        'per': '적자면 공백 (44%)'}
# 0/1 필드 — 곡선이 아니라 case. 켜고/끄고 둘뿐이다.
DIGITAL = [('전환', 'op_turn'), ('전환', 'acc'), ('모멘텀', 'nh:52')]

LO, HI = 0.02, 0.98        # 격자 양 끝 분위수 — 바깥 2% 는 종목이 거의 없어 곡선이 요동친다


def grid_for(P, field: str, op: str, n: int) -> list[float]:
    """패널의 실제 분위수로 임계값 격자를 만든다. 반환은 **실제 값**(오름차순, 중복 제거)."""
    return [v for v, _q in grid_q(P, field, n)]


def grid_q(P, field: str, n: int) -> list[tuple[float, float]]:
    """(실제 값, 그 값의 분위수). 분위수를 같이 들고 다녀야 '최고점이 격자 끝인가' 를 볼 수 있다."""
    v = pd.Series(np.asarray(P.get(field), float).ravel())
    v = v.replace([np.inf, -np.inf], np.nan).dropna()
    if len(v) < 100:
        return []
    qs = np.linspace(LO, HI, int(n))
    seen, out = set(), []
    for q in qs:
        x = round(float(v.quantile(q)), 4)
        if x not in seen:
            seen.add(x)
            out.append((x, round(float(q), 3)))
    return sorted(out)


def coverage(P, field: str) -> float:
    """그 필드가 패널에서 **비어 있지 않은** 비율.

    ⚠️ 커버리지가 낮은 필드에 조건을 걸면 그 조건이 아니라 **'그 값이 있는 종목'** 을 고른다.
    US `oi_g` 는 커버리지 50% 인데 최고점이 2분위(-68.69, 거의 안 걸러내는 값)였다 —
    성적이 좋아진 이유는 조건이 아니라 **데이터가 있는 절반만 샀기 때문**일 수 있다.
    """
    v = np.asarray(P.get(field), float)
    return round(float(np.isfinite(v).mean()), 3)


def _dead(p: dict) -> bool:
    """이 점은 **매매가 한 건도 없었다** — 성적이 아니라 '해당 없음'이다.

    2026-12-07: KR add 모드에서 `op_yoy >= x` 30점이 전부 CAGR 0% 로 **평평한 선**으로 그려졌다.
    v1.9 의 `op_turn==1`(흑자전환) 이 이미 걸려 있어 `op_yoy` 는 늘 결측이고, 거기에 조건을 더하면
    후보가 0종목이 된다 — 수익률 0% 가 아니라 **돌려본 적이 없는 것**이다.
    0% 로 찍으면 '조건을 조여도 성적이 안 변한다'(평탄)로 읽혀 거짓 결론이 나온다.
    판별: 매도 0건 + CAGR 0 + MDD 0 → 자산곡선이 한 번도 움직이지 않았다.
    """
    return (not p.get('매도')) and not (p.get('CAGR') or 0) and not (p.get('MDD') or 0)


def _blank_dead(pts: list[dict]) -> int:
    """무매매 점의 성적을 None 으로 비운다(모양·기준초과 계산에서 자동으로 빠진다)."""
    n = 0
    for p in pts:
        if _dead(p):
            n += 1
            p['무매매'] = True
            for k in ('CAGR', 'MDD', 'Calmar', '최소레짐_Calmar'):
                p[k] = None
            p['레짐'] = None
    return n


def _shape(x: list[float], y: list[float]) -> dict:
    """곡선의 모양 — 고원폭 · 인접안정 · 톱니 · 추세. 최고점보다 이것들이 먼저다."""
    y = np.asarray([np.nan if v is None else v for v in y], float)
    ok = np.isfinite(y)
    if ok.sum() < 5:
        return dict(n=int(ok.sum()))
    yy, xx = y[ok], np.asarray(x, float)[ok]
    i = int(np.argmax(yy))
    best = float(yy[i])
    out = dict(n=int(len(yy)), 최고=round(best, 3), 최고임계=round(float(xx[i]), 4),
               중앙=round(float(np.median(yy)), 3), 최저=round(float(yy.min()), 3))
    if best <= 0:
        out['고원폭'] = out['인접안정'] = None
    else:
        # ① 고원폭 — 최고의 90% 이상을 지키는 **연속** 구간(최고점을 품은 것)의 폭
        good = yy >= best * 0.9
        lo = i
        while lo > 0 and good[lo - 1]:
            lo -= 1
        hi = i
        while hi < len(yy) - 1 and good[hi + 1]:
            hi += 1
        out['고원폭'] = round((hi - lo + 1) / len(yy), 3)
        # ② 인접안정 — 최고점 양옆 두 점의 평균 ÷ 최고점
        nb = [yy[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(yy)]
        out['인접안정'] = round(float(np.mean(nb)) / best, 3) if nb else None
    # ③ 톱니 — 이웃 차분의 부호가 뒤집히는 비율
    d0 = np.diff(yy)
    # 평탄 — 임계값을 움직여도 **성적이 한 숫자도 안 바뀐** 구간의 비율.
    #   2026-12-07: US `rs` 는 30점 전부 같은 값이었는데 고원폭 1.00 · 인접 1.00 · 톱니 None 으로
    #   찍혀 '완벽한 고원' 처럼 보였다. 실제로는 **그 조건이 아무것도 안 걸러낸 것**이다.
    #   (v1.9 의 rs_min 80 이 이미 더 센 조건이어서 US 에서는 후보가 안 바뀐다 — nh_check 의 '무효 섭동'과 같은 일)
    out['평탄'] = round(float((d0 == 0).mean()), 3) if len(d0) else None
    d = d0[d0 != 0]
    out['톱니'] = round(float((np.sign(d[1:]) != np.sign(d[:-1])).mean()), 3) if len(d) > 2 else None
    # ④ 추세 — 임계값과 성적의 순위상관(조일수록 좋아지는가)
    out['추세'] = round(float(pd.Series(xx).rank().corr(pd.Series(yy).rank())), 3)
    return out


def _vs_base(x: list[float], y: list[float], base: float | None, mult: float = 1.5) -> dict:
    """**출발선 기준** 폭 — 고원폭의 약점을 메운다.

    고원폭은 '최고의 90%' 를 기준으로 하니, 좋은 구간 안에 한 점만 크게 튀면
    그 구간 전체가 고원이 아닌 것처럼 보인다(12-07 vol:26 이 그랬다 — 24~62 가 전부
    출발선의 2~5배인데 45 하나가 0.98 로 튀어 고원폭이 0.03 으로 나왔다).
    그래서 '출발 전략의 mult 배를 넘는 점이 몇 %인가 · 그게 몇 점 연속인가' 를 같이 센다.
    """
    if base is None or not np.isfinite(base) or base <= 0:
        return {}
    yy = np.asarray([np.nan if v is None else v for v in y], float)
    ok = np.isfinite(yy)
    if ok.sum() < 5:
        return {}
    xx, yy = np.asarray(x, float)[ok], yy[ok]
    g = yy >= base * mult
    best = cur = 0
    lo = hi = None
    c0 = None
    for i, v in enumerate(g):
        if v:
            cur = cur + 1 if cur else 1
            c0 = i if cur == 1 else c0
            if cur > best:
                best, lo, hi = cur, c0, i
        else:
            cur = 0
    return dict(기준=round(float(base), 3), 배수=mult, 초과비율=round(float(g.mean()), 3),
                최장연속=int(best),
                연속구간=([round(float(xx[lo]), 4), round(float(xx[hi]), 4)] if best >= 2 else None))


def _with(FS, base, conds, mode):
    """mode='replace' → 모수만 남기고 교체 · 'add' → 출발 전략 필터에 **더한다**."""
    if mode == 'add':
        s = copy.deepcopy(base)
        s['filters'] = list(base.get('filters') or []) + [dict(field=f, op=op, value=v) for _g, f, op, v in conds]
        s['logic'] = ''
        return s
    return FS._spec_with(base, conds)


def run(market='KR', preset='v19', fields=None, points=30, start=None, end=None,
        tag=None, digital=True, mode='replace') -> dict:
    S, FS = _mod('sweep'), _mod('factor_search')
    QS, _UQ = S._mods()
    tag = tag or f'curve_{market}' + ('_add' if mode == 'add' else '')
    picks = [f for f in FIELDS if not fields or f[1] in fields]
    digs = [d for d in DIGITAL if digital and (not fields or d[1] in fields)]
    # 돌릴 점 수를 먼저 센다(진행률 때문에) — 격자는 아래에서 패널을 읽고 만든다
    base, _idx, P, runner, t0, _ = S._prep(market, preset, 'none(CSCV)', start, end,
                                           max(1, (len(picks) * points + len(digs)) // 2))
    fam = S._fam(market, preset, 'none(CSCV)', {})
    run_id = time.strftime('%Y%m%dT%H%M%S')
    b_row, _ = FS._eval(market, '출발 v1.9', base, {}, runner, S, QS)
    res = dict(run=run_id, tag=tag, kind='curve', market=market, preset=preset, points=int(points),
               mode=mode,
               질문=('v1.9 의 필터를 그대로 두고 이 조건을 **더하면**?' if mode == 'add'
                   else 'v1.9 의 세 조건을 이 팩터 하나로 **갈아치우면**?'),
               grid='분위수(2~98%)로 자르고 실제 값으로 적는다', base=b_row, 곡선=[], case=[])

    led = []
    for g, f, op in picks:
        gq = grid_q(P, f, points)
        vals = [v for v, _q in gq]
        qof = dict(gq)
        if not vals:
            print(f'  ⏭  {f}: 값이 너무 적어 건너뜀')
            continue
        pts = []
        for v in vals:
            spec = _with(FS, base, [(g, f, op, v)], mode)
            row, wk = FS._eval(market, f'{f}{op}{v:g}', spec, {}, runner, S, QS)
            pts.append(dict(임계=v, 분위=qof.get(v), CAGR=row['CAGR'], MDD=row['MDD'], Calmar=row['Calmar'],
                            최소레짐_Calmar=row['최소레짐_Calmar'], 매도=row['매도'],
                            레짐=[x['CAGR'] for x in row['레짐'].values()]))
            led.append(dict(fam=fam, run=run_id, tag=f'{tag}:{f}', market=market, preset=preset,
                            split='none(CSCV)', combo={'이름': f'{f}{op}{v:g}', '모드': mode},
                            spec_id=S._spec_id(spec),
                            sharpe=(float(QS._overfit().sharpe(np.asarray(wk, float))) if len(wk) > 2 else None),
                            CAGR=row['CAGR'], MDD=row['MDD'], Calmar=row['Calmar'],
                            최소레짐_Calmar=row['최소레짐_Calmar'], 매도=row['매도'],
                            curve_field=f, curve_x=v))
        dead = _blank_dead(pts)
        if dead:
            print(f'  ⚠️  {f}: {dead}/{len(pts)}점이 **매매 0건**(후보 없음) — 성적 아님, 비움', flush=True)
        x = [p['임계'] for p in pts]
        ys_c = [p['최소레짐_Calmar'] for p in pts]
        ys_g = [p['CAGR'] for p in pts]
        res['곡선'].append(dict(묶음=g, 필드=f, 방향=op, 점=pts, 얇음=THIN.get(f),
                               커버리지=coverage(P, f), 출발매도=b_row.get('매도'), 무매매점=dead,
                               모양_Calmar=_shape(x, ys_c),
                               모양_CAGR=_shape(x, ys_g),
                               기준초과_Calmar=_vs_base(x, ys_c, b_row.get('최소레짐_Calmar')),
                               기준초과_CAGR=_vs_base(x, ys_g, b_row.get('CAGR'), 1.2)))
        m = res['곡선'][-1]['모양_Calmar']
        print(f"  ✓ {f:12s} {len(pts):3d}점 · 최고 {m.get('최고')} @ {m.get('최고임계')} "
              f"· 고원폭 {m.get('고원폭')} · 인접 {m.get('인접안정')} · 톱니 {m.get('톱니')}", flush=True)

    for g, f in digs:
        spec = _with(FS, base, [(g, f, '==', 1)], mode)
        row, wk = FS._eval(market, f'{f}==1', spec, {}, runner, S, QS)
        res['case'].append(dict(묶음=g, 필드=f, CAGR=row['CAGR'], MDD=row['MDD'],
                                Calmar=row['Calmar'], 최소레짐_Calmar=row['최소레짐_Calmar'],
                                매도=row['매도'], 레짐=[x['CAGR'] for x in row['레짐'].values()]))
        led.append(dict(fam=fam, run=run_id, tag=f'{tag}:{f}', market=market, preset=preset,
                        split='none(CSCV)', combo={'이름': f'{f}==1', '모드': mode}, spec_id=S._spec_id(spec),
                        sharpe=(float(QS._overfit().sharpe(np.asarray(wk, float))) if len(wk) > 2 else None),
                        CAGR=row['CAGR'], MDD=row['MDD'], Calmar=row['Calmar'],
                        최소레짐_Calmar=row['최소레짐_Calmar'], 매도=row['매도'])) 
        print(f"  ✓ {f:12s} case — 최소레짐 {row['최소레짐_Calmar']} · CAGR {row['CAGR']}%", flush=True)

    S.ledger_append(led)
    res['시도'] = len(led)
    res['유효시도'] = effective_trials(res)
    res['elapsed_s'] = round(time.time() - t0, 1)
    p = os.path.join(ROOT, 'results', f'factor_{tag}.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return res


def effective_trials(res: dict) -> dict:
    """조밀 스윕의 **유효 시도 수**.

    한 팩터의 인접 임계값은 독립 시도가 아니다 — per ≤ 14.0 과 per ≤ 14.1 은 거의 같은
    포트폴리오다. DSR 의 N 은 독립 시도를 전제하므로, 조밀하게 돌렸다고 N 을 그대로 세면
    합격선이 **거짓으로** 올라간다(반대 방향의 자기기만: 아무것도 통과 못 하게 만들어 놓고
    "엄격하게 했다" 고 말하게 된다).

    여기서는 곡선마다 '서로 다른 성적' 의 수로 센다 — 이웃과 **Calmar 가 5% 넘게 다른 점**의
    수. 매끈한 곡선(진짜 신호)은 점이 30개여도 유효 시도가 몇 개뿐이고, 톱니(노이즈)는
    거의 30개 다 센다. 노이즈를 많이 쏜 쪽이 더 높은 합격선을 받는다 — 그게 맞다.
    """
    nom = eff = 0
    for c in res.get('곡선', []):
        y = [p.get('최소레짐_Calmar') for p in c['점']]
        y = [v for v in y if isinstance(v, (int, float)) and np.isfinite(v)]
        nom += len(c['점'])
        if len(y) < 2:
            eff += len(y)
            continue
        k, last = 1, y[0]
        for v in y[1:]:
            if abs(v - last) > max(0.05 * max(abs(last), 1e-9), 0.02):
                k += 1
                last = v
        eff += k
    nom += len(res.get('case', []))
    eff += len(res.get('case', []))
    return dict(명목=nom, 유효=eff, 비율=round(eff / nom, 3) if nom else None)


def _line(c: dict, mk: str, vk: str) -> str:
    """한 팩터의 한 줄. 커버리지·최고점 분위·매도비를 **점수와 같은 줄에** 둔다 —
    따로 두면 아무도 안 본다(12-07 US oi_g 를 하루 믿은 이유)."""
    m, v = c[mk], (c.get(vk) or {})
    f = lambda k: ('-' if m.get(k) is None else f"{m[k]:.2f}")
    th = m.get('최고임계')
    pt = next((p for p in c['점'] if p['임계'] == th), None) or {}
    q = pt.get('분위')
    nb, n0 = pt.get('매도'), c.get('출발매도')
    cov = f"{c['커버리지']:.0%}" if c.get('커버리지') is not None else '-'
    return (f"{c['필드']:14s}{f('최고'):>9}{(th if th is not None else 0):>11.4g}"
            f"{(f'{q:.2f}' if q is not None else '-'):>6}"
            f'{cov:>6}'
            f"{(f'{nb / n0:.2f}' if nb and n0 else '-'):>7}"
            f"{(v.get('초과비율') if v.get('초과비율') is not None else 0):>10.0%}"
            f"{v.get('최장연속', 0):>5}"
            f"{f('고원폭'):>8}{f('인접안정'):>7}{f('톱니'):>7}{f('평탄'):>7}{f('추세'):>7}")


def report(res: dict, top: int = 12):
    b = res['base']
    dead = {}
    for c in res.get('곡선', []):                 # 옛 결과 파일에는 기준초과가 없다 — 여기서 채운다
        n = c.get('무매매점')
        if n is None:                            # 옛 파일: 무매매 점이 CAGR 0% 로 남아 있다
            n = _blank_dead(c['점'])
            c['무매매점'] = n
            if n:                                # 비웠으니 모양·기준초과를 다시 센다
                x = [p['임계'] for p in c['점']]
                c['모양_Calmar'] = _shape(x, [p['최소레짐_Calmar'] for p in c['점']])
                c['모양_CAGR'] = _shape(x, [p['CAGR'] for p in c['점']])
                c.pop('기준초과_CAGR', None)
        if n:
            dead[c['필드']] = f"{n}/{len(c['점'])}"
        if '기준초과_CAGR' not in c:
            x = [p['임계'] for p in c['점']]
            c['기준초과_Calmar'] = _vs_base(x, [p['최소레짐_Calmar'] for p in c['점']],
                                          b.get('최소레짐_Calmar'))
            c['기준초과_CAGR'] = _vs_base(x, [p['CAGR'] for p in c['점']], b.get('CAGR'), 1.2)
    print(f"\n[{res['tag']}] {res['market']} · {res['preset']} · {res['elapsed_s']}s · 격자 {res['grid']}")
    print(f"  **모드 {res.get('mode', 'replace')}** — {res.get('질문') or 'v1.9 의 세 조건을 이 팩터 하나로 갈아치우면?'}")
    print(f"  출발 v1.9  전체 CAGR {b['CAGR']}% · MDD {b['MDD']}% · 최소레짐 Calmar {b['최소레짐_Calmar']}")
    e = res['유효시도']
    print(f"  시도 {e['명목']}점 → **유효 {e['유효']}점**({e['비율']:.0%}) — 인접 임계값은 독립 시도가 아니다")
    if dead:
        blob = ' · '.join(f'{k} {v}' for k, v in dead.items())
        print(f"  ⚠️ **매매 0건**(후보가 없어 돌려본 적 없는 점) — {blob}. 성적 0% 가 아니라 '해당 없음'이라 비웠다.")
    base_c = b['CAGR'] or 0
    cs = sorted(res['곡선'], key=lambda c: (-(c.get('기준초과_CAGR') or {}).get('최장연속', 0),
                                           -((c['모양_CAGR'].get('고원폭') or 0)
                                             * (c['모양_CAGR'].get('최고') or 0))))
    print(f"\n  ── **수익률 곡선의 모양** (출발선 1.2배를 넘는 연속 구간 → 고원폭 순)")
    print(f"  {'필드':14s}{'최고CAGR':>9}{'@임계':>11}{'분위':>6}{'커버':>6}{'매도비':>7}"
          f"{'출발1.2배↑':>10}{'연속':>5}{'고원폭':>8}{'인접':>7}{'톱니':>7}{'평탄':>7}{'추세':>7}  얇음")
    for c in cs[:top]:
        print('  ' + _line(c, '모양_CAGR', '기준초과_CAGR') + f"  {c.get('얇음') or ''}")
    print(f"  {'(출발 v1.9)':14s}{base_c:>9.2f}")
    print(f"\n  ── 같은 곡선을 **낙폭까지 본 점수**(두 레짐 중 나쁜 쪽 Calmar)로 다시")
    print(f"  {'필드':14s}{'최고':>9}{'@임계':>11}{'분위':>6}{'커버':>6}{'매도비':>7}"
          f"{'출발1.5배↑':>10}{'연속':>5}{'고원폭':>8}{'인접':>7}{'톱니':>7}{'평탄':>7}{'추세':>7}")
    for c in sorted(res['곡선'], key=lambda c: (-(c.get('기준초과_Calmar') or {}).get('최장연속', 0),
                                               -(c['모양_Calmar'].get('최고') or -9)))[:top]:
        print('  ' + _line(c, '모양_Calmar', '기준초과_Calmar'))
    print(f"  {'(출발 v1.9)':14s}{(b['최소레짐_Calmar'] or 0):>9.2f}")
    if res.get('case'):
        _blank_dead(res['case'])
        print(f"\n  ── 0/1 필드 (곡선이 아니라 case)")
        g = lambda c, k, w, d: ('-'.rjust(w) if c.get(k) is None else f"{c[k]:{w}.{d}f}")
        for c in sorted(res['case'], key=lambda x: -(x['최소레짐_Calmar'] or -9)):
            tail = ' ← **매매 0건**(후보 없음)' if c.get('무매매') else ''
            print(f"  {c['필드']:14s} 최소레짐 {g(c, '최소레짐_Calmar', 6, 2)} · CAGR {g(c, 'CAGR', 6, 1)}% "
                  f"· MDD {g(c, 'MDD', 6, 1)}% · 레짐 {c['레짐']} · 매도 {g(c, '매도', 4, 0)}{tail}")
    print("\n  읽는 법 — **연속 구간이 3점 이상**이고 톱니가 낮으면(≤0.4) 그 팩터는 '진짜' 쪽이다.")
    print("           ⚠️ **평탄**이 0.5 이상이면 그 조건은 후보를 거의 안 바꾼 것이다 — 고원이 아니다.")
    print("           ⚠️ **분위 × 커버** 를 먼저 본다. 분위가 0.1 이하(= 거의 안 걸러내는 값)인데")
    print("              커버가 낮으면, 성적이 좋아진 이유는 조건이 아니라 **그 값이 있는 종목만 샀기**")
    print("              때문이다(12-07 US oi_g: 커버 50% · 최고점 분위 0.02). 그건 팩터가 아니다.")
    print("           고원폭이 넓고(≥0.3) 인접안정이 1 에 가까우면 더 좋다.")
    print("           고원폭이 좁고 톱니가 높으면 최고점이 아무리 높아도 **그 값에서만** 좋은 것이다.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--market', default='KR', choices=['KR', 'US'])
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--fields', default=None, help='쉼표로. 비우면 전 필드')
    ap.add_argument('--points', type=int, default=30)
    ap.add_argument('--mode', default='replace', choices=['replace', 'add'],
                    help="replace=그 팩터 하나로 갈아치움(기본) · add=v1.9 에 더함")
    ap.add_argument('--start', default=None)
    ap.add_argument('--end', default=None)
    ap.add_argument('--tag', default=None)
    a = ap.parse_args()
    fs = [x.strip() for x in a.fields.split(',')] if a.fields else None
    r = run(a.market, a.preset, fs, a.points, a.start, a.end, a.tag, mode=a.mode)
    report(r)
    try:
        chart(r)
    except Exception as e:                                  # kaleido 가 없어도 보고는 나와야 한다
        print(f'  (그림 생략: {str(e)[:120]})')




# ── 그림 — 표로는 모양이 안 보인다 (kaleido PNG) ──────────────────────
def chart(res: dict, path: str | None = None, cols: int = 4):
    """곡선 전부를 한 장에. x = 임계값(분위수 순서) · y = CAGR, 아래 띠 = 매도 건수."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    cs = [c for c in res['곡선'] if c['점']]
    if not cs:
        return None
    for c in cs:                                   # 옛 결과 파일: 무매매 점이 0% 로 남아 있다
        if c.get('무매매점') is None:
            c['무매매점'] = _blank_dead(c['점'])
    rows = (len(cs) + cols - 1) // cols
    fig = make_subplots(rows=rows, cols=cols, shared_xaxes=False,
                        subplot_titles=[f"{c['필드']} {c['방향']} x" + ('  ⚠️얇음' if c.get('얇음') else '')
                                        + (f"  ⚠️매매0건 {c['무매매점']}점" if c.get('무매매점') else '')
                                        for c in cs],
                        vertical_spacing=0.09, horizontal_spacing=0.055)
    b = res['base']['CAGR']
    for k, c in enumerate(cs):
        r, cc = k // cols + 1, k % cols + 1
        x = list(range(len(c['점'])))                   # 분위수 순서(값은 hover 에)
        y = [p['CAGR'] for p in c['점']]
        # 결측(그 임계값에서 매매가 아예 없음)이 섞일 수 있다 — 포맷 전에 막는다
        tx = [(f"임계 {p['임계']:.4g}<br>**매매 0건** — 후보가 없다(성적 아님)"
               if p.get('무매매') else
               f"임계 {p['임계']:.4g}<br>CAGR {p['CAGR']}%<br>MDD {p['MDD']}%"
               f"<br>매도 {(f"{p['매도']:.0f}" if p.get('매도') is not None else '-')}")
              + (f"<br>분위 {p['분위']:.2f}" if p.get('분위') is not None else '')
              for p in c['점']]
        fig.add_trace(go.Scatter(x=x, y=y, mode='lines+markers', hovertext=tx, hoverinfo='text',
                                 line=dict(width=2, color='#2563eb'), marker=dict(size=4),
                                 showlegend=False), row=r, col=cc)
        if b is not None:
            fig.add_hline(y=b, line=dict(color='#9ca3af', width=1, dash='dot'), row=r, col=cc)
        if c.get('무매매점') == len(c['점']):
            # 선이 아예 없는 칸 — 빈칸으로 두면 '0% 평탄'으로 오독된다. 글자로 말한다.
            fig.add_annotation(x=0.5, y=0.5, xref='x domain', yref='y domain', row=r, col=cc,
                               text='매매 0건<br>(후보 없음)', showarrow=False,
                               font=dict(size=11, color='#b91c1c'))
        m = c['모양_CAGR']
        if m.get('고원폭'):
            # ⚠️ xref='x1 domain' 은 plotly 가 거부한다(첫 축은 'x'). row/col 을 주면 알아서 맞춘다.
            fig.add_annotation(x=0, y=1.0, xref='x domain', yref='y domain', row=r, col=cc,
                               text=f"고원 {m['고원폭']:.0%} · 톱니 {m.get('톱니') or 0:.2f}",
                               showarrow=False, font=dict(size=9, color='#6b7280'),
                               xanchor='left', yanchor='bottom')
    fig.update_layout(height=230 * rows, width=380 * cols, template='plotly_white',
                      title=f"S5 팩터 곡선 — {res['market']} · 임계값 {res['points']}점(분위수 2~98%) · "
                            f"점선 = 출발 v1.9 ({b}%)",
                      margin=dict(l=40, r=20, t=70, b=40), font=dict(size=11))
    fig.update_xaxes(title_text='', showticklabels=False)
    fig.update_yaxes(title_text='', ticksuffix='%')
    path = path or os.path.join(ROOT, 'results', f"factor_{res['tag']}.png")
    fig.write_image(path, scale=2)
    print(f'→ {path}')
    return path


# ⚠️ 이 블록은 **파일 맨 끝**이어야 한다 — 가운데 두면 main() 이 아래에 정의된
#    chart() 를 못 본다(12-07: '(그림 생략: name \'chart\' is not defined)').
if __name__ == '__main__':
    main()
