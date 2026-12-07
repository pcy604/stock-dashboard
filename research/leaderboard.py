# -*- coding: utf-8 -*-
"""🏁 시도 리더보드 — 장부(results/sweep_trials.jsonl)에 쌓인 **모든 시도**를 한 표로 (2026-12-07 차니 요구)

왜 화면에 두는가: 백테스트 숫자는 '몇 번 찾아봤는가' 를 모르면 읽을 수 없다. 같은 22% 가
3번 중 1등이면 실력이고 2,000번 중 1등이면 운이다. 그 분모를 숨기지 않는 것이 이 표의 목적이다.

- 가족 = 같은 시장·출발 전략(평가 방식이 달라도 한 가족 — sweep._fam).
- **N = 서로 다른 조합 수**(spec_id 로 중복 제거). 재실행만으로 N 이 늘지 않는다.
- 합격선은 N 과 함께 올라간다 — `research/overfit.expected_max_sharpe` 의 SR0.
- 순위는 **CAGR 이 아니라 Calmar(수익÷낙폭)**, 전 구간 탐색(S3)은 **두 레짐 중 나쁜 쪽**으로.

화면 비의존 — 테스트가 이 함수들을 직접 본다. 화면은 ui_quant 가 표로 그린다.
"""
from __future__ import annotations

