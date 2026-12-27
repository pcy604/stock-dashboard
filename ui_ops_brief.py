# -*- coding: utf-8 -*-
"""📋 경영실 리포트 — 현황 · 할 일 · 계획을 한 장으로 (2026-12-24 차니: "파일이 보기 힘들다, 보기 쉽게 리포트 형식으로").

원칙
  · 새 원천을 만들지 않는다. docs/roadmap.json(+사이트 수정값) · live/public_perf.json · results/ops_report.json 만 읽는다.
  · 문장은 roadmap.json 의 plain(쉬운 제목)·why(왜 하는지)·steps(차니가 할 순서)를 그대로 쓴다. 없으면 task 로 대신한다.
  · 용어·번호·부서명은 여기 쓰지 않는다. 자세한 것은 옆 '상세 보드'(ui_office).
"""
from __future__ import annotations

import datetime as _dt
import json
import re

from ui_office import BASE, _d, _e, _read, current_phase, today_kst

VERSION = '2026-12-24c'
WD = '월화수목금토일'
SOON = 14                     # Claude 할 일 표에 바로 보이는 기간(일). 그 뒤는 접는다
# (제목, 언제) — 사람이 누르지 않아도 도는 일. 시각은 server/cron · live-plan · ops-report 워크플로와 같다
AUTO = [('주문 실행과 체결 확인', '평일 아침 8:40 · 9:10'), ('하루 점검 결과(운영 일보)', '월~토 저녁 7시쯤'),
        ('다음 주 매매계획', '토요일 저녁 6:23'), ('주간 경영 보고', '일요일 아침 9시쯤')]

