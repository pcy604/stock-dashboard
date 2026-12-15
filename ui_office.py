# -*- coding: utf-8 -*-
"""🏛️ 경영실 — 탑다운 PM 보드 (2026-12-15 차니: "사람 친화적이지 않다 · 대일정·목표부터 상세 일정까지 탑다운").

구성(위 → 아래 = 큰 것 → 작은 것)
  0 헤더   미션 · 현재 단계 · 게이트까지 D-n · 진행률 · 차니 대기 · 기한 초과 · 운영 상태
  1 목표   북극성 지표 카드
  2 대일정 단계(P0~P4) 간트 — 오늘 선 · 게이트
  3 현재 단계 목표·게이트·진행률
  4 다가오는 2주 기한순 할 일(기한 초과·차단 포함) — 차니 항목은 방법·링크까지
  5 상세 일정 단계별 WBS(현재 단계만 펼침)
  6 결정 대기 · 리스크
  7 접기   운영 리듬 · 최근 변경 · 현황 전문 · 설명서 비공개

원천: docs/roadmap.json(일정·상태의 단일 원천 — 이 화면에서 고치지 않는다, 세션 종료 시 Claude 가 갱신)
      docs/현황.md · docs/changelog.md(운영 기록). 2026-11-27 의 '현황 첫 절을 그대로 붙이기'는 폐지.
"""
from __future__ import annotations

import datetime as _dt
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
VERSION = '2026-12-15b'

ST_COLOR = {'완료': ('#047857', '#D1FAE5'), '진행': ('#1D4ED8', '#DBEAFE'),
            '대기': ('#4B5563', '#F3F4F6'), '차단': ('#B91C1C', '#FEE2E2'), '보류': ('#6B7280', '#F9FAFB'),
            '승인': ('#047857', '#D1FAE5'), '기각': ('#6B7280', '#E5E7EB')}
WBS_ST = ['대기', '진행', '완료', '차단', '보류']
DEC_ST = ['대기', '승인', '기각', '보류']
SRC = 'rm2027'          # gov_items.meta.src — 11-12 입력형 경영실의 옛 행과 섞이지 않게
OWN_COLOR = {'차니': ('#9A3412', '#FFEDD5'), 'Claude': ('#5B21B6', '#EDE9FE'), '함께': ('#0F766E', '#CCFBF1')}