import importlib.util
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sweep():
    sp = importlib.util.spec_from_file_location('_sw_lb', os.path.join(ROOT, 'research', 'sweep.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# 장부 줄의 모양이 두 가지다 — S1·S2(학습/검증 분할)와 S3(전 구간 + 레짐).
#   둘을 한 표에 올리려면 '무엇으로 줄 세울 것인가' 를 한 열로 모아야 한다.
# 점수 기준의 **신뢰 순서**. 숫자가 작을수록 믿을 만하다.
#   한 표에서 서로 다른 기준의 점수를 한 자로 재면 안 된다 — 폐기된 기준의 2.70 이
#   살아 있는 기준의 1.00 을 밀어내는 일이 생긴다(2026-12-07 실제로 그랬다).
TRUST = {'두 레짐 중 나쁜 쪽 Calmar': 0, '전 구간 Calmar': 1, '검증 구간 Calmar ⚠️': 2}


def _score(r: dict) -> tuple[float | None, str]:
    """(점수, 그 점수가 무엇인지). 없으면 (None, '')."""
    v = r.get('최소레짐_Calmar')
    if isinstance(v, (int, float)) and np.isfinite(v):
        return float(v), '두 레짐 중 나쁜 쪽 Calmar'
    v = r.get('Calmar')
    if isinstance(v, (int, float)) and np.isfinite(v):
        return float(v), '전 구간 Calmar'
    v = r.get('검증_Calmar')
    if isinstance(v, (int, float)) and np.isfinite(v):
        # 단일 분할(2023-01-01) 검증 — 12-07 폐기. 레짐 차이와 섞여 있어 그대로 믿으면 안 된다.
        return float(v), '검증 구간 Calmar ⚠️'
    return None, ''


def _rd(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and np.isfinite(v) else None


def _label(r: dict) -> str:
    c = r.get('combo')
    if isinstance(c, dict):
        if '이름' in c:
            return str(c['이름'])
        return ' · '.join(f'{k}={v}' for k, v in c.items())
    return str(c or '')


def families(ledger=None) -> list[dict]:
    """가족별 요약 — 시도 N(서로 다른 조합) · 장부 줄 수 · 마지막 실행."""
    S = _sweep()
    rows = ledger if ledger is not None else S.ledger_read(None)
    out: dict[str, dict] = {}
    for r in rows:
        fam = (r.get('fam') or '')
        key = '|'.join(fam.split('|')[:2])            # 옛 줄의 분할일을 떼어 한 가족으로
        d = out.setdefault(key, dict(가족=key, 줄=0, ids=set(), 마지막=None, 태그=set()))
        d['줄'] += 1
        if r.get('spec_id'):
            d['ids'].add(r['spec_id'])
        if r.get('run'):
            d['마지막'] = max(d['마지막'] or '', str(r['run']))
        if r.get('tag'):
            d['태그'].add(str(r['tag']).split(':')[0])
    res = []
    for d in out.values():
        res.append(dict(가족=d['가족'], 시도N=len(d['ids']) or d['줄'], 장부줄=d['줄'],
                        재실행=d['줄'] - (len(d['ids']) or d['줄']),
                        실험=', '.join(sorted(d['태그'])), 마지막=d['마지막']))
    return sorted(res, key=lambda x: -x['시도N'])


def board(fam: str, top: int = 20, ledger=None) -> dict:
    """한 가족의 상위 top 개 + 합격선. 점수는 _score 가 고른 열(섞인 실험을 한 자로 재지 않게 열에 적는다)."""
    S = _sweep()
    rows = ledger if ledger is not None else S.ledger_read(fam)
    seen, uniq = set(), []
    for r in rows:
        sid = r.get('spec_id')
        if sid is not None:
            if sid in seen:
                continue
            seen.add(sid)
        uniq.append(r)
    sh = np.array([float(r['sharpe']) for r in uniq
                   if isinstance(r.get('sharpe'), (int, float)) and np.isfinite(r['sharpe'])], float)
    O = _sweep_overfit()
    sr0 = float(O.expected_max_sharpe(sh)) if len(sh) > 1 else None
    recs = []
    for r in uniq:
        sc, what = _score(r)
        if sc is None:
            continue
        recs.append(dict(이름=_label(r), 실험=str(r.get('tag') or ''), 점수=round(sc, 3), 점수기준=what,
                         CAGR=_rd(r.get('CAGR') if r.get('CAGR') is not None else r.get('검증_CAGR')),
                         MDD=_rd(r.get('MDD') if r.get('MDD') is not None else r.get('검증_MDD')),
                         샤프=(round(float(r['sharpe']), 4) if isinstance(r.get('sharpe'), (int, float)) else None),
                         매도=r.get('매도') if r.get('매도') is not None else r.get('검증_n')))
    recs.sort(key=lambda x: (TRUST.get(x['점수기준'], 9), -x['점수']))   # 믿을 만한 기준 먼저, 그 안에서 점수순
    return dict(가족=fam, 시도N=len(sh), 장부줄=len(rows), 재실행=len(rows) - len(uniq),
                운으로_나오는_최대샤프=(round(sr0, 4) if sr0 is not None else None),
                샤프_최고=(round(float(sh.max()), 4) if len(sh) else None),
                운을_넘는_조합수=(int((sh > sr0).sum()) if sr0 is not None else None),
                상위=recs[:top])


def _sweep_overfit():
    sp = importlib.util.spec_from_file_location('_of_lb', os.path.join(ROOT, 'research', 'overfit.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def frame(b: dict) -> pd.DataFrame:
    """표 규칙(table_ui)에 맞춘 데이터프레임 — No. 는 table_ui 가 붙인다."""
    df = pd.DataFrame(b['상위'])
    if df.empty:
        return df
    return df[['이름', '실험', '점수', '점수기준', 'CAGR', 'MDD', '샤프', '매도']]


if __name__ == '__main__':
    for f in families():
        print(f"{f['가족']:14s} 서로 다른 조합 {f['시도N']:5,}개 (장부 {f['장부줄']:,}줄 · 재실행 {f['재실행']}) "
              f"· 실험 {f['실험']} · 마지막 {f['마지막']}")
    for f in families():
        b = board(f['가족'], top=10)
        print(f"\n── {b['가족']} — 시도 {b['시도N']:,}개 · 운으로 나오는 최대 샤프 SR0 {b['운으로_나오는_최대샤프']} "
              f"· 실제 최고 {b['샤프_최고']} · SR0 넘는 조합 {b['운을_넘는_조합수']}개")
        for i, r in enumerate(b['상위'], 1):
            print(f"  {i:2d}. {r['이름'][:44]:46s} {r['점수']:6.2f} ({r['점수기준']}) "
                  f"CAGR {r['CAGR']}% MDD {r['MDD']}%")
