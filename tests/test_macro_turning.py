# -*- coding: utf-8 -*-
"""매크로 변곡점 연구 검산 — 미래 정보 차단 · 알려진 정답 · 채점기 정답. 시세 캐시(MT_CACHE)가 없으면 그 검사만 건너뛴다."""
import pytest
pytest.importorskip("scipy")   # 연구용 의존성 — 앱 requirements 에는 없다
import json, os, sys
import numpy as np, pandas as pd, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "research", "macro_turning"))
import data as D, controls as K, rules as R, panel as P, stock_vp as V, leadership as LD, turns as T  # noqa: E402
need = pytest.mark.skipif(not os.path.exists(os.path.join(D.CACHE, "SPX.parquet")), reason="시세 캐시 없음(MT_CACHE)")


def walk(n=2600, seed=1):
    g = np.random.default_rng(seed); ix = pd.bdate_range("2010-01-04", periods=n); c = pd.Series(100 * np.exp(np.cumsum(g.normal(2e-4, .012, n))), ix)
    return pd.DataFrame(dict(open=c, high=c * 1.01, low=c * .99, close=c, volume=g.uniform(1e6, 2e6, n)), ix)


@pytest.mark.parametrize("name", ["ma200", "faber", "cross", "tsmom", "voltarget", "vprofile", "donch", "distday"])
@pytest.mark.parametrize("cut", [1507, 1911, 2203])
def test_price_rules_do_not_see_future(name, cut):
    f = {"ma200": lambda o: R.ma(o.close, 200), "faber": lambda o: R.faber(o.close, 10), "cross": lambda o: R.cross(o.close, 50, 200), "tsmom": lambda o: R.tsmom(o.close, 12, False), "voltarget": lambda o: R.voltgt(o.close, 15), "vprofile": lambda o: R.vprof(o, 252), "donch": lambda o: R.donch(o.close, 252), "distday": lambda o: R.distday(o, 5)}[name]
    o = walk(); pd.testing.assert_series_equal(f(o).iloc[:cut], f(o.iloc[:cut]), check_freq=False, check_names=False)


@pytest.mark.parametrize("name,fn", [("credit", lambda i: R.credit(i, .3, 13)), ("sahm", lambda i: R.sahm(i, .5)), ("claims", lambda i: R.claims(i, 15)), ("curve", lambda i: R.curve(i, 0)), ("resteep", lambda i: R.resteep(i, 12)), ("cfnai", lambda i: R.cfnai(i, -.7)), ("fed", lambda i: R.fedtight(i, .5)), ("y10", lambda i: R.y10(i, 1.)), ("nfci", lambda i: R.nfci(i, 0)), ("m2real", lambda i: R.m2real(i, 0)), ("netliq", lambda i: R.netliq(i, 13))])
def test_macro_rules_ignore_unpublished(name, fn, monkeypatch):
    """d 이후 관측을 전부 엉뚱한 값으로 바꿔도 d 까지의 신호는 같아야 한다."""
    ix = pd.bdate_range("2005-01-03", "2020-12-31"); base = fn(ix)
    for d in (pd.Timestamp("2009-03-12"), pd.Timestamp("2016-07-20")):
        monkeypatch.setattr(R, "F", {k: s.where(s.index <= d, s * -3 + 7) for k, s in D.fred().items()}); k = ix <= d; np.testing.assert_array_equal(fn(ix)[k].values, base[k].values)


def test_monthly_data_waits_for_release():
    s = pd.Series([1., 2.], pd.to_datetime(["2020-01-01", "2020-02-01"])); a = D.avail(s, 1); assert list(a.index) == list(pd.to_datetime(["2020-02-29", "2020-03-31"]))


def test_apply_next_bar_and_cost():
    r = np.array([.1, -.5, .1]); x = K.apply(r, np.zeros(3), np.array([0., 0., 0.]), .001); np.testing.assert_allclose(x, [.1, -.001, 0.])


