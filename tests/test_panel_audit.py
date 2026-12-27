import importlib.util
import os

import numpy as np
import pandas as pd

sp = importlib.util.spec_from_file_location("pa", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "panel_audit.py"))
A = importlib.util.module_from_spec(sp); sp.loader.exec_module(A)


def panel():
    D = pd.date_range("2015-01-05", "2026-12-14", freq="W-MON"); r = []
    for s, n, k in (("000010", "가나", len(D)), ("000020", "메리츠증권", len(D)), ("000030", "망한회사", 500)):
        r.append(pd.DataFrame(dict(sym=s, name=n, date=D[:k], open=100., high=101., low=99., close=100., marcap=2e11, per=10., opm=5.)))
    return pd.concat(r, ignore_index=True)


def lv(d, word, **k): return next(x[0] for x in A.audit(d, today="2026-12-24", **k) if word in x[1])


def test_멀쩡하면_빨간불이_없다(): assert not [x for x in A.audit(panel(), today="2026-12-24") if x[0] == "🔴"]


def test_문제마다_걸린다():
    d = panel(); d.loc[d.sym == "000010", "name"] = "한국ANKOR유전"; assert lv(d, "펀드") == "🔴"
    d = panel(); d.loc[5, "per"] = np.inf; assert lv(d, "무한대") == "🔴"
    d = panel(); d.loc[50:, ["open", "high", "low", "close"]] *= .3; assert lv(d, "−35%") == "🟡"
    d = panel(); d.loc[d.sym == "000030", ["per", "opm"]] = np.nan; assert lv(d, "상폐사 재무") == "🔴"
    assert lv(panel()[lambda x: x.sym != "000030"], "생존 편향") == "🔴"
    d = panel(); d.loc[5, "high"] = 90.; d.loc[9, ["open", "high", "low"]] = 0.; assert next(x[2] for x in A.audit(d, today="2026-12-24") if "어긋나나" in x[1]).startswith("1행")   # 거래정지 주는 세지 않는다
    assert lv(pd.concat([panel(), panel().head(1)]), "두 번") == "🔴"


def test_과거가_바뀌면_해를_짚고_순서와_새_주는_무시한다():
    d = panel(); z = {"end": "2026-12-14", "years": A.fingerprint(d)}; assert lv(d.sample(frac=1, random_state=1), "얼려", frozen=z) == "✅"
    assert lv(d[d.date < "2026-12-07"], "얼려", frozen=z) == "✅"
    d.loc[d.date == "2019-03-04", "per"] = 11.; r = next(x for x in A.audit(d, frozen=z, today="2026-12-24") if "얼려" in x[1]); assert r[0] == "🔴" and "2019" in r[2] and "2018" not in r[2]
