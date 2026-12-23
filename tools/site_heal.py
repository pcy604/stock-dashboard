"""사이트 자동 복구 (2026-12-22) — 실사이트가 502·503 으로 멈추면 사람 없이 다시 켠다.

왜: 12-22 저녁 배포 뒤 사이트가 'Oh no' 로 멈췄는데 아무도 몰랐다(텔레그램 전송 실패 + 점검이 5~8시간 간격).
어떻게: 상태 주소를 1분 간격으로 CHECKS 번 본다 → **전부** 5xx 일 때만 requirements.txt 의 같은 뜻인 하한 표기를 바꿔 커밋
  (requests>=2.31 ↔ >=2.31.0). 의존성 파일이 바뀌면 Streamlit 이 환경을 다시 설치하고 앱을 새로 켠다 — 12-22 에 이 방법으로 살아났다.
안전장치: 30분에 1번 · 하루 3번까지. 그래도 죽어 있으면 고치지 않고 사람을 부른다(코드 오류를 재시작으로 덮지 않게).
  접속 자체가 안 되면(러너 쪽 네트워크) 고치지 않는다.
알림: 복구함 / 못 고침 / 돌아옴. 같은 상태로 되풀이하지 않되, **전송에 실패한 알림은 다음 실행이 다시 보낸다**.
상태는 app-health 브랜치 results/site_heal.json. 저장소 파일은 전부 GitHub API 로 다룬다(checkout 경합 없음).
"""
import base64
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HEALTH = 'https://stockstudian.streamlit.app/~/+/_stcore/health'
REPO = os.environ.get('GITHUB_REPOSITORY', 'pcy604/stock-dashboard')
API = f'https://api.github.com/repos/{REPO}'
MARK = 'auto(site-heal)'
SPEC = ('requests>=2.31', 'requests>=2.31.0')
STATE = 'results/site_heal.json'
CHECKS, GAP = 4, 60
COOLDOWN_MIN, MAX_DAY = 30, 3
WAIT_MIN = 8


def probe() -> int:
    """상태 코드. 접속 자체가 안 되면 0. 로그인 중계 쿠키가 필요해 매번 새 세션으로 리다이렉트를 따라간다."""
    try:
        return requests.Session().get(HEALTH, timeout=20).status_code
    except requests.RequestException:
        return 0


def verdict(codes: list) -> str:
    """'ok' 한 번이라도 200 · 'down' 전부 5xx · 'unknown' 나머지."""
    if 200 in codes:
        return 'ok'
    return 'down' if codes and all(500 <= c < 600 for c in codes) else 'unknown'


def look(sleep=time.sleep) -> str:
    codes = []
    for i in range(CHECKS):
        if i:
            sleep(GAP)
        codes.append(probe())
        if codes[-1] == 200:
            break
    print('상태 코드', codes)
    return verdict(codes)


def allowed(times: list, now: datetime) -> tuple:
    """최근 24시간의 복구 시각들 → (지금 복구해도 되나, 이유)."""
    day = [t for t in times if now - t < timedelta(days=1)]
    if len(day) >= MAX_DAY:
        return False, f'하루 {MAX_DAY}번 재시작했는데 또 멈췄습니다'
    if day and now - max(day) < timedelta(minutes=COOLDOWN_MIN):
        return False, f'{COOLDOWN_MIN}분 안에 재시작했는데 다시 멈췄습니다'
    return True, ''


def toggle(txt: str) -> str:
    """requirements.txt 의 표시 줄만 같은 뜻의 다른 표기로. 줄이 없으면 예외(엉뚱한 곳을 고치지 않는다)."""
    lines = txt.splitlines(keepends=True)
    hit = [i for i, x in enumerate(lines) if x.strip() in SPEC]
    if len(hit) != 1:
        raise RuntimeError(f'requirements.txt 에 {SPEC[0]} 줄이 {len(hit)}개')
    s = lines[hit[0]].strip()
    lines[hit[0]] = lines[hit[0]].replace(s, SPEC[1 - SPEC.index(s)])
    return ''.join(lines)