CSS = """
<style>
  .pm { font-family:'Pretendard',-apple-system,'Malgun Gothic',system-ui,sans-serif; color:var(--ink,#111827); }
  .pm, .pm * { word-break:keep-all; overflow-wrap:anywhere; box-sizing:border-box; }
  .pm-hero { border:1px solid var(--line,#E5E7EB); border-left:6px solid #1D4ED8; border-radius:16px; padding:18px 22px 16px;
             background:linear-gradient(120deg, color-mix(in srgb,#1D4ED8 8%, var(--surface,#fff)) 0%, var(--surface,#fff) 62%); }
  .pm-kick { font-size:11.5px; font-weight:700; letter-spacing:.06em; color:#1D4ED8; margin-bottom:6px; }
  .pm-hero h3 { font-size:20px !important; font-weight:800 !important; letter-spacing:-.03em; margin:0 0 10px; line-height:1.35;
             color:var(--ink,#111827) !important; }
  .pm-stats { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px; }
  .pm-stat { background:var(--surface,#fff); border:1px solid var(--line,#E5E7EB); border-radius:10px; padding:8px 11px; }
  .pm-stat .l { font-size:11px; color:var(--ink-3,#6B7280); }
  .pm-stat .v { font-size:17px; font-weight:800; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
  .pm-stat .v.r { color:#B91C1C; } .pm-stat .v.o { color:#C2410C; } .pm-stat .v.b { color:#1D4ED8; }
  .pm-hero .fg { font-size:12.5px; color:var(--ink-2,#374151); margin-top:10px; line-height:1.6; }
  .pm-hero .ops { font-size:11.5px; color:var(--ink-3,#6B7280); margin-top:4px; }
  .pm-sec { display:flex; align-items:baseline; gap:10px; margin:22px 2px 8px; }
  .pm-sec b { white-space:nowrap; font-size:15px; font-weight:750; letter-spacing:-.02em; }
  .pm-sec .no { font-size:11px; font-weight:800; color:#fff; background:#111827; border-radius:6px; padding:1px 7px; }
  .pm-sec span.s { font-size:12px; color:var(--ink-3,#6B7280); }
  .pm-kpis { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; }
  .pm-card { background:var(--surface,#fff); border:1px solid var(--line,#E5E7EB); border-radius:12px; padding:11px 13px; }
  .pm-card .nm { font-size:12px; color:var(--ink-3,#6B7280); font-weight:600; }
  .pm-card .tg { font-size:19px; font-weight:800; letter-spacing:-.02em; margin:2px 0; }
  .pm-card .cu { font-size:12px; color:var(--ink-2,#374151); }
  .pm-card .bs { font-size:11px; color:var(--ink-3,#6B7280); margin-top:2px; }
  /* 간트 */
  .pm-gt { background:var(--surface,#fff); border:1px solid var(--line,#E5E7EB); border-radius:12px; padding:10px 12px 8px; }
  .pm-gt .row { display:grid; grid-template-columns:150px 1fr 230px; align-items:center; gap:10px; min-height:34px;
                border-top:1px solid var(--line,#F3F4F6); }
  .pm-gt .row.h { border-top:0; min-height:22px; }
  .pm-gt .ph b { font-size:13px; } .pm-gt .ph span { font-size:11px; color:var(--ink-3,#6B7280); display:block; }
  .pm-gt .tr { position:relative; height:22px; }
  .pm-gt .ms { position:absolute; top:0; height:22px; border-left:1px dashed var(--line,#E5E7EB); font-size:10.5px;
               color:var(--ink-3,#6B7280); padding-left:3px; line-height:22px; }
  .pm-gt .bar { position:absolute; top:3px; height:16px; border-radius:5px; font-size:10.5px; font-weight:700; line-height:16px;
                padding-left:6px; white-space:nowrap; overflow:hidden; }
  .pm-gt .bar.cur { background:#1D4ED8; color:#fff; }
  .pm-gt .bar.fut { background:#E5E7EB; color:#374151; }
  .pm-gt .bar.done { background:#047857; color:#fff; }
  .pm-gt .now { position:absolute; top:-2px; bottom:-2px; width:2px; background:#DC2626; }
  .pm-gt .gate { font-size:11.5px; color:var(--ink-2,#374151); line-height:1.4; }
  .pm-gt .gate i { font-style:normal; color:var(--ink-3,#6B7280); }
  /* 현재 단계 */
  .pm-cur { display:grid; grid-template-columns:1.3fr 1fr; gap:8px; }
  .pm-pg { height:8px; border-radius:99px; background:#E5E7EB; overflow:hidden; margin:8px 0 4px; }
  .pm-pg i { display:block; height:100%; background:#1D4ED8; }
  .pm-cur .lb { font-size:11px; color:var(--ink-3,#6B7280); font-weight:700; letter-spacing:.04em; }
  .pm-cur .tx { font-size:13.5px; font-weight:650; margin-top:2px; line-height:1.5; }
  /* 할 일 목록 */
  .pm-list { background:var(--surface,#fff); border:1px solid var(--line,#E5E7EB); border-radius:12px; overflow:hidden; }
  .pm-it { display:grid; grid-template-columns:64px 1fr; gap:12px; padding:10px 13px; border-top:1px solid var(--line,#F3F4F6); }
  .pm-it:first-child { border-top:0; }
  .pm-dd { font-size:12px; font-weight:800; text-align:center; border-radius:8px; padding:5px 0; font-variant-numeric:tabular-nums; }
  .pm-dd.r { background:#FEE2E2; color:#B91C1C; } .pm-dd.o { background:#FFEDD5; color:#C2410C; } .pm-dd.g { background:#F3F4F6; color:#374151; }
  .pm-dd small { display:block; font-size:10px; font-weight:600; opacity:.8; }
  .pm-it .t { font-size:13.5px; font-weight:700; }
  .pm-it .m { font-size:12px; color:var(--ink-2,#374151); margin-top:3px; line-height:1.55; }
  .pm-it .m a { color:#1D4ED8; text-decoration:none; font-weight:600; }
  .pm-tag { display:inline-block; font-size:10.5px; font-weight:700; border-radius:999px; padding:1px 8px; margin-left:6px; vertical-align:1px; }
  /* 표 */
  .pm table { width:100%; border-collapse:collapse; font-size:12.5px; }
  .pm th { text-align:left; font-size:11px; color:var(--ink-3,#6B7280); font-weight:700; padding:6px 8px; border-bottom:1px solid var(--line,#E5E7EB);
           background:#F9FAFB; white-space:nowrap; }
  .pm td { padding:7px 8px; border-bottom:1px solid var(--line,#F3F4F6); vertical-align:top; }
  .pm td.n { color:var(--ink-3,#6B7280); font-variant-numeric:tabular-nums; width:34px; }
  .pm td.d { white-space:nowrap; font-variant-numeric:tabular-nums; }
  .pm details { background:var(--surface,#fff); border:1px solid var(--line,#E5E7EB); border-radius:12px; margin-bottom:6px; overflow:hidden; }
  .pm summary { cursor:pointer; padding:9px 13px; font-size:13px; font-weight:700; list-style:none; display:flex; gap:10px; align-items:center; }
  .pm summary::-webkit-details-marker { display:none; }
  .pm summary::before { content:'▸'; color:var(--ink-3,#6B7280); } .pm details[open] summary::before { content:'▾'; }
  .pm summary span { font-size:11.5px; font-weight:500; color:var(--ink-3,#6B7280); }
  .pm-two { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  .pm-box { background:var(--surface,#fff); border:1px solid var(--line,#E5E7EB); border-radius:12px; overflow:hidden; }
  .pm-rh .rr { display:grid; grid-template-columns:52px 1fr; gap:10px; padding:7px 12px; border-top:1px solid var(--line,#F3F4F6); font-size:12.5px; }
  .pm-rh .rr:first-child { border-top:0; } .pm-rh .rr b { color:var(--ink-3,#6B7280); font-weight:700; }
  .pm-foot { font-size:12px; color:var(--ink-3,#6B7280); line-height:1.7; margin-top:14px; }
  @media (max-width:980px) { .pm-stats { grid-template-columns:repeat(2,minmax(0,1fr)); } .pm-kpis { grid-template-columns:repeat(2,minmax(0,1fr)); }
    .pm-cur, .pm-two { grid-template-columns:1fr; } .pm-gt .row { grid-template-columns:90px 1fr; } .pm-gt .gate { display:none; } .pm-gt .ms.mq { display:none; } }
</style>
"""


