# -*- coding: utf-8 -*-
"""서버 준비 점검 (2026-12-15) — 설치 직후와, 토스 연결이 될 때까지 30분마다 cron 이 부른다.

텔레그램으로 알린다: 공인 IP(토스 허용 IP 에 넣을 값) · Supabase 원장 · 토스 연결.
토스가 처음 연결되면 ~/.toss_ok 를 만들고 '준비 끝' 을 한 번 보낸 뒤 더 부르지 않는다.
"""
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
OK = Path.home() / '.toss_ok'


def tg(text):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if tok and chat:
        requests.post(f'https://api.telegram.org/bot{tok}/sendMessage', data={'chat_id': chat, 'text': text}, timeout=10)
    print(text)


def main(first=False):
    if OK.exists() and not first:
        return 0
    try:
        ip = requests.get('https://api.ipify.org', timeout=10).text.strip()
    except Exception as e:
        ip = f'확인 실패({type(e).__name__})'
    import state_store as S
    try:
        sb = '✅ 연결' if S.ready() else '❌ 키 없음'
    except Exception as e:
        sb = f'❌ {type(e).__name__}'
    cid, sec = os.environ.get('TOSS_CLIENT_ID', ''), os.environ.get('TOSS_CLIENT_SECRET', '')
    if not (cid and sec):
        toss = '❌ 키 없음 — /etc/buza/bot.env 확인'
    else:
        try:
            from executor.broker_toss import TossReader
            n = len(TossReader(cid, sec).accounts() or [])
            toss = f'✅ 연결 (계좌 {n}개)'
        except Exception as e:
            msg = str(e)
            toss = ('⏳ 403 — 토스 허용 IP 에 아래 IP 를 넣어 주세요' if '403' in msg else f'❌ {msg[:120]}')
    done = toss.startswith('✅') and sb.startswith('✅')
    if first or done:
        tg(f"🖥️ [서버] {'준비 끝 — 평일 08:40·09:10 자동 실행' if done else '설치 완료 — 토스 연결 대기'}\n"
           f"공인 IP: {ip}\nSupabase: {sb}\n토스: {toss}"
           + ('' if done else '\n(토스가 연결되면 30분 안에 다시 알립니다)'))
    if done:
        OK.write_text(ip)
    return 0


if __name__ == '__main__':
    sys.exit(main(first='--first' in sys.argv))
