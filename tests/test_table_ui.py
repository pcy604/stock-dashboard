"""table_ui 규칙 고정 — 색·숫자 해석·필터 재매핑 (2026-10-15).

규칙이 조용히 바뀌면 화면은 멀쩡해 보이면서 뜻이 뒤집힌다(초록이 '좋음'이 아닌 열을 칠하는 등).
그래서 '무엇을 칠하고 무엇을 안 칠하는가'를 테스트로 박아 둔다."""
import math
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import table_ui as T  # noqa: E402


def test_parse_strings():
    assert T._parse('+12.3%') == 12.3
    assert T._parse('✅ +61%') == 61
    assert T._parse('$-19M') == -19e6                 # 부호가 통화 기호 뒤
    assert T._parse('$-1.14B') < T._parse('$144M')    # 단위가 섞여도 크기 순 유지
    assert T._parse('1.2조') > T._parse('3,456억')
    assert math.isnan(T._parse('2026-03-31'))         # 날짜는 숫자가 아니다
    assert math.isnan(T._parse('-'))
    assert math.isnan(T._parse('흑자전환'))


def test_signed_vs_level_columns():
    df = pd.DataFrame({
        '수익률': [5, -3, 10, 2], 'PER': [-5, 10, 30, 12], '시총($B)': [1, 2, 3, 4],
        '위닝점수': [50, 60, 70, 80], '코드': ['1', '2', '3', '4'], 'OPM': [5, 6, 7, 8],
        '상위1% 의존': [10, 50, 80, 30], 'RS (L)': [70, 80, 90, 99]})
    plan = T.color_plan(df)
    assert '수익률' in plan and 'OPM' in plan          # 부호에 뜻이 있다(OPM 은 음수 없어도)
    for c in ('PER', '시총($B)', '위닝점수', '코드', '상위1% 의존', 'RS (L)'):
        assert c not in plan, c                        # 수준·위험·식별자는 칠하지 않는다


def test_progress_columns_are_not_colored():
    """⚠️ 2026-12-24 — 진척도를 성적처럼 칠했다(연구실 측정 진행 표, 실측: 100% 가 짙은 초록).

    `%` 가 이름에 있다는 이유로 `_SIGNED` 에 걸렸다. CLAUDE.md 2026-10-15:
    색은 **부호에 뜻이 있는 열만**. 진행률·덮음률은 부호가 없다 — 0% 도 100% 도 성적이 아니다.
    """
    df = pd.DataFrame({'진행(%)': [100.0, 50.0, 0.0, 12.5],
                       '덮음률(%)': [0.0, 42.0, 80.0, 99.0],
                       '커버리지(%)': [44.0, 10.0, 90.0, 1.0],
                       'CAGR(%)': [12.0, -3.0, 5.0, 0.4]})
    plan = T.color_plan(df)
    for c in ('진행(%)', '덮음률(%)', '커버리지(%)'):
        assert c not in plan, f'{c} 를 칠하고 있다 — 진척도는 성적이 아니다'
    assert 'CAGR(%)' in plan, '성적 열까지 꺼 버리면 안 된다'


def test_centers():
    df = pd.DataFrame({'승률': [40, 60, 55, 30], 'RS13': [0.8, 1.2, 1.5, 0.9], '손익비': [0.5, 2, 3, 1.1]})
    plan = T.color_plan(df)
    assert plan['승률'][0] == 50 and plan['RS13'][0] == 1 and plan['손익비'][0] == 1


def test_colors_green_red_and_intensity():
    assert 'rgba(22,163,74' in T._bg(5, 10)          # + 초록
    assert 'rgba(220,38,38' in T._bg(-5, 10)         # − 빨강
    a = lambda s: float(s.rsplit(',', 1)[1].rstrip(')'))
    assert a(T._bg(9, 10)) > a(T._bg(2, 10))          # 클수록 진하다
    assert T._bg(0, 10) == '' and T._bg(float('nan'), 10) == ''