def _read(p):
    try:
        return (BASE / p).read_text(encoding='utf-8')
    except Exception:
        return ''


def _e(x) -> str:
    return html.escape(str(x if x is not None else '-'))


def _d(s):
    try:
        return _dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def today_kst() -> _dt.date:
    return (_dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(hours=9)).date()


def load() -> dict:
    try:
        return json.loads(_read('docs/roadmap.json') or '{}')
    except Exception:
        return {}


def _tag(txt, pal):
    fg, bg = pal.get(txt, ('#374151', '#F3F4F6'))
    return f"<span class='pm-tag' style='color:{fg};background:{bg}'>{_e(txt)}</span>"


def _dday(due, today):
    d = _d(due)
    if not d:
        return 'g', '-', ''
    n = (d - today).days
    cls = 'r' if n < 0 else ('o' if n <= 7 else 'g')
    lab = f"D+{-n}" if n < 0 else ('D-Day' if n == 0 else f"D-{n}")
    return cls, lab, d.strftime('%m-%d')


def current_phase(rm: dict, today: _dt.date) -> dict:
    ph = rm.get('phases') or []
    for p in ph:
        if _d(p['start']) <= today <= _d(p['end']):
            return p
    fut = [p for p in ph if _d(p['start']) > today]
    return fut[0] if fut else (ph[-1] if ph else {})


