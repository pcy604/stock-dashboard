# -*- coding: utf-8 -*-
"""경영실 리포트(2026-12-24) — 쉬운 말 한 장. 원천은 roadmap.json 하나."""
import copy
import datetime as dt

import ui_office as U
import ui_report as R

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
    rm = U.apply_overrides(RM, {'W11': {'status': '완료'}})          # 사이트에서 완료로 바꾸면 사라진다
    assert '유튜브 자동 업로드 연결' not in R.report_html(rm, PERF, REP, T)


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
