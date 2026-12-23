# -*- coding: utf-8 -*-
"""장중 손절(switch.json touch_stop) — 끄면 지금과 똑같고, 켜면 고점은 끝난 주의 종가로만 오르며 닿는 즉시 한 번만 판다. 가짜 브로커."""
import json
import subprocess
from datetime import date
from pathlib import Path

import pytest

from test_live_bot import B, BM, L0, P, PLAN

THU = date(2026, 11, 19)                                    # 목요일. 그 주 월요일 = 11-16, 지난 금요일 = 11-13
X = "000002"


def test_off_is_unchanged():
    p = P(peak=15000, stop=12000)
    assert B.peak_stop(p, 20000, "2026-11-18", THU) == (20000, 16000)
    assert B.decide(L0({X: p}), PLAN, {X: (11900.0, "2026-11-18")}, BM, today=THU)[0][0]["cid"].endswith("STOP")


def test_on_raises_peak_only_after_week_ends():
    p = P(peak=15000, stop=12000)
    assert B.peak_stop(p, 20000, "2026-11-18", THU, touch=True) == (15000, 12000)          # 이번 주 수요일 종가
    assert B.peak_stop(p, 20000, "2026-11-13", date(2026, 11, 16), touch=True) == (20000, 16000)   # 월요일 아침, 지난 금요일 종가
    assert B.peak_stop(p, 20000, "2026-12-31", date(2027, 1, 4), touch=True) == (20000, 16000)     # 해가 바뀌어도
    assert B.peak_stop(p, 20000, "d", THU, touch=True) == (15000, 12000)                    # 날짜를 못 읽으면 올리지 않는다
    L = L0({X: P(peak=15000, stop=12000)})
    B.mark_peaks(L, {X: (20000.0, "2026-11-18")}, touch=True, today=THU)
    assert (L["KR"]["positions"][X]["peak"], L["KR"]["positions"][X]["last_px"]) == (15000, 20000)


def h(px, sym=X, qty=3):
    return dict(sym=sym, qty=qty, last_price=px, market="KR")


def test_orders_only_when_touched_once():
    L = L0({X: P()})
    assert B.touch_orders(L, [h(12001)], "2026-11-19") == []
    o = B.touch_orders(L, [h(12000)], "2026-11-19")
    assert [(x["side"], x["quantity"]) for x in o] == [("SELL", 3)]
    assert B.touch_orders(L, [h(0)], "2026-11-19") == [] and B.touch_orders(L, [], "2026-11-19") == []   # 가격을 모르면 팔지 않는다
    L["pending"]["다른-STOP"] = dict(o=dict(sym=X, side="SELL"))                              # 아침 손절이 이미 나가 있으면
    assert B.touch_orders(L, [h(9000)], "2026-11-19") == []


class Fake:
    placed, qty, px, fail = [], 3, 11000, False

    def __init__(self, *a, **k): pass
    def accounts(self): return [{"accountSeq": 1}]
    def holdings(self, a): return [h(Fake.px, qty=Fake.qty)] if Fake.qty else []
    def order(self, a, oid): return {"execution": {"filledQuantity": "3", "averageFilledPrice": "10950", "commission": "5"}}

    def place(self, a, **k):
        if Fake.fail:
            raise RuntimeError("거부")
        Fake.placed.append(k); Fake.qty = 0; return {"orderId": "1"}


@pytest.fixture
def env(tmp_path, monkeypatch):
    import executor.broker_toss as BT
    Fake.placed, Fake.qty, Fake.px, Fake.fail = [], 3, 11000, False
    for n in ("LEDGER", "SWITCH", "TRADES", "VIOL"):
        monkeypatch.setattr(B, n, tmp_path / f"{n}.json")
    monkeypatch.setattr(B, "LIVE", tmp_path); monkeypatch.setattr(BT, "TossTrader", Fake)
    monkeypatch.setattr(B, "_save", lambda L: B.LEDGER.write_text(json.dumps(L), encoding="utf-8"))
    monkeypatch.setattr(B, "_fill", lambda r: (3.0, 10950.0, 5.0)); monkeypatch.setattr(B.time, "sleep", lambda s: None)
    monkeypatch.setattr(B, "_keys", lambda: ("a", "b")); monkeypatch.setenv("LIVE_TRADING", "ON")
    B.LEDGER.write_text(json.dumps(L0({X: P()}, cash=1000)), encoding="utf-8")

    def sw(**k):
        B.SWITCH.write_text(json.dumps(dict(live=True, touch_stop=True, **k) if "live" not in k else k), encoding="utf-8")
    sw(); return sw


def led():
    return json.loads(B.LEDGER.read_text(encoding="utf-8"))


def test_sells_and_books_once(env):
    B.run_touch(); L = led()
    assert len(Fake.placed) == 1 and Fake.placed[0]["quantity"] == 3
    assert L["KR"]["positions"] == {} and L["KR"]["cash_krw"] == 1000 + 3 * 10950 - 5 and X in L["cooldown"] and not L["pending"]
    B.run_touch(); assert len(Fake.placed) == 1


def test_never_orders_when_off_mismatched_or_not_live(env, monkeypatch):
    env(live=True); B.run_touch()                                            # touch_stop 없음 = 꺼짐
    env(live=False, touch_stop=True); B.run_touch()
    env(); Fake.qty = 2; B.run_touch()                                       # 토스 수량이 원장과 다름
    Fake.qty = 3; Fake.px = 12500; B.run_touch()                             # 손절선 위
    assert Fake.placed == [] and X in led()["KR"]["positions"]


def test_rejected_order_keeps_position(env):
    Fake.fail = True; B.run_touch(); L = led()
    assert X in L["KR"]["positions"] and not L["pending"]


def test_server_script_is_valid_and_gated():
    p = Path(B.ROOT) / "server/run_bot.sh"
    assert subprocess.run(["bash", "-n", str(p)]).returncode == 0
    t = p.read_text(encoding="utf-8")
    assert t.index("touch_stop") < t.index("flock -n") < t.index("bot.py --touch") < t.index("git fetch")