def summary(rm: dict, today: _dt.date) -> dict:
    w = rm.get('wbs') or []
    open_ = [x for x in w if x.get('status') != '완료']
    cur = current_phase(rm, today)
    return {
        'phase': cur,
        'gate_d': (_d(cur.get('end')) - today).days if cur else None,
        'done': sum(x.get('status') == '완료' for x in w), 'total': len(w),
        'chani': sum(x.get('owner') in ('차니',) for x in open_),
        'late': sum((_d(x.get('due')) or today) < today for x in open_),
        'blocked': sum(x.get('status') == '차단' for x in open_),
        'decide': sum(x.get('status') == '대기' for x in rm.get('decisions') or []),
    }


# ── 조각 ────────────────────────────────────────────────────────────────
def hero(rm, sm, ops_line):
    p = sm['phase'] or {}
    gd = sm['gate_d']
    st = [('현재 단계', f"{_e(p.get('id'))} {_e(p.get('name'))}", 'b'),
          ('게이트까지', '-' if gd is None else f"D-{gd}", 'o' if (gd is not None and gd <= 7) else ''),
          ('전체 진행', f"{sm['done']}/{sm['total']}", ''),
          ('차니 대기', f"{sm['chani']}건", 'o' if sm['chani'] else ''),
          ('기한 초과 · 차단', f"{sm['late']} · {sm['blocked']}", 'r' if (sm['late'] or sm['blocked']) else '')]
    cells = ''.join(f"<div class='pm-stat'><div class='l'>{l}</div><div class='v {c}'>{v}</div></div>" for l, v, c in st)
    return (f"<div class='pm-hero'><div class='pm-kick'>🏛️ 경영실 · 2027 마스터 로드맵 · 기준 {_e(rm.get('asof'))}</div>"
            f"<h3>{_e(rm.get('mission'))}</h3><div class='pm-stats'>{cells}</div>"
            f"<div class='fg'><b>최종 완료 조건</b> {_e(rm.get('final_goal'))} &nbsp;·&nbsp; {_e(rm.get('sell'))}</div>"
            f"<div class='ops'>{ops_line}</div></div>")


def sec(no, title, sub=''):
    return f"<div class='pm-sec'><span class='no'>{no}</span><b>{_e(title)}</b><span class='s'>{_e(sub)}</span></div>"


def kpis(rm):
    c = ''.join(f"<div class='pm-card'><div class='nm'>{_e(k['name'])}</div><div class='tg'>{_e(k['target'])}</div>"
                f"<div class='cu'>현재 <b>{_e(k.get('current'))}</b> · {_e(k.get('note'))}</div><div class='bs'>{_e(k.get('basis'))}</div></div>"
                for k in rm.get('kpis') or [])
    return f"<div class='pm-kpis'>{c}</div>"


def gantt(rm, today):
    ph = rm.get('phases') or []
    if not ph:
        return ''
    t0 = min(_d(p['start']) for p in ph).replace(day=1)
    t1 = max(_d(p['end']) for p in ph) + _dt.timedelta(days=1)
    span = (t1 - t0).days

    def x(d):
        return max(0.0, min(100.0, (d - t0).days / span * 100))

    months, m = [], t0
    while m < t1:
        lab = m.strftime('%y.%m') if m.month in (1,) or m == t0 else f"{m.month}월"
        q = '' if m.month in (1, 4, 7, 10) or m == t0 else ' mq'
        months.append(f"<div class='ms{q}' style='left:{x(m):.2f}%'>{lab}</div>")
        m = (m.replace(day=28) + _dt.timedelta(days=4)).replace(day=1)
    head = f"<div class='row h'><div></div><div class='tr'>{''.join(months)}</div><div class='gate'><i>통과 게이트</i></div></div>"
    now = f"<div class='now' style='left:{x(today):.2f}%' title='오늘 {today}'></div>" if t0 <= today <= t1 else ''
    rows = []
    for p in ph:
        s, e = _d(p['start']), _d(p['end'])
        cls = 'done' if e < today else ('cur' if s <= today <= e else 'fut')
        bar = (f"<div class='bar {cls}' style='left:{x(s):.2f}%;width:{max(1.5, x(e + _dt.timedelta(days=1)) - x(s)):.2f}%'"
               f" title='{_e(p['goal'])}'>{_e(p['id'])}</div>")
        rows.append(f"<div class='row'><div class='ph'><b>{_e(p['id'])} {_e(p['name'])}</b><span>{s:%m.%d} – {e:%m.%d}</span></div>"
                    f"<div class='tr'>{bar}{now}</div><div class='gate'>{_e(p['gate'])}</div></div>")
    return f"<div class='pm-gt'>{head}{''.join(rows)}</div>"


