"""수급 카드 — 투자자별 20거래일 추이 (2026-12-15 차니 3p).

"외국인, 기관, 개인 각각 차트로 표현해서 (최근 5거래일 혹은 20거래일쯤으로)
해당 기간 동안의 추이와 기간 합계로 표현하는 건 어떻게 생각해?"

글자 줄('외국인 -2.5조 · 기관 +0.1조 · 개인 +1.6조')은 **오늘 하루**만 말한다.
수급에서 알고 싶은 것은 '며칠째인가' 다 — 외국인이 20일 내내 팔았는지, 오늘만 팔았는지.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ui_home as U                                    # noqa: E402

IV = {
    'KOSPI':  [{'date': f'2026-11-{d:02d}', '외국인': -1000 * d, '기관': 300 * d, '개인': 700 * d}
               for d in range(1, 26)],
    'KOSDAQ': [{'date': f'2026-11-{d:02d}', '외국인': -100 * d, '기관': 30 * d, '개인': 70 * d}
               for d in range(1, 26)],
}


def test_series_sums_both_markets_and_keeps_the_last_20_days():
    ser = U._flow_series(IV, 20)
    assert len(ser) == 20
    assert ser[0][0] == '2026-11-06' and ser[-1][0] == '2026-11-25', ser[0][0]
    # 코스피 + 코스닥 합산
    assert ser[-1][1]['외국인'] == -1000 * 25 + -100 * 25


def test_the_three_strips_share_one_scale():
    """각자 최대값에 맞춰 늘리면 '기관이 외국인만큼 샀다' 로 보인다 — 실제로는 한 자릿수 차이다.
    눈금이 다른 그림을 나란히 놓으면 그림이 거짓말을 한다."""
    h = U._flow_chart(IV, 20)
    bars = {}
    for row in re.findall(r"<div class='hm-flow'>.*?</div>", h, re.S):
        who = re.search(r"class='w'>(.*?)<", row).group(1)
        bars[who] = [float(x) for x in re.findall(r"height='([\d.]+)'", row)]
    # 마지막 날: 외국인 -27,500 · 기관 +8,250 · 개인 +19,250 → 막대 길이도 같은 비로
    f, g, p = bars['외국인'][-1], bars['기관'][-1], bars['개인'][-1]
    assert abs(g / f - 8250 / 27500) < 0.02, (f, g)
    assert abs(p / f - 19250 / 27500) < 0.02, (f, p)


def test_each_strip_states_its_period_total():
    h = U._flow_chart(IV, 20)
    tot = {}
    for row in re.findall(r"<div class='hm-flow'>.*?</div>", h, re.S):
        who = re.search(r"class='w'>(.*?)<", row).group(1)
        tot[who] = re.search(r"class='t'>(.*?)</span>\s*</div>", row, re.S).group(1)
    assert '-' in tot['외국인'] and '+' in tot['기관'] and '+' in tot['개인'], tot
    assert '20거래일' in h and '기간 합계' in h


def test_the_chart_says_which_investors_are_missing():
    """원천(네이버)이 주는 것은 세 주체뿐이라 날마다 합이 0 이 안 된다. 그걸 숨기지 않는다."""
    assert '기타법인 제외' in U._flow_chart(IV, 20)


def test_no_chart_without_enough_days_and_the_old_rows_come_back():
    assert U._flow_chart({'KOSPI': IV['KOSPI'][:3]}, 20) == ''
    fl = dict(summary={'KOSPI': {'date': '2026-11-25', 'd1': -100.0, 'd5': -500.0, 'd20': -900.0}},
              today={}, investor={}, asof='2026-11-25')
    h = U.flow_box(fl)
    assert 'hm-flow' not in h and '코스피' in h, '추이가 없는 판에서는 옛 글자 줄이 본문이어야 한다'


def test_the_market_split_is_still_reachable():
    """시장별 숫자를 없앤 게 아니라 접기로 내렸다 — 코스닥 수급은 따로 본다."""
    fl = dict(summary={'KOSPI': {'date': '2026-11-25', 'd1': -100.0, 'd5': -500.0, 'd20': -900.0},
                       'KOSDAQ': {'date': '2026-11-25', 'd1': -10.0, 'd5': -50.0, 'd20': -90.0}},
              today={}, investor=IV, asof='2026-11-25')
    h = U.flow_box(fl)
    assert 'hm-flow' in h and '코스피 · 코스닥 따로 보기' in h and '코스닥' in h
