"""정답 점검 — 단일 스냅샷(results/kr_snapshot.json) 6문항이 **실제로 무는지** 본다.

CLAUDE.md: "새 산출물을 만들면 질문을 같이 추가한다. 실패를 끄려고 기준을 낮추지 말 것."
질문만 추가하고 끝내면 그게 장식인지 알 수 없다 — 2026-12-16 에 실제로 난 사고 다섯 가지를
그대로 재현해, 멀쩡한 스냅샷은 통과하고 **사고 난 스냅샷은 하나하나 걸리는지** 확인한다.
"""
import copy
import json
import os
import shutil
import sys

import pytest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, 'tools'))
import known_answers as KA                                        # noqa: E402

AREA = '단일 스냅샷'

#  멀쩡한 12-16 스냅샷(실측값 — 코스피 5,039.69 는 12-15 5,010.04 대비 +0.59%).
GOOD = {
    'version': 1, 'asof': '2026-12-16', 'sealed': True,
    'indices': {
        '코스피': dict(sym='^KS11', date='2026-12-16', close=5039.69,
                    prev_close=5010.04, prev_date='2026-12-15', d1=0.59, from_52w_high=-44.71),
        '코스닥': dict(sym='^KQ11', date='2026-12-16', close=732.52,
                    prev_close=740.52, prev_date='2026-12-15', d1=-1.08, from_52w_high=-40.26),
    },
    'flow': {
        'KOSPI': dict(date='2026-12-16', 개인=-2021.0, 외국인=-9365.0, 기관=2145.0,
                      기타=9241.0, prov=False, src='naver:close'),
        'KOSDAQ': dict(date='2026-12-16', 개인=3601.0, 외국인=-3144.0, 기관=-535.0,
                       기타=78.0, prov=False, src='naver:close'),
    },
    'breadth': dict(up=445, down=800, flat=46, universe=1291,
                    up_pct=34.5, down_pct=62.0, flat_pct=3.6, denom='universe'),
    'hilo': {
        'daily': dict(n=7, n_intraday=9, n_reversed=2, universe=1291, asof='2026-12-16',
                      top=[dict(name='삼현', sym='437730', ret=12.4),
                           dict(name='케이엔솔', sym='396470', ret=3.1)]),
        'weekly': dict(week='2026-12-11', nh=35, nl=23, asof='2026-12-15',
                       in_progress_week='2026-12-18'),
    },
}


#  거래일 달력의 원천 — 코스피 수급 날짜(tools/kr_index.trading_days 와 같은 원천).
#  12-13·12-14 는 주말, 12-15·12-16 이 거래일. '12-16 앞은 12-15' 를 여기서 안다.
FLOW = {'investor': {'KOSPI': [{'date': d} for d in
                               ('2026-12-10', '2026-12-11', '2026-12-15', '2026-12-16')]}}


def _run(tmp_path, snap, question_has, flow=FLOW):
    """스냅샷 하나를 tmp 에 깔고, 질문에 `question_has` 가 든 점검 하나를 돌린다."""
    os.makedirs(tmp_path / 'results', exist_ok=True)
    (tmp_path / 'results' / 'kr_snapshot.json').write_text(
        json.dumps(snap, ensure_ascii=False), encoding='utf-8')
    (tmp_path / 'results' / 'kr_flow.json').write_text(
        json.dumps(flow, ensure_ascii=False), encoding='utf-8')
    #  52주 고점 질문의 별도 원천 — 진짜 파일을 그대로 놓는다
    os.makedirs(tmp_path / 'data' / 'research', exist_ok=True)
    shutil.copy(os.path.join(BASE, 'data', 'research', 'macro_long_px.parquet'), tmp_path / 'data' / 'research')
    hit = [(q, fn) for a, q, fn in KA.CHECKS if a == AREA and question_has in q]
    assert len(hit) == 1, f'{question_has!r} 로 걸리는 질문이 {len(hit)}개'
    old, KA.BASE = KA.BASE, str(tmp_path)
    try:
        return hit[0][1]()
    finally:
        KA.BASE = old


QUESTIONS = ['지수 d1', '100%', '종가 52주 신고가', '미래 날짜', '마감 확정치', '1년치 최고']


def test_the_six_snapshot_questions_are_registered():
    """질문이 실제로 등록돼 있어야 한다 — 파일에 적어만 두면 돌지 않는다."""
    qs = [q for a, q, _ in KA.CHECKS if a == AREA]
    assert len(qs) == 6, qs
    for frag in QUESTIONS:
        assert any(frag in q for q in qs), (frag, qs)


@pytest.mark.parametrize('frag', QUESTIONS)
def test_a_sound_snapshot_passes_every_question(tmp_path, frag):
    ok, msg = _run(tmp_path, copy.deepcopy(GOOD), frag)
    assert ok, (frag, msg)