def cur_phase_box(rm, sm):
    p = sm['phase'] or {}
    w = [x for x in rm.get('wbs') or [] if x.get('phase') == p.get('id')]
    dn = sum(x.get('status') == '완료' for x in w)
    pct = dn / len(w) * 100 if w else 0
    by = {}
    for x in w:
        if x.get('status') != '완료':
            by[x.get('owner')] = by.get(x.get('owner'), 0) + 1
    own = ' '.join(_tag(f"{k} {v}", {f"{k} {v}": OWN_COLOR.get(k, ('#374151', '#F3F4F6'))}) for k, v in by.items())
    return (f"<div class='pm-cur'><div class='pm-card'><div class='lb'>목표</div><div class='tx'>{_e(p.get('goal'))}</div>"
            f"<div class='lb' style='margin-top:10px'>통과 게이트</div><div class='tx'>{_e(p.get('gate'))}</div></div>"
            f"<div class='pm-card'><div class='lb'>진행률</div><div class='tx'>{dn} / {len(w)} 완료 ({pct:.0f}%)</div>"
            f"<div class='pm-pg'><i style='width:{pct:.1f}%'></i></div>"
            f"<div class='lb' style='margin-top:10px'>남은 일 담당</div><div class='tx'>{own or '없음'}</div></div></div>")


def upcoming(rm, today, days=14):
    w = [x for x in rm.get('wbs') or [] if x.get('status') != '완료'
         and ((_d(x.get('due')) or today + _dt.timedelta(999)) <= today + _dt.timedelta(days) or x.get('status') == '차단')]
    w.sort(key=lambda x: (_d(x.get('due')) or today, 0 if x.get('owner') == '차니' else 1))
    if not w:
        return "<div class='pm-list'><div class='pm-it'><div></div><div class='m'>2주 안에 기한인 일이 없습니다.</div></div></div>"
    out = []
    for x in w:
        cls, lab, md = _dday(x.get('due'), today)
        meta = [f"완료 기준: {_e(x.get('done'))}"]
        if x.get('blocker'):
            meta.append(f"<b style='color:#B91C1C'>선행: {_e(x['blocker'])}</b>")
        if x.get('memo'):
            meta.append(f"<b>메모: {_e(x['memo'])}</b>")
        if x.get('how'):
            meta.append(f"방법: {_e(x['how'])}")
        if x.get('link'):
            meta.append(f"<a href='{_e(x['link'])}' target='_blank'>바로가기 ↗</a>")
        out.append(f"<div class='pm-it'><div class='pm-dd {cls}'>{lab}<small>{md}</small></div><div>"
                   f"<div class='t'>{_e(x.get('task'))}{_tag(x.get('owner'), OWN_COLOR)}{_tag(x.get('status'), ST_COLOR)}"
                   f"<span class='pm-tag' style='color:#6B7280;background:transparent'>WBS {x.get('id')} · {_e(x.get('dept'))}</span></div>"
                   f"<div class='m'>{' &nbsp;·&nbsp; '.join(meta)}</div></div></div>")
    return f"<div class='pm-list'>{''.join(out)}</div>"