CSS = """
<style>
  .ob { font-family:'Pretendard',-apple-system,'Malgun Gothic',system-ui,sans-serif; color:var(--ink,#16181D); max-width:980px; }
  .ob, .ob * { box-sizing:border-box; word-break:keep-all; overflow-wrap:anywhere; }
  .ob-date { font-size:13px; color:var(--ink-3,#676D77); }
  .ob-lead { font-size:22px; font-weight:750; letter-spacing:-.02em; line-height:1.45; margin:4px 0 0; }
  .ob-h { font-size:17px; font-weight:750; letter-spacing:-.02em; margin:34px 0 10px; }
  .ob-h span { font-size:13px; font-weight:500; color:var(--ink-3,#676D77); margin-left:8px; letter-spacing:0; }
  .ob-box { background:var(--surface,#fff); border:1px solid var(--line,#E3E5EA); border-radius:12px; overflow:hidden; }
  .ob-row { display:grid; gap:4px 18px; padding:14px 18px; border-top:1px solid var(--line-2,#F0F1F4); align-items:start; }
  .ob-row:first-child { border-top:0; }
  .ob-goal { grid-template-columns:150px 170px 1fr; align-items:baseline; }
  .ob-todo { grid-template-columns:118px 1fr auto; }
  .ob-job { grid-template-columns:118px 1fr 72px; }
  .ob-t { font-size:15px; font-weight:650; line-height:1.5; }
  .ob-s { font-size:13.5px; color:var(--ink-2,#4B5058); line-height:1.6; }
  .ob-v { font-size:20px; font-weight:750; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
  .ob-v.up { color:#047857; } .ob-v.dn { color:#B91C1C; } .ob-v.no { color:var(--ink-3,#676D77); font-size:16px; }
  .ob-due { font-size:14px; font-weight:650; font-variant-numeric:tabular-nums; line-height:1.5; }
  .ob-due small { display:block; font-size:12.5px; font-weight:500; color:var(--ink-3,#676D77); }
  .ob-due.late, .ob-due.late small { color:#B91C1C; } .ob-due.near small { color:#B45309; font-weight:650; }
  .ob-st { font-size:13px; font-weight:650; text-align:right; color:var(--ink-3,#676D77); line-height:1.7; }
  .ob-st.go { color:#1D4ED8; } .ob-st.stop { color:#B91C1C; } .ob-st.ok { color:#047857; }
  .ob-cnt { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; margin-top:16px; }
  .ob-cnt > div { background:var(--surface,#fff); border:1px solid var(--line,#E3E5EA); border-radius:10px; padding:9px 14px; display:flex; justify-content:space-between; align-items:baseline; gap:6px; }
  .ob-cnt span { font-size:13px; color:var(--ink-2,#4B5058); } .ob-cnt b { font-size:20px; font-variant-numeric:tabular-nums; }
  .ob-cnt .go b { color:#1D4ED8; } .ob-cnt .stop b { color:#B91C1C; } .ob-cnt .ok b { color:#047857; }
  .ob ul.ob-ul { margin:0; padding:12px 18px 12px 34px; font-size:14.5px; line-height:1.7; } .ob-ul li + li { margin-top:5px; }
  .ob-wk { grid-template-columns:96px 1fr; }
  .ob-wk.on { background:#EFF4FF; } .ob-wk.on .ob-due, .ob-wk.on .ob-s { color:#16181D; }
  .ob-raw { padding:0 18px 12px; font-size:12.5px; line-height:1.65; color:var(--ink-2,#4B5058); } .ob-raw p { margin:0 0 8px; }
  .ob ol.ob-ol { margin:6px 0 0; padding-left:20px; font-size:13.5px; color:var(--ink-2,#4B5058); line-height:1.7; }
  .ob a.ob-btn { display:inline-block; font-size:13px; font-weight:650; color:#1D4ED8; border:1px solid #BFD0F7; border-radius:8px;
                 padding:5px 12px; text-decoration:none; white-space:nowrap; }
  .ob a.ob-btn:hover { background:#EFF4FF; } .ob a:focus-visible { outline:2px solid #1D4ED8; outline-offset:2px; }
  .ob details { border-top:1px solid var(--line-2,#F0F1F4); }
  .ob summary { cursor:pointer; padding:12px 18px; font-size:13.5px; font-weight:650; color:var(--ink-2,#4B5058); }
  .ob-plan { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); }
  .ob-ph { padding:14px 16px 16px; border-left:1px solid var(--line-2,#F0F1F4); }
  .ob-ph:first-child { border-left:0; }
  .ob-ph .ob-pw { font-size:12.5px; color:var(--ink-3,#676D77); font-variant-numeric:tabular-nums; }
  .ob-ph .ob-pn { font-size:15px; font-weight:750; margin:2px 0 6px; }
  .ob-ph .ob-pg { font-size:12.5px; color:var(--ink-3,#676D77); margin-top:8px; line-height:1.55; }
  .ob-ph.cur { background:#EFF4FF; } .ob-ph.cur .ob-pw { color:#1D4ED8; font-weight:650; }
  .ob-ph.cur, .ob-ph.cur .ob-pn { color:#16181D; } .ob-ph.cur .ob-s, .ob-ph.cur .ob-pg { color:#4B5058; }
  .ob-foot { font-size:12.5px; color:var(--ink-3,#676D77); line-height:1.7; margin-top:16px; }
  @media (max-width:760px) {
    .ob-lead { font-size:19px; } .ob-cnt { grid-template-columns:1fr 1fr; } .ob-wk { grid-template-columns:78px 1fr; }
    .ob-row { padding:13px 14px; }
    .ob-goal, .ob-todo { grid-template-columns:1fr; } .ob-job { grid-template-columns:1fr auto; }
    .ob-job .ob-due { grid-column:1; } .ob-job .ob-st { grid-column:2; grid-row:1; } .ob-job .ob-b { grid-column:1 / -1; }
    .ob-due small { display:inline; margin-left:6px; }
    .ob-plan { grid-template-columns:1fr; } .ob-ph { border-left:0; border-top:1px solid var(--line-2,#F0F1F4); } .ob-ph:first-child { border-top:0; }
  }
</style>
"""


def _day(d: _dt.date, today: _dt.date) -> str:
    y = f'{d.year}년 ' if d.year != today.year and (d - today).days > 180 else ''
    return f'{y}{d.month}월 {d.day}일({WD[d.weekday()]})'