def test_a_day_shifted_previous_close_is_caught(tmp_path):
    """12-16 사고 — 야후의 12-15 봉이 비어 전일이 12-12 로 밀렸다(+0.59% → -1.78%)."""
    bad = copy.deepcopy(GOOD)
    bad['indices']['코스피'].update(prev_close=5131.0, prev_date='2026-12-12', d1=-1.78)
    ok, msg = _run(tmp_path, bad, '지수 d1')
    assert not ok and '코스피' in msg, msg


def test_arithmetic_alone_does_not_satisfy_the_question(tmp_path):
    """⚠️ 12-16 사고는 **산수가 맞았다**(5,039.69 / 5,131.00 - 1 = -1.78%).

    틀린 것은 분모의 날짜다. 거래일 달력이 없으면 이 점검은 그 사실을 못 본다 —
    못 보면 '달력 없음' 이라고 적지, 통과시키는 척하지 않는다.
    """
    bad = copy.deepcopy(GOOD)
    bad['indices']['코스피'].update(prev_close=5131.0, prev_date='2026-12-12', d1=-1.78)
    ok, msg = _run(tmp_path, bad, '지수 d1', flow={})
    assert ok and '달력 없음' in msg, msg       # 달력이 없으면 산수만 본다 — 그렇다고 적는다


def test_a_change_without_a_previous_day_is_caught(tmp_path):
    """전일 종가를 모르는데 등락률만 있는 것 — '무엇 대비' 가 없는 숫자다."""
    bad = copy.deepcopy(GOOD)
    bad['indices']['코스닥'].update(prev_close=None, prev_date=None)
    ok, msg = _run(tmp_path, bad, '지수 d1')
    assert not ok and '코스닥' in msg, msg


def test_breadth_on_two_different_denominators_is_caught(tmp_path):
    """12-16 사고 — 대시보드 상승 34%(분모 전 종목) · 시황 하락 64%(분모 상승+하락)."""
    bad = copy.deepcopy(GOOD)
    bad['breadth'].update(up_pct=35.7, down_pct=64.3, flat_pct=3.6)   # 보합을 뺀 비율
    ok, msg = _run(tmp_path, bad, '100%')
    assert not ok, msg


def test_a_plunging_stock_in_the_closing_new_highs_is_caught(tmp_path):
    """12-16 사고 — '52주 신고가 9종' 에 안랩(-10.9%)·라온시큐어(-13.4%)."""
    bad = copy.deepcopy(GOOD)
    bad['hilo']['daily']['top'].append(dict(name='안랩', sym='053800', ret=-10.9))
    ok, msg = _run(tmp_path, bad, '종가 52주 신고가')
    assert not ok and '안랩' in msg, msg


def test_a_future_week_label_is_caught(tmp_path):
    """12-16 사고 — 주간 차트 오른쪽 끝이 2026-12-18(아직 오지 않은 금요일)."""
    bad = copy.deepcopy(GOOD)
    bad['hilo']['weekly'].update(week='2026-12-18', in_progress_week=None)
    ok, msg = _run(tmp_path, bad, '미래 날짜')
    assert not ok and '2026-12-18' in msg, msg


def test_a_week_label_that_is_not_a_friday_is_caught(tmp_path):
    """주차 라벨은 그 주 금요일이다 — 12-14 는 월요일이다(쇼츠 6컷 사고)."""
    bad = copy.deepcopy(GOOD)
    bad['hilo']['weekly'].update(week='2026-12-14', in_progress_week=None)
    ok, msg = _run(tmp_path, bad, '미래 날짜')
    assert not ok and '금요일이 아니다' in msg, msg


def test_an_intraday_provisional_flow_is_caught(tmp_path):
    """12-16 사고 — 대시보드가 12:58 에 읽은 장중 잠정치(-8,617억)를 마감인 양 썼다."""
    bad = copy.deepcopy(GOOD)
    bad['flow']['KOSPI'].update(prov=True, 외국인=-8617.0, 기관=1444.0, 기타=0.0, 개인=7173.0)
    ok, msg = _run(tmp_path, bad, '마감 확정치')
    assert not ok and 'KOSPI' in msg, msg


def test_investors_that_do_not_cancel_out_are_caught(tmp_path):
    """개인+외국인+기관+기타 는 정의상 0 이다 — 아니면 한 주체가 빠졌거나 시장이 섞였다."""
    bad = copy.deepcopy(GOOD)
    bad['flow']['KOSDAQ']['기타'] = 0.0          # 잔차를 안 채운 상태
    ok, msg = _run(tmp_path, bad, '마감 확정치')
    assert not ok and 'KOSDAQ' in msg, msg


@pytest.mark.parametrize('wrong', [-28.98, None])
def test_a_half_year_high_called_52w_is_caught(tmp_path, wrong):
    """12-22 사고 — 약 110일치 최고를 52주 고점이라 불렀다. 빈칸도 통과시키지 않는다."""
    bad = copy.deepcopy(GOOD)
    bad['indices']['코스피']['from_52w_high'] = wrong
    ok, msg = _run(tmp_path, bad, '1년치 최고')
    assert not ok and '코스피' in msg, msg