def test_word_columns_only_short_verdicts():
    df = pd.DataFrame({'판정': ['흑자전환', '적자전환', '-', '흑전'],
                       '설명': ['실적이 개선되는 구간을 찾는 규칙입니다'] * 4})
    plan = T.color_plan(df)
    assert '판정' in plan and '설명' not in plan       # 문장 속 '개선'은 판정이 아니다


def test_no_filter_popover_anywhere():
    """2026-12-06 차니 — 표 위 '🔎 필터·정렬' 팝오버 폐지. 걸러내기는 표 안(AgGrid 열 머리글 필터)에서만.
    다시 st.popover 로 표 위에 붙이면 여기서 잡는다."""
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / 'table_ui.py').read_text(encoding='utf-8')
    assert 'st.popover' not in src and '_filter_ui' not in src
    assert 'AG_LOCALE' in src and T.AG_LOCALE['greaterThanOrEqual'] == '이상'   # 필터 창은 한글


# ── 2026-10-24 디자인 재점검 ─────────────────────────────────────
def test_fit_height_no_blank_row():
    """5행 표 = 머리행 31 + 5×31 + 테두리 2 — 35px 가정으로 빈 행이 생기던 사고 재발 방지(크로미움 실측값)."""
    import table_ui as t
    assert t.fit_height(5) == 31 + 5 * 31 + 2
    assert t.fit_height(0) == t.fit_height(1)          # 빈 표도 한 줄 자리


def test_split_note_keeps_all_text():
    import table_ui as t
    long = ('표본 21개월 — 분위가 불안정하다. 자본(잔액) 기준. 월말 시가총액 ÷ 그 시점 TTM. '
            '⚠️ 증자·자사주로 주식수가 크게 변한 종목은 과거 멀티플이 왜곡된다. ⚠️ **10분위는 바닥이 아니다** — 분모가 줄면 하단도 뚫린다. '
            '환산주가는 최근 TTM 이 유지된다면의 가정이다.')
    assert len(long) > t.NOTE_MAX
    head, rest = t.split_note(long)
    assert rest and len(head) <= t.NOTE_MAX
    assert (head + ' ' + rest).replace(' ', '') .startswith(long.replace(' ', '')[:20])
    assert len(head.replace(' ', '')) + len(rest.replace(' ', '')) >= len(long.replace(' ', '')) - 3   # 글자를 버리지 않는다
    short = '짧은 설명.'
    assert t.split_note(short) == (short, '')


def test_footer_folds_long_source_but_keeps_both_ends():
    """⚠️ 2026-12-24 — 출처 줄이 176자까지 통으로 깔렸다(연구실 실측 11줄 중 2줄).

    `_caption_patch` 가 `출처` 로 시작하는 캡션을 접기에서 빼 두었기 때문이다(법적 문구와 묶임).
    CLAUDE.md 2026-10-19 가 요구하는 **출처와 마지막 갱신은 화면에 남고**, 열 정의만 접혀야 한다.
    """
    import table_ui as t

    class _St:
        def __init__(self): self.cap, self.md, self.session_state = [], [], {}
        def caption(self, s, **k): self.cap.append(s)
        def markdown(self, s, **k): self.md.append(s)
    long_src = ('research/exhaustive_search.py (GitHub Actions research-exhaustive · 2시간마다)'
                ' · 유효 = 매도 30건 이상 · 자리표 제외 · 개수 = 칸 · 단위 %')
    st = _St()
    t._footer(st, long_src, '2026-12-24 07:44 UTC')
    assert not st.cap and len(st.md) == 1, '긴 출처 줄이 접히지 않았다'
    html = st.md[0]
    vis = html.split('<details>')[0]
    assert '출처:' in vis, '출처가 접혀 버렸다'
    assert '2026-12-24 07:44 UTC' in vis, '마지막 갱신이 접혀 버렸다 — CLAUDE.md 위반'
    import re as _re
    assert len(_re.sub('<[^>]+>', '', vis)) <= t.NOTE_MAX
    assert '유효 = 매도 30건 이상' in html, '열 정의를 버렸다 — 삭제가 아니라 이동이다'

    st2 = _St()                                   # 짧으면 평소대로 한 줄
    t._footer(st2, 'results/x.json', '2026-12-24')
    assert st2.cap == ['출처: results/x.json · 마지막 갱신: 2026-12-24'] and not st2.md

    st3 = _St()                                   # 안 주면 '⚠️ 미지정'(일부러)
    t._footer(st3, None, None)
    assert st3.cap == ['출처: ⚠️ 미지정 · 마지막 갱신: 미상']


