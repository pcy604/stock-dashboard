# -*- coding: utf-8 -*-
"""계좌 중단선 — 꺼짐이면 무영향, 입금 중립, 주 1회, −20% 전량 매도, 13주 재개 (네트워크·실주문 없음)."""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "live"))
import account_stop as A  # noqa: E402
import bot as B  # noqa: E402
import bot_livermore as LV  # noqa: E402

D = date(2027, 1, 4)


def pos(n=10, px=10000.0):
    return dict(name="가", shares=n, avg=px, first_px=px, peak=px, stop=px * 0.5, last_px=px, opened="2027-01-04", adds=0)


def test_line_and_resume_after_13_weeks():
    s = A.step(None, 100.0, 100.0, D)
    s = A.step(s, 125.0, 100.0, D + timedelta(weeks=1))
    s = A.step(s, 100.1, 100.0, D + timedelta(weeks=2)); assert s["halt"] is None      # −19.92%
    s = A.step(s, 100.0, 100.0, D + timedelta(weeks=3)); assert s["halt"] == str(D + timedelta(weeks=3))
    t0 = D + timedelta(weeks=3)
    for k in range(1, 13):
        s = A.step(s, 100.0, 100.0, t0 + timedelta(weeks=k)); assert s["halt"]
    s = A.step(s, 100.0, 100.0, t0 + timedelta(weeks=13))
    assert s["halt"] is None and s["peak"] == s["idx"]                                 # 고점을 다시 세서 바로 또 멈추지 않는다
    assert [x[1] for x in s["log"]] == ["중단", "재개"]


def test_deposits_and_moves_between_labs_are_not_profit():
    s = A.step(None, 100.0, 100.0, D)
    s = A.step(s, 200.0, 200.0, D + timedelta(weeks=1)); assert s["idx"] == pytest.approx(1)
    s = A.step(s, 90.0, 100.0, D + timedelta(weeks=2)); assert s["idx"] == pytest.approx(0.95)   # 100 출금, 10 손실
    v, l = dict(cash_krw=60, deposits=[["d", 100], ["d", -40]]), dict(cash_krw=40, deposits=[["d", 40]])
    assert A.nav(v, l, {})[:2] == (100, 100)


def test_judged_once_a_week():
    s = A.step(None, 100.0, 100.0, D)
    assert A.step(s, 10.0, 100.0, D + timedelta(days=3)) is s


def test_exits_sell_all_but_not_twice():
    L = dict(done_ids=["LV-2027-02-01-B-ACCT"], pending={"x": {"o": {"sym": "C"}}})
    o = A.exits({"A": pos(), "B": pos(), "C": pos()}, {"A": (9000.0, "d")}, L, "2027-02-01", "LV-")
    assert [(x["sym"], x["quantity"], x["px"], x["cid"]) for x in o] == [("A", 10, 9000.0, "LV-2027-02-01-A-ACCT")]


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """두 봇을 임시 폴더에서 모의로 돌린다 — 키 없음, 시세는 고정."""
    px = {"A": 10000.0, "B": 10000.0}
    day = [datetime(2027, 1, 4, 8, 40, tzinfo=B.KST)]

    class Now(datetime):
        @classmethod
        def now(cls, tz=None):
            return day[0]
    monkeypatch.setattr(B, "datetime", Now); monkeypatch.setattr(LV, "datetime", Now)
    monkeypatch.setattr(B, "LIVE", tmp_path); monkeypatch.setattr(LV, "LIVE", tmp_path)
    for m, d in ((B, dict(LEDGER="ledger.json", PLAN="p.json", SWITCH="switch.json", XFER="x.json", TRADES="t.jsonl")),
                 (LV, dict(LEDGER="ledger_livermore.json", V19="ledger.json", PLAN="pl.json", SWITCH="switch.json", TRADES="tl.jsonl"))):
        for k, v in d.items():
            monkeypatch.setattr(m, k, tmp_path / v)
    monkeypatch.setattr(B, "_keys", lambda: ("", "")); monkeypatch.setattr(B, "board", lambda: {})
    monkeypatch.setattr(B, "last_closes", lambda syms: {s: (px[s], "2027-01-01") for s in syms if s in px})
    w = lambda n, o: (tmp_path / n).write_text(json.dumps(o), encoding="utf-8")
    w("ledger.json", dict(KR=dict(cash_krw=300000, positions={"A": pos()}, deposits=[["2027-01-04", 400000]]), done_ids=[], pending={}))
    w("ledger_livermore.json", dict(cash_krw=0, positions={"B": pos()}, deposits=[["2027-01-04", 100000]], cooldown={}, done_ids=[], pending={}))
    return dict(dir=tmp_path, w=w, px=px, day=day)


def test_off_by_default_changes_nothing(desk, capsys):
    B.run(); LV.run()
    out = capsys.readouterr().out
    assert "중단선" not in out and "계좌 중단" not in out
    assert out.count("주문 없음") == 2
    assert "acct" not in json.loads((desk["dir"] / "ledger.json").read_text(encoding="utf-8"))


def test_both_bots_sell_everything_when_halted(desk, capsys):
    desk["w"]("switch.json", {"account_stop": True})
    L = json.loads((desk["dir"] / "ledger.json").read_text(encoding="utf-8"))
    st = B.account_check(L, {"A": (10000.0, "d")}); assert st["nav"] == 500000 and st["halt"] is None
    desk["w"]("ledger.json", L); desk["px"].update(A=5000.0, B=5000.0); desk["day"][0] += timedelta(weeks=1)   # 합산 −20%
    st = B.account_check(L, {"A": (5000.0, "d")}); assert st["halt"] == "2027-01-11"
    desk["w"]("ledger.json", L); capsys.readouterr()
    B.run(); LV.run()
    out = capsys.readouterr().out
    assert out.count("계좌 중단: 고점 대비 -20%") == 2 and out.count("🔵 매도") == 2 and "🔴 매수" not in out


def test_missing_close_postpones_judgement(desk):
    desk["w"]("switch.json", {"account_stop": True}); desk["px"].pop("B")
    L = json.loads((desk["dir"] / "ledger.json").read_text(encoding="utf-8"))
    assert B.account_check(L, {"A": (10000.0, "d")}) is None and "acct" not in L
