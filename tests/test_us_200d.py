"""시황 글의 S&P500 200일선 거리는 그 리포트의 종가로 낸다 — 늦은 macro.json 값이 방향을 뒤집었다(2026-12-24 판)."""
import inspect

import market_report as MR


def test_늦은_값이_방향을_뒤집지_않는다():
    f = dict(verdict=dict(core_gap_200d=-0.27, core_on=False), indices=[dict(name='S&P500', close=7430.93, ma200=7391.33)])
    MR.fresh_gap(f)
    assert f['verdict'] == dict(core_gap_200d=0.54, core_on=False)


def test_지수가_없으면_원래_값을_둔다():
    for ix in ([], [dict(name='S&P500', close=7430.93, ma200=None)]):
        f = dict(verdict=dict(core_gap_200d=-0.27), indices=ix)
        MR.fresh_gap(f)
        assert f['verdict']['core_gap_200d'] == -0.27
    MR.fresh_gap(dict(verdict={}, indices=[]))


def test_리포트를_만들_때_실제로_부른다():
    assert '\n    fresh_gap(f)\n' in inspect.getsource(MR)