def test_random_signal_has_no_edge():
    g = np.random.default_rng(0); r = g.normal(4e-4, .01, 6000); d = []
    for s in range(300):
        z = np.repeat(np.random.default_rng(s).integers(0, 2, 300), 20).astype(float); x = K.apply(r, r * 0, z, 0.); m = np.r_[1, z[:-1]].mean(); d.append(x.mean() - m * r.mean())
    d = np.array(d) * 252 * 100; assert abs(d.mean()) < 3 * d.std() / np.sqrt(300)


def test_placebo_p_is_uniform_for_noise():
    ix = pd.bdate_range("2000-01-03", periods=2000); p = []
    for s in range(60):
        g = np.random.default_rng(s); r = pd.Series(g.normal(3e-4, .01, 2000), ix); z = np.repeat(g.integers(0, 2, 100), 20).astype(float); p.append(K.evaluate(r, r * 0, z, n=100)["p"])
    assert np.mean(np.array(p) <= .05) < .15 and .35 < np.mean(p) < .65


def test_overhead_hand_example():
    c = np.r_[np.full(30, 10.), np.full(22, 20.), 15.][:, None].astype(np.float32); v = np.ones_like(c); assert V.overhead(c, c, v)[-1, 0] == pytest.approx(22 / 52 * 100)


def test_first_requires_arming():
    arm, fire = np.array([[0], [1], [0], [0], [0]], bool), np.array([[1], [0], [1], [1], [0]], bool); assert V.first(arm, fire)[:, 0].tolist() == [False, False, True, False, False]


def test_regime_pick_finds_planted_signal():
    g = np.random.default_rng(2); l = np.repeat(g.integers(0, 2, 60), 20); X = g.normal(0, .5, (1200, 6)); X[:, 0] += np.where(l == 1, .5, -.5); X[:, 1] += np.where(l == 0, .5, -.5)
    assert LD.pick(X, l, 2, 1).mean() > LD.pick(X, l, 2, 1, cond=False).mean() + .2


@need
def test_known_peaks():
    pk = {str(z[0].date()) for z in T.zigzag(D.yahoo("SPX").close["1995":], .2)}; assert {"2000-03-24", "2007-10-09", "2020-02-19", "2022-01-03"} <= pk


@need
def test_replicates_october_study():
    """macro_regime_result_2026-10-20: 1988~ 매수보유 11.65%/−54.7%, 200일선 8.89%/−29.5%(주간)."""
    c, r = D.spx_long(); tr = (1 + r["1988":"2026-10-20"]).cumprod(); w = tr.resample("W-FRI").last(); rw = w.pct_change().dropna(); bh = K.stats(rw.values, 52)
    assert abs(bh["CAGR"] - 11.65) < .3 and abs(bh["MDD"] + 54.7) < 1.
    z = D.on(rw.index, R.ma(tr, 200).dropna()).fillna(0); s = K.stats(K.apply(rw.values, D.cash_daily(rw.index).values, (1 - z).values, .001), 52); print(s); assert abs(s["CAGR"] - 8.89) < 1. and abs(s["MDD"] + 29.5) < 5.


def test_saved_verdicts_follow_the_registered_gate():
    """합격 표시는 다섯 기준을 다 넘긴 것만. 기준을 사후에 낮추면 여기서 걸린다."""
    q = json.load(open(os.path.join(D.OUT, "rules.json"), encoding="utf-8"))
    for x in q:
        d = x.get("off0")
        if d and d["pass"]: assert d["dCAGR"] >= -3 and d["dMDD"] >= 5 and d["st"]["CAGR"] > d["const"]["CAGR"] and d["st"]["MDD"] > d["const"]["MDD"] and d["p"] <= .05 and sum(n["g1"] for n in d["nb"]) >= len(d["nb"]) / 2
    o = json.load(open(os.path.join(D.OUT, "overlay.json"), encoding="utf-8")); assert not any(d["pass"] for m in ("KR", "KR2017", "US") for d in o[m]["rules"].values())
