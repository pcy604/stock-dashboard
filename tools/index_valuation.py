# -*- coding: utf-8 -*-
"""지수 밸류에이션 역사 — 코스피·코스닥·미국 대형 500 의 주간 PER·PBR (2026-11-28 차니: "지수도 역사 PER·PBR · 추정치 플레이").

  python tools/index_valuation.py      # results/quant_panel_{KR,US}.parquet → results/index_valuation.json

계산 (지수 회사 방식과 같은 '합산' — 종목 PER 평균이 아님)
  PER = Σ시총 ÷ Σ순이익   **적자도 뺀 적 없이 더한다**(이익 합에서 손실만큼 줄어든다)
  PBR = Σ시총 ÷ Σ자본
  2026-12-22 차니 지적으로 고침: 전에는 패널 PER 이 빈 적자 종목을 통째로 빼서 코스닥이 13.6배로 나왔다(거래소 공식 46.5배).
  지금은 순이익을 PER(흑자)과 ROE×자본(적자)에서 되살린다. 거래소 공식 월별 PER 과의 차(중앙값): 코스닥 67% → 10%, 코스피 24% → 10%.
  · 한국 우선주 시총은 보통주 이익이 있을 때 더한다(회사 이익은 보통주 한 줄에만 있다).
  · 이익을 모르는 종목은 시총도 뺀다. 그 비중이 20%를 넘는 주(한국 2017년 이전 대부분)는 값을 내지 않는다(cover_per).
  · 이익 합이 0 이하인 주는 PER 이 없다. 자본잠식 종목은 자본의 크기를 몰라 빠진다(n_unknown_loss).
  ⚠️ 거래소는 직전 사업연도 이익, 여기는 최근 4분기 이익이라 완전히 같지는 않다.
  미국 = 그 주 시총 상위 500(S&P500 근사 — 공식 구성 종목 아님).
  나스닥 = 지금 상장 종목으로 **마지막 주 한 칸만**(2026-12-23). 지금 목록으로 과거를 그리면 그 사이 상장폐지된 회사가 빠져 왜곡된다.
선행 PER(추정치): 한국은 results/consensus_q.json 의 컨센서스 순이익이 있으면 dashboard 가 따로 붙인다.
"""
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results/index_valuation.json')
PANEL = os.environ.get('QP_DIR') or os.path.join(ROOT, 'results')
COVER_MIN = 80.0
PBR_MAX = 1000.0
COLS = ['date', 'sym', 'market', 'marcap', 'per', 'pbr', 'roe', 'ni_neg']


def prepare(d: pd.DataFrame, kr: bool) -> pd.DataFrame:
    """종목별 순이익 ni·자본 eq 를 되살리고, PER·PBR 분자에 들어갈 시총(cap_e·cap_b)을 정한다."""
    d = d[d['marcap'] > 0].copy()
    for c in ('marcap', 'per', 'pbr', 'roe'):
        d[c] = d[c].astype('float64')
    # 적자인데 PBR 1,000배 초과 = 패널 시총 오류(2014년 PALI 18조 달러 — 병합 처리). 시총 순위에도 못 들게 행을 뺀다
    d = d[~((d['pbr'] > PBR_MAX) & ~(d['per'] > 0))].copy()
    d['eq'] = (d['marcap'] / d['pbr']).where(d['pbr'] > 0)
    d['ni'] = (d['marcap'] / d['per']).where(d['per'] > 0).fillna(d['roe'] / 100 * d['eq'])
    e, b = d['ni'].notna(), d['eq'].notna()
    if kr:                                                  # 우선주 코드 = 보통주 앞 5자리 + 5·7·K…
        base = d['sym'].str[:5] + '0'
        key = lambda s: pd.MultiIndex.from_arrays([d['date'], s])
        pref = d['sym'] != base
        e |= pref & key(base).isin(key(d['sym'])[e.values])
        b |= pref & key(base).isin(key(d['sym'])[b.values])
    d['cap_e'], d['cap_b'] = d['marcap'].where(e), d['marcap'].where(b)
    return d


def agg(g: pd.DataFrame) -> dict:
    tot, ce, cb = float(g['marcap'].sum()), float(g['cap_e'].sum()), float(g['cap_b'].sum())
    ni, eq = float(g['ni'].sum()), float(g['eq'].sum())
    cov, covb = (ce / tot * 100, cb / tot * 100) if tot else (0.0, 0.0)
    return dict(per=round(ce / ni, 2) if cov >= COVER_MIN and ni > 0 else None,
                pbr=round(cb / eq, 3) if covb >= COVER_MIN and eq > 0 else None,
                cover_per=round(cov, 1), n=int(len(g)), n_loss=int((g['ni'] < 0).sum()),
                n_unknown_loss=int(((g['ni_neg'] == 1) & g['ni'].isna()).sum()))


def series(df: pd.DataFrame) -> list:
    return [dict(agg(g), date=str(pd.Timestamp(d).date())) for d, g in df.groupby('date')]


def stats(s: list) -> dict:
    v = np.array([x['per'] for x in s if x.get('per')])
    if len(v) < 20:
        return {}
    cur = float(v[-1])
    return dict(now=cur, mean=round(float(v.mean()), 2), sd=round(float(v.std()), 2),
                pct=round(float((v <= cur).mean() * 100), 0), lo=round(float(v.min()), 2), hi=round(float(v.max()), 2))


def nasdaq_last(us: pd.DataFrame, members: set) -> list:
    """마지막 주의 나스닥 합산. 구성은 일봉 표(Release price-panel)의 상장 거래소."""
    g = us[(us['date'] == us['date'].max()) & us['sym'].isin(members)]
    return series(g) if len(g) >= 500 else []


def nasdaq_members() -> set:
    import sys
    sys.path.insert(0, ROOT)
    import market_panel
    return {s for s, r in market_panel.fetch('US')['meta'].items() if '나스닥' in r['grp']}


def main():
    res = {}
    kr = prepare(pd.read_parquet(os.path.join(PANEL, 'quant_panel_KR.parquet'), columns=COLS), True)
    for mk, name in (('KOSPI', '코스피'), ('KOSDAQ', '코스닥')):
        s = series(kr[kr['market'] == mk])
        res[name] = dict(series=s, stats=stats(s))
    us = prepare(pd.read_parquet(os.path.join(PANEL, 'quant_panel_US.parquet'), columns=COLS), False)
    try:
        s = nasdaq_last(us, nasdaq_members())
    except Exception as e:                                  # 구성 목록을 못 받으면 지난 값을 지금 값인 척 두지 않는다
        print('  나스닥 합산 실패:', type(e).__name__, str(e)[:100])
        s = []
    res['나스닥'] = dict(series=s, stats={})
    us = us[us.groupby('date')['marcap'].rank(ascending=False) <= 500]
    s = series(us)
    res['미국 대형 500'] = dict(series=s, stats=stats(s))
    json.dump(dict(made=str(pd.Timestamp.today().date()), method='합산 PER·PBR(적자 포함) · 주간 · quant_panel',
                   indices=res), open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    for k, v in res.items():
        print(k, (v['series'] or ['없음'])[-1], v['stats'])


if __name__ == '__main__':
    main()