def wbs(rm, sm, today):
    cur = (sm['phase'] or {}).get('id')
    blocks = []
    for p in rm.get('phases') or []:
        w = [x for x in rm.get('wbs') or [] if x.get('phase') == p['id']]
        if not w:
            continue
        w.sort(key=lambda x: _d(x.get('due')) or today)
        dn = sum(x.get('status') == '완료' for x in w)
        rows = ''.join(
            f"<tr><td class='n'>{i}</td><td><b>{_e(x.get('task'))}</b><div style='font-size:11.5px;color:#6B7280'>{_e(x.get('done'))}"
            f"{(' · <b>메모</b> ' + _e(x['memo'])) if x.get('memo') else ''}</div></td>"
            f"<td>{_e(x.get('dept'))}</td><td>{_tag(x.get('owner'), OWN_COLOR)}</td>"
            f"<td class='d'>{_e(x.get('due'))[5:]} <span style='color:#6B7280;font-size:11px'>{_dday(x.get('due'), today)[1]}</span></td>"
            f"<td>{_tag(x.get('status'), ST_COLOR)}</td></tr>" for i, x in enumerate(w, 1))
        op = ' open' if p['id'] == cur else ''
        blocks.append(f"<details{op}><summary>{_e(p['id'])} {_e(p['name'])} <span>{_d(p['start']):%m.%d} – {_d(p['end']):%m.%d} · "
                      f"{dn}/{len(w)} 완료 · {_e(p['goal'])}</span></summary>"
                      f"<table><tr><th>No.</th><th>작업 · 완료 기준</th><th>부서</th><th>담당</th><th>기한</th><th>상태</th></tr>{rows}</table></details>")
    return ''.join(blocks)


def dec_risk(rm):
    dr = ''.join(f"<tr><td class='n'>{_e(d['id'])}</td><td><b>{_e(d['title'])}</b><div style='font-size:11.5px;color:#6B7280'>권고: {_e(d['rec'])}"
                 f"{(' · <b>메모</b> ' + _e(d['memo'])) if d.get('memo') else ''}</div></td>"
                 f"<td>{_tag(d.get('status'), ST_COLOR)}</td></tr>" for d in rm.get('decisions') or [])
    lv = {'상': ('#B91C1C', '#FEE2E2'), '중': ('#C2410C', '#FFEDD5'), '하': ('#4B5563', '#F3F4F6')}
    rr = ''.join(f"<tr><td class='n'>{i}</td><td><b>{_e(r['title'])}</b><div style='font-size:11.5px;color:#6B7280'>대응: {_e(r['response'])}</div></td>"
                 f"<td>{_tag(r.get('level'), lv)}</td></tr>" for i, r in enumerate(rm.get('risks') or [], 1))
    dd = (rm.get('decisions') or [{}])[0].get('due', '')
    return (f"<div class='pm-two'><div>{sec('6', '결정 대기', f'차니 · {dd[5:]} 까지 · 아래 ✏️ 결정 대기 탭에서 승인·기각')}"
            f"<div class='pm-box'><table><tr><th>No.</th><th>결정 · Claude 권고</th><th>상태</th></tr>{dr}</table></div></div>"
            f"<div>{sec('7', '리스크', '상위 5')}<div class='pm-box'><table><tr><th>No.</th><th>리스크 · 대응</th><th>수준</th></tr>{rr}</table></div></div></div>")


def foot(rm):
    rh = ''.join(f"<div class='rr'><b>{_e(r.split(' — ')[0])}</b><span>{_e(r.split(' — ', 1)[-1])}</span></div>" for r in rm.get('rhythm') or [])
    return (f"<div class='pm-two' style='margin-top:4px'><div>{sec('8', '운영 리듬')}<div class='pm-box pm-rh'>{rh}</div></div>"
            f"<div>{sec('9', '보류 — 착수 안 함')}<div class='pm-box pm-rh'><div class='rr'><b>조건</b><span>P3 게이트 통과 후 재평가</span></div>"
            + ''.join(f"<div class='rr'><b>{'대상' if i == 0 else ''}</b><span>{_e(t.strip())}</span></div>"
                      for i, t in enumerate(str(rm.get('parked', '')).split(' — ')[0].split('·')))
            + "</div></div></div><div class='pm-foot'>계획 원천 docs/roadmap.json(Claude 가 세션 끝에 갱신) · 상태·기한·메모는 아래 ✏️ 에서 직접 고친다(이력 보존)</div>")