def _left(d: _dt.date, today: _dt.date) -> tuple[str, str]:
    n = (d - today).days
    if n < 0:
        return 'late', f'{-n}일 지남'
    return ('near' if n <= 7 else ''), ('오늘까지' if n == 0 else f'{n}일 남음')


def _due(x, today) -> str:
    d = _d(x.get('due'))
    if not d:
        return "<div class='ob-due'>기한 없음</div>"
    cls, left = _left(d, today)
    return f"<div class='ob-due {cls}'>{_day(d, today)}<small>{left}</small></div>"


def _title(x) -> str:
    return _e(x.get('plain') or x.get('task'))


def _key(x):
    return _d(x.get('due')) or _dt.date.max


def split(rm: dict) -> tuple[list, list, list]:
    """(결정할 것, 차니 일, Claude 일) — 끝난 것은 뺀다. '함께'는 Claude 쪽에 두고 '함께'로 표시한다."""
    w = sorted((x for x in rm.get('wbs') or [] if x.get('status') != '완료'), key=_key)
    dec = [x for x in rm.get('decisions') or [] if x.get('status') == '대기']
    return dec, [x for x in w if x.get('owner') == '차니'], [x for x in w if x.get('owner') != '차니']


def lead(rm, today) -> str:
    """첫 문장 = 차니가 지금 알아야 할 것 하나. 기한이 지난 일 → 결정 → 가장 빠른 할 일 순서."""
    dec, mine, _ = split(rm)
    late = [x for x in mine if _key(x) < today]
    if late:
        return f"기한이 지난 할 일이 {len(late)}건 있습니다. 먼저 ‘{_title(late[0])}’부터 확인해 주세요."
    if dec:
        return f"결정해 주실 일이 {len(dec)}건 있습니다."
    if mine and _d(mine[0].get('due')):
        n = (_key(mine[0]) - today).days
        head = '오늘까지 하실 일은' if n == 0 else ('이번 주에 하실 일은' if n <= 7 else '급하게 하실 일은 없습니다. 가장 빠른 할 일은')
        return f"{head} ‘{_title(mine[0])}’이고, {_day(_key(mine[0]), today)}까지입니다."
    return '지금 하실 일은 없습니다.'


def goals(perf: dict, rep: dict) -> str:
    """목표 3개의 지금 숫자. 못 재는 것은 0 이 아니라 '측정 전'으로 쓴다."""
    y = (perf or {}).get('ytd') or {}
    rows = []
    if isinstance(y.get('pct'), (int, float)) and _d(y.get('asof')) and _d(y.get('base_date')):
        a, b, n = _d(y['asof']), _d(y['base_date']), sum((s or {}).get('n') or 0 for s in (perf.get('sleeves') or {}).values())
        since = f'{b.month}월 {b.day}일부터 {a.month}월 {a.day}일 종가까지의 수익률입니다.'
        rows.append(('실전 매매', f"{y['pct']:+.1f}%", 'up' if y['pct'] > 0 else ('dn' if y['pct'] < 0 else ''),
                     f'{since} 지금 {n}종목을 갖고 있습니다. 목표는 코스피200보다 높은 수익, 고점 대비 하락 20% 이내입니다.'))
    else:
        rows.append(('실전 매매', '측정 전', 'no', '수익률 기록을 읽지 못했습니다.'))
    day = (rep or {}).get('daily') or {}
    md = next((x.get('text') or '' for x in day.get('depts') or [] if x.get('name') == '미디어본부'), '')
    m, k, dd = re.search(r'7일 발행 (\d+)건', md), re.search(r'초안 (\d+)건', md), _d(day.get('date'))
    if m and dd:
        rows.append(('SNS', f'7일간 {m[1]}건', 'dn' if m[1] == '0' else '',
                     f'{dd.month}월 {dd.day}일 기준 발행한 글 수입니다. ' + (f'확인을 기다리는 초안이 {k[1]}건 있습니다. ' if k else '') + '1분기 목표는 주 7회입니다.'))
    else:
        rows.append(('SNS', '측정 전', 'no', '발행 기록을 읽지 못했습니다.'))
    rows.append(('사이트 이용자', '측정 전', 'no', '자동 점검 접속이 섞여 아직 셀 수 없습니다. 1분기 목표는 주간 30명입니다.'))
    return "<div class='ob-box'>" + ''.join(
        f"<div class='ob-row ob-goal'><div class='ob-t'>{_e(a)}</div><div class='ob-v {c}'>{_e(v)}</div><div class='ob-s'>{_e(s)}</div></div>"
        for a, v, c, s in rows) + '</div>'


