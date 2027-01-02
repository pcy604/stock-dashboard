# -*- coding: utf-8 -*-
"""AI 질문의 과거 확률 계산용 월별 이력(2027-01-02) — 퀀트 패널(주봉) → results/chat_hist.parquet.

한 행 = 한 종목의 한 달 마지막 주. 그때 알 수 있던 값(시총·RS·고점 대비·실적·PER·변동성·다음 달의 계절성)과 그 뒤 1·3·6·12개월 수익률.
· 시총 하한: 한국 1,000억 원 · 미국 3억 달러(패널과 같다). RS 는 화면과 같은 식(0.4×13주+0.2×26·39·52주의 시장 안 백분위).
· 보유 중 거래가 끝난 종목(상장폐지)은 마지막 가격으로 끝낸다. 미국 패널에는 상장폐지 종목이 거의 없다 — 확률이 실제보다 좋게 나온다.
· 배포: quant-panel 워크플로가 Release `quant-panel` 에 올린다(약 10MB — 저장소에 커밋하지 않는다). 쓰는 쪽은 chat_data.hist().
· 마지막 달은 수익률이 비어 있고, 지금 변동성을 읽는 데 쓴다.
실행: python tools/chat_hist.py [KR패널 US패널]   (quant-panel 워크플로가 패널을 만든 뒤 부른다)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'results', 'chat_hist.parquet')
FLOOR = {'KR': 1e11, 'US': 3e8}
START = {'KR': '2010-01', 'US': '2015-03'}          # 미국 패널은 2014-02 부터라 RS(52주)가 이때부터 선다
HS = (1, 3, 6, 12)


def build(d: pd.DataFrame, m: str) -> pd.DataFrame:
    d = d.sort_values(['sym', 'date']).reset_index(drop=True)
    g = d.groupby('sym').close
    chg = {n: g.pct_change(n, fill_method=None) for n in (1, 13, 26, 39, 52)}
    d['RS'] = (.4 * chg[13] + .2 * chg[26] + .2 * chg[39] + .2 * chg[52]).groupby(d.date).rank(pct=True) * 99
    d['hi'] = (d.close / d.groupby('sym').high.transform(lambda s: s.rolling(52, min_periods=40).max()) - 1) * 100
    d['vol'] = chg[1].groupby(d.sym).transform(lambda s: s.rolling(26, min_periods=20).std()) * 52 ** .5 * 100
    d['per'] = d.per.where(d.ni_neg != 1, -1.0)      # 적자 = -1, 모름 = 빈칸
    d['ym'] = (d.date + pd.Timedelta(days=4)).dt.to_period('M')
    M = d.groupby(['sym', 'ym'], sort=True).last().reset_index()
    M['i'] = M.ym.dt.year * 12 + M.ym.dt.month - 1
    last = int(M.i.max())
    px = M.pivot(index='i', columns='sym', values='close').reindex(range(int(M.i.min()), last + 1)).ffill()
    partial = (d.date.max() + pd.Timedelta(days=4)) < M.ym.max().end_time - pd.Timedelta(days=4)
    full = last - 1 if partial else last             # 덜 끝난 달의 가격으로 수익률을 만들지 않는다
    long = px.stack().rename('p')
    base = M.set_index(['i', 'sym']).close
    for h in HS:
        f = long.copy()
        f.index = f.index.set_levels(f.index.levels[0] - h, level=0)
        r = (f.reindex(base.index) / base - 1) * 100
        M[f'f{h}'] = r.where(base.index.get_level_values(0) + h <= full).values
    prev = M.groupby('sym').close.shift(1)
    M['mr'] = (M.close / prev - 1).where(M.groupby('sym').i.diff() == 1) * 100
    S = M.dropna(subset=['mr']).copy()
    if partial:
        S = S[S.i <= full]
    S['mon'] = S.i % 12
    k = S.groupby(['sym', 'mon'])
    S['sn'] = k.cumcount() + 1
    S['sm'] = k.mr.cumsum() / S.sn
    S['sw'] = (S.mr > 0).astype(float).groupby([S.sym, S.mon]).cumsum() / S.sn * 100
    S['i'] += 11                                     # 작년 1월까지의 통계 → 올해 1월을 앞둔 12월 행
    M = M.merge(S[['sym', 'i', 'sn', 'sm', 'sw']], on=['sym', 'i'], how='left')
    M = M[(M.marcap >= FLOOR[m]) & (M.ym >= START[m])]
    o = pd.DataFrame({'mk': m, 'sym': M.sym, 'i': M.i.astype('int16'), 'cap': M.marcap.astype('float32')})
    for a, b in (('RS', 'RS'), ('hi', 'hi'), ('vol', 'vol'), ('per', 'per'), ('op', 'op_yoy'), ('rev', 'rev_yoy'), ('roe', 'roe'),
                 ('sm', 'sm'), ('sw', 'sw'), ('sn', 'sn'), *((f'f{h}', f'f{h}') for h in HS)):
        o[a] = np.round(M[b].astype('float32').clip(-3e4, 3e4), 0 if a in ('RS', 'sw', 'sn', 'op', 'rev', 'roe') else 1)
    o['turn'] = M.op_turn.fillna(0).astype('int8')
    return o


def main(paths):
    cols = ['sym', 'date', 'high', 'close', 'marcap', 'per', 'op_yoy', 'rev_yoy', 'roe', 'ni_neg', 'op_turn']
    out = pd.concat([build(pd.read_parquet(p, columns=cols), m) for m, p in paths.items()], ignore_index=True)
    out['mk'], out['sym'] = out.mk.astype('category'), out.sym.astype('category')
    for m, n in (('KR', 150_000), ('US', 150_000)):  # 반쪽 패널로 덮어쓰지 않는다
        if (out.mk == m).sum() < n:
            raise SystemExit(f'::error::{m} 행이 {(out.mk == m).sum():,}개뿐 — 저장하지 않음')
    for m, s, lo in (('KR', '005930', 1e14), ('US', 'NVDA', 1e12), ('US', 'AAPL', 1e12)):      # 알려진 정답
        z = out[(out.mk == m) & (out.sym == s)]
        if z.empty or z.cap.iloc[-1] < lo or len(z) < 100:
            raise SystemExit(f'::error::{s} 이력이 이상함({len(z)}달) — 저장하지 않음')
    out.to_parquet(OUT, index=False, compression='zstd')
    print(json.dumps({m: int((out.mk == m).sum()) for m in paths}), round(os.path.getsize(OUT) / 1e6, 1), 'MB')


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')] or [os.path.join(ROOT, 'results', f'quant_panel_{m}.parquet') for m in FLOOR]
    main(dict(zip(FLOOR, a)))
