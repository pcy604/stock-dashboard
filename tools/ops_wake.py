"""운영 보고를 제시간에 깨운다 (2026-12-23).

GitHub 예약은 7~10시간 밀린다(12-22 실측: 20:37 예정분이 다음 날 03:12 에 실행) → 12-23 저녁 일보가 제때 나오지 않았다.
15분마다 정시에 도는 site-heal(Cloudflare 가 깨움) 안에서, 아래 시간대에 그날 보고가 아직 없을 때만 ops-report 를 실행시킨다.
시간대를 30분으로 좁힌 이유: ops-report 가 계속 실패해도 15분마다 밤새 다시 돌지 않게(최대 2~3회). 그 밖의 재시도는 ops-report 자체 예약이 한다.
"""
import datetime as dt
import json
import os
import pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / 'results/ops_report.json'
REPO = os.environ.get('GITHUB_REPOSITORY', 'pcy604/stock-dashboard')


def due(now, st):
    """지금 깨워야 할 보고 — 'daily' · 'weekly' · None. 월~토 19:00~19:30 · 일 09:00~09:30 KST."""
    sunday = now.weekday() == 6
    if now.hour != (9 if sunday else 19) or now.minute >= 30:
        return None
    if sunday:
        mon = (now.date() - dt.timedelta(days=6)).isoformat()
        return 'weekly' if str((st.get('weekly') or {}).get('week', '')) < mon else None
    return 'daily' if str((st.get('daily') or {}).get('date', '')) < now.date().isoformat() else None


def main():
    import requests
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    kind = due(now, json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {})
    if not kind:
        print('깨울 운영 보고 없음')
        return
    r = requests.post(f'https://api.github.com/repos/{REPO}/actions/workflows/ops-report.yml/dispatches',
                      headers={'Authorization': f"Bearer {os.environ['GITHUB_TOKEN']}", 'Accept': 'application/vnd.github+json'},
                      json={'ref': 'main'}, timeout=20)
    print(kind, '실행 요청', r.status_code)
    if r.status_code >= 300:
        print(f'::warning::운영 보고를 깨우지 못함 — HTTP {r.status_code}')


if __name__ == '__main__':
    main()