def my_todo(dec, mine, today) -> str:
    out = []
    for x in dec:
        out.append(f"<div class='ob-row ob-todo'>{_due(x, today)}<div><div class='ob-t'>결정: {_e(x.get('title'))}</div>"
                   f"<div class='ob-s'>추천: {_e(x.get('rec'))}</div></div></div>")
    for x in mine:
        steps = ''.join(f'<li>{_e(s)}</li>' for s in x.get('steps') or [])
        link = str(x.get('link') or '')
        btn = f"<a class='ob-btn' href='{_e(link)}' target='_blank' rel='noopener'>안내 열기</a>" if link.startswith('https://') else ''
        out.append(f"<div class='ob-row ob-todo'>{_due(x, today)}<div><div class='ob-t'>{_title(x)}</div><div class='ob-s'>{_e(x.get('why') or '')}</div>"
                   + (f"<ol class='ob-ol'>{steps}</ol>" if steps else '') + f'</div><div>{btn}</div></div>')
    return "<div class='ob-box'>" + (''.join(out) or "<div class='ob-row ob-s'>지금 하실 일이 없습니다.</div>") + '</div>'


def _job(x, today) -> str:
    st = str(x.get('status'))
    cls = {'진행': 'go', '차단': 'stop', '보류': 'stop'}.get(st, '')
    lab = {'진행': '진행 중', '차단': '막힘', '보류': '보류', '대기': '대기'}.get(st, st)
    both = " <span style='font-size:12.5px;font-weight:500;color:#676D77'>차니와 함께</span>" if x.get('owner') == '함께' else ''
    return (f"<div class='ob-row ob-job'>{_due(x, today)}<div class='ob-b'><div class='ob-t'>{_title(x)}{both}</div>"
            f"<div class='ob-s'>{_e(x.get('why') or '')}</div></div><div class='ob-st {cls}'>{_e(lab)}</div></div>")


def counts(rm) -> str:
    n = {}
    for x in rm.get('wbs') or []:
        n[x.get('status')] = n.get(x.get('status'), 0) + 1
    cells = [('대기', n.get('대기', 0), ''), ('진행 중', n.get('진행', 0), 'go'), ('보류·막힘', n.get('보류', 0) + n.get('차단', 0), 'stop'), ('완료', n.get('완료', 0), 'ok')]
    return "<div class='ob-cnt'>" + ''.join(f"<div class='{c}'><span>{a}</span><b>{v}</b></div>" for a, v, c in cells) + '</div>'


def done_list(rm) -> str:
    w = sorted((x for x in rm.get('wbs') or [] if x.get('status') == '완료'), key=lambda x: str(x.get('done_at') or ''), reverse=True)
    rows = ''.join(f"<div class='ob-row ob-job'><div class='ob-due'>{f'{d.month}월 {d.day}일 완료' if (d := _d(x.get('done_at'))) else '완료일 기록 없음'}</div>"
                   f"<div class='ob-b ob-s'>{_title(x)}</div><div class='ob-st ok'>완료</div></div>" for x in w)
    return f"<div class='ob-box' style='margin-top:8px'><details style='border-top:0'><summary>끝난 일 {len(w)}건과 끝난 날짜</summary>{rows}</details></div>"