def board_html(rm: dict, today: _dt.date, ops_line: str = '') -> str:
    sm = summary(rm, today)
    p = sm['phase'] or {}
    return (CSS + "<div class='pm'>" + hero(rm, sm, ops_line)
            + sec('1', '목표 지표', '북극성 — 이 숫자가 움직이지 않으면 나머지는 의미 없음') + kpis(rm)
            + sec('2', '대일정', '2026-12 ~ 2027-12 · 빨간 선 = 오늘') + gantt(rm, today)
            + sec('3', f"현재 단계 — {p.get('id', '')} {p.get('name', '')}", f"{p.get('start', '')[5:]} ~ {p.get('end', '')[5:]}") + cur_phase_box(rm, sm)
            + sec('4', '다가오는 2주', '기한순 · 차단 포함 · 차니 항목은 방법·링크') + upcoming(rm, today)
            + sec('5', '상세 일정 (WBS)', '단계별 — 현재 단계만 펼침') + wbs(rm, sm, today)
            + dec_risk(rm)
            + foot(rm)
            + "</div>")


# ── 사이트에서 고친 상태 (2026-12-15 차니 "사이트에서 직접 상태 업데이트") ─────────────────
#   roadmap.json = 계획(Claude 가 세션 끝에 고침) · Supabase gov_items(meta.src=rm2027) = 차니가 화면에서 고친 상태·기한·메모.
#   화면은 json 위에 덮어 그린다(덮어쓴 값이 이긴다). 모든 수정은 gov_audit 트리거가 전/후로 남긴다(앱이 못 지움).
def overrides() -> tuple[dict, str]:
    try:
        import gov
        if not gov.ready():
            return {}, 'Secrets [store] 없음 — 사이트 수정 꺼짐'
        rows = gov._req('GET', 'gov_items', {'select': 'id,status,due,body,meta,updated_at,updated_by',
                                             'meta->>src': f'eq.{SRC}', 'deleted': 'eq.false'}).json()
        return {str((r.get('meta') or {}).get('ref')): r for r in rows}, ''
    except Exception as e:
        return {}, f'수정값 읽기 실패: {str(e)[:100]}'


def apply_overrides(rm: dict, ov: dict) -> dict:
    rm = json.loads(json.dumps(rm))
    for kind, key in (('wbs', 'W'), ('decisions', 'D')):
        for x in rm.get(kind) or []:
            r = ov.get(f"{key}{x['id']}" if key == 'W' else str(x['id']))
            if not r:
                continue
            if r.get('status'):
                x['status'] = r['status']
            if kind == 'wbs' and r.get('due'):
                x['due'] = str(r['due'])[:10]
            if r.get('body'):
                x['memo'] = r['body']
    return rm


def editor(st, rm: dict, ov: dict, actor: str):
    """상태·기한·메모를 표에서 바로 고친다. 바뀐 행만 저장."""
    import pandas as pd
    import gov
    t1, t2, t3 = st.tabs(['작업(WBS)', '결정 대기', '변경 이력'])
    with t1:
        df = pd.DataFrame([{'ref': f"W{x['id']}", '단계': x['phase'], '작업': x['task'], '담당': x['owner'],
                            '기한': _d(x['due']), '상태': x['status'], '메모': x.get('memo', '')} for x in rm.get('wbs') or []])
        ed = st.data_editor(df, key='pm_ed_w', hide_index=True, use_container_width=True, disabled=['ref', '단계', '작업', '담당'],
                            column_config={'ref': st.column_config.TextColumn('No.', width='small'),
                                           '기한': st.column_config.DateColumn('기한', format='YYYY-MM-DD'),
                                           '상태': st.column_config.SelectboxColumn('상태', options=WBS_ST, required=True),
                                           '메모': st.column_config.TextColumn('메모', width='large')})
        if st.button('저장', key='pm_sv_w', type='primary'):
            n = _save(gov, df, ed, ov, actor, with_due=True)
            st.toast(f'{n}건 저장' if n else '바뀐 것 없음')
            if n:
                st.rerun()
    with t2:
        df = pd.DataFrame([{'ref': x['id'], '결정': x['title'], 'Claude 권고': x['rec'], '상태': x['status'],
                            '메모': x.get('memo', '')} for x in rm.get('decisions') or []])
        ed = st.data_editor(df, key='pm_ed_d', hide_index=True, use_container_width=True, disabled=['ref', '결정', 'Claude 권고'],
                            column_config={'ref': st.column_config.TextColumn('No.', width='small'),
                                           '상태': st.column_config.SelectboxColumn('상태', options=DEC_ST, required=True),
                                           '메모': st.column_config.TextColumn('메모', width='large')})
        if st.button('저장', key='pm_sv_d', type='primary'):
            n = _save(gov, df, ed, ov, actor, with_due=False)
            st.toast(f'{n}건 저장' if n else '바뀐 것 없음')
            if n:
                st.rerun()
    with t3:
        try:
            ids = {str(r['id']): k for k, r in ov.items()}
            rows = [a for a in gov.audit(200, 'gov_items') if str(a.get('row_key')) in ids][:15]
            st.markdown('\n'.join(f"- {str(a.get('at'))[:16].replace('T', ' ')} · **{ids[str(a['row_key'])]}** · "
                                   f"{gov.diff(a.get('before'), a.get('after'))} · {a.get('actor', '')}" for a in rows) or '_아직 없음_')
        except Exception as e:
            st.caption(f'`이력 읽기 실패: {str(e)[:100]}`')


