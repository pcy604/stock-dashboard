# -*- coding: utf-8 -*-
"""S6 에서 **유일하게 두 시장에 같이 살아남은 한 수**를 흔들어 본다 (2026-12-07)

S6(KR·US 각 87시도)의 결론은 "거의 전부 재현되지 않는다" 였다(PBO 0.27/0.49 ·
IS→OOS 기울기 -0.78/-1.05). 그 안에서 **부호가 두 시장에 같았던 것은 하나**다:

    불타기를 **그 주가 52주 신고가일 때만** 한다 (`entry.on='nh'`), 계단은 현행 그대로.
      KR  최소레짐 0.183 → 0.260 (+42%) · MDD -29.7% → -28.0% · CAGR 18.0 → 18.4
      US  최소레짐 0.051 → 0.057 (+12%) · MDD -37.5% → -36.6% · CAGR  7.2 →  7.3

한 줄 바꿔 낙폭이 줄고 수익이 안 줄었다. 하지만 **그것만으로는 못 믿는다** —
88개를 줄 세워 1등을 고른 것과 다름없기 때문이다. 그래서 여기서는 등수를 세지 않고,
**다른 설정 위에 같은 한 수를 올려 부호가 유지되는지만** 본다(섭동 검사).

부호가 대부분 유지되면 그 한 수는 '이 격자에서만 좋은 값'이 아니라 설계 원칙이다.
유지되지 않으면 S6 의 1위도 운이었다는 뜻이고, 그러면 **아무것도 바꾸지 않는다.**

실행:  python research/nh_check.py
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _mod(name):
    sp = importlib.util.spec_from_file_location(f'_{name}_nh', os.path.join(ROOT, 'research', f'{name}.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# 섭동 — '그 한 수' 와 **무관한** 축을 흔든다. 각각 v1.9 에서 한 축만 바꾼 것.
PERTURB = [
    ('그대로 v1.9', {}),
    ('max_pos 7', dict(max_pos=7)),
    ('max_pos 15', dict(max_pos=15)),
    ('rs_min 60', dict(filters='rs60')),
    ('rs_min 85', dict(filters='rs85')),
    ('trail 15%', dict(exit='trail15')),
    ('trail 30%', dict(exit='trail30')),
    ('rebalance 2주', dict(rebalance=2)),
    ('cooldown 0', dict(exit='cool0')),
    ('weight rank', dict(weight='rank')),
    ('계단 5→20%', dict(ladder=(0.5, [[10, 0.5], [20, 0.5], [35, 0.5]]))),
    ('계단 5→15%', dict(ladder=(0.5, [[10, 0.5], [20, 0.5]]))),
    # 2026-12-07 차니 5번 — "지수가 5일선 아래인 경우 매도 전략 취하기 뭐 이런 식이면
    # 결과가 또 어떻게 나올지 모르잖아?" 맞다. 다만 이걸 **탐색 격자의 축**으로 넣으면
    # 경우의 수가 (밴드 수)×(시장 규칙 수)로 곱해지고 DSR 합격선이 터진다.
    # 올바른 자리는 여기다 — 시장 규칙을 고정하고 찾은 뒤, **흔들어서 부호가 유지되나** 본다.
    # 같은 질문인데 방향이 반대다: 탐색으로 넣으면 과적합, 섭동으로 넣으면 검증이다.
    ('지수선 3주', dict(exposure='ma3')),
    ('지수선 10주', dict(exposure='ma10')),
    ('지수 규칙 없음', dict(exposure='off')),
    ('지수 이탈 시 반만', dict(exposure='half')),
]
ONS = ['gain', 'nh', 'last', 'rs_hold']


def _apply(base, kw):
    s = copy.deepcopy(base)
    for k, v in kw.items():
        if k == 'filters':
            n = int(v.replace('rs', ''))
            s['filters'] = [dict(f) for f in s.get('filters') or []]
            for f in s['filters']:
                if f.get('field') == 'rs':
                    f['value'] = n
        elif k == 'exit':
            s['exit'] = dict(s['exit'])
            if v.startswith('trail'):
                s['exit']['trail'] = [[0, int(v.replace('trail', ''))]]
            elif v == 'cool0':
                s['exit']['cooldown'] = 0
        elif k == 'exposure':
            e = dict(s.get('exposure') or {})
            if v == 'off':
                e['below'] = 1.0            # 지수가 밑이어도 그대로 산다 = 규칙 끔
            elif v == 'half':
                e['below'] = 0.5
            else:
                e['ma'] = int(v.replace('ma', ''))
            s['exposure'] = e
        elif k == 'ladder':
            s['entry'] = dict(s['entry'], init=v[0], pyramid=copy.deepcopy(v[1]))
        else:
            s[k] = v
    return s


def run(markets=('KR', 'US'), preset='v19') -> dict:
    S, FS = _mod('sweep'), _mod('factor_search')
    QS, _UQ = S._mods()
    out = dict(run=time.strftime('%Y%m%dT%H%M%S'), kind='nh_check', preset=preset,
               질문='불타기를 52주 신고가일 때만 하면 좋아지는가 — 다른 설정 위에서도?',
               ONS=list(ONS), 시장={})
    for mkt in markets:
        base, _i, _P, runner, t0, _ = S._prep(mkt, preset, 'none(CSCV)', None, None,
                                              max(1, len(PERTURB) * len(ONS) // 2))
        rows = []
        for pname, kw in PERTURB:
            b = _apply(base, kw)
            cell = dict(섭동=pname)
            for on in ONS:
                sp = copy.deepcopy(b)
                sp['entry'] = dict(sp['entry'], on=on, ma=10)
                r, _wk = FS._eval(mkt, f'{pname}·{on}', sp, {}, runner, S, QS)
                cell[on] = dict(최소레짐=r['최소레짐_Calmar'], CAGR=r['CAGR'], MDD=r['MDD'])
            for on in ONS:
                if on == 'gain':
                    continue
                g, v = cell['gain']['최소레짐'], cell[on]['최소레짐']
                cell[f'{on}_차'] = (None if g is None or v is None else round(v - g, 4))
            # 섭동이 **실제로 아무것도 바꾸지 않은** 경우를 표시한다.
            #   US 는 rs_min 60/85 가 그렇다 — 후보가 늘 10개 넘게 있어 순위 상위 10개가 안 바뀐다.
            #   이걸 세면 '12개 중 8개' 같은 집계가 부풀려진다.
            if rows and pname != '그대로 v1.9':
                b0 = rows[0]
                cell['무효'] = all(cell[on]['최소레짐'] == b0[on]['최소레짐'] for on in ONS)
            else:
                cell['무효'] = False
            rows.append(cell)
            print(f"  [{mkt}] {pname:14s} " + ' · '.join(
                f"{on} {cell[on]['최소레짐']}" for on in ONS), flush=True)
        tally = {}
        eff = [r for r in rows if not r.get('무효')]
        for on in ONS:
            if on == 'gain':
                continue
            ds = [r[f'{on}_차'] for r in eff if r.get(f'{on}_차') is not None]
            tally[on] = dict(섭동수=len(ds), 좋아진수=sum(1 for d in ds if d > 0),
                             중앙차=round(float(np.median(ds)), 4) if ds else None,
                             최악차=round(float(min(ds)), 4) if ds else None)
        out['시장'][mkt] = dict(표=rows, 집계=tally, 유효섭동=len(eff), 무효섭동=len(rows) - len(eff),
                               elapsed_s=round(time.time() - t0, 1))
    p = os.path.join(ROOT, 'results', 'nh_check.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=S._py)
    print(f'→ {p}')
    return out


def report(out: dict) -> str:
    L = ['## 불타기 조건 섭동 검사 — 등수가 아니라 **부호**를 본다', '',
         out['질문'], '',
         '각 줄은 v1.9 에서 **한 축만** 바꾼 설정이다. 그 위에 불타기 조건만 갈아끼운다.',
         '숫자는 두 레짐 Calmar 중 나쁜 쪽. `차` = 그 조건 − gain(현행).']
    for mkt, d in out['시장'].items():
        L += ['', f'### {mkt}']
        hdr = f"{'섭동':16s}" + ''.join(f"{on:>10s}" for on in out['ONS']) + \
              ''.join(f"{on + '차':>10s}" for on in out['ONS'] if on != 'gain')
        L.append(hdr)
        for r in d['표']:
            L.append(f"{r['섭동'] + (' ⃰무효' if r.get('무효') else ''):16s}"
                     + ''.join(f"{(r[on]['최소레짐'] if r[on]['최소레짐'] is not None else 0):>10.3f}" for on in out['ONS'])
                     + ''.join(f"{(r.get(on + '_차') or 0):>+10.3f}" for on in out['ONS'] if on != 'gain'))
        L.append('')
        if d.get('무효섭동'):
            L.append(f"  ⃰무효 {d['무효섭동']}개 — 그 축을 바꿔도 결과가 한 숫자도 안 바뀌었다(집계에서 제외).")
        for on, t in d['집계'].items():
            L.append(f"  {on:8s} 유효섭동 {t['섭동수']}개 중 **{t['좋아진수']}개에서 개선** · "
                     f"중앙 차 {t['중앙차']:+} · 최악 {t['최악차']:+}")
    L += ['', '읽는 법 — 섭동 대부분(≥9/12)에서 부호가 +이고 최악 차가 작으면 설계 원칙으로 쓸 만하다.',
          '         절반쯤이면 운이다 — **그러면 아무것도 바꾸지 않는다.**']
    return '\n'.join(L)


if __name__ == '__main__':
    r = run()
    print()
    print(report(r))
