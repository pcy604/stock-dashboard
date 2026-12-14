# -*- coding: utf-8 -*-
"""리버모어 랩 봇 + 같은 계좌를 나눠 쓰는 v1.9 봇 (2026-12-14)."""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "live"))
import bot as B  # noqa: E402
import bot_livermore as LV  # noqa: E402

D = date(2026, 12, 15)


def _plan(**kw):
    p = dict(made="2026-12-14", buys=[dict(sym="136540", name="윈스테크넷", ref_px=17100.0, w=0.05, why="t"),
                                      dict(sym="033560", name="블루콤", ref_px=5870.0, w=0.05, why="t")], adds=[], exits=[])
    p.update(kw); return p


def test_new_buys_5pct_integer_and_two_max():
    L = LV.new_ledger(3_000_000, "2026-12-14")
    o, n, E = LV.decide(L, _plan(), {"136540": (17100.0, "2026-12-14"), "033560": (5870.0, "2026-12-14")}, D)
    assert E == 3_000_000
    assert [(x["sym"], x["quantity"]) for x in o] == [("136540", 8), ("033560", 25)]      # 15만 / 단가 내림
    assert all(x["cid"].startswith("LV-") for x in o)


def test_stop_15pct_from_peak_and_stale_plan_only_stops():
    L = LV.new_ledger(1_000_000)
    L["positions"]["A"] = dict(name="A", shares=10, avg=100.0, first_px=100.0, peak=200.0, stop=170.0, adds=0, opened="2026-12-01")
    o, n, _ = LV.decide(L, _plan(made="2026-11-01"), {"A": (170.0, "2026-12-14")}, D)
    assert o and o[0]["side"] == "SELL" and "STOP" in o[0]["cid"]
    o, n, _ = LV.decide(L, _plan(made="2026-11-01"), {"A": (171.0, "2026-12-14")}, D)
    assert o == [] and any("7일" in x for x in n)


def test_add_capped_at_20pct_and_ma10_exit():
    L = LV.new_ledger(1_000_000)
    L["cash_krw"] = 820_000
    L["positions"]["A"] = dict(name="A", shares=18, avg=10000.0, first_px=10000.0, peak=10000.0, stop=8500.0, adds=0, opened="2026-12-01")
    plan = _plan(buys=[], adds=[dict(sym="A", step=1, w=0.05, why="불타기 1차")])
    o, _, E = LV.decide(L, plan, {"A": (10000.0, "2026-12-11")}, D)
    assert o and o[0]["quantity"] == 2           # 자산 100만 → 상한 20만 − 보유 18만 = 2만 → 2주
    plan = _plan(buys=[], exits=[dict(sym="A", why="10주선")])
    o, _, _ = LV.decide(L, plan, {"A": (10000.0, "2026-12-11")}, D)
    assert o[0]["side"] == "SELL" and o[0]["cid"].endswith("MA10")


def test_cooldown_and_guard_uses_lab_cash_not_account():
    L = LV.new_ledger(200_000); L["cooldown"] = {"136540": "2026-12-10"}
    o, n, E = LV.decide(L, _plan(), {"136540": (17100.0, "x"), "033560": (5870.0, "x")}, D)
    assert [x["sym"] for x in o] == ["033560"] and any("냉각" in x for x in n)
    L["cash_krw"] = 100.0                         # 토스 현금이 많아도 랩 현금이 없으면 못 산다
    ok, why = LV.guard(o, L, _plan(), E, toss_cash=10_000_000)
    assert ok == [] and why


def test_reconcile_subtracts_v19_share():
    pos = {"X": dict(shares=5)}
    hold = [dict(sym="X", qty=12, market="KR")]
    assert LV.reconcile(pos, hold, {"X": 7}) == []
    assert LV.reconcile(pos, hold, {}) != []


def test_v19_reconcile_unchanged_without_other_and_subtracts_with_other():
    hold = [dict(sym="X", qty=12, market="KR"), dict(sym="Y", qty=3, market="KR")]
    d0, leg0 = B.reconcile({"X": dict(shares=12)}, hold)
    assert d0 == [] and leg0 == ["Y"]
    d1, leg1 = B.reconcile({"X": dict(shares=7)}, hold, {"X": 5, "Y": 3})
    assert d1 == [] and leg1 == []               # Y 는 전부 리버모어 몫 → 레거시 아님(신규 매수 '이미 보유' 오판 방지)
    d2, _ = B.reconcile({"X": dict(shares=12)}, hold, {"X": 5})
    assert d2 and d2[0]["sym"] == "X"


def test_v19_transfer_sell_skips_other_lab_share():
    hold = [dict(sym="Z", qty=10, market="KR", name="z")]
    out = B.transfer_sells(hold, {}, {"sell": {"Z": "z"}}, "2026-12-15", {"Z": 4})
    assert out[0]["quantity"] == 6


def test_other_lab_absent_is_noop(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "LIVE", tmp_path)
    assert B.other_lab() == ({}, 0.0)
    (tmp_path / "ledger_livermore.json").write_text(json.dumps(dict(cash_krw=123.0, positions={"A": dict(shares=2)})), encoding="utf-8")
    assert B.other_lab() == ({"A": 2}, 123.0)


def test_switch_needs_livermore_key_and_env(tmp_path, monkeypatch):
    monkeypatch.setattr(LV, "SWITCH", tmp_path / "s.json")
    (tmp_path / "s.json").write_text(json.dumps({"live": True}), encoding="utf-8")
    monkeypatch.setenv("LIVE_TRADING", "ON")
    assert LV.is_live() is False                  # v1.9 스위치만으로는 리버모어가 실주문하지 않는다
    (tmp_path / "s.json").write_text(json.dumps({"livermore": True}), encoding="utf-8")
    assert LV.is_live() is True
