# -*- coding: utf-8 -*-
"""서버 준비 점검 (2026-12-15 · 12-16 보강) — 설치 직후와 30분마다 cron 이 부른다.

알리는 곳 두 군데:
  ① Supabase state_files 'stock-dashboard/server/status.txt' — 항상 쓴다. 텔레그램이 막혀도 Claude 가 직접 읽는다.
     (12-16: 텔레그램이 안 와서 서버가 살았는지 죽었는지 아무도 몰랐다 — 그 사각을 없앤다)
  ② 텔레그램 — 처음 한 번 + 토스가 처음 연결됐을 때 한 번. 보낸 결과(성공/HTTP 코드)도 ①에 남긴다.
"""
import os
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]
OK = Path.home() / '.toss_ok'
KST = timezone(timedelta(hours=9))


def tg(text) -> str:
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    print(text)
    if not (tok and chat):
        return '키 없음'
    try:
        r = requests.post(f'https://api.telegram.org/bot{tok}/sendMessage', data={'chat_id': chat, 'text': text}, timeout=10)
        return 'ok' if r.ok else f'HTTP {r.status_code} {r.text[:120]}'
    except Exception as e:
        return type(e).__name__


def report(lines) -> str:
    """Supabase 에 상태 한 장. 실패해도 넘어간다(점검이 점검 때문에 죽지 않게)."""
    try:
        import state_store as S
        S._upsert(S._sb(), [{'name': S.PREFIX + 'server/status.txt',
                             'data': {'text': '\n'.join(lines)}, 'updated_at': S._now()}])
        return 'ok'
    except Exception as e:
        return f'{type(e).__name__}: {str(e)[:120]}'


def main(first=False):
    now = datetime.now(KST).strftime('%Y-%m-%d %H:%M KST')
    try:
        ip = requests.get('https://api.ipify.org', timeout=10).text.strip()
    except Exception as e:
        ip = f'확인 실패({type(e).__name__})'
    import state_store as S
    try:
        S._remote(S._sb(), ['live/bot_last.txt'])           # 키가 '있다' 가 아니라 실제로 읽힌다
        sb = '✅ 연결'
    except Exception as e:
        sb = f'❌ {str(e)[:120]}'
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
            toss = ('⏳ 403 — 토스 허용 IP 에 공인 IP 를 넣어 주세요' if '403' in msg else f'❌ {msg[:120]}')
    done = toss.startswith('✅') and sb.startswith('✅')
    sent = '-'
    if first or (done and not OK.exists()):
        sent = tg(f"🖥️ [서버] {'준비 끝 — 평일 08:40·09:10 자동 실행' if done else '설치 완료 — 토스 연결 대기'}\n"
                  f"공인 IP: {ip}\nSupabase: {sb}\n토스: {toss}"
                  + ('' if done else '\n(토스가 연결되면 30분 안에 다시 알립니다)'))
    if done and not OK.exists():
        OK.write_text(ip)
    lines = [f'점검 {now} · 호스트 {socket.gethostname()}', f'공인 IP: {ip}', f'Supabase: {sb}', f'토스: {toss}',
             f'텔레그램 발송: {sent}',
             f"cron run_bot 줄: {os.popen('crontab -l 2>/dev/null | grep -c run_bot').read().strip()}",
             f"시간대: {os.popen('cat /etc/timezone 2>/dev/null').read().strip()}"]
    lines.append('보고: ' + report(lines))
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main(first='--first' in sys.argv))
