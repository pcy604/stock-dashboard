# -*- coding: utf-8 -*-
"""주문 봇 — 일부 체결 · 응답 끊김 · 원장 올리기 실패 · 감시 (2026-12-25 실전 전 점검, 가짜 브로커만 쓴다)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "live")); sys.path.insert(0, str(ROOT / "tools"))
import bot as B
import bot_livermore as LV
import live_heartbeat as H
import state_store as SS
from executor.broker_toss import TossError

DAY = "2026-12-28"


@pytest.fixture(autouse=True)
def _iso(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "TRADES", tmp_path / "t.jsonl")
    monkeypatch.setattr(LV, "TRADES", tmp_path / "t2.jsonl")
    monkeypatch.setattr(LV.B, "_append", B._append)
    monkeypatch.setattr(B.time, "sleep", lambda s: None)


def ex(q, px=10000, fee=0):
    return {"execution": {"filledQuantity": str(q), "averageFilledPrice": str(px), "commission": str(fee)}}


def pos(n):
    return dict(shares=n, avg=10000, first_px=10000, peak=15000, stop=12000, adds=0, last_px=11000, opened="2026-12-01", name="가나")


def led(shares=10, cash=100000):
    return {"KR": {"cash_krw": cash, "positions": {"000001": pos(shares)} if shares else {}}, "done_ids": [], "pending": {}}


def order(side, q, cid="c1"):
    return dict(sym="000001", side=side, name="가나", quantity=q, px=10000, why="x", cid=cid)


class Fake:
    """order() 응답을 차례로 돌려준다. 예외를 넣으면 던진다."""
    def __init__(self, *answers, orders=()):
        self.answers, self.orders, self.asked = list(answers), list(orders), []

    def order(self, acct, oid):
        self.asked.append(oid)
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(a, Exception):
            raise a
        return a

    def _get(self, path, account=None, params=None, what=""):
        return {"orders": [o for o in self.orders if o["_st"] == params["status"]], "hasNext": False}


def test_partial_sell_keeps_the_rest_in_the_ledger():
    L = led(10); L["pending"]["c1"] = dict(orderId="A", o=order("SELL", 10), at=DAY)
    B.settle_pending(L, Fake(ex(4)), "a", DAY, [])
    assert L["KR"]["positions"]["000001"]["shares"] == 6 and "c1" in L["pending"]
    B.settle_pending(L, Fake(ex(10, 9900, 20)), "a", DAY, [])                # 나머지 6주 — 평균가 9,900
    assert not L["KR"]["positions"] and not L["pending"] and L["done_ids"] == ["c1"]
    assert L["KR"]["cash_krw"] == pytest.approx(100000 + 10 * 9900 - 20)
    assert L["cooldown"]["000001"] == DAY


def test_partial_sell_that_expired_is_decided_again():
    L = led(10); L["pending"]["c1"] = dict(orderId="A", o=order("SELL", 10), at="2026-12-24")
    B.settle_pending(L, Fake(ex(4)), "a", DAY, [])
    assert L["KR"]["positions"]["000001"]["shares"] == 6
    assert not L["pending"] and "c1" not in L["done_ids"]                    # 남은 6주는 같은 규칙으로 다시 팔 수 있다


def test_partial_buy_counts_each_share_and_the_step_once():
    L = led(3); L["pending"]["c1"] = dict(orderId="A", o=order("BUY", 5), at=DAY)
    B.settle_pending(L, Fake(ex(2, 10000, 5)), "a", DAY, [])
    B.settle_pending(L, Fake(ex(2, 10000, 5)), "a", DAY, [])                 # 같은 답을 두 번 봐도 한 번만 반영
    p = L["KR"]["positions"]["000001"]
    assert p["shares"] == 5 and "c1" in L["pending"]
    B.settle_pending(L, Fake(ex(5, 10040, 12)), "a", DAY, [])
    assert p["shares"] == 8 and p["adds"] == 1 and not L["pending"]
    assert L["KR"]["cash_krw"] == pytest.approx(100000 - 5 * 10040 - 12)


def test_partial_buy_that_expired_is_not_bought_twice():
    L = led(0); L["pending"]["c1"] = dict(orderId="A", o=order("BUY", 5), at="2026-12-24")
    B.settle_pending(L, Fake(ex(2)), "a", DAY, [])
    assert L["KR"]["positions"]["000001"]["shares"] == 2 and L["done_ids"] == ["c1"]


def test_one_failed_lookup_does_not_stop_the_others():
    L = led(10)
    L["pending"] = {"bad": dict(orderId=None, o=order("BUY", 1, "bad"), at="2026-12-24"),
                    "c1": dict(orderId="A", o=order("SELL", 10), at=DAY)}
    msg = []
    assert B.settle_pending(L, Fake(TossError("HTTP 404"), ex(10)), "a", DAY, msg) == 1
    assert "bad" in L["pending"] and not L["KR"]["positions"] and any("⛔" in m for m in msg)


def test_wait_fill_survives_a_network_error():
    L = led(10); o = order("SELL", 10); L["pending"]["c1"] = dict(orderId="A", o=o, at=DAY)
    assert "10주" in B.wait_fill(Fake(TossError("응답 없음"), ex(4), ex(10)), "a", L, o, "A", DAY)
    assert not L["pending"]
    L = led(10); L["pending"]["c1"] = dict(orderId="A", o=o, at=DAY)
    assert "미체결" in B.wait_fill(Fake(TossError("응답 없음")), "a", L, o, "A", DAY) and "c1" in L["pending"]


def _placing(err, orders=()):
    T = Fake({}, orders=orders)
    def place(*a, **k):
        raise err
    T.place = place
    return T


def test_lost_response_finds_the_accepted_order():
    row = dict(_st="CLOSED", orderId="Z9", symbol="000001", side="SELL", quantity="10", status="FILLED",
               orderedAt="2026-12-27T23:40:05Z")                             # 한국 시각 12-28 08:40
    r, bad = B.send_order(_placing(requests.exceptions.ReadTimeout(), [row]), "a", order("SELL", 10), led(), DAY)
    assert r == {"orderId": "Z9"} and not bad
    r, bad = B.send_order(_placing(requests.exceptions.ReadTimeout()), "a", order("SELL", 10), led(), DAY)
    assert r is None and "응답 없음" in bad
    r, bad = B.send_order(_placing(TossError("주문 실패 HTTP 422"), [row]), "a", order("SELL", 10), led(), DAY)
    assert r is None and "실패" in bad                                       # 거절은 찾으러 가지 않는다


def test_livermore_partial_sell_keeps_the_rest():
    L = dict(cash_krw=0.0, positions={"000001": pos(10)}, done_ids=[], pending={"c1": dict(orderId="A", o=order("SELL", 10), at=DAY)})
    LV.B.settle_pending(L, Fake(ex(4)), "a", DAY, [], apply=LV.apply_fill)
    assert L["positions"]["000001"]["shares"] == 6 and "c1" in L["pending"]


def test_other_lab_fill_is_known_before_reconcile(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "LIVE", tmp_path); monkeypatch.setattr(B, "SWITCH", tmp_path / "switch.json")
    (tmp_path / "switch.json").write_text('{"livermore": true}', encoding="utf-8")
    L2 = dict(cash_krw=100000.0, positions={}, pending={"c1": dict(orderId="A", o=order("BUY", 2), at=DAY)})
    (tmp_path / "ledger_livermore.json").write_text(json.dumps(L2), encoding="utf-8")
    hold = [{"sym": "000001", "qty": 12, "market": "KR"}]
    assert B.reconcile(led(10)["KR"]["positions"], hold, B.other_lab()[0])[0]
    assert B.settle_other_lab(Fake(ex(2)), "a", DAY, []) == 1
    assert not B.reconcile(led(10)["KR"]["positions"], hold, B.other_lab()[0])[0]


def _store(tmp_path, monkeypatch, remote):
    monkeypatch.setattr(SS, "ROOT", tmp_path); monkeypatch.setattr(SS, "BASE", tmp_path / ".state_base")
    monkeypatch.setattr(SS, "_sb", lambda: None)
    monkeypatch.setattr(SS, "_remote", lambda sb, names=None: dict(remote))
    monkeypatch.setattr(SS, "_upsert", lambda sb, rows: remote.update({r["name"][len(SS.PREFIX):]: r["data"]["text"] for r in rows}))
    (tmp_path / "live").mkdir(exist_ok=True)


def test_unsent_ledger_is_uploaded_before_download(tmp_path, monkeypatch):
    remote = {"live/ledger.json": '{"v": 1}'}
    _store(tmp_path, monkeypatch, remote)
    SS.pull()
    f, mark = tmp_path / "live/ledger.json", tmp_path / ".state_base" / SS.UNSENT
    f.write_text('{"v": 2}', encoding="utf-8"); mark.write_text("")           # 봇이 돌았는데 올리기가 실패했다
    SS.pull()
    assert f.read_text(encoding="utf-8") == '{"v": 2}' == remote["live/ledger.json"] and not mark.exists()
    f.write_text('{"v": 3', encoding="utf-8"); mark.write_text("")            # 쓰다 만 파일은 올리지 않는다
    SS.pull()
    assert remote["live/ledger.json"] == '{"v": 2}'


def test_unsent_ledger_blocks_the_run_when_upload_fails_again(tmp_path, monkeypatch):
    _store(tmp_path, monkeypatch, {"live/ledger.json": '{"v": 1}'})
    SS.pull()
    f = tmp_path / "live/ledger.json"; f.write_text('{"v": 2}', encoding="utf-8")
    (tmp_path / ".state_base" / SS.UNSENT).write_text("")
    monkeypatch.setattr(SS, "_upsert", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    with pytest.raises(RuntimeError):
        SS.pull()
    assert f.read_text(encoding="utf-8") == '{"v": 2}'


def _probs(monkeypatch, text):
    from datetime import datetime
    monkeypatch.setattr(H, "fetch", lambda u, k: ("2026-12-28T00:10", text))
    return H.check(datetime(2026, 12, 28, 9, 25, tzinfo=H.KST), "u", "k")


def test_heartbeat_knows_holidays_and_a_missing_second_run(monkeypatch):
    head = "🔴 실전 주문 봇 2026-12-28 · 🇰🇷 · "
    assert _probs(monkeypatch, head + "정규장\n  주문 없음") == []
    shut = '\n  🔵 매도 ⛔ 실패 HTTP 422 {"code":"order-hours-closed","message":"주문가능일이 아닙니다"}'
    assert _probs(monkeypatch, head + "정규장" + shut) == []
    assert _probs(monkeypatch, head + "정규장" + shut.replace("주문가능일이 아닙니다", "주문 가능 시간이 아닙니다"))
    assert "정규장 실행 기록 없음" in _probs(monkeypatch, head + "시가 단일가 창")[0]


def test_server_script_updates_code_even_after_the_bot_rewrote_public_files(tmp_path):
    lines = [ln for ln in (ROOT / "tools/server/run_bot.sh").read_text(encoding="utf-8").splitlines()
             if ln.startswith(("git checkout", "git pull"))]
    sh = "\n".join(["say() { echo \"$1\"; }"] + lines)
    git = lambda d, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True)
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "o.git"); git(tmp_path, "clone", "-q", "o.git", "a")
    a, srv = tmp_path / "a", tmp_path / "srv"
    (a / "live").mkdir(); (a / "code").write_text("old")
    for n in ("public_perf", "plan_public"):
        (a / f"live/{n}.json").write_text("1")
    git(a, "add", "."); git(a, "commit", "-qm", "1"); git(a, "push", "-q", "origin", "HEAD:main")
    git(tmp_path, "clone", "-q", "-b", "main", "o.git", "srv")
    (a / "code").write_text("new"); (a / "live/public_perf.json").write_text("2")
    git(a, "commit", "-qam", "2"); git(a, "push", "-q", "origin", "HEAD:main")
    (srv / "live/public_perf.json").write_text("3")
    r = subprocess.run(["bash", "-c", sh], cwd=srv, capture_output=True, text=True)
    assert (srv / "code").read_text() == "new", r.stdout + r.stderr


def test_two_runs_end_to_end_with_a_fake_broker(tmp_path, monkeypatch):
    """08:40 손절 주문 → 09:10 에 4주만 체결 → 다음 날 나머지 6주를 다시 판다. 봇 전체(run)를 가짜 브로커로 돌린다."""
    import executor.broker_toss as BT
    live = tmp_path / "live"; live.mkdir()
    for k, f in dict(LEDGER="ledger.json", PLAN="plan_latest.json", SWITCH="switch.json", XFER="x.json").items():
        monkeypatch.setattr(B, k, live / f)
    monkeypatch.setattr(B, "LIVE", live); monkeypatch.setattr(B, "VIOL", live / "v.jsonl")
    monkeypatch.setattr(B, "is_live", lambda: True); monkeypatch.setattr(B, "_keys", lambda: ("i", "s"))
    monkeypatch.setattr(B, "board", lambda: {}); monkeypatch.setattr(B, "last_closes", lambda s: {x: (11000.0, "2026-12-24") for x in s})
    monkeypatch.setattr(B, "_save", lambda L: B.LEDGER.write_text(json.dumps(L), encoding="utf-8"))
    B.LEDGER.write_text(json.dumps(led(10)), encoding="utf-8")
    book = dict(held=10, sent=[], filled=0)

    class T:
        def __init__(self, *a, **k): pass
        def accounts(self): return [{"accountSeq": 1}]
        def holdings(self, a): return [{"sym": "000001", "qty": book["held"], "market": "KR"}] if book["held"] else []
        def cash(self, a): return {"KRW": 1e6}
        def _get(self, *a, **k): return {}
        def place(self, a, **k): book["sent"].append((k["side"], k["quantity"])); return {"orderId": f"O{len(book['sent'])}"}
        def order(self, a, oid): return ex(book["filled"], 10800)
    monkeypatch.setattr(BT, "TossTrader", T)
    shares = lambda: json.loads(B.LEDGER.read_text(encoding="utf-8"))["KR"]["positions"].get("000001", {}).get("shares", 0)

    B.run(phase="pre"); assert book["sent"] == [("SELL", 10)]
    book.update(filled=4, held=6)
    out = B.run(phase="reg"); assert shares() == 6 and len(book["sent"]) == 1 and "⛔" not in out      # 진행 중 — 또 내지 않는다
    L = json.loads(B.LEDGER.read_text(encoding="utf-8")); L["pending"] = {k: dict(v, at="2026-01-01") for k, v in L["pending"].items()}
    B.LEDGER.write_text(json.dumps(L), encoding="utf-8")                                          # 하루가 지났다
    B.run(phase="pre"); assert book["sent"][1:] == [("SELL", 6)]
    book.update(filled=6, held=0)
    B.run(phase="reg"); assert shares() == 0


def test_public_asof_is_the_price_date():
    import publish_live as PL
    L = led(10); L.update(px_day="2026-12-24", toss=dict(at="2026-12-25 09:10 KST"))
    assert PL.build_perf(L)["asof"] == "2026-12-24"
