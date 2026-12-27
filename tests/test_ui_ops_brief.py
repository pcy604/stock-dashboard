# -*- coding: utf-8 -*-
"""경영실 리포트(2026-12-24) — 쉬운 말 한 장. 원천은 roadmap.json 하나."""
import copy
import datetime as dt

import ui_office as U
import ui_ops_brief as R

RM = U.load()
T = dt.date(2026, 12, 24)
PERF = {'asof': '2026-12-24', 'ytd': {'pct': -0.8, 'base_date': '2026-12-07', 'asof': '2026-12-23'}, 'sleeves': {'KR': {'n': 9}, 'US': {'n': 0}}}
REP = {'daily': {'date': '2026-12-23', 'depts': [{'name': '미디어본부', 'text': 'SNS 7일 발행 0건 · 승인 대기 초안 40건'}],
                 'issues': [{'key': 'bot:norun', 'level': '중대', 'title': '주문 봇 실행 기록 없음', 'detail': 'x'},
                            {'key': 'z', 'level': '주의', 'title': '가벼운 것'}]}}


def test_open_items_have_plain_words():
    for w in RM['wbs']:
        if w['status'] != '완료':
            assert w.get('plain') and w.get('why'), f"WBS {w['id']} 에 plain·why 가 없다"
    assert all(p.get('plain') and p.get('plain_goal') and p.get('plain_gate') for p in RM['phases'])


def test_every_open_item_shown_once_and_done_hidden():
    h = R.report_html(RM, PERF, REP, T)
    dec, mine, jobs = R.split(RM)
    assert len(mine) + len(jobs) == sum(w['status'] != '완료' for w in RM['wbs'])
    for w in mine + jobs:
        assert R._title(w) in h
    rm = U.apply_overrides(RM, {'W11': {'status': '완료'}})          # 사이트에서 완료로 바꾸면 할 일에서 빠지고 끝난 일로 간다
    assert '유튜브' not in R.my_todo(*R.split(rm)[:2], T) and '유튜브 자동 업로드 연결' in R.done_list(rm)


def test_lead_priority():
    rm = copy.deepcopy(RM)
    assert '유튜브' in R.lead(rm, T) and '급하게 하실 일은 없습니다' in R.lead(rm, T)
    assert '이번 주' in R.lead(rm, dt.date(2027, 1, 5))
    assert '기한이 지난' in R.lead(rm, dt.date(2027, 1, 11))
    rm['decisions'][0]['status'] = '대기'
    assert '결정해 주실 일이 1건' in R.lead(rm, T)


def test_numbers_and_missing_are_honest():
    h = R.goals(PERF, REP)
    assert '-0.8%' in h and '12월 23일 종가' in h and '9종목' in h and '7일간 0건' in h and '40건' in h
    e = R.goals({}, {})
    assert e.count('측정 전') == 3 and '%<' not in e


def test_alerts_only_critical_with_recovery_note():
    h = R.alerts(REP, T, PERF)
    assert '12월 24일에 다시 돈 것을 확인' in h and '가벼운 것' not in h and '1건 있습니다' in h
    assert '다시 돈' not in R.alerts(REP, T, {'asof': '2026-12-23'})


def test_renders_any_day():
    for d in (T, dt.date(2027, 5, 1), dt.date(2028, 2, 1)):
        assert '2027년 계획' in R.report_html(RM, {}, {}, d)


# ── 날짜별 기록 ──────────────────────────────────────────────────────────
def test_done_items_have_date():
    for w in RM['wbs']:
        if w['status'] == '완료' and w['id'] not in (0, 3, 23):          # 셋은 끝난 날을 적어 두지 않았다
            assert R._d(w.get('done_at')), f"WBS {w['id']} 완료일(done_at) 없음"
    h = R.done_list(RM)
    assert '12월 24일 완료' in h and h.count('완료일 기록 없음') == 3


def test_done_on_site_gets_date():
    rm = U.apply_overrides(RM, {'W11': {'status': '완료', 'updated_at': '2027-01-04T16:00:00+00:00'}})   # KST 1-05
    assert next(x for x in rm['wbs'] if x['id'] == 11)['done_at'] == '2027-01-05'


def test_diary_files_are_plain():
    import re
    days = R.diary_days()
    assert dt.date(2026, 12, 24) in days
    for d, r in days.items():
        j = r.get('d')
        if j:
            assert j['date'] == d.isoformat() and j['summary'] and (j['done'] or j['decided'])
            for t in [j['summary'], *j['done'], *j['decided'], *j.get('doing', [])]:
                assert not re.search(r'`|PR ?#?\d|\.py|\.json|WBS|[\d,]+원', t), (d, t)


def test_diary_page_plain_raw_and_empty():
    days = R.diary_days()
    h = R.diary_html(days, dt.date(2026, 12, 24), T)
    assert '한 일' in h and '정한 것' in h and '제주항공' in h and '그 주에 있었던 일' in h
    old = R.diary_html(days, dt.date(2026, 12, 14), T)
    assert '쉬운 말 정리가 없는 날' in old and '작업 기록 원문' in old
    assert '남긴 기록이 없습니다' in R.diary_html(days, dt.date(2026, 1, 1), T)
    o = {T: {'o': {'generated': '2026-12-24 19:05', 'left': [{'t': '<b>x', 'owner': '차니', 'due': None, 'status': '진행'}],
                   'trades': [{'name': '가', 'side': '매수'}], 'grave': []}}}
    h = R.diary_html(o, T, T)
    assert '&lt;b&gt;x' in h and '매수 가' in h and '진행 중' in h


def test_diary_date_picker_changes_day():
    from streamlit.testing.v1 import AppTest

    def app():
        import streamlit as st
        import ui_ops_brief
        ui_ops_brief.render_diary(st)
    at = AppTest.from_function(app).run()
    assert not at.exception and at.date_input[0].value in R.diary_days()
    at.date_input[0].set_value(dt.date(2026, 12, 14)).run()
    assert not at.exception
    assert any('2026년 12월 14일(월)' in str(x.proto) for x in at.get('html'))
