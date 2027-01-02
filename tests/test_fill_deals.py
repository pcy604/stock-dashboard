"""수시 편입 매매 내역(fill_deals) — 성적을 잰 계산기(simh)와 같은 순서로 사고파는지."""
import json
import os
import sys
import zlib

import numpy as np
import pandas as pd
import pytest

import fill_deals as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make(d, O, C, L, bits, st=None, seed=0, cost=.003):
    W, N = C.shape
    w = (N + 63) // 64
    pk = lambda x: np.packbits(x, axis=-1, bitorder='little')
    pad = lambda x: np.concatenate([x, np.zeros((*x.shape[:-1], w * 64 - N), bool)], -1)
    st = np.zeros((5, W), bool) if st is None else st
    rows = [pk(pad(b)).view('uint64').reshape(W, w) for b in bits]
    b, A, o = b'', [], 0
    for r in rows:
        c = zlib.compress(r.tobytes())
        b, o = b + c, (A.append([o, len(c)]) or o + len(c))
    open(d / 'A.bin', 'wb').write(b)
    od = np.stack([np.tile(np.arange(N), (W, 1)), np.tile(np.arange(N)[::-1], (W, 1))]).astype('int16')
    Fv = np.where(C > 0, C, O)
    a = dict(U=pk(pad(np.ones((W, N), bool))).view('uint64').reshape(W, w), od=od, band=pk(np.ones((1, W, N), bool)), bl=pk(np.zeros((4, W, N), bool)), dead=pk(np.zeros((W, N), bool)),
             O=O.T, C=C.T, L=L.T, F=Fv.T, st=st, mo=np.arange(W) // 4 % 12 + 1, fd=np.zeros((1, 5), 'float32'), fi=np.zeros((0, 4), 'int32'))
    for k, v in a.items():
        np.save(d / f'{k}.npy', np.ascontiguousarray(v.astype('float32') if k in 'OCLF' else v))
    np.save(d / 'ix.npy', np.ones(W))
    json.dump(dict(A=A, bands=['0 1'], D=[str(x)[:10] for x in np.arange('2020-01-06', np.datetime64('2020-01-06') + 7 * W, 7, dtype='datetime64[D]')], n=N, sym=[f's{i}' for i in range(N)], name=[f'n{i}' for i in range(N)], cost=cost), open(d / 'deal.json', 'w'))
    return F.Data(str(d)), a, rows, Fv


def test_고점에서_내려오면_주중에_팔고_다음_주_시가에_다시_산다(tmp_path):
    C = np.array([[10.], [10], [20], [15], [30], [30]])
    O = np.array([[10.], [10], [10], [19], [30], [30]])
    L = np.array([[10.], [10], [10], [15], [30], [30]])
    X, *_ = make(tmp_path, O, C, L, [np.ones((6, 1), bool)], cost=0)
    T, eq, _ = F.deals(X, [('C', 0, 0)], False, (0, 1, 7, 3), 0)          # 최고 주봉 종가 20 의 -20% = 16 에 닿으면 바로
    assert T[['날짜', '구분', '가격', '사유']].values.tolist() == [['2020-01-13', '매수', 10., '조건 충족'], ['2020-01-27', '매도', 16., '고점 대비 -20%'], ['2020-02-03', '매수', 30., '조건 충족']]
    assert T['수익률'][1] == 60. and abs(eq.iloc[-1] - 1.12) < 1e-9     # 비중 20% × +60%
    T, *_ = F.deals(X, [('C', 0, 0)], False, (0, 1, 9, 1), 0)
    assert T['사유'].tolist() == ['조건 충족', '4주 보유'] and T['날짜'].tolist() == ['2020-01-13', '2020-02-10']


def test_성적을_잰_계산기와_같다(tmp_path):
    pytest.importorskip('numba')
    sys.path.insert(0, os.path.join(ROOT, 'research', 'lab_rules'))
    import simh as Z
    g = np.random.default_rng(4)
    W, N = 160, 70
    C = np.exp(np.cumsum(g.normal(.002, .06, (W, N)), 0)) * 10
    O = C * np.exp(g.normal(0, .02, C.shape))
    L = np.minimum(O, C) * np.exp(-np.abs(g.normal(0, .03, C.shape)))
    hole = g.random(C.shape) < .01
    O, C, L = (np.where(hole, 0, x).astype('float32') for x in (O, C, L))
    st = g.random((5, W)) < .3
    X, a, rows, Fv = make(tmp_path, O, C, L, [g.random((W, N)) < .3, g.random((W, N)) < .5], st)
    bl = np.zeros((4, W, N), bool)
    bl[:] = np.unpackbits(a['bl'], axis=-1, bitorder='little')[..., :N]
    z = np.zeros((W, N), 'float32')
    D = Z.pack(dict(O=O, C=C, L=L, F=Fv.astype('float32'), rs=z, dead=z, fs=z, fe=z, st=st, bl=bl, mo=a['mo'], fd=a['fd']))
    for items in ([('C', 0, 0)], [('C', 0, 0), ('C', 1, 0)], [('C', 0, 0), ('S', 4, 3)], [('C', 0, 0), ('S', 9, 1)], [('S', 4, 2), ('C', 1, 0)], [('C', 1, 0), ('R', 11, 2)], [('C', 1, 0), ('R', 10, 2)], [('C', 1, 0), ('R', 12, 1)], [('C', 1, 0), ('M', 48, 0)]):
        for way in ((0, 1, 7, 2), (1, 2, 7, 5), (0, 2, 9, 1), (1, 1, 9, 3)):
            bits, r = F.rule(X, items, False, way)
            T, e = F.run(X, bits, r, 10)
            od = np.full((W, N), -1, 'int16')
            for t in range(10, W):
                q = a['od'][way[0]][t]
                q = q[bits[t, q]]
                od[t, :len(q)] = q
            eq = np.zeros(W)
            n, *_ = Z.sim(od, np.array(r[1:]), D, .003, 1, eq, *Z.buf(N))
            assert sum(x['구분'] == '매도' for x in T) == n and np.allclose(e, eq, rtol=1e-6), (items, way)


def test_날짜별_보유_종목은_매매_기록과_맞는다(tmp_path):
    """자산 그래프에서 날짜를 고르면 그 주의 구성을 보여 준다(2027-01-02 차니) — 산 것에서 판 것을 뺀 것과 같아야 한다."""
    g = np.random.default_rng(7)
    W, N = 120, 40
    C = np.exp(np.cumsum(g.normal(.002, .06, (W, N)), 0)) * 10
    O, L = C * .99, C * .96
    X, *_ = make(tmp_path, *(x.astype('float32') for x in (O, C, L)), [g.random((W, N)) < .3])
    X.ix = np.linspace(100, 200, W)
    T, eq, bm, H, G = F.view(X, [('C', 0, 0)], False, (0, 2, 7, 3), 10)
    assert len(bm) == len(eq) and bm.iloc[-1] == 200 and len(H)
    for t in eq.index[::9]:
        b = T[pd.to_datetime(T['날짜']) <= t]
        n = b['구분'].map({'매수': 1, '매도': -1}).groupby(b['코드']).sum()
        h = H[H['주'] == t]
        assert set(n[n > 0].index) == set(h['코드']) and h['비중'].sum() <= 100.01 and len(h) <= 10


def test_종목별_손익을_모두_더하면_자산_증가분이다(tmp_path):
    """처음 매수부터 매도까지 한 줄(2027-01-02 차니 "이걸로 돈을 얼마나 벌었는지 알기가 어렵네") — 추가 매수·시장 조건 매도가 있어도 남거나 빠지는 돈이 없어야 한다."""
    g = np.random.default_rng(8)
    W, N = 140, 40
    C = np.exp(np.cumsum(g.normal(.004, .06, (W, N)), 0)) * 10
    X, *_ = make(tmp_path, *(x.astype('float32') for x in (C * .99, C, C * .96)), [g.random((W, N)) < .3], g.random((5, W)) < .1)
    X.ix = np.ones(W)
    for items in ([('C', 0, 0)], [('C', 0, 0), ('R', 11, 1)], [('C', 0, 0), ('S', 4, 3)]):
        for way in ((0, 2, 7, 3), (1, 2, 9, 3)):
            T, eq, _, H, G = F.view(X, items, False, way, 10)
            assert abs(G['손익'].sum() - (eq.iloc[-1] - 1) * 100) < 1e-6
            assert (G['사유'] != '보유 중').sum() == (T['구분'] == '매도').sum() and G['추가 횟수'].sum() == (T['구분'] == '불타기').sum() and (G['사유'] == '보유 중').sum() == (H['주'] == eq.index[-1]).sum()
    assert F.view(X, [('C', 0, 0), ('R', 11, 1)], False, (0, 2, 7, 3), 10)[4]['추가'].sum() > 0