def test_split_note_cuts_at_middot_not_midphrase():
    """⚠️ 2026-12-24 — `·` 로 끊어 읽는 캡션을 **토막 중간**에서 잘랐다(연구실 측정 조건 배너, 실측).

    `2026-12-07` 과 `(12.8년)` 사이가 갈라져 미국 구간의 연수가 접힌 쪽으로 넘어갔다.
    docstring 은 `·` 에서 자른다고 적혀 있었지만 **marks 목록에 `·` 가 없었다.**
    """
    import table_ui as t
    banner = ('📏 **측정 조건 고정** — 계획표 US p4(옛 p3 는 보관본) · KR p5(옛 p3 는 보관본) · '
              '측정 구간 🇰🇷 한국 2004-08-16 ~ 2026-12-07 (22.3년) · '
              '🇺🇸 미국 2014-03-01 ~ 2026-12-07 (12.8년) · 종료일은 전 조합 동일 · '
              '데이터 지문 US `0e04` · 실행 20회')
    assert len(banner) > t.NOTE_MAX
    head, rest = t.split_note(banner)
    assert rest, '접히지 않았다'
    assert head.endswith('(12.8년)'), f'`·` 경계가 아닌 곳에서 잘렸다: …{head[-24:]!r}'
    assert rest.lstrip(' ·').startswith('종료일은'), f'나머지가 토막 중간에서 시작한다: {rest[:24]!r}'
    #   글자를 버리지 않는다 — 삭제가 아니라 이동이다
    assert len(head.replace(' ', '')) + len(rest.replace(' ', '')) >= \
        len(banner.replace(' ', '')) - 3
    #   문장 부호가 있으면 '첫 문장만' 규칙이 그대로여야 한다(`·` 가 그걸 밀어내면 안 된다)
    sent = '첫 문장이 여기서 끝난다. ' + '뒤 문장 · 또 하나 · ' * 12
    h2, r2 = t.split_note(sent)
    assert h2.startswith('첫 문장이 여기서 끝난다.') and len(h2) <= t.NOTE_MAX and r2


def test_auto_widths_fit_container_text_first():
    """반쪽 칸에 글 많은 표(부문·주요제품)가 넘쳐 오른쪽 숫자 열이 잘리던 사고(2026-10-24 TSLA) —
    자리를 넘으면 글 열만 줄이고 숫자 열 폭은 그대로."""
    import pandas as pd, table_ui as t
    df = pd.DataFrame({'No.': [1, 2], '사업부문': ['Automotive', 'Energy Generation And Storage'],
                       '주요제품': ['Electric vehicles (sales, leasing), regulatory credits and services', 'Energy storage'],
                       '매출($B)': [25.2, 2.9], '부문 GPM(%)': [18.0, 33.1]})
    wide = t.auto_widths(df, {}, None)
    fit = t.auto_widths(df, {}, 560)
    assert t.total_width(fit) <= 560 < t.total_width(wide)
    for c in ('매출($B)', '부문 GPM(%)', 'No.'):
        assert fit[c]['width'] == wide[c]['width']
    assert fit['주요제품']['width'] < wide['주요제품']['width']


# ── AgGrid 경로 (2026-11-04) — 화면 없이 확인할 수 있는 부분 ──
def test_grid_frame_colors_travel_with_rows():
    import table_ui as T
    df = pd.DataFrame({'No.': [1, 2, 3], '종목': ['가', '나', '다'], '1개월(%)': [10.0, -20.0, None], '시총(억원)': [1.0, 2.0, 3.0]})
    data, bgs = T.grid_frame(df)
    assert list(bgs) == ['1개월(%)'], bgs                    # 수준 열(시총)은 칠하지 않는다 — st.dataframe 경로와 같은 규칙
    col = data[bgs['1개월(%)']]
    assert col[0].startswith('rgba(22,163,74') and col[1].startswith('rgba(220,38,38') and col[2] == ''
    assert not T.grid_frame(df, color=False)[1]


