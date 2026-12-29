# -*- coding: utf-8 -*-
"""운영 일보(월~토 1장) · 주간 경영 보고(일요일) — 2026-12-22, 현황 O4.

왜
  상태를 보여 주는 곳이 여러 군데였다(정답 점검 · 플랫폼 감시 · site-check · 봇 기록 · 워크플로 실패 메시지).
  대표는 그걸 하나씩 볼 시간이 없고(주 5시간), 텔레그램은 경보가 섞여 중요한 것이 묻혔다.
  12-22 확정: 즉시 알림은 **자금 · 규제 · 공개 숫자 오류**만, 나머지는 여기로 모은다.

다른 화면과의 구분 (겹치지 않게)
  · 경영실 보드(ui_office)   = 계획: 목표 · 로드맵 · 결정. 여기서는 그중 '대표 확인'만 가져온다.
  · 상시 점검(Claude 세션)   = 수리: 고칠 수 있는 고장을 고친다. 이 파일은 고치지 않는다.
  · 이 보고                 = 상태: 본부별 판정 한 줄 + 미해결 지적(며칠째인지) + 대표 확인 사항.
  새로 재는 숫자는 없다. 이미 있는 점검 결과를 읽어 모은다. AI 를 쓰지 않는다(같은 입력 → 같은 보고).

원칙
  · **못 읽은 것은 '확인 불가'** 다. 정상으로 세지 않고, 그 출처의 지난 지적도 '해소'로 처리하지 않는다.
  · 저장소가 공개라 **금액·수량·봇 로그 원문을 싣지 않는다**(비율·종목명·건수만). 쓰기 직전에 검사한다.
  · 예약 실행은 3~10시간 늦게 돈다(실측) → 하루 여러 번 깨워, 그날 보고가 없을 때만 만든다.

산출물  results/ops_report.json(최신본 · 지적 대장 · 이력) · docs/ops/daily.md · docs/ops/weekly.md · docs/ops/days/<날짜>.json(날짜별 기록)
        지난 판은 git 이력에 남는다.
실행    python tools/ops_report.py [--daily|--weekly] [--force] [--send]
"""
import datetime as dt
import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'tools')]

KST = dt.timezone(dt.timedelta(hours=9))
OUT = ROOT / 'results/ops_report.json'
MD = {'daily': ROOT / 'docs/ops/daily.md', 'weekly': ROOT / 'docs/ops/weekly.md'}
REPO = os.environ.get('GITHUB_REPOSITORY') or 'pcy604/stock-dashboard'
WEB = f'https://github.com/{REPO}'
CUT = dt.time(18, 30)                   # 이 시각부터 그날의 일보를 낸다(한국 시황 15:50 · 수급 17:47 뒤)
KEEP_DAYS = 400                         # 일별 요약(작다) 보관
PUBLISH_MIN = 5                         # 주간 발행 하한 — 운용체계서 6장 '목표별 판정' G2

DEPTS = ['운용본부', '미디어본부', '제품본부', '데이터센터', '리스크실']
RANK = {'중대': 2, '주의': 1}
DOT = {'중대': '🔴', '주의': '🟡', '정상': '🟢', '확인 불가': '⚪'}
WD = '월화수목금토일'

# 워크플로 → 소속(운용체계서 부록 A). 여기 없는 것은 데이터센터로 본다.
WF_DEPT = {**{w: '운용본부' for w in ('live-plan', 'rs-refresh', 'verdict', 'research-exhaustive', 'research-ratchet', 'research-rs',
                                  'research-oneil', 'research-events', 'diag-accel')},
           'market-report': '미디어본부',
           **{w: '제품본부' for w in ('smoke', 'site-heal', 'ui-snap', 'manual-pdf', 'verify-analysis')},
           **{w: '리스크실' for w in ('platform-watch', 'ext-audit', 'bot-watchdog', 'diag-sources', 'diag-backlog')}}
# 결과 파일을 직접 읽는 것(같은 고장을 두 번 적지 않는다) · 자기 자신 · 알림 시험
WF_SKIP = {'site-check', 'keepalive', 'live-heartbeat', 'ops-report', 'tg-test'}
WF_FRESH_D = 10                         # 이보다 오래된 실패는 지금 상태가 아니다(수동 전용 워크플로)
INCIDENT = {'bot:norun', 'bot:mode', 'bot:stop', 'plan:basis', 'plan:override'}   # 무사고 주를 끊는 것


# ── 공통 ────────────────────────────────────────────────────────────────
def now_kst():
    return dt.datetime.now(KST)