def _save(gov, before, after, ov, actor, with_due) -> int:
    n = 0
    for (_, b), (_, a) in zip(before.iterrows(), after.iterrows()):
        due_b, due_a = (b.get('기한'), a.get('기한')) if with_due else (None, None)
        if b['상태'] == a['상태'] and (b['메모'] or '') == (a['메모'] or '') and str(due_b) == str(due_a):
            continue
        cur = ov.get(str(a['ref']))
        row = {'id': cur['id'] if cur else None, 'kind': 'roadmap' if with_due else 'decision',
               'title': str(a.get('작업') or a.get('결정')), 'status': a['상태'], 'body': a['메모'] or '',
               'meta': {'src': SRC, 'ref': str(a['ref'])}}
        if with_due and a.get('기한') is not None and str(a['기한']) != 'NaT':
            row['due'] = _d(str(a['기한']))
        gov.save_item(row, actor)
        n += 1
    return n


def render(st, ops_counts=None, ops_today=None, actor: str = '차니(사이트)'):
    rm = load()
    if not rm:
        st.caption('`docs/roadmap.json 없음 또는 형식 오류`')
        return
    ka, stl = ops_counts or (None, None)
    bits = [f"정답 점검 {'✅' if not ka else f'🔴 {ka}건'}", f"데이터 신선도 {'✅' if not stl else f'🔴 {stl}건 정지'}"]
    try:
        heal = json.loads(_read('results/auto_heal.json') or '{}')
        if heal.get('escalate'):
            bits.append(f"🔴 반복 실패 {', '.join(heal['escalate'])}")
    except Exception:
        pass
    ov, why = overrides()
    rm = apply_overrides(rm, ov)
    last = max((r.get('updated_at') or '' for r in ov.values()), default='')
    edit = f" · 사이트 수정 {len(ov)}건(마지막 {last[:16].replace('T', ' ')} UTC)" if ov else ''
    st.html(board_html(rm, today_kst(), '운영 상태 ' + ' · '.join(bits) + edit))
    with st.expander('✏️ 상태 업데이트 — 완료·진행·기한·메모, 결정 승인·기각', expanded=False):
        if why:
            st.caption(f'`{why}`')
        else:
            editor(st, rm, ov, actor)

    # 운영 기록 — 4개 접기를 탭 하나로(12-15 차니: 하단이 어수선)
    with st.expander('📂 운영 기록 — 최근 변경 · 오늘 운영 · 현황 전문 · 설명서(비공개)', expanded=False):
        a, b, c, d = st.tabs(['🕘 최근 변경', '📟 오늘 운영', '📄 현황 전문', '📘 설명서(비공개)'])
        with a:
            cl = [x for x in _read('docs/changelog.md').splitlines() if x.startswith('- 20')]
            st.markdown('\n'.join(cl[-10:][::-1]) or '_없음_')
        with b:
            if ops_today:
                ops_today()
            else:
                st.caption('_없음_')
        with c:
            st.markdown(_read('docs/현황.md'))
        with d:
            try:
                import ui_home as _UH
                _UH.manual_internal()
            except Exception as e:
                st.caption(f'`설명서 비공개 절 실패: {str(e)[:120]}`')
