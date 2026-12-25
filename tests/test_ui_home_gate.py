"""이번 주 시장 신호 — 판정 근거는 **끝난 주** 주봉 (2026-12-22 차니: 금요일 장이 끝나야 정해지는 값).

12-22(화) 다시 만들어진 계획표가 월요일 종가를 '12-25 주봉'으로 담았고, 화면이 그대로 그려 점검기가 빨개졌다."""
import re

import ui_home as U

MID = {'made': '2026-12-22', 'index': {'KR': dict(last=5290.30, ma200=5132.50, ok=True, date='2026-12-25'),
                                       'KQ': dict(last=759.20, ma200=726.90, ok=True, date='2026-12-25')}}
DONE = {'코스피': dict(close=5150.48, ma=5048.40, week='2026-12-18'), '코스닥': dict(close=746.92, ma=704.17, week='2026-12-18')}


def test_midweek_plan_does_not_become_the_basis():
    g = U.gate(MID, DONE)
    assert [(r['last'], r['ma'], r['date']) for r in g['rows']] == [(5150.48, 5048.40, '2026-12-18'), (746.92, 704.17, '2026-12-18')]
    assert g['tone'] == 'g' and not g['conflict']          # 숫자만 다르고 판정이 같으면 경고하지 않는다


def test_conflict_only_when_the_verdict_differs():
    g = U.gate(MID, dict(DONE, 코스피=dict(close=5000, ma=5048.40, week='2026-12-18')))
    assert g['conflict'] == ['코스피'] and g['tone'] == 'y' and g['rows'][0]['rule_ok'] is False


def test_older_plan_is_not_a_conflict():
    """금 15:50 리포트 ~ 토 18:23 계획표 사이 — 계획표가 한 주 전 것이면 판정이 달라도 정상이다."""
    old = {'index': {k: dict(v, date='2026-12-11', last=1, ma200=2) for k, v in MID['index'].items()}}
    g = U.gate(old, DONE)
    assert not g['conflict'] and g['tone'] == 'g'


def test_falls_back_to_plan_without_report():
    assert U.gate(MID)['rows'][0]['last'] == 5290.30 and U.gate({}, DONE)['tone'] == 'g' and U.gate({})['tone'] == 'k'


def test_hero_tells_conflict_and_finished_week(monkeypatch):
    out = []
    monkeypatch.setattr(U, '_html', out.append)
    U.hero(U.gate(MID, DONE), {'코스피': dict(close=5173.41, gap=1.3)}, today='2026-12-22')
    assert '확정 12-18 주봉 5,150.48' in out[0] and '진행 중' not in out[0].split('</style>')[1] and '계획표 판정과' not in out[0]
    U.hero(U.gate(MID, dict(DONE, 코스피=dict(close=5000, ma=5048.40, week='2026-12-18'))), {}, today='2026-12-22')
    assert '계획표 판정과 다름(코스피)' in out[1]


def test_rate_axis_rounds_outward_to_fives():
    assert U.rate_axis([7.5, 91]) == (5, 95) and U.rate_axis([40, 60]) == (35, 65) and U.rate_axis([0, 100]) == (0, 100)
    lo, hi = U.rate_axis([50])
    assert lo < 50 < hi


def test_two_column_rank_keeps_tags_in_tooltip():
    h = U._rank_two([dict(name=f'종목{i}', sym=str(i), ret=1.0, tag='거래대금 3위', young=True) for i in range(8)], 'tag')
    assert '--rows:4' in h and "title='종목0 · 거래대금 3위 · 상장 1년 미만'" in h and '<em>' not in h
    assert len(re.findall("class='hm-row'", h)) == 8


def test_card_says_paused_while_the_bot_does_not_buy():
    """2026-12-25 — 봇은 매수를 멈췄는데 화면은 지수만 보고 '신규 매수 가능'이라고 했다."""
    g = U.gate(MID, DONE, paused='x')
    assert g['head'] == '자동매매 매수 중지 — 코스피·코스닥 모두 주봉 5주선 위' and g['tone'] == 'k' and g['paused']
    half = U.gate(MID, dict(DONE, 코스피=dict(close=5000, ma=5048.40, week='2026-12-18')), paused='x')
    assert half['head'].endswith('코스닥만 주봉 5주선 위')
    assert U.gate({}, None, paused='x')['tone'] == 'k' and not U.gate({}, None, paused='x')['paused']
