# -*- coding: utf-8 -*-
"""계좌 중단선 (차니 결정 2026-12-23, docs/실전규칙.md 안건 2) — 두 랩을 합친 계좌가 고점 대비 −20% 면 전량 매도, 13주 뒤 재개.

켜는 법: live/switch.json 에 "account_stop": true. **없으면 아무 일도 하지 않는다**(두 봇의 주문은 예전과 같다).
  · 판정은 한 주에 한 번 — 그 주 첫 실행에서 마지막으로 확정된 종가로 본다(월요일이면 금요일 종가). 매도는 그날 시가.
  · 고점은 금액이 아니라 수익률 지수로 센다. 입금·출금과 두 랩 사이의 돈 이동은 손익이 아니다(원장 deposits 로 뺀다).
  · 보유 종목 하나라도 종가를 못 받으면 판정하지 않고 다음 실행에서 다시 본다.
  · 쉬는 동안 두 봇 모두 신규·추가 매수 없음. 13주가 지나면 고점을 그때 지수로 다시 세고 평소 규칙으로 돌아간다.
상태는 비공개 원장 live/ledger.json 의 "acct" 칸에 둔다(새 파일을 만들지 않는다 — Supabase 동기화 목록 그대로).
근거: docs/research/2026-12-23_실전규칙_백테스트.md '정정' 절. 낙폭을 −20% 에서 막아 주지 않는다(백테스트 −34.2 → −31.6).
"""
from datetime import date, timedelta

LINE, WEEKS = -0.20, 13


def enabled(switch):
    return (switch or {}).get("account_stop") is True


def nav(v19, liv, closes):
    """(평가액, 누적 입금, 종가 없는 종목). v19 = ledger.json 의 KR 칸, liv = 리버모어 원장(없으면 None)."""
    total = dep = 0.0
    miss = []
    for book in (v19, liv):
        if not book:
            continue
        total += float(book.get("cash_krw") or 0)
        dep += sum(float(a) for _, a in book.get("deposits") or [])
        for s, p in (book.get("positions") or {}).items():
            if s in closes:
                total += p["shares"] * closes[s][0]
            else:
                miss.append(s)
    return total, dep, miss


def step(st, total, dep, today):
    """주 1회 판정. st(지난 상태, 없으면 None) → 새 상태. 같은 주에 두 번 부르면 그대로 돌려준다."""
    wk = "%dW%02d" % today.isocalendar()[:2]
    if not st:
        return dict(idx=1.0, peak=1.0, nav=total, dep=dep, week=wk, halt=None, log=[])
    if st.get("week") == wk:
        return st
    st = dict(st, log=list(st.get("log") or []))
    if st["nav"] > 0:
        st["idx"] *= (total - (dep - st["dep"])) / st["nav"]     # 지난 판정 뒤의 입출금은 손익에서 뺀다
    st.update(nav=total, dep=dep, week=wk)
    if st.get("halt"):
        if today >= date.fromisoformat(st["halt"]) + timedelta(weeks=WEEKS):
            st.update(halt=None, peak=st["idx"]); st["log"].append([str(today), "재개"])
        return st
    st["peak"] = max(st["peak"], st["idx"])
    if st["idx"] / st["peak"] - 1 <= LINE + 1e-9:                # 정확히 −20% 가 소수 오차로 빠지지 않게
        st["halt"] = str(today); st["log"].append([str(today), "중단"])
    return st


def exits(positions, closes, L, halt, prefix=""):
    """중단 중 주문 = 보유 전량 매도. 이미 그 종목에 나가 있는 주문이 있으면 겹쳐 내지 않는다."""
    busy = {(x.get("o") or {}).get("sym") for x in (L.get("pending") or {}).values()}
    done = set(L.get("done_ids") or [])
    out = [dict(sym=s, name=p.get("name"), side="SELL", quantity=int(p["shares"]),
                px=closes.get(s, (p.get("last_px", p["avg"]),))[0],
                why=f"계좌 중단: 고점 대비 {LINE * 100:.0f}% ({halt})", cid=f"{prefix}{halt}-{s}-ACCT")
           for s, p in positions.items() if s not in busy]
    return [o for o in out if o["cid"] not in done]


def note(st):
    dd = (st["idx"] / st["peak"] - 1) * 100
    if st.get("halt"):
        back = date.fromisoformat(st["halt"]) + timedelta(weeks=WEEKS)
        return f"⛔ 계좌 중단 중({st['halt']}~) — 전량 매도 · 신규 없음 · 재개 {back} 이후 첫 판정"
    return f"계좌 고점 대비 {dd:.1f}% (중단선 {LINE * 100:.0f}%)"
