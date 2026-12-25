"""live_heartbeat.py — 실전 주문 봇이 '오늘 실제로 돌았나'를 바깥에서 확인한다 (2026-12-07).
─────────────────────────────────────────────────────────────────
왜: 11-30~12-07 노트북 git 충돌로 봇이 일주일 동안 옛 코드·모의 모드로 돌았는데 아무 경보가 없었다.
    platform-watch 의 '토스' 항목은 산출물 신선도로 간접 판정해 계속 '정상'이었다.
    → 봇 자체가 남기는 흔적(Supabase 의 live/bot_last.txt)을 직접 본다.

본다 (평일 09:25 KST — Cloudflare 가 깨운다. GitHub 예약은 6시간쯤 밀려 장이 끝난 뒤에야 돌았다. 08:40·09:10 두 번 실행이 끝난 뒤):
  ① 오늘 날짜 실행 기록이 있는가          없음 → 서버 꺼짐·예약·업로드 실패. 08:40 것만 있고 09:10 것이 없어도 알린다
  ② '🔴 실전' 인가                          '🧪 모의' → switch.json 없음·LIVE_TRADING 꺼짐
  ③ '⛔' 가 있는가                          원장≠토스 대조 실패·토스 연결 실패로 실행 중단
알린다: 운영자 텔레그램(TELEGRAM_TOKEN·TELEGRAM_CHAT_ID).
돈이 걸린 감시라 **자격(SUPABASE_URL·SUPABASE_KEY)이 없어도 조용히 넘어가지 않고 알린다.**
휴장일은 증권사 답으로 안다 — '주문가능일이 아닙니다'(order-hours-closed) 로 거절된 주문은 고장으로 세지 않는다.
"""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

KST = timezone(timedelta(hours=9))
NAME = 'stock-dashboard/live/bot_last.txt'
TABLE = os.environ.get('LIVE_STATE_TABLE', 'state_files')


def endpoint(url: str) -> str:
    # 2026-10-21 에 user_store 가 겪은 함정 — Data API 화면이 주는 URL 은 '…supabase.co/rest/v1'
    #   까지 들어 있다. 그대로 붙이면 /rest/v1/rest/v1 (PGRST125). 같은 비밀값을 여기서도 쓴다.
    base = str(url).strip().rstrip('/')
    for suf in ('/rest/v1', '/rest'):
        if base.endswith(suf):
            base = base[: -len(suf)]
    return f'{base}/rest/v1/{TABLE}'


def headers(key: str) -> dict:
    h = {'apikey': key}
    if str(key).startswith('eyJ'):   # 옛 JWT 키만 Bearer — 새 sb_secret_ 키는 apikey 헤더만 받는다
        h['Authorization'] = f'Bearer {key}'
    return h


def fetch(url, key):
    r = requests.get(endpoint(url),
                     params={'name': f'eq.{NAME}', 'select': 'updated_at,data'},
                     headers=headers(key), timeout=20)
    r.raise_for_status()
    rows = r.json()
    if not rows:
        return None, ''
    d = rows[0].get('data') or {}
    return rows[0].get('updated_at'), (d.get('text') if isinstance(d, dict) else str(d)) or ''


def closed_day(line: str) -> bool:
    """휴장일이라 거절된 주문 줄인가 — 코드와 문구가 둘 다 맞을 때만(장중 시간 문제로 거절된 것은 고장으로 본다)."""
    return 'order-hours-closed' in line and '주문가능일이 아닙' in line


def check(now=None, url=None, key=None):
    """문제 목록을 돌려준다. 빈 목록 = 정상."""
    now = now or datetime.now(KST)
    today = str(now.date())
    url = url if url is not None else os.environ.get('SUPABASE_URL', '')
    key = key if key is not None else os.environ.get('SUPABASE_KEY', '')
    if not (url and key):
        return ['감시 불가 — GitHub 비밀 SUPABASE_URL·SUPABASE_KEY 없음 (봇이 돌았는지 확인 못 함)']
    try:
        at, text = fetch(url, key)
    except Exception as e:
        return [f'감시 불가 — Supabase 조회 실패: {type(e).__name__}: {str(e)[:120]}']
    if at is None:
        return ['오늘 실행 기록 없음 — Supabase 에 bot_last.txt 가 한 번도 올라온 적 없다 (서버 키·업로드 확인)']
    probs = []
    if f'주문 봇 {today}' not in text:
        probs.append(f'오늘({today}) 실행 기록 없음 — 마지막 업로드 {at[:16]} UTC. 서버·예약 실행·git·업로드 확인')
        return probs
    if not re.search(rf'주문 봇 {today}.*정규장', text):
        probs.append('09:10 정규장 실행 기록 없음 — 08:40 시가 주문의 체결 확인과 재주문이 안 됐다')
    if '🔴 실전' not in text:
        probs.append('오늘 실행이 모의(🧪) — live/switch.json 이 없거나 live:false, 또는 LIVE_TRADING 꺼짐 → 주문이 안 나간다')
    stops = [ln.strip() for ln in text.splitlines() if '⛔' in ln and not closed_day(ln)]
    if stops:
        probs.append('실행 중단/실패: ' + ' | '.join(stops[:3])[:300])
    return probs


PAUSE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'live', 'pause.json')


def paused(today: str) -> str:
    """계획된 운용 중지(live/pause.json until 이하)면 이유를, 아니면 ''. 12-15 — 노트북 쓸 수 없는 기간에 매일 오경보 방지."""
    try:
        import json
        d = json.load(open(PAUSE, encoding='utf-8'))
        return d.get('why', '계획된 중지') if today <= str(d.get('until', '')) else ''
    except Exception:
        return ''


def main():
    now = datetime.now(KST)
    if now.weekday() >= 5:
        print('주말 — 건너뜀')
        return 0
    why = paused(str(now.date()))
    if why:
        print(f'⏸ 계획된 운용 중지 — {why} (live/pause.json)')
        return 0
    probs = check(now)
    if not probs:
        print('✅ 오늘 실전 봇 정상 실행')
        return 0
    msg = '🚨 실전 주문 봇 경보 ' + str(now.date()) + '\n' + '\n'.join('• ' + p for p in probs)
    print(msg)
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if tok and chat:
        from telegram_notifier import send_message
        send_message(tok, chat, msg)
    else:
        print('::warning::텔레그램 비밀 없음 — 경보를 보내지 못했다')
    print('::error::' + probs[0])
    return 1


if __name__ == '__main__':
    sys.exit(main())