def _d(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _j(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8'))


def day_label(d):
    return f'{d:%m-%d}({WD[d.weekday()]})'


def last_weekday(d):
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def last_session(day, bars=None):
    """day 이하 마지막 한국 거래일 — KODEX 200 일봉이 있는 날. 시세를 못 읽으면 주말만 뺀 날(휴장일을 모른다고 본다).

    시세가 하루 늦은 것과 휴장을 헷갈리지 않게, 국내 시황도 그날 것이 없을 때만 휴장으로 본다.
    """
    d = last_weekday(day)
    try:
        if bars is None:
            import kr_price
            bars = [_d(x) for x in kr_price.daily('069500', (d - dt.timedelta(days=20)).isoformat()).index]
        last = max(x for x in bars if x <= d)
        kr = _d((_j('results/market_report.json').get('latest_kr') or {}).get('date'))
        return last if last < d and kr and kr < d else d
    except Exception:
        return d


def issue(src, key, dept, level, title, detail='', link=''):
    return dict(src=src, key=key, dept=dept, level=level, title=title, detail=detail, link=link)


def daily_target(now):
    """이 시각에 내야 할 일보의 날짜. 18:30 이후 = 오늘, 정오 전 = 어제, 그 사이 = 없음. 일요일 판은 없다(주간 보고가 대신)."""
    d = now.date() if now.time() >= CUT else (now.date() - dt.timedelta(days=1) if now.hour < 12 else None)
    return None if d is None or d.weekday() == 6 else d


def weekly_target(now):
    """이 시각에 내야 할 주간 보고의 월요일 날짜. 일요일 09시 ~ 월요일 자정 전에만."""
    if now.weekday() == 6 and now.hour >= 9:
        return now.date() - dt.timedelta(days=6)
    if now.weekday() == 0:
        return now.date() - dt.timedelta(days=7)
    return None


# ── 판정(입력 → 요지 한 줄 · 지적 목록). 네트워크를 쓰지 않는다 ─────────────
def judge_bot(day, bot_text, ledger, server_text, switch, now, holiday=False):
    """운용 — 주문 봇 실행 · 체결 확인 · 서버."""
    iss, bits = [], []
    want = last_weekday(day)
    dates = [_d(x) for x in re.findall(r'주문 봇 (\d{4}-\d{2}-\d{2})', bot_text or '')]
    ran = max([x for x in dates if x], default=None)
    if ran is None or ran < want:
        iss.append(issue('bot', 'bot:norun', '운용본부', '중대', '주문 봇 실행 기록 없음',
                         f'기대 {want} · 마지막 {ran or "없음"} · 휴장일이면 정상'))
    else:
        if '🔴 실전' not in bot_text:
            iss.append(issue('bot', 'bot:mode', '운용본부', '중대', '주문 봇이 모의로 실행됨', f'{ran} 실행 기준'))
        stops = [x for x in bot_text.splitlines() if '⛔' in x]
        shut = [x for x in stops if holiday and 'order-hours-closed' in x]      # 휴장일 주문 거절 = 사고가 아니다
        n_stop = len(stops) - len(shut)
        if n_stop:
            iss.append(issue('bot', 'bot:stop', '운용본부', '중대', f'주문 봇 중단 기록 {n_stop}건',
                             '사유는 서버 기록(비공개)에서 확인'))
        if shut:
            names = [m[1] for x in shut if (m := re.search(r'매[수도] ([^(]+)\(', x))]
            iss.append(issue('bot', 'bot:holiday', '운용본부', '주의', f'휴장일 주문 거절 {len(shut)}건',
                             f"{', '.join(names)} · 다음 거래일 실행에서 다시 판정"))
        took = '\n'.join(x for x in bot_text.splitlines() if '⛔' not in x)      # 거절된 주문은 접수로 세지 않는다
        buys = re.findall(r'^\s*🔴 매수 ([^(\n]+)\(', took, re.M)
        sells = re.findall(r'^\s*🔵 매도 ([^(\n]+)\(', took, re.M)
        bits.append(f'주문 봇 {ran:%m-%d} 정상 실행' if not n_stop else f'주문 봇 {ran:%m-%d} 실행')
        if buys or sells:
            bits.append(' · '.join(x for x in (f'매수 접수 {len(buys)}종' if buys else '',
                                               f'매도 접수 {len(sells)}종' if sells else '') if x))
    if not isinstance(ledger, dict) or not ledger:
        raise RuntimeError('실전 원장을 읽지 못함')
    pend = ledger.get('pending') or {}
    names = sorted({str((p.get('o') or {}).get('name') or k) for k, p in pend.items()
                    if (_d(p.get('at')) or day) <= day})
    if names:
        iss.append(issue('bot', 'bot:unsettled', '운용본부', '주의', f'체결 확인 미완료 {len(names)}건', ', '.join(names)))
    until = _d((switch or {}).get('gate_override_until'))
    if until and until >= day:
        iss.append(issue('bot', 'plan:override', '운용본부', '주의', '지수 게이트 예외 적용 중', f'{until}까지'))
    m = re.search(r'점검 (\d{4}-\d{2}-\d{2} \d{2}:\d{2})', server_text or '')
    if m:
        age = (now.replace(tzinfo=None) - dt.datetime.strptime(m[1], '%Y-%m-%d %H:%M')).total_seconds() / 3600
        if age > 3:
            iss.append(issue('bot', 'server:quiet', '운용본부', '중대', '주문 서버 응답 없음', f'마지막 점검 {m[1]}'))
        if '토스: ✅' not in server_text:
            iss.append(issue('bot', 'server:toss', '운용본부', '중대', '주문 서버와 토스증권 연결 이상', f'점검 {m[1]}'))
    else:
        iss.append(issue('bot', 'server:quiet', '운용본부', '중대', '주문 서버 점검 기록 없음'))
    return bits, iss


def judge_plan(day, plan, perf):
    """운용 — 계획표 기준일 · 보유 성과(비율만)."""
    iss, bits = [], []
    made = _d(plan.get('made'))
    if not made:
        raise RuntimeError('계획표에 작성일이 없음')
    ahead = sorted({str(x.get('date')) for x in (plan.get('index') or {}).values()
                    if _d(x.get('date')) and _d(x['date']) > made})
    if ahead:
        iss.append(issue('plan', 'plan:basis', '운용본부', '주의', '매매계획이 확정되지 않은 주봉으로 작성됨',
                         f'작성 {made} · 지수 기준 주 {ahead[-1]}'))
    if (day - made).days > 8:
        iss.append(issue('plan', 'plan:old', '운용본부', '중대', '매매계획 갱신 정지', f'마지막 작성 {made}'))
    kr = (perf.get('sleeves') or {}).get('KR') or {}
    pos = kr.get('positions') or []
    if pos:
        bits.append(f"보유 {len(pos)}종")
        y = kr.get('ytd') or {}
        if y.get('pct') is not None:
            bits.append(f"{'올해' if y.get('basis') == 'ytd' else '기록 이후'} {y['pct']:+.2f}%({y['asof'][5:]} 종가)")
        near = [p['name'] for p in pos if (p.get('from_peak_pct') or 0) <= -15]
        if near:
            bits.append(f"손절선 5%p 이내 {', '.join(near)}")
    return bits, iss


def judge_media(day, report, posts, want=None):
    """미디어 — 시황 발행 · SNS 게시."""
    iss, bits = [], []
    kr = _d((report.get('latest_kr') or {}).get('date'))
    us = _d((report.get('latest_daily') or {}).get('date'))
    want = want or last_weekday(day)
    if not kr or kr < want:
        iss.append(issue('report', 'report:kr', '미디어본부', '주의', '한국 시황 미발행', f'기대 {want} · 마지막 {kr or "없음"} · 휴장일이면 정상'))
    if not us or (day - us).days > 4:
        iss.append(issue('report', 'report:us', '미디어본부', '주의', '미국 시황 갱신 지연', f'마지막 {us or "없음"}'))
    bits.append(f"시황 한국 {kr:%m-%d} · 미국 {us:%m-%d}" if kr and us else '시황 일부 없음')
    if posts is not None:
        s = post_stats(posts, day - dt.timedelta(days=6), day)
        bits.append(f"SNS 7일 발행 {s['pub']}건 · 승인 대기 초안 {s['draft']}건")
        if s['pub'] < PUBLISH_MIN:
            iss.append(issue('posts', 'sns:few', '미디어본부', '주의', f"SNS 발행 최근 7일 {s['pub']}건(기준 {PUBLISH_MIN}건)",
                             f"승인 대기 초안 {s['draft']}건"))
        if s['failed']:
            iss.append(issue('posts', 'sns:failed', '미디어본부', '주의', f"SNS 게시 실패 {s['failed']}건"))
    return bits, iss


def _kst_day(ts):
    try:
        return dt.datetime.fromisoformat(str(ts).replace('Z', '+00:00')).astimezone(KST).date()
    except ValueError:
        return None


def post_stats(posts, d0, d1):
    """기간 안 게시·초안·실패. 초안은 '그 기간에 만들어져 아직 발행 안 된 것'."""
    inn = lambda ts: (x := _kst_day(ts)) is not None and d0 <= x <= d1      # noqa: E731
    pub = [p for p in posts if p.get('status') == 'published' and inn(p.get('published_at'))]
    by = {}
    for p in pub:
        by[p['platform']] = by.get(p['platform'], 0) + 1
    return dict(pub=len(pub), by=by,
                draft=sum(p.get('status') in ('draft', 'approved') and inn(p.get('created_at')) for p in posts),
                failed=sum(p.get('status') == 'failed' and inn(p.get('created_at')) for p in posts))


def judge_site(now, site, health):
    """제품 — 화면 숫자 대조 · 화면 가동."""
    iss, bits = [], []
    link = f'{WEB}/blob/app-health/results/site_check.json'
    at = dt.datetime.fromisoformat(site['at'].replace('Z', '+00:00')).astimezone(KST)
    bad = [r for r in site.get('results') or [] if not r.get('ok')]
    n = len(site.get('results') or [])
    bits.append(f'화면 숫자 대조 {n - len(bad)}/{n}({at:%m-%d %H:%M})')
    if bad:
        # 운용체계서 6장: 부적합 1건 = 주의, 시장 신호 오류 = 즉시 보고. 점검기 고장(카나리)도 1건이면 중대다.
        grave = len(bad) >= 2 or any('판정' in r['item'] or '위/아래' in r['item'] or '카나리' in r['item'] for r in bad)
        iss.append(issue('site', 'site:mismatch', '제품본부', '중대' if grave else '주의', f'화면 숫자 불일치 {len(bad)}건',
                         ' / '.join(f"{r['item']}: {r['why']}" for r in bad[:3]), link))
    if (now - at).total_seconds() > 14 * 3600:
        iss.append(issue('site', 'site:quiet', '제품본부', '주의', '화면 숫자 대조 지연', f'마지막 {at:%m-%d %H:%M}', link))
    broken = [c['page'] for c in (health or {}).get('checks') or [] if not c.get('ok')]
    if broken:
        iss.append(issue('site', 'site:down', '제품본부', '중대', f'사이트 화면 점검 실패 {len(broken)}건', ' / '.join(broken[:4]),
                         f'{WEB}/blob/app-health/results/app_health.json'))
    return bits, iss


def judge_voc(rows):
    op = [r for r in rows if r.get('status') in ('접수', '검토', '진행')]
    if not op:
        return ['고객 의견 미처리 0건'], []
    return [f'고객 의견 미처리 {len(op)}건'], [issue('voc', 'voc:open', '제품본부', '주의', f'고객 의견 미처리 {len(op)}건')]


def judge_data(day, known, platform, heal):
    """데이터센터 — 정답 점검 · 신선도 · 자동 복구."""
    iss, bits = [], []
    fails = [c for c in known.get('checks') or [] if c.get('ok') is False]
    gen = _d(known.get('generated'))
    bits.append(f"기준값 점검 {known.get('passed')}/{known.get('total')}({known.get('generated', '')[5:10]})")
    by = {}
    for c in fails:                                # 한 원인이 여러 문항을 떨어뜨린다 → 영역별 한 줄
        q = re.split(r'\s+—\s+', re.sub(r'\s*\(.*$', '', c['question']).strip())[0]
        by.setdefault(c['area'], []).append(q)
    for area, qs in by.items():
        iss.append(issue('data', f'known:{area}', '데이터센터', '주의', f'기준값 점검 실패: {area} {len(qs)}건', ' / '.join(qs)[:220],
                         f'{WEB}/blob/main/results/known_answers.json'))
    if not gen or (day - gen).days > 3:
        iss.append(issue('data', 'known:old', '데이터센터', '주의', '기준값 점검 정지', f'마지막 {gen or "없음"}'))
    fr = platform.get('freshness') or {}
    bits.append(f"신선도 {fr.get('total', 0) - len(fr.get('bad') or [])}/{fr.get('total', 0)}")
    for b in fr.get('bad') or []:
        t = b if isinstance(b, str) else (b.get('label') or b.get('path') or str(b))
        iss.append(issue('data', f'fresh:{t[:50]}', '데이터센터', '주의', f'자료 갱신 정지: {t}'))
    for name, p in (platform.get('platforms') or {}).items():
        if p.get('state') not in ('ok', 'manual', 'unchecked') and (p.get('streak') or 0) >= 2:
            iss.append(issue('data', f'platform:{name}', '리스크실', '주의', f"외부 연결 이상: {name}", f"{p.get('why', '')} · {p['streak']}회 연속"))
    for w in heal.get('escalate') or []:
        r = (heal.get('runs') or {}).get(w) or {}
        # escalate 는 스스로 지워지지 않는다 — 최근 사흘 안의 재실행만 지금 상태로 본다. live-plan 은 자동 재실행 금지(12-22).
        if w != 'live-plan' and _d(r.get('date')) and (day - _d(r['date'])).days <= 3:
            iss.append(issue('data', f'heal:{w}', '데이터센터', '주의', f'자동 복구 반복 실패: {w}', f"{r.get('tries')}회 재실행"))
    return bits, iss


def judge_verify(day, v):
    """데이터센터 — 전 종목 대조(tools/data_verify.py). 점검 11개를 다 늘어놓지 않고 '먼저 볼 것'만 최대 네 줄로 올린다."""
    link, iss = f'{WEB}/blob/main/results/data_verify.json', []
    cs = v.get('checks') or []
    gen = _d(v.get('generated'))
    if not gen or (day - gen).days > 3:
        iss.append(issue('verify', 'verify:old', '데이터센터', '주의', '전 종목 대조 정지', f'마지막 {gen or "없음"}', link))
    bad = [c for c in cs if c.get('state') == '불일치']
    nm = {(c['id'], x['sym']): x['name'] for c in bad for x in c.get('items') or []}
    who = lambda c, syms: ', '.join(nm.get((c['id'], s), s) for s in syms[:4]) + (f' 외 {len(syms) - 4}' if len(syms) > 4 else '')
    live = [f"{who(c, c['live'])}({c['cause']})" for c in bad if c.get('live')]
    if live:
        iss.append(issue('verify', 'verify:live', '데이터센터', '중대', '실전 보유·계획 종목의 데이터 불일치', ' / '.join(live)[:220], link))
    new = [f"{who(c, c['new'])}({c['cause']})" for c in bad if c.get('new')]
    if new:
        iss.append(issue('verify', 'verify:new', '데이터센터', '주의', f"데이터 불일치 새로 발생 {sum(len(c.get('new') or []) for c in bad)}건",
                         ' / '.join(new)[:220], link))
    blind = [c for c in cs if c.get('state') in ('비교 못 함', '점검 고장')]
    if blind:
        iss.append(issue('verify', 'verify:blind', '데이터센터', '주의', f'전 종목 대조 중 {len(blind)}개 항목을 보지 못함',
                         ' / '.join(f"{c['title'][:40]}: {c.get('why', '')[:60]}" for c in blind)[:220], link))
    if bad:
        iss.append(issue('verify', 'verify:open', '데이터센터', '주의', '데이터 불일치 미해결',
                         ' / '.join(f"{c['title'].split('(')[0][:34]} {c['n']}" for c in sorted(bad, key=lambda c: -c['n']))[:220], link))
    return [f"전 종목 대조 불일치 {v.get('n_bad', 0)}건"], iss


def judge_ci(now, runs):
    """워크플로별 최신 실행. runs = [{name, conclusion, at, url, why, contract}]."""
    iss, bad = [], 0
    for r in runs:
        at = dt.datetime.fromisoformat(r['at'].replace('Z', '+00:00'))
        if r['name'] in WF_SKIP or (now - at).days > WF_FRESH_D:
            continue
        dept = WF_DEPT.get(r['name'], '데이터센터')
        if r['conclusion'] in ('failure', 'timed_out', 'startup_failure'):
            bad += 1
            iss.append(issue('ci', f"ci:{r['name']}", dept, '주의', f"자동 작업 실패: {r['name']}",
                             f"{at.astimezone(KST):%m-%d %H:%M} · {r.get('why') or '원인은 실행 기록 참고'}", r.get('url', '')))
        for c in r.get('contract') or []:
            iss.append(issue('ci', f"contract:{c['title'][:60]}", dept, '주의', c['title'], c['message'][:160], r.get('url', '')))
    return [f'자동 작업 실패 {bad}개'] if bad else ['자동 작업 전부 정상'], iss


def judge_audit(files):
    """리스크실 — 최신 외부 감사지의 답안 상태. files = {파일명: 내용}."""
    packs = sorted(k for k in files if '__' not in k)
    if not packs:
        return ['외부 감사 기록 없음'], []
    pid = packs[-1][:-5]
    ans = [v for k, v in files.items() if k.startswith(pid + '__')]
    if not ans:
        return [f'외부 감사지 {pid} 답안 대기'], []
    nums = [n for a in ans for n in a.get('numbers') or []]
    bad = sorted({n['no'] for n in nums if n.get('status') == '불일치'})
    # 불일치는 여기서 '지적'으로 올리지 않는다 — 판정·수리는 external-audit 스킬이 현황 표에 적는다(같은 일을 두 곳에서 추적하지 않는다).
    return [f"외부 감사 {pid[4:6]}-{pid[6:]} 답안 {len(ans)}건 · 불일치 {len(bad)}건"], []


def audit_todo(bits):
    """외부 감사지 답안은 대표만 붙여 넣을 수 있다 — 대기 중이면 확인 사항에 올린다(12-22 별도 텔레그램 폐지)."""
    return [dict(kind='작업', id='외부 감사', title='감사지 답안 붙여넣기', due=None, link=f'{WEB}/issues/new?template=ext-audit.md')
            for b in bits['리스크실'] if b.endswith('답안 대기')]


def owner_items(day, roadmap, status_md, days=7):
    """대표 확인 사항 — 로드맵의 결정 대기·기한 임박 + 현황 문서에서 주인이 '차니'로 시작하는 열린 행."""
    out = []
    for x in roadmap.get('decisions') or []:
        if x.get('status') == '대기':
            out.append(dict(kind='결정', id=x['id'], title=x['title'], due=x.get('due')))
    for x in roadmap.get('wbs') or []:
        due = _d(x.get('due'))
        if x.get('owner') == '차니' and x.get('status') in ('대기', '진행') and due and due <= day + dt.timedelta(days=days):
            out.append(dict(kind='작업', id=f"WBS {x['id']}", title=x['task'], due=x['due']))
    for ln in (status_md or '').splitlines():
        c = [x.strip() for x in ln.strip().strip('|').split('|')]
        if len(c) == 4 and re.fullmatch(r'O\d+', c[0]) and c[2].startswith('차니') \
                and '✅' not in c[3] and not re.fullmatch(r'20\d\d-\d\d', c[3]):      # 끝난 것 · 먼 달만 적힌 것은 뺀다
            t = re.sub(r'[*`]', '', c[1])
            t = re.split(r'\s+—\s+|\.\s', t)[0].strip()
            out.append(dict(kind=c[3].split('(')[0].strip()[:12] if re.match('제안|대기|결정', c[3]) else '조치', id=c[0], title=t, due=None))
    return out


# ── 지적 대장: 며칠째인지 · 새로 생겼는지 · 풀렸는지 ─────────────────────────
def merge_issues(prev, cur, unread, day):
    """prev = {key: 지적}. 못 읽은 출처(unread)의 지난 지적은 풀린 것으로 치지 않고 그대로 이어 간다."""
    today = day.isoformat()
    book, new = {}, []
    for x in cur:
        old = prev.get(x['key'])
        if not old:
            new.append(x['key'])
        book[x['key']] = {**x, 'first': (old or {}).get('first', today), 'last': today}
    solved = []
    for k, old in prev.items():
        if k in book:
            continue
        if old.get('src') in unread:
            book[k] = {**old, 'unread': True}
        else:
            solved.append(old['title'])
    for x in book.values():
        x['days'] = (day - _d(x['first'])).days + 1
    order = sorted(book.values(), key=lambda x: (-RANK[x['level']], DEPTS.index(x['dept']), -x['days'], x['key']))
    return {x['key']: x for x in order}, new, solved


def dept_state(dept, book, blind):
    lv = max((RANK[x['level']] for x in book.values() if x['dept'] == dept), default=0)
    if lv == 2:
        return '중대'
    if dept in blind:
        return '확인 불가'
    return '주의' if lv else '정상'


# ── 읽기(네트워크·파일). 하나가 실패해도 나머지는 나간다 ────────────────────
def _sb(table, params):
    """Supabase 읽기 전용 GET. 자격은 state_store 와 같은 곳에서."""
    import requests
    import state_store as S
    if not S.ready():
        raise RuntimeError('Supabase 자격 없음')
    url, h = S._sb()
    r = requests.get(url.rsplit('/', 1)[0] + '/' + table, params=params, headers=h, timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f'{table} HTTP {r.status_code}')
    return r.json()


def _state(names):
    rows = _sb('state_files', {'select': 'name,data', 'name': 'in.(' + ','.join(f'"stock-dashboard/{n}"' for n in names) + ')'})
    return {r['name'].split('/', 1)[1]: (r['data'] or {}).get('text', '') for r in rows}


def _gh(path):
    import requests
    tok = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    h = {'Accept': 'application/vnd.github+json', **({'Authorization': f'Bearer {tok}'} if tok else {})}
    r = requests.get(f'https://api.github.com/repos/{REPO}/{path}', headers=h, timeout=20)
    r.raise_for_status()
    return r.json()


def _health_file(name, by):
    """app-health 브랜치의 결과. 두 점검이 서로의 파일을 지운 채 커밋한 이력이 있어(12-22 수정) 그 점검의 마지막 커밋에서 읽는다."""
    import base64
    for c in _gh('commits?sha=app-health&per_page=30'):
        if c['commit']['message'].startswith(by):
            return json.loads(base64.b64decode(_gh(f"contents/results/{name}?ref={c['sha']}")['content']))
    raise RuntimeError(f'{by} 기록 없음')


CONTRACT_WF = {'daily-refresh', 'weekly-accel', 'weekly-profile'}


def ci_runs():
    out = []
    for w in _gh('actions/workflows?per_page=100')['workflows']:
        if w.get('state') != 'active' or w['name'] in WF_SKIP:
            continue
        rs = _gh(f"actions/workflows/{w['id']}/runs?branch=main&status=completed&per_page=5")['workflow_runs']
        r = next((x for x in rs if x.get('conclusion') not in ('cancelled', 'skipped', 'neutral')), None)
        if not r:
            continue
        row = dict(name=w['name'], conclusion=r['conclusion'], at=r['updated_at'], url=r['html_url'], why='', contract=[])
        if r['conclusion'] != 'success' or w['name'] in CONTRACT_WF:
            row['why'], row['contract'] = run_notes(r['id'])
        out.append(row)
    return out


def run_notes(rid):
    """실패 단계 이름 · 산출물 계약 경고(성공한 실행에도 남는다). 원인을 못 읽어도 보고는 나간다."""
    steps, notes, errs = [], [], []
    try:
        for j in _gh(f'actions/runs/{rid}/jobs')['jobs']:
            steps += [s['name'] for s in j.get('steps') or [] if s.get('conclusion') == 'failure']
            for a in _gh(f"check-runs/{j['id']}/annotations"):
                msg = (a.get('message') or '').strip()
                if str(a.get('title') or '').startswith('계약 '):
                    notes.append(dict(title='산출물 ' + a['title'], message=msg))
                elif a.get('annotation_level') == 'failure' and not msg.startswith('Process completed'):
                    errs.append(msg.splitlines()[0])
    except Exception as e:
        print(f'(실행 {rid} 원인 조회 실패: {type(e).__name__})')
    why = ' · '.join(x for x in (f"실패 단계: {', '.join(dict.fromkeys(steps))[:90]}" if steps else '', errs[0][:120] if errs else '') if x)
    return why, notes


def collect(day, now):
    """본부별 (요지, 지적) + 못 읽은 출처. 한 출처의 실패가 보고 전체를 막지 않는다."""
    bits = {d: [] for d in DEPTS}
    iss, unread, blind, raw = [], {}, set(), {}
    sess = last_session(day)

    def run(src, dept, fn):
        try:
            b, i = fn()
            bits[dept] += b
            iss.extend(i)
        except Exception as e:
            unread[src] = f'{type(e).__name__}: {str(e)[:80]}'
            blind.add(dept)

    def _bot():
        f = _state(['live/bot_last.txt', 'live/ledger.json', 'live/switch.json', 'server/status.txt'])
        led = json.loads(f.get('live/ledger.json') or '{}')
        raw['ledger'] = led
        return judge_bot(day, f.get('live/bot_last.txt', ''), led, f.get('server/status.txt', ''),
                         json.loads(f.get('live/switch.json') or '{}'), now, holiday=sess < last_weekday(day))

    def _plan():
        import publish_live as P
        # 저장소의 공개본은 하루 늦을 수 있다 → 원장을 읽었으면 그것으로 다시 만든다(금액은 빠진다).
        perf = P.build_perf(raw['ledger']) if raw.get('ledger') else _j('live/public_perf.json')
        raw['perf'] = perf
        return judge_plan(day, _j('live/plan_public.json'), perf)

    def _media():
        raw['posts'] = None
        try:
            raw['posts'] = _sb('social_posts', {'select': 'platform,status,created_at,published_at', 'order': 'id.desc', 'limit': '1000'})
        except Exception as e:
            unread['posts'] = f'{type(e).__name__}: {str(e)[:80]}'
            blind.add('미디어본부')
        return judge_media(day, _j('results/market_report.json'), raw['posts'], want=sess)

    def _site():
        return judge_site(now, _health_file('site_check.json', 'site-check'), _health_file('app_health.json', 'app-health'))

    run('bot', '운용본부', _bot)
    run('plan', '운용본부', _plan)
    run('report', '미디어본부', _media)
    run('site', '제품본부', _site)
    run('voc', '제품본부', lambda: judge_voc(_sb('voc', {'select': 'status', 'limit': '1000'})))
    run('data', '데이터센터', lambda: judge_data(day, _j('results/known_answers.json'), _j('results/platform_status.json'),
                                            _j('results/auto_heal.json')))
    run('verify', '데이터센터', lambda: judge_verify(day, _j('results/data_verify.json')))

    def _metrics():
        import health_metrics as H
        h = H.history()
        return [], [issue('metrics', f"metric:{b.split(':')[0]}", '데이터센터', '주의', f'내용 지표 이상: {b[:80]}')
                    for b in H.judge(h[-1], h[:-1])]
    run('metrics', '데이터센터', _metrics)
    run('ci', '데이터센터', lambda: judge_ci(now, ci_runs()))
    run('audit', '리스크실', lambda: judge_audit({p.name: json.loads(p.read_text(encoding='utf-8'))
                                              for p in (ROOT / 'results/ext_audit').glob('*.json')}))
    return bits, iss, unread, blind, raw


def load_roadmap():
    """계획 파일 위에 경영실 화면에서 고친 상태를 덮는다. 덮을 값을 못 읽으면 파일 그대로."""
    import ui_office as U
    rm = _j('docs/roadmap.json')
    try:
        rows = _sb('gov_items', {'select': 'id,status,due,body,meta', 'meta->>src': f'eq.{U.SRC}', 'deleted': 'eq.false'})
        return U.apply_overrides(rm, {str((r.get('meta') or {}).get('ref')): r for r in rows})
    except Exception as e:
        print(f'(경영실 수정값 읽기 실패: {type(e).__name__})')
        return rm


# ── 날짜별 기록(2026-12-24 차니 "나중에 12월 24일쯤에 뭐했지 하면 알 수 있어?") ─────────
#   사람 말로 쓴 '한 일·정한 것'  = docs/diary/<날짜>.json — 그날 일한 Claude 세션이 마감 때 쓴다(session-close).
#   그날 저녁의 상태(남은 일·매매·문제) = docs/ops/days/<날짜>.json — 여기서 일보와 함께 쓴다. 덮어쓰지 않고 날마다 한 장씩 남는다.
DAYS = ROOT / 'docs/ops/days'
DIARY_FROM = dt.date(2026, 12, 24)


def day_record(rep, rm, trades):
    left = [dict(t=x.get('plain') or x['task'], owner=x['owner'], due=x.get('due'), status=x['status'])
            for x in sorted(rm.get('wbs') or [], key=lambda x: str(x.get('due'))) if x.get('status') != '완료']
    return dict(date=rep['date'], generated=rep['generated'], left=left,
                trades=None if trades is None else [dict(name=t['name'], side=t['side']) for t in trades],
                grave=[x['title'] for x in rep['issues'] if x['level'] == '중대'], minor=sum(x['level'] != '중대' for x in rep['issues']))


def diary_missing(day, changelog, have, back=5):
    """일은 했는데(변경 이력이 있는데) 쉬운 말 기록이 없는 지난 날. 그날 밤까지는 기다린다."""
    out = []
    for i in range(1, back + 1):
        d = day - dt.timedelta(days=i)
        if d >= DIARY_FROM and f'- {d}' in changelog and d.isoformat() not in have:
            out.append(d)
    return out


def _day_trades(day):
    try:
        txt = _state(['live/trades.jsonl'])['live/trades.jsonl']
        return week_trades([json.loads(x) for x in txt.splitlines() if x.strip()], day, day)
    except Exception as e:
        print(f'(그날 매매 읽기 실패: {type(e).__name__})')
        return None


# ── 일보 ────────────────────────────────────────────────────────────────
def build_daily(day, now, prev):
    bits, iss, unread, blind, raw = collect(day, now)
    iss += [issue('diary', f'diary:{d}', '리스크실', '주의', f'{d.month}월 {d.day}일 날짜별 기록 없음',
                  '변경 이력은 있으나 쉬운 말 기록이 없음 — docs/diary 에 작성')
            for d in diary_missing(day, (ROOT / 'docs/changelog.md').read_text(encoding='utf-8'),
                                   {p.stem for p in (ROOT / 'docs/diary').glob('*.json')})]
    book, new, solved = merge_issues(prev.get('issues') or {}, iss, set(unread), day)
    # 다른 본부에 걸린 지적(예: 미디어본부 소속 자동 작업)도 그 본부 판정에 들어간다
    depts = [dict(name=d, state=dept_state(d, book, blind), text=' · '.join(bits[d]) or '-') for d in DEPTS]
    status = (ROOT / 'docs/현황.md').read_text(encoding='utf-8')
    rep = dict(date=day.isoformat(), generated=f'{now:%Y-%m-%d %H:%M}', depts=depts,
               issues=list(book.values()), new=new, solved=solved, unread=unread,
               owner=owner_items(day, load_roadmap(), status) + audit_todo(bits))
    rep['headline'] = headline(rep)
    return rep, book, raw


def headline(rep):
    n = len(rep['issues'])
    g = sum(x['level'] == '중대' for x in rep['issues'])
    if not n and not rep['unread']:
        return '전 본부 정상 · 미해결 지적 없음'
    s = f'미해결 지적 {n}건' + (f'(중대 {g}건)' if g else '(중대 없음)')
    s += f" · 신규 {len(rep['new'])} · 해소 {len(rep['solved'])}"
    return s + (f" · 확인 불가 {len(rep['unread'])}개 출처" if rep['unread'] else '')


def _own(x):
    return f"[{x['kind']}] {x['title']}" + (f" ({x['id']}{', 기한 ' + x['due'][5:] if x.get('due') else ''})")


def _own_md(x):
    return _own(x) + (f" — [바로가기]({x['link']})" if x.get('link') else '')


def _cell(s):
    return str(s).replace('|', '/').replace('\n', ' ')


def issue_table(rows):
    if not rows:
        return '미해결 지적 없음\n'
    out = ['| No. | 수준 | 소속 | 지적 사항 | 내용 | 경과(일) |', '|---|---|---|---|---|---|']
    for i, x in enumerate(rows, 1):
        t = f"[{_cell(x['title'])}]({x['link']})" if x.get('link') else _cell(x['title'])
        out.append(f"| {i} | {DOT[x['level']]} {x['level']} | {x['dept']} | {t} | {_cell(x.get('detail') or '-')}"
                   f"{' (이번 회차 확인 불가)' if x.get('unread') else ''} | {x['days']} |")
    return '\n'.join(out) + '\n'


def md_daily(r):
    d = _d(r['date'])
    L = [f"# 운영 일보 {d} ({WD[d.weekday()]})", '', f"작성 {r['generated']} KST · 자동 생성(`tools/ops_report.py`)", '',
         f"**{r['headline']}**", '', '## 본부별 상태', '', '| No. | 본부 | 판정 | 요지 |', '|---|---|---|---|']
    L += [f"| {i} | {x['name']} | {DOT[x['state']]} {x['state']} | {_cell(x['text'])} |" for i, x in enumerate(r['depts'], 1)]
    L += ['', '## 미해결 지적', '', issue_table(r['issues'])]
    if r['solved']:
        L += ['**해소**', '', *[f'- {x}' for x in r['solved']], '']
    L += ['## 대표 확인 사항', '', *([f'- {_own_md(x)}' for x in r['owner']] or ['- 없음']), '']
    if r['unread']:
        L += ['## 확인 불가', '', '아래 출처를 읽지 못해 해당 본부의 상태를 판정하지 않음.', '',
              *[f'- {k}: {v}' for k, v in r['unread'].items()], '']
    return '\n'.join(L)


def tg_daily(r):
    e = html.escape
    L = [f"📋 <b>운영 일보 {day_label(_d(r['date']))}</b>", e(r['headline']), '']
    L += [f"{DOT[x['state']]} <b>{x['name']}</b> {e(x['text'])}" for x in r['depts']]
    top = [x for x in r['issues'] if x['level'] == '중대' or x['key'] in r['new']][:5]
    if top:
        L += ['', '<b>중대·신규 지적</b>'] + [f"{DOT[x['level']]} {e(x['title'])}" for x in top]
    if r['owner']:
        L += ['', '<b>대표 확인</b>'] + [f'· {e(_own(x))}' for x in r['owner'][:4]]
        if len(r['owner']) > 4:
            L.append(f"· 외 {len(r['owner']) - 4}건")
    return '\n'.join(L + ['', f'<a href="{WEB}/blob/main/docs/ops/daily.md">전문</a>'])


# ── 주간 경영 보고 ────────────────────────────────────────────────────────
def lab_perf(ledger, bench=None):
    """랩 수익률·낙폭과 KODEX 200 — 봇이 원장에 남긴 평가액 기록으로 잰다(일보의 '기록 이후'와 같은 값). **비율만** 돌려준다.

    2026-12-27: 체결 기록(trades.jsonl)을 처음부터 굴리던 방식은 폐기 — 기록 시작 전 매수와 이관 입고가 없어 틀린 값이 나왔다.
    """
    import pandas as pd
    from live import perf as P
    kr = ledger.get('KR') or {}
    hist = kr.get('nav_hist') or []
    if len(hist) < 2:
        raise RuntimeError('평가액 기록 2일 미만')
    if bench is None:
        import kr_price
        bench = kr_price.daily(P.BENCH, min(str(h[0])[:10] for h in hist))['Close']
        bench.index = pd.DatetimeIndex([pd.Timestamp(x).date() for x in bench.index])
    s = P.nav_summary(hist, kr.get('deposits'), bench)
    if not s:
        raise RuntimeError('KODEX 200 시세 없음')
    pct = lambda k: round(s[k] * 100, 2)                       # noqa: E731
    return dict(start=s['start'], end=s['end'], points=s['points'], twr=pct('twr'), bench=pct('bench_twr'), excess=pct('excess'), mdd=pct('mdd'))


def week_trades(trades, d0, d1):
    return [dict(day=t['day'], name=t.get('name') or t['sym'], sym=t['sym'], side='매수' if t['side'] == 'BUY' else '매도',
                 why=re.split(r'[:：]', str(t.get('why') or '-'))[0][:40])       # 콜론 뒤는 가격 — 싣지 않는다
            for t in trades if (x := _d(t.get('day'))) and d0 <= x <= d1]


def week_ops(hist, d0, d1, streak_prev):
    """일보 이력 → 주간 운영 요약. 무사고 연속 주는 평일 4일 이상 기록이 있을 때만 늘어난다."""
    rows = [h for h in hist if d0 <= _d(h['date']) <= d1]
    wk = [h for h in rows if _d(h['date']).weekday() < 5]
    inc = sorted({k for h in rows for k in h.get('incidents') or []})
    return dict(days=len(rows), incidents=inc, incident_days=sum(bool(h.get('incidents')) for h in rows),
                streak=0 if inc else (streak_prev + 1 if len(wk) >= 4 else streak_prev),
                measured=len(wk) >= 4)


def build_weekly(mon, now, prev):
    d1 = mon + dt.timedelta(days=6)
    day = min(now.date(), d1)
    bits, iss, unread, blind, raw = collect(day, now)
    book, _, solved = merge_issues(prev.get('issues') or {}, iss, set(unread), day)
    hist = prev.get('history') or []
    last_wk = (prev.get('weekly') or {})
    ops = week_ops(hist, mon, d1, int((last_wk.get('ops') or {}).get('streak') or 0) if last_wk.get('week') != mon.isoformat()
                   else int(last_wk.get('streak_prev') or 0))
    rm = load_roadmap()
    trades, lab, why = None, None, ''
    try:
        txt = _state(['live/trades.jsonl']).get('live/trades.jsonl', '')
        trades = [json.loads(x) for x in txt.splitlines() if x.strip()]
    except Exception as e:
        unread['trades'] = f'{type(e).__name__}: {str(e)[:60]}'
    try:
        lab = lab_perf(raw.get('ledger') or {})
    except Exception as e:
        why = f'{type(e).__name__}: {str(e)[:60]}'
        unread['lab'] = why
    posts = post_stats(raw['posts'], mon, d1) if raw.get('posts') is not None else None
    kpi = [
        dict(name='랩 초과수익(%p)', target='0 초과', actual=lab and f"{lab['excess']:+.2f}",
             note=f"랩 {lab['twr']:+.2f}% · KODEX 200 {lab['bench']:+.2f}% · {lab['start']}~{lab['end']}" if lab else why),
        dict(name='계좌 최대낙폭(%)', target='-20 이내', actual=lab and f"{lab['mdd']:.2f}", note=f"기록이 있는 {lab['points']}일 기준 — 그 사이 날의 낙폭은 빠짐" if lab else why),
        dict(name='무사고 연속(주)', target='12', actual=str(ops['streak']),
             note=(f"사고 {ops['incident_days']}일" if ops['incidents'] else '사고 없음') if ops['measured'] or ops['incidents']
             else f"일보 {ops['days']}일분 — 주 단위 판정 전"),
        dict(name='SNS 발행(건)', target=f'주 {PUBLISH_MIN} 이상(목표 7)', actual=posts and str(posts['pub']),
             note=(' · '.join(f'{k} {v}' for k, v in posts['by'].items()) or '발행 없음') + f" · 대기 초안 {posts['draft']}건" if posts else '읽기 실패'),
        # 방문 기록에는 자동 점검이 여는 접속이 섞여 있다(하루 50~100건). 사람 수로 적지 않는다 — WBS 14 완료 뒤 연결.
        dict(name='주간 이용자(명)', target='1분기 30', actual=None, note='측정 불가 — 자동 점검 접속이 섞여 있음(WBS 14)'),
    ]
    nxt = [dict(id=x['id'], title=x['task'], owner=x['owner'], due=x['due'], status=x['status']) for x in rm.get('wbs') or []
           if x.get('status') in ('대기', '진행', '차단') and _d(x.get('due')) and _d(x['due']) <= d1 + dt.timedelta(days=14)]
    nxt.sort(key=lambda x: x['due'])
    rep = dict(week=mon.isoformat(), end=d1.isoformat(), date=day.isoformat(), generated=f'{now:%Y-%m-%d %H:%M}', kpi=kpi, ops=ops,
               streak_prev=ops['streak'] - 1 if ops['measured'] and not ops['incidents'] else int((last_wk.get('ops') or {}).get('streak') or 0),
               trades=None if trades is None else week_trades(trades, mon, d1),
               depts=[dict(name=d, state=dept_state(d, book, blind), text=' · '.join(bits[d]) or '-') for d in DEPTS],
               issues=list(book.values()), solved=sorted({s for h in hist if mon <= _d(h['date']) <= d1 for s in h.get('solved') or []} | set(solved)),
               owner=owner_items(day, rm, (ROOT / 'docs/현황.md').read_text(encoding='utf-8'), days=14) + audit_todo(bits), next=nxt, unread=unread)
    rep['summary'] = weekly_summary(rep, lab, posts)
    return rep, book


def weekly_summary(r, lab, posts):
    """핵심 세 줄 — 목표 3개(성과 · 브랜딩 · 제품)별 이번 주 판정. 숫자는 위 표와 같은 값만 쓴다."""
    st = {x['name']: x['state'] for x in r['depts']}
    a = (f"{lab['start'][5:]} 이후 수익률 {lab['twr']:+.2f}%로 KODEX 200({lab['bench']:+.2f}%) 대비 {lab['excess']:+.2f}%p · 최대낙폭 {lab['mdd']:.2f}%"
         if lab else '수익률 산출 불가')
    a += f" · 주간 체결 {len(r['trades'])}건" if r['trades'] is not None else ''
    b = f"발행 {posts['pub']}건(하한 {PUBLISH_MIN}건) · 승인 대기 초안 {posts['draft']}건" if posts else '발행 실적 확인 불가'
    c = next(x['text'] for x in r['depts'] if x['name'] == '제품본부')
    return [f"운용 — {a}. 운영 판정 {st['운용본부']}.", f'미디어 — {b}.', f"제품 — {c}. 운영 판정 {st['제품본부']}."]


def md_weekly(r):
    L = [f"# 주간 경영 보고 {r['week']} ~ {r['end']}", '', f"작성 {r['generated']} KST · 자동 생성(`tools/ops_report.py`)", '',
         '## 요약', '', *[f'- {x}' for x in r['summary']], '',
         '## 대표 결정·확인 요청', '', *([f'{i}. {_own_md(x)}' for i, x in enumerate(r['owner'], 1)] or ['없음']), '',
         '## 핵심 지표', '', '| No. | 지표 | 목표 | 실적 | 비고 |', '|---|---|---|---|---|']
    L += [f"| {i} | {k['name']} | {k['target']} | {k['actual'] if k['actual'] is not None else '-'} | {_cell(k['note'])} |" for i, k in enumerate(r['kpi'], 1)]
    L += ['', '## 매매 내역', '']
    if r['trades']:
        L += ['| No. | 종목 | 코드 | 체결일 | 구분 | 사유 |', '|---|---|---|---|---|---|']
        L += [f"| {i} | {t['name']} | {t['sym']} | {t['day']} | {t['side']} | {_cell(t['why'])} |" for i, t in enumerate(r['trades'], 1)]
    else:
        L.append('원장 읽기 실패' if r['trades'] is None else '원장에 확정된 체결 없음')
    L += ['', '수량·금액은 공개하지 않음. 체결 확인이 끝난 거래만 집계함.', '', '## 본부별 상태', '', '| No. | 본부 | 판정 | 요지 |', '|---|---|---|---|']
    L += [f"| {i} | {x['name']} | {DOT[x['state']]} {x['state']} | {_cell(x['text'])} |" for i, x in enumerate(r['depts'], 1)]
    L += ['', '## 미해결 지적', '', issue_table(r['issues'])]
    if r['solved']:
        L += ['**주중 해소**', '', *[f'- {x}' for x in r['solved']], '']
    L += ['## 다음 2주 일정', '']
    if r['next']:
        L += ['| No. | 작업 | 담당 | 기한 | 상태 |', '|---|---|---|---|---|']
        L += [f"| {i} | {_cell(x['title'])} (WBS {x['id']}) | {x['owner']} | {x['due']} | {x['status']} |" for i, x in enumerate(r['next'], 1)]
    else:
        L.append('기한이 도래하는 작업 없음')
    if r['unread']:
        L += ['', '## 확인 불가', '', *[f'- {k}: {v}' for k, v in r['unread'].items()]]
    return '\n'.join(L) + '\n'


def tg_weekly(r):
    e = html.escape
    L = [f"📑 <b>주간 경영 보고 {r['week'][5:]}~{r['end'][5:]}</b>", '', *[f'· {e(x)}' for x in r['summary']],
         f"· 미해결 지적 {len(r['issues'])}건(중대 {sum(x['level'] == '중대' for x in r['issues'])}건)"]
    if r['owner']:
        L += ['', '<b>대표 결정·확인 요청</b>'] + [f'{i}. {e(_own(x))}' for i, x in enumerate(r['owner'][:6], 1)]
    return '\n'.join(L + ['', f'<a href="{WEB}/blob/main/docs/ops/weekly.md">전문</a>'])


# ── 저장 · 발송 ─────────────────────────────────────────────────────────
def leaks(obj):
    """공개 저장소에 나가면 안 되는 문구(원화 금액·수량). 빈 목록이면 통과."""
    import publish_live as P
    txt = json.dumps(obj, ensure_ascii=False)
    return P._check(obj, 'ops') + re.findall(r'\d+주 ≈[^"]{0,30}|≈ ?[\d,]+원', txt)


def send(text):
    """정기 보고는 **무음**으로 보낸다 — 소리가 나는 것은 즉시 알림 3종뿐이다."""
    import requests
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat):
        print('::warning::텔레그램 자격 없음 — 보고를 보내지 못함')
        return
    r = requests.post(f'https://api.telegram.org/bot{tok}/sendMessage', timeout=15,
                      json=dict(chat_id=chat, text=text[:4000], parse_mode='HTML', disable_notification=True, disable_web_page_preview=True))
    print('텔레그램', '발송' if r.ok else f'실패 HTTP {r.status_code}')
    if not r.ok:
        print('::warning::운영 보고 텔레그램 발송 실패')


def main(argv):
    now, force = now_kst(), '--force' in argv
    st = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    only = {'daily': '--daily' in argv, 'weekly': '--weekly' in argv}
    want = lambda k: only[k] or not any(only.values())         # noqa: E731
    made, dayrec = [], None

    day = daily_target(now) or (last_weekday(now.date()) if force and only['daily'] else None)
    if want('daily') and day and (force or str((st.get('daily') or {}).get('date', '')) < day.isoformat()):
        rep, book, _ = build_daily(day, now, st)
        rec = dict(date=rep['date'], states={x['name']: x['state'] for x in rep['depts']}, n=len(rep['issues']),
                   grave=sum(x['level'] == '중대' for x in rep['issues']), solved=rep['solved'],
                   incidents=sorted(INCIDENT & set(book)))
        st.update(daily=rep, issues=book,
                  history=([h for h in st.get('history') or [] if h['date'] != rep['date']] + [rec])[-KEEP_DAYS:])
        dayrec = day_record(rep, load_roadmap(), _day_trades(day))
        made.append(('daily', rep, md_daily(rep), tg_daily(rep)))

    mon = weekly_target(now) or (now.date() - dt.timedelta(days=now.weekday()) if force and only['weekly'] else None)
    if want('weekly') and mon and (force or str((st.get('weekly') or {}).get('week', '')) < mon.isoformat()):
        rep, book = build_weekly(mon, now, st)
        st.update(weekly=rep, issues=book)
        made.append(('weekly', rep, md_weekly(rep), tg_weekly(rep)))

    if not made:
        print('낼 보고 없음 — 이미 냈거나 아직 때가 아님')
        return 0
    bad = [x for _, r, _, _ in made for x in leaks(r)] + leaks(dayrec or {})
    if bad:
        print('::error::공개하면 안 되는 문구가 섞여 저장하지 않음 — ' + ' / '.join(bad[:3]))
        return 1
    st['asof'] = f'{now:%Y-%m-%d}'
    OUT.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding='utf-8')
    if dayrec:
        DAYS.mkdir(parents=True, exist_ok=True)
        (DAYS / f"{dayrec['date']}.json").write_text(json.dumps(dayrec, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for kind, rep, md, tg in made:
        MD[kind].parent.mkdir(parents=True, exist_ok=True)
        MD[kind].write_text(md, encoding='utf-8')
        print(md)
        if '--send' in argv:
            send(tg)
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main(sys.argv[1:]))