def claude_todo(jobs, today) -> str:
    # 진행 중인 일은 기한이 멀어도 위에 보인다
    near = [x for x in jobs if x.get('status') == '진행' or _key(x) <= today + _dt.timedelta(days=SOON)]
    near.sort(key=lambda x: x.get('status') != '진행')
    far = [x for x in jobs if x not in near]
    h = ''.join(_job(x, today) for x in near) or "<div class='ob-row ob-s'>2주 안에 기한인 일이 없습니다.</div>"
    if far:
        h += f"<details><summary>그 뒤에 할 일 {len(far)}건</summary>{''.join(_job(x, today) for x in far)}</details>"
    return f"<div class='ob-box'>{h}</div>"


def plan(rm, today) -> str:
    cur = current_phase(rm, today).get('id')
    out = []
    for p in rm.get('phases') or []:
        s, e = _d(p['start']), _d(p['end'])
        when = f'{s.year}년 {s.month}월' if (s.year, s.month) == (e.year, e.month) else f'{s.year}년 {s.month}~{e.month}월'
        on = p['id'] == cur
        out.append(f"<div class='ob-ph{' cur' if on else ''}'><div class='ob-pw'>{when}{' · 지금' if on else ''}</div><div class='ob-pn'>{_e(p.get('plain') or p['name'])}</div>"
                   f"<div class='ob-s'>{_e(p.get('plain_goal') or p['goal'])}</div><div class='ob-pg'>넘어가는 조건: {_e(p.get('plain_gate') or p['gate'])}</div></div>")
    return f"<div class='ob-box ob-plan'>{''.join(out)}</div>"


# 일보 지적(key)의 쉬운 말. 없는 key 는 일보 제목을 그대로 쓴다(숨기지 않는다)
PLAIN = {'bot:norun': '주문 봇이 돌지 않았습니다', 'site:down': '사이트 화면 점검에서 실패가 나왔습니다',
         'bot:stop': '주문 봇이 도중에 멈췄습니다', 'bot:mode': '주문 봇이 실전이 아닌 모의로 돌았습니다'}


def _alert(x, dd, perf) -> str:
    note = str(x.get('detail') or '')
    ran = _d((perf or {}).get('asof'))                # 봇이 돌 때마다 갱신하는 날짜 — 일보 뒤에 다시 돌았으면 같이 적는다
    if x.get('key') == 'bot:norun' and ran and ran > dd:
        note = f'{dd.month}월 {dd.day}일 점검 때의 기록입니다. 그 뒤 {ran.month}월 {ran.day}일에 다시 돈 것을 확인했습니다.'
    if x.get('key') == 'site:down' and note:
        note = f'실패한 항목: {note}'
    link = str(x.get('link') or '')
    a = f" <a href='{_e(link)}' target='_blank' rel='noopener' style='color:#1D4ED8'>기록 보기</a>" if link.startswith('https://') else ''
    return (f"<div class='ob-row'><div class='ob-t'>{_e(PLAIN.get(x.get('key')) or x.get('title'))}</div>"
            f"<div class='ob-s'>{_e(note)}{a}</div></div>")


def alerts(rep, today, perf=None) -> str:
    """운영 일보의 '중대' 지적만. 판정은 일보가 한 것 그대로이고 기준일을 붙인다."""
    day = (rep or {}).get('daily') or {}
    dd = _d(day.get('date'))
    if not dd:
        return "<div class='ob-box'><div class='ob-row ob-s'>아직 발행된 운영 일보가 없습니다.</div></div>"
    iss = day.get('issues') or []
    top, rest = [x for x in iss if x.get('level') == '중대'], sum(x.get('level') != '중대' for x in iss)
    h = ''.join(_alert(x, dd, perf) for x in top) \
        or "<div class='ob-row ob-s'>중대한 문제는 없습니다.</div>"
    if rest:
        h += f"<div class='ob-row ob-s'>이 밖에 가벼운 점검 사항이 {rest}건 있습니다. 상세 보드에서 볼 수 있습니다.</div>"
    return f"<div class='ob-box'>{h}</div>"


