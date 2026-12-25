# -*- coding: utf-8 -*-
"""같은 계산을 되풀이하지 않게 하는 덧대기 — 엔진 파일은 고치지 않는다.
원래 엔진과 평가액·매매가 완전히 같은지 전략 20개로 확인했다(2026-12-25).
  ① 소속 시장 지수 판정(market_block)은 이동평균 값이 같으면 늘 같은 표다 → 저장
  ② 분위 순위는 측정 시작 직전 주부터만 매긴다(그 앞 주의 조건은 아무 매매에도 쓰이지 않는다)"""
import numpy as np
import pandas as pd


def speed(Q, start):
    mb, pc, memo = Q.market_block, Q._pct_cond, {}

    def market_block(P, sm, ix, ma, *a, **k):
        key = (id(P), int(ma), a, tuple(sorted(k.items())))
        if key not in memo:
            memo[key] = mb(P, sm, ix, ma, *a, **k)
        return memo[key]

    def _pct_cond(M, op, val, base):
        i = max(int(np.searchsorted(M.index, pd.Timestamp(start))) - 2, 0)
        keep = np.flatnonzero(base[i:].any(0))              # 조건을 한 번도 통과하지 못한 종목은 순위에 없다
        X = pd.DataFrame(np.where(base[i:][:, keep], M.to_numpy()[i:][:, keep], np.nan))
        q = X.rank(axis=1, pct=True, na_option='keep').to_numpy()
        if op == 'pct<=':
            r = q <= float(val)
        elif op == 'pct>=':
            r = q >= float(val)
        else:
            r = (q >= float(val[0])) & (q <= float(val[1]))
        r &= (X.notna().to_numpy().sum(1) >= 2)[:, None]
        out = np.zeros(base.shape, bool)
        out[np.ix_(np.arange(i, len(base)), keep)] = r
        return pd.DataFrame(out, index=M.index, columns=M.columns)
    Q.market_block, Q._pct_cond = market_block, _pct_cond
    return Q
