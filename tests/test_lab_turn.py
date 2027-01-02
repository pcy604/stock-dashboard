"""정기 교체 계산 — 고속 계산기(research/lab_rules/turn.py)와 사이트에서 다시 돌리는 계산(fill_deals.turn)이 같은지, 해·대통령 주기 표가 맞는지."""
import os
import sys
import types

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'research', 'lab_rules')]
import fill_deals as FD  # noqa: E402


def test_해와_대통령_주기():
    assert [FD.tenure(y) for y in (2004, 2008, 2009, 2016, 2017, 2020, 2021, 2024, 2025, 2026, 2027)] == [4, 8, 1, 8, 1, 4, 1, 4, 5, 6, 7]
    assert FD.cycle_years('미 대통령 재임 5년차', 2004, 2026) == [2005, 2013, 2025] and FD.cycle_years('홀수해', 2023, 2026) == [2023, 2025]
    assert FD.cycle_years('미 대통령 임기 2년차 외', 2021, 2024) == [2021, 2023, 2024] and FD.cycle_years('VIX 20 이상', 2021, 2024) == []
    with pytest.raises(StopIteration):
        FD.tenure(2029)


def fake(tmp, W=260, N=70):
    """오르내리고 멈추고 사라지는 종목 70개."""
    g = np.random.default_rng(4)
    C = np.exp(np.cumsum(g.normal(.001, .05, (W, N)), 0)) * 10
    O = C * np.exp(g.normal(0, .01, (W, N)))
    F, dead = C.copy(), np.zeros((W, N), bool)
    for j in range(6):                                       # 거래정지
        t = int(g.integers(60, 200))
        O[t:t + 5, j] = C[t:t + 5, j] = np.nan
        F[t:t + 5, j] = F[t - 1, j]
    for j in range(6, 10):                                   # 가격이 끊김
        t = int(g.integers(60, 200))
        O[t:, j] = C[t:, j] = np.nan
        F[t:, j] = F[t - 1, j]
        dead[t:, j] = True
    M = (np.nan_to_num(C) * np.linspace(1, 50, N)).astype('float32')
    on = (C > 0) & ~dead
    od = np.full((W, N), -1, 'int32')
    for t in range(W):
        q = np.flatnonzero(on[t])
        od[t, :len(q)] = q[np.argsort(-M[t, q], kind='stable')]
    ok = on & (g.random((W, N)) < .5)
    pk = lambda b: np.packbits(np.pad(b, ((0, 0), (0, 128 - N))), axis=1, bitorder='little').view('uint64')
    np.save(tmp / 'M.npy', M)
    X = types.SimpleNamespace(d=str(tmp), W=W, N=N, D=[f'w{t:03d}' for t in range(W)], O=O.T, C=C.T, F=F.T, U=pk(on), od=od[None], band=np.zeros((1, W, 16), 'uint8'),
                              dead=np.packbits(dead, axis=1, bitorder='little'), row=lambda i: pk(ok), ix=np.ones(W), meta=dict(cost=.005, name=[f'n{j}' for j in range(N)], sym=[str(j) for j in range(N)], bands=[]))
    return X, on, ok, od, M, dead


def test_두_계산이_같다(tmp_path):
    pytest.importorskip('numba')
    import turn as TN
    X, on, ok, od, M, dead = fake(tmp_path)
    O, C, F = (np.ascontiguousarray(getattr(X, k).T) for k in 'OCF')
    W, N, s0 = X.W, X.N, 10
    MG = M.astype(float) * FD.momentum(C, on)
    mem, cnt = np.empty((W, N), np.int32), np.zeros(W, np.int64)
    TN.members(X.row(0)[None], np.array([0, -1]), od, s0, mem, cnt)
    for k, w in enumerate(FD.TWAYS):
        if k % 7 and w[0] not in (1, 4):
            continue
        small, n = FD.THOLD[w[0]]
        eq = np.empty(W)
        sells, _ = TN.sim(mem, cnt, small > 0, n, w[1], FD.TEV[w[2]], M.astype(float), MG, O, C, F, dead, .005, s0, eq, np.zeros(N), np.zeros(N), np.zeros(N, np.int64), np.empty(N, np.int64), np.empty(N, np.int64), np.empty(N), np.empty(N, np.int64))
        T, e, H, G = FD.turn(X, [['C', 0, 0]], w, s0)
        assert np.allclose(eq, e, rtol=1e-9), w
        assert sells == (T['구분'] == '매도').sum(), w