def report_html(rm: dict, perf: dict, rep: dict, today: _dt.date) -> str:
    dec, mine, jobs = split(rm)
    dd = _d(((rep or {}).get('daily') or {}).get('date'))
    auto = ''.join(f"<div class='ob-row ob-goal' style='grid-template-columns:minmax(0,1fr) minmax(0,1fr)'><div class='ob-t'>{_e(a)}</div><div class='ob-s'>{_e(b)}</div></div>" for a, b in AUTO)

    def h(t, s=''):
        return f"<div class='ob-h' role='heading' aria-level='3'>{t}" + (f'<span>{s}</span>' if s else '') + '</div>'
    return (CSS + f"<div class='ob'><div class='ob-date'>{today.year}년 {_day(today, today)} 경영 리포트</div><div class='ob-lead'>{lead(rm, today)}</div>" + counts(rm)
            + h('차니가 할 일', f'{len(dec) + len(mine)}건') + my_todo(dec, mine, today)
            + h('지금 성적') + goals(perf, rep)
            + h('Claude가 할 일', f'{len(jobs)}건') + claude_todo(jobs, today) + done_list(rm)
            + h('운영 중 문제', f'{dd.month}월 {dd.day}일 저녁 점검 기준' if dd else '') + alerts(rep, today, perf)
            + h('2027년 계획') + plan(rm, today)
            + f"<div class='ob-box' style='margin-top:8px'><details style='border-top:0'><summary>저절로 도는 일과 시각</summary>{auto}</details></div>"
            + f"<div class='ob-foot'>계획 기준일 {_e(rm.get('asof'))}. 할 일을 끝냈으면 옆 ‘상세 보드’ 탭의 ‘상태 업데이트’에서 완료로 바꾸면 여기서는 ‘끝난 일’로 옮겨집니다. 지난 일은 ‘날짜별 기록’ 탭에 있습니다.</div></div>")


def _j(p):
    try:
        return json.loads(_read(p) or '{}')
    except Exception:
        return {}


def render(st, rm: dict):
    if not rm:
        st.caption('`docs/roadmap.json 없음 또는 형식 오류`')
        return
    st.html(report_html(rm, _j('live/public_perf.json'), _j('results/ops_report.json'), today_kst()))


# ── 🗓️ 날짜별 기록 (2026-12-24 차니 "나중에 12월 24일쯤에 뭐했지 하면 알 수 있는 거야?") ──────────
#   docs/diary/<날짜>.json    한 일·정한 것·하던 일 — 그날 일한 Claude 가 마감 때 쉬운 말로 쓴다
#   docs/ops/days/<날짜>.json 그날 저녁의 남은 일·매매·문제 — 운영 일보가 자동으로 남긴다
#   docs/changelog.md         쉬운 말 기록이 없던 날은 원문을 접어서 보여 준다(없는 척하지 않는다)
def diary_days() -> dict:
    """{날짜: {'d': 쉬운 말 기록, 'o': 저녁 기록, 'raw': [변경 이력 원문]}}"""
    out: dict = {}
    for key, path in (('d', 'docs/diary'), ('o', 'docs/ops/days')):
        for p in sorted((BASE / path).glob('*.json')):
            d = _d(p.stem)
            if d and (j := _j(f'{path}/{p.name}')):
                out.setdefault(d, {})[key] = j
    for ln in _read('docs/changelog.md').splitlines():
        m = re.match(r'- (20\d\d-\d\d-\d\d)\s*[·:—-]*\s*(.*)', ln)
        if m and _d(m[1]):
            out.setdefault(_d(m[1]), {}).setdefault('raw', []).append(re.sub(r'[*`]', '', m[2]))
    return out


def _ul(xs) -> str:
    return "<div class='ob-box'><ul class='ob-ul'>" + ''.join(f'<li>{_e(x)}</li>' for x in xs) + '</ul></div>'