# ── GitHub ─────────────────────────────────────────────────────────────
def _gh(method, path, **kw):
    r = requests.request(method, f'{API}/{path}', timeout=20, headers={
        'Authorization': f"Bearer {os.environ['GITHUB_TOKEN']}", 'Accept': 'application/vnd.github+json'}, **kw)
    if r.status_code == 404 and method == 'GET':
        return None
    r.raise_for_status()
    return r.json()


def read(path, ref):
    j = _gh('GET', f'contents/{path}', params={'ref': ref})
    return (base64.b64decode(j['content']).decode('utf-8'), j['sha']) if j else (None, None)


def write(path, branch, text, sha, msg):
    body = dict(message=msg, branch=branch, content=base64.b64encode(text.encode('utf-8')).decode())
    if sha:
        body['sha'] = sha
    _gh('PUT', f'contents/{path}', json=body)


def repairs(now) -> list:
    js = _gh('GET', 'commits', params={'path': 'requirements.txt', 'sha': 'main', 'per_page': 50,
                                       'since': (now - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ')}) or []
    return [datetime.fromisoformat(c['commit']['committer']['date'].replace('Z', '+00:00'))
            for c in js if c['commit']['message'].startswith(MARK)]


def restart(now):
    txt, sha = read('requirements.txt', 'main')
    write('requirements.txt', 'main', toggle(txt), sha,
          f"{MARK}: 실사이트 502·503 — 환경 재설치로 다시 켬 {now:%Y-%m-%d %H:%M} UTC")


def notify(text, sleep=time.sleep) -> bool:
    from telegram_notifier import send_message
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        return False
    for i in range(4):
        if send_message(tok, chat, text):
            return True
        sleep(5 * (i + 1))
    return False


# ── 실행 ───────────────────────────────────────────────────────────────
def step(state: dict, now, sleep=time.sleep) -> dict:
    """한 번 점검 → 필요하면 복구 → 새 상태. 상태 = {status, pending(못 보낸 알림), at}."""
    v = look(sleep)
    was = state.get('status', 'ok')
    pending = state.get('pending') or ''
    status = was if v == 'unknown' else v
    msg = ''
    if v == 'down':
        ok, why = allowed(repairs(now), now)
        if ok:
            restart(now)
            for _ in range(WAIT_MIN * 3):
                sleep(20)
                if probe() == 200:
                    status = 'ok'
                    msg = '🟢 사이트가 멈춰서 자동으로 다시 켰습니다. 지금은 정상입니다.'
                    break
            else:
                why = f'다시 켰지만 {WAIT_MIN}분 안에 살아나지 않았습니다'
        if status == 'down' and was != 'down':
            msg = (f'🔴 사이트가 멈췄고 자동으로 고치지 못했습니다 — {why}.\n'
                   'share.streamlit.io → 앱 ⋮ → Reboot, 안 되면 같은 메뉴의 로그를 확인해 주세요.')
    elif v == 'ok' and was == 'down':
        msg = '🟢 멈췄던 사이트가 다시 정상입니다.'
    msg = msg or pending
    left = msg if msg and not notify(msg, sleep) else ''
    print('판정', v, '→', status, '· 알림', '미전송(다음에 재시도)' if left else (msg and '보냄') or '없음')
    return dict(status=status, pending=left, at=f'{now:%Y-%m-%dT%H:%M:%SZ}')


def main() -> int:
    now = datetime.now(timezone.utc)
    raw, sha = read(STATE, 'app-health')
    old = json.loads(raw) if raw else {}
    new = step(old, now)
    if any(new[k] != (old.get(k) or d) for k, d in (('status', 'ok'), ('pending', ''))):   # 바뀐 때만 커밋
        write(STATE, 'app-health', json.dumps(new, ensure_ascii=False, indent=1), sha, f"site-heal {new['status']} {new['at']}")
    return 0 if new['status'] == 'ok' else 1


if __name__ == '__main__':
    sys.exit(main())
