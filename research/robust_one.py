# -*- coding: utf-8 -*-
"""한 수씩 흔들어 본다 — 등수가 아니라 **부호가 유지되는지** (2026-12-07)

조밀 곡선(S5)·격자(S6·S7)는 전부 "수천 개 중 1등"을 내놓는다. 그 1등은 못 믿는다 —
S6 에서 PBO 0.27/0.49 · IS→OOS 기울기 −0.78/−1.05 로 직접 확인했다(음수 = 역행).

그래서 채택 직전의 마지막 관문은 **줄 세우기가 아니다.** 후보 하나를 집어, v1.9 에서
**무관한 축을 한 개씩만** 바꾼 여러 설정 위에 같은 한 수를 올리고 **부호만** 본다.
세 가지를 같이 재고, 셋 다 통과해야 채택한다.

  ① 섭동 — 12개 설정 중 몇 개에서 좋아지는가 (≥9/12 · 최악 차가 작아야)
  ② 연도 집중 — 이득이 **몇 해에 몰려 있나**. 최근 2년이 이득의 절반 이상이면 기각.
     12-07 `rev_yoy ≥ −9%` 가 그랬다: CAGR 18.0 → 23.9, 고원폭 0.47(그날 최대), 매도는
     457 → 447 로 거의 안 줄었는데, **이득의 86% 가 2025·2026 두 해**였고 2017~2023 은
     오히려 같거나 나빴다. 29종목 차이가 만든 숫자다. 곡선 모양만 보면 절대 못 걸러낸다.
  ③ 두 시장 — KR 과 US 에서 부호가 같은가.

⚠️ **2026-12-07 차니 — ③ 은 기각 사유가 아니다. 꼬리표다.**
   > "KR이랑 US랑 장이 구조적으로 달라서, 모두 적용 가능한 필터 찾는 시도가 과연 맞는건가 싶어"

   맞는 지적이고, 두 가지가 섞여 있었다.
     (a) '두 시장에 다 통하는 필터를 찾는다' — 목표로서 틀렸다. 한국은 개인 수급·중소형,
         미국은 기관·대형주 중심이고 회계·공시·상장 문턱이 다르다. PSR 1.68 이 한국에서
         하위 30% 면 미국에서는 하위 3% 다. **같은 숫자가 다른 뜻이다.**
     (b) '다른 시장을 공짜 외표본으로 쓴다' — 유효하다. 단 **실패가 기각 사유는 아니다.**
         "보편적이지 않다"는 것만 말한다.
   나는 (b) 를 (a) 처럼 하드 게이트로 썼다. 그래서 ③ 은 판정에서 빼고 `시장범위` 라는
   꼬리표로만 적는다 — '두 시장' 또는 '한국 전용'. 채택을 막는 건 ①②뿐이다.
   그리고 애초에 **값이 아니라 분위로 걸면** 이 문제의 절반이 사라진다(quant_engine 의
   pct_between · research/band_sweep.py).

실행:  python research/robust_one.py
       python research/robust_one.py --only nh:52,acc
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
    sp = importlib.util.spec_from_file_location(f'_{name}_r1', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ── 후보 = v1.9 에서 **딱 한 가지**만 바꾼 것 ───────────────────────────
#   filter: 조건 하나를 **더한다**(replace 가 아니다 — 12-07 모드 혼동 사고 참고)
#   entry:  entry 명세의 키를 바꾼다
CANDS = {
    '불타기를 52주 신고가일 때만': dict(entry=dict(on='nh')),
    '진입도 52주 신고가일 때만': dict(filter=dict(field='nh:52', op='==', value=1)),
    '이익 가속 종목만': dict(filter=dict(field='acc', op='==', value=1)),
    'PSR 1.71 이하': dict(filter=dict(field='psr', op='<=', value=1.713)),
    '52주 고점 -13.8% 안': dict(filter=dict(field='dist_hi:52', op='>=', value=-13.78)),
    '매출YoY -9% 이상': dict(filter=dict(field='rev_yoy', op='>=', value=-9.17)),
}

# 섭동 — 후보와 **무관한** 축을 한 개씩. nh_check.PERTURB 와 같은 목록을 쓴다.
RECENT = (2025, 2026)          # '최근 2년' — 연도 집중 판정 기준


def _with(base, cand):
    s = copy.deepcopy(base)
    if cand.get('filter'):
        s['filters'] = list(base.get('filters') or []) + [dict(cand['filter'])]
    for k, v in (cand.get('entry') or {}).items():
        s['entry'] = dict(s.get('entry') or {})
        s['entry'][k] = v
    return s


def _yearly(eq: pd.Series) -> dict:
    y = eq.resample('YE').last() / eq.resample('YE').first() - 1
    return {int(i.year): round(float(v) * 100, 2) for i, v in y.items()}


def run(markets=('KR', 'US'), preset='v19', only=None) -> dict:
    S, FS, NH = _mod('sweep'), _mod('factor_search'), _mod('nh_check')
    QS, UQ = S._mods()
    cands = {k: v for k, v in CANDS.items()
             if not only or any(o in k or o in json.dumps(v, ensure_ascii=False) for o in only)}
    out = dict(run=time.strftime('%Y%m%dT%H%M%S'), kind='robust_one', preset=preset,
               관문=['섭동 ≥9/12', '연도 집중 ≤50%'],
               꼬리표=['시장범위 — 두 시장 / 한국 전용 (기각 사유 아님, 12-07 차니)'],
               최근2년=list(RECENT), 시장={})
    for mkt in markets:
        base, _i, P, runner, t0, _ = S._prep(mkt, preset, 'none(CSCV)', None, None,
                                             max(1, len(cands) * (len(NH.PERTURB) + 1) // 2))
        b_row, _ = FS._eval(mkt, '출발 v1.9', base, {}, runner, S, QS)
        yb = _yearly(UQ.run_raw(mkt, copy.deepcopy(base), P)['equity'])
        rows = []
        for name, cand in cands.items():
            cell = dict(후보=name, 바꾼것=cand)
            # ① 섭동
            ds = []
            for pname, kw in NH.PERTURB:
                b = NH._apply(base, kw)
                g, _ = FS._eval(mkt, f'{pname}·기준', b, {}, runner, S, QS)
                v, _ = FS._eval(mkt, f'{pname}·{name}', _with(b, cand), {}, runner, S, QS)
                if g['최소레짐_Calmar'] is None or v['최소레짐_Calmar'] is None:
                    continue
                ds.append(dict(섭동=pname, 기준=g['최소레짐_Calmar'], 후보=v['최소레짐_Calmar'],
                               차=round(v['최소레짐_Calmar'] - g['최소레짐_Calmar'], 4)))
            # 무효 섭동(축을 바꿰도 기준·후보가 둘 다 '그대로' 와 같음)은 뺀다
            if ds:
                b0 = ds[0]
                eff = [d for d in ds if d is b0 or not (d['기준'] == b0['기준'] and d['후보'] == b0['후보'])]
            else:
                eff = []
            cell['섭동'] = ds
            cell['섭동_유효'] = len(eff)
            cell['섭동_개선'] = sum(1 for d in eff if d['차'] > 0)
            cell['섭동_중앙'] = round(float(np.median([d['차'] for d in eff])), 4) if eff else None
            cell['섭동_최악'] = round(float(min(d['차'] for d in eff)), 4) if eff else None
            # ② 연도 집중
            r1 = UQ.run_raw(mkt, copy.deepcopy(_with(base, cand)), P)
            ya = _yearly(r1['equity'])
            d = {y: round(ya.get(y, 0.0) - yb[y], 2) for y in yb}
            tot = sum(abs(v) for v in d.values()) or 1.0
            cell['연도'] = ya
            cell['연도차'] = d
            cell['이긴해'] = sum(1 for v in d.values() if v > 0)
            cell['최근2년몫'] = round(sum(abs(d.get(y, 0.0)) for y in RECENT) / tot, 3)
            # 전체
            v_all, _ = FS._eval(mkt, name, _with(base, cand), {}, runner, S, QS)
            cell.update(CAGR=v_all['CAGR'], MDD=v_all['MDD'], 최소레짐=v_all['최소레짐_Calmar'],
                        매도=v_all['매도'], 매도비=(round(v_all['매도'] / b_row['매도'], 2)
                                                if b_row.get('매도') else None))
            rows.append(cell)
            print(f"  [{mkt}] {name:22s} 섭동 {cell['섭동_개선']}/{cell['섭동_유효']} "
                  f"(중앙 {cell['섭동_중앙']:+}) · 최근2년몫 {cell['최근2년몫']:.0%} · "
                  f"CAGR {cell['CAGR']} · 최소레짐 {cell['최소레짐']}", flush=True)
        out['시장'][mkt] = dict(base=b_row, 연도_기준=yb, 표=rows, elapsed_s=round(time.time() - t0, 1))
    p = os.path.join(ROOT, 'results', 'robust_one.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return out


def verdict(cell: dict) -> str:
    n, k = cell['섭동_유효'], cell['섭동_개선']
    if not n:
        return '판정불가'
    if cell['최근2년몫'] > 0.5:
        return f"기각 — 이득의 {cell['최근2년몫']:.0%} 가 최근 2년"
    if k >= max(9, int(n * 0.75)) and (cell['섭동_최악'] or -1) > -0.05:
        return '통과'
    if k >= n * 0.6:
        return '보류 — 섭동이 반 넘게만 통과'
    return '기각 — 섭동에서 부호가 안 유지'


def report(out: dict) -> str:
    L = ['## 한 수씩 흔들어 본다 — 채택 직전의 마지막 관문', '',
         '세 관문을 **다** 통과해야 채택한다: ' + ' · '.join(out['관문']), '',
         '`섭동` = v1.9 에서 무관한 축 한 개씩만 바꾼 설정 위에서 몇 개가 개선되나.',
         '`최근2년몫` = 이득(연도별 차의 절댓값 합) 중 최근 2년의 비중. 절반을 넘으면 기각.']
    for mkt, d in out['시장'].items():
        b = d['base']
        L += ['', f"### {mkt} — 출발 v1.9 CAGR {b['CAGR']}% · MDD {b['MDD']}% · 최소레짐 {b['최소레짐_Calmar']}",
              f"{'후보':24s}{'CAGR':>7}{'MDD':>8}{'최소레짐':>9}{'매도비':>7}{'섭동':>8}{'중앙차':>8}{'최악':>8}{'최근2년':>8}  판정"]
        for c in sorted(d['표'], key=lambda c: -(c['최소레짐'] or -9)):
            pert = '{}/{}'.format(c['섭동_개선'], c['섭동_유효'])
            L.append(f"{c['후보']:24s}{(c['CAGR'] or 0):>7.2f}{(c['MDD'] or 0):>8.2f}"
                     f"{(c['최소레짐'] or 0):>9.3f}{(c['매도비'] or 0):>7.2f}"
                     f"{pert:>8}"
                     f"{(c['섭동_중앙'] or 0):>+8.3f}{(c['섭동_최악'] or 0):>+8.3f}"
                     f"{c['최근2년몫']:>8.0%}  {verdict(c)}")
    L += ['', '연도별 수익률(%)은 results/robust_one.json 의 `연도`·`연도차` 에.']
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--markets', default='KR,US')
    ap.add_argument('--preset', default='v19')
    ap.add_argument('--only', default=None, help='후보 이름이나 필드 일부를 쉼표로')
    a = ap.parse_args()
    r = run(tuple(a.markets.split(',')), a.preset,
            [x.strip() for x in a.only.split(',')] if a.only else None)
    print()
    print(report(r))


if __name__ == '__main__':
    main()