def _brief(r: dict) -> str:
    if (r.get('d') or {}).get('summary'):
        return r['d']['summary']
    return f"쉬운 말 정리가 없는 날입니다. 원문 기록 {len(r['raw'])}건이 있습니다." if r.get('raw') else '저녁 점검 기록만 있습니다.'


def diary_html(days: dict, day: _dt.date, today: _dt.date) -> str:
    r = days.get(day) or {}
    d, o, raw = r.get('d') or {}, r.get('o') or {}, r.get('raw') or []

    def h(t, s=''):
        return f"<div class='ob-h' role='heading' aria-level='3'>{t}" + (f'<span>{s}</span>' if s else '') + '</div>'
    out = f"<div class='ob-date'>{day.year}년 {_day(day, day)}</div><div class='ob-lead'>{_e(_brief(r)) if r else '이 날은 남긴 기록이 없습니다.'}</div>"
    if d.get('done'):
        out += h('한 일', f"{len(d['done'])}건") + _ul(d['done'])
    if d.get('decided'):
        out += h('정한 것', f"{len(d['decided'])}건") + _ul(d['decided'])
    if d.get('doing'):
        out += h('하던 일', '이 날 끝나지 않은 일') + _ul(d['doing'])
    if o.get('trades'):
        out += h('이 날 체결이 확인된 매매', '주문은 며칠 전에 했을 수 있습니다') + _ul(f"{k} {', '.join(t['name'] for t in o['trades'] if t['side'] == k)}" for k in ('매도', '매수') if any(t['side'] == k for t in o['trades']))
    if o.get('grave'):
        out += h('그날 저녁의 문제') + _ul(o['grave'])
    if o.get('left'):
        rows = ''.join(f"<div class='ob-row ob-job'><div class='ob-due'>{f'{q.month}월 {q.day}일까지' if (q := _d(x.get('due'))) else '기한 없음'}</div>"
                       f"<div class='ob-b ob-s'>{_e(x['t'])} <span style='color:var(--ink-3,#676D77)'>· {_e(x['owner'])}</span></div>"
                       f"<div class='ob-st{' go' if x['status'] == '진행' else ''}'>{'진행 중' if x['status'] == '진행' else _e(x['status'])}</div></div>" for x in o['left'])
        out += h('그날 남은 일', f"{_e(o['generated'])} 기준") + f"<div class='ob-box'><details style='border-top:0'><summary>{len(o['left'])}건 펼쳐 보기</summary>{rows}</details></div>"
    if raw:
        out += ("<div class='ob-box' style='margin-top:18px'><details style='border-top:0'><summary>작업 기록 원문 " + str(len(raw)) + '건 (기술 용어가 많습니다)</summary>'
                "<div class='ob-raw'>" + ''.join(f'<p>{_e(x)}</p>' for x in raw) + '</div></details></div>')
    mon = day - _dt.timedelta(days=day.weekday())
    wk = [mon + _dt.timedelta(days=i) for i in range(7)]
    rows = ''.join(f"<div class='ob-row ob-wk{' on' if x == day else ''}'><div class='ob-due'>{x.month}월 {x.day}일({WD[x.weekday()]})</div><div class='ob-s'>{_e(_brief(days[x]))}</div></div>"
                   for x in wk if x in days)
    if rows:
        out += h('그 주에 있었던 일') + f"<div class='ob-box'>{rows}</div>"
    return CSS + f"<div class='ob'>{out}</div>"


def render_diary(st):
    days, today = diary_days(), today_kst()
    if not days:
        st.caption('`날짜별 기록 파일을 읽지 못했습니다`')
        return
    first = min(days)
    c, _ = st.columns([1, 3])
    day = c.date_input('날짜 고르기', value=max(d for d in days if d <= today) if any(d <= today for d in days) else today,
                       min_value=min(first, today), max_value=today, format='YYYY-MM-DD', key='ob_day')
    st.html(diary_html(days, day, today))
    st.caption(f'기록은 {first.year}년 {first.month}월 {first.day}일부터 있습니다. 쉬운 말 정리는 2026년 12월 22일부터입니다.')
