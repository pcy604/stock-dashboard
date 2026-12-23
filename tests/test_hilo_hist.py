"""일별 신고가·신저가 추이의 마지막 값은 카드 숫자(_view k=1)와 같아야 한다 (2026-12-22)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import market_internals as M                            # noqa: E402


def _px(n_day, n_sym=120, seed=3):
    g = np.random.default_rng(seed)
    ix = pd.bdate_range(end='2026-12-22', periods=n_day)
    c = pd.DataFrame(100 * np.exp(np.cumsum(g.normal(0, .015, (n_day, n_sym)), 0)), index=ix, columns=[f's{i}' for i in range(n_sym)])
    h, lo = c * (1 + abs(g.normal(0, .008, c.shape))), c * (1 - abs(g.normal(0, .008, c.shape)))
    c.iloc[:n_day - 25, 0] = h.iloc[:n_day - 25, 0] = lo.iloc[:n_day - 25, 0] = np.nan      # 상장 25일 — 이력 부족
    return c, h, lo


def test_last_point_equals_the_card():
    c, h, lo = _px(300)
    meta = {s: (s, 1e12) for s in c.columns}
    o = M._pack(c, h, c * 0 + 1e6, meta, set(c.columns), str, 1e12, lambda s: 'x', 30, lo=lo)
    hh = o['hilo_hist']
    assert len(hh) == 30 and hh[-1]['date'] == '2026-12-22'
    assert (hh[-1]['hi'], hh[-1]['lo']) == (o['new_high_52w']['n'], o['new_low_52w']['n'])
    assert sum(x['hi'] + x['lo'] for x in hh) > 0


def test_days_without_a_full_year_behind_them_are_left_out():
    c, h, lo = _px(260)
    assert [x['date'] for x in M._hilo_hist(c, h, lo)] == [str(d.date()) for d in c.index[252:]]