def test_grid_fmt_spec():
    import table_ui as T
    assert T._fmt_spec({'type_config': {'format': '%,.1f'}}) == (1, True)
    assert T._fmt_spec({'type_config': {'format': '%d'}}) == (0, False)
    assert T._fmt_spec({'type_config': {'format': 'localized'}}) == (None, True)
    assert T._fmt_spec(None) == (None, True)


def test_grid_constants_do_not_shadow_table_heights():
    import table_ui as T
    assert (T.HEAD_PX, T.ROW_PX) == (31, 31)                   # 그리드 상수가 기존 표 높이를 바꾸지 않는다


def test_grid_fmt_full_keeps_sign_and_suffix():
    import table_ui as T
    f = T._fmt_full({'type_config': {'format': '%+.1f'}})
    assert (f['dp'], f['plus'], f['pre'], f['suf']) == (1, True, '', '')
    f = T._fmt_full({'type_config': {'format': '%.0f%%'}})
    assert (f['dp'], f['plus'], f['suf']) == (0, False, '%')
    assert T._fmt_full({'type_config': {'format': '%,d'}})['comma'] is True
    assert T._fmt_full(None)['dp'] is None


def test_grid_frame_dates_as_text():
    import pandas as pd
    import table_ui as T
    data, _ = T.grid_frame(pd.DataFrame({'날짜': pd.to_datetime(['2026-11-05'])}), color=False)
    assert data['날짜'].tolist() == ['2026-11-05']


def test_dashboard_requires_current_table_ui():
    """대시보드가 요구하는 table_ui 버전 = 현재 버전. 낮으면 클라우드가 옛 모듈을 계속 쓴다(2026-11-05 실화면)."""
    import re
    from pathlib import Path
    import table_ui as T
    src = (Path(__file__).resolve().parents[1] / 'dashboard.py').read_text(encoding='utf-8')
    req = int(re.search(r'^_TUI_REQ = (\d+)', src, re.M).group(1))
    assert req == T.API_VERSION


def test_time_desc_latest_on_top():
    """B2 정렬 표준 — 시계열 표는 최신이 위, '연도' 문자열은 정수로, 합계 행이 섞이면 그대로."""
    import pandas as pd
    import table_ui as T
    d, _, _ = T.normalize(pd.DataFrame({'연도': ['2023', '2024', '2025'], '전략(%)': [1.0, 2.0, 3.0]}))
    out = T.time_desc(d)
    assert out['연도'].tolist() == [2025, 2024, 2023] and out['No.'].tolist() == [1, 2, 3] and out['전략(%)'].tolist() == [3.0, 2.0, 1.0]
    d2, _, _ = T.normalize(pd.DataFrame({'연도': ['2023', '2024', '평균'], 'x': [1, 2, 3]}))
    assert T.time_desc(d2)['연도'].tolist() == ['2023', '2024', '평균']
    d3, _, _ = T.normalize(pd.DataFrame({'업종': ['A', 'B', 'C'], '연도': [1, 2, 3]}))
    assert T.time_desc(d3)['업종'].tolist() == ['A', 'B', 'C']          # 첫 데이터 열이 시간 열이 아니면 그대로


def test_보유_중인_행은_확정된_행과_다른_색이다():
    """2027-01-02 차니 — 아직 팔지 않은 종목의 수익률은 확정 수익률과 색으로 구분한다. 진하기는 그대로다."""
    for v in (30, -30):
        a, b = T._bg(v, 50), T.live_bg(T._bg(v, 50))
        assert a != b and a.rsplit(',', 1)[1] == b.rsplit(',', 1)[1]
    assert T.live_bg('') == ''
