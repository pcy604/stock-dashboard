"""수급 카드 — 투자자별 20거래일 추이 (2026-12-15 차니 3p).

"외국인, 기관, 개인 각각 차트로 표현해서 (최근 5거래일 혹은 20거래일쯤으로)
해당 기간 동안의 추이와 기간 합계로 표현하는 건 어떻게 생각해?"

글자 줄('외국인 -2.5조 · 기관 +0.1조 · 개인 +1.6조')은 **오늘 하루**만 말한다.
수급에서 알고 싶은 것은 '며칠째인가' 다 — 외국인이 20일 내내 팔았는지, 오늘만 팔았는지.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote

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
        bars[who] = [float(x) for x in re.findall(r"height='([\d.]+)'", unquote(row))]   # 막대는 data URI 안에 있다
    # 마지막 날: 외국인 -27,500 · 기관 +8,250 · 개인 +19,250 → 막대 길이도 같은 비로
    f, g, p = bars['외국인'][-1], bars['기관'][-1], bars['개인'][-1]
    assert abs(g / f - 8250 / 27500) < 0.02, (f, g)
    assert abs(p / f - 19250 / 27500) < 0.02, (f, p)


def test_each_strip_states_todays_number_not_the_period_sum():
    """오른쪽 숫자는 **마지막 거래일**이다 (2026-12-16 차니).

    전에는 20일 합계였다. 쇼츠 컷③ 실물에서 카드가 '외국인 -6.8조'(20일)라 말하고
    자막이 '2.8조원을 팔았습니다'(당일)라 말했다 — 둘 다 맞지만 한 화면에 있으면
    어느 쪽이 오늘인지 알 수 없다. 오늘 시황이니 오늘 숫자를 크게 둔다.
    """
    h = U._flow_chart(IV, 20)
    got = {}
    for row in re.findall(r"<div class='hm-flow'>.*?</div>", h, re.S):
        who = re.search(r"class='w'>(.*?)<", row).group(1)
        got[who] = re.search(r"class='t'>(.*?)</span>\s*</div>", row, re.S).group(1)
    ser = U._flow_series(IV, 20)
    last = ser[-1][1]
    for who in ('외국인', '기관', '개인'):
        sign = '-' if (last.get(who) or 0) < 0 else '+'
        assert sign in got[who], f'{who}: 마지막 거래일({last.get(who)}) 부호와 다르다 — {got[who]}'
        # 20일 합계와 부호가 같아도 **값**이 다르면 합계를 쓰고 있지 않다는 뜻
        tot = sum((a.get(who) or 0) for _, a in ser)
        if abs(abs(tot) - abs(last.get(who) or 0)) > 1:
            assert U._sgn(tot, U._jo(tot)) != got[who], f'{who}: 아직 기간 합계를 쓴다'
    assert '20거래일' in h and '하루' in h and '기간 합계' not in h


def test_the_chart_says_which_investors_are_missing():
    """원천(네이버)이 주는 것은 세 주체뿐이라 날마다 합이 0 이 안 된다. 그걸 숨기지 않는다.

    2026-12-16 — 전에는 범례가 '기타법인 제외' 라고만 적고 끝이었다. 이제 남는 몫을
    **'기타(잔차)' 로 실제 보여 준다**(접기 안).
    """
    h = U._flow_chart(IV, 20)
    assert '기타' in h, f'남는 몫이 어디 있는지 범례가 말하지 않는다 — {h[-200:]}'
    assert all(w in h for w in ('개인', '외국인', '기관'))


def test_the_residual_is_shown_and_is_not_called_other_corporations():
    """잔차는 보여 주되 **이름을 단정하지 않는다** (2026-12-16 #2).

    12-16 실측: 코스피 개인 -2,021 + 외국인 -9,365 + 기관 +2,145 = -9,241 → 잔차 +9,241억.
    같은 날 코스닥 잔차는 +78억이다. 코스닥 쪽 크기는 기타법인다운데 코스피 쪽은 아니다 —
    네이버의 '기관' 이 기관계인지 확인할 길이 이 API 에는 없다. 그래서 '기타법인' 이
    아니라 '기타(잔차)' 라고 쓴다.
    """
    fl = dict(summary={'KOSPI': {'date': '2026-11-25', 'd1': -100.0, 'd5': -500.0, 'd20': -900.0}},
              today={'KOSPI': {'개인': -2021.0, '외국인': -9365.0, '기관': 2145.0, '기타': 9241.0}},
              investor=IV, asof='2026-11-25')
    h = U.flow_box(fl)
    assert '기타(잔차)' in h, '잔차를 보여 주지 않는다'
    assert '기타법인' not in h, '잔차를 기타법인이라고 단정했다'
    assert '+9,241억' in h, h[:400]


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

def test_the_sealed_snapshot_wins_over_an_intraday_reading():
    """단일 정본이 있으면 **그 값이 이긴다** (2026-12-16 #2 — 세 화면이 세 숫자를 말했다).

    `fl['today']` 는 12:58 에 읽은 장중 잠정치(-8,617억), 스냅샷은 마감 확정치(-9,365억)다.
    카드는 확정치를 말해야 한다. 그리고 이 선택은 **인자로 들어온 스냅샷**이 정하지,
    레포에 파일이 있느냐가 정하지 않는다.
    """
    fl = dict(summary={'KOSPI': {'date': '2026-11-25', 'd1': -8617.0, 'd5': -500.0, 'd20': -900.0}},
              today={'KOSPI': {'개인': 7173.0, '외국인': -8617.0, '기관': 1444.0}},
              investor=IV, asof='2026-11-25')
    snap = dict(sealed=True, flow={'KOSPI': dict(date='2026-11-25', 개인=-2021.0,
                                                 외국인=-9365.0, 기관=2145.0, 기타=9241.0,
                                                 prov=False)})
    h = U.flow_box(fl, snap)
    assert '-9,365억' in h, h[:400]
    assert '-8,617억' not in h.split('5일')[0], '장중 잠정치가 남아 있다'


def test_a_provisional_snapshot_does_not_overwrite_anything():
    """마감 전에 만든 스냅샷(prov)은 **덮지 않는다** — 잠정치로 잠정치를 가릴 이유가 없다."""
    fl = dict(summary={'KOSPI': {'date': '2026-11-25', 'd1': -8617.0, 'd5': -500.0, 'd20': -900.0}},
              today={'KOSPI': {'개인': 7173.0, '외국인': -8617.0, '기관': 1444.0}},
              investor=IV, asof='2026-11-25')
    snap = dict(sealed=False, flow={'KOSPI': dict(date='2026-11-25', 외국인=-9365.0, prov=True)})
    h = U.flow_box(fl, snap)
    assert '-8,617억' in h, h[:400]
