# -*- coding: utf-8 -*-
"""토스 계좌(잔고 + 입출금 내역) → Supabase 비공개 칸 — **주문 서버**에서 봇이 끝난 뒤 돈다 (2026-12-23).

왜  노트북 동기화(toss_sync)는 노트북이 꺼지면 멈춘다(12-05 이후 정지). 주문 서버는 허용 IP 에서 매 거래일 돈다.
어디  state_files 표의 live/toss_account.json — 원장과 같은 비공개 칸. **디스크·git 에는 쓰지 않는다.**
      화면은 소유자 로그인일 때만 live_data.toss_account() 로 읽는다.
조회만 한다(TossReader). 화면·기록에 금액을 찍지 않는다.
"""
import json, os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
NAME = "live/toss_account.json"


def main():
    import state_store as SS
    from executor.broker_toss import TossReader, add_flows
    cid, sec = os.environ.get("TOSS_CLIENT_ID", "").strip(), os.environ.get("TOSS_CLIENT_SECRET", "").strip()
    if not (cid and sec and SS.ready()):
        print("[toss_account] 토스 키 또는 저장소 자격 없음 → 건너뜀")
        return 0
    try:
        r = TossReader(cid, sec)
        snap = add_flows(r, r.snapshot())
        if not snap["accounts"] or any((a["cash"] or {}).get("KRW") is None for a in snap["accounts"]):
            raise RuntimeError("계좌 또는 현금을 받지 못함 — 앞 자료를 그대로 둔다")
        snap["asof"] = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
        SS._upsert(SS._sb(), [{"name": SS.PREFIX + NAME, "data": {"text": json.dumps(snap, ensure_ascii=False)},
                               "updated_at": SS._now()}])
    except Exception as e:
        print(f"[toss_account] 실패: {type(e).__name__}: {str(e)[:200]}")
        return 1
    bad = [e for a in snap["accounts"] for e in a["flows"].get("errors") or []]
    print(f"[toss_account] 저장 {snap['asof']} · 계좌 {len(snap['accounts'])} · 입출금 "
          f"{sum(a['flows'].get('n') or 0 for a in snap['accounts'])}건" + (f" · 못 받은 구간 {bad}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
