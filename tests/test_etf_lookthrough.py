"""🧺 ETF 룩스루 — 가중 평균·커버리지·정규화 (2026-12-07 차니 요구).

여기서 지키는 것: **없는 데이터를 0 으로 치지 않는다.** 구성 종목 중 우리 패널에 없는 것,
값이 빈 것은 분모에서 빼고, 얼마나 뺐는지를 결과에 적는다. 그래야 "RS 72" 가 거짓이 아니다.
"""
import numpy as np
import pandas as pd

import etf_lookthrough as LT


def _base():
    """common_metrics.build() 모양의 작은 표 — index = 코드."""
    return pd.DataFrame({
        '종목': ['가', '나', '다', '라'],
        'RS': [90.0, 70.0, 50.0, np.nan],
        '1개월(%)': [10.0, 0.0, -5.0, 1.0],
        '52주고점대비(%)': [-1.0, -20.0, -3.0, -50.0],
        '매출YoY(%)': [30.0, 10.0, np.nan, 5.0],
        '영업익YoY(%)': [40.0, 20.0, 0.0, 0.0],
        '_ey': [0.05, 0.02, -0.01, 0.10],          # 이익수익률 = 1/PER (적자면 음수)
    }, index=['A', 'B', 'C', 'D'])


def test_symbol_normalisation():
    assert LT.norm_sym('005930.KS') == '005930'
    assert LT.norm_sym('5930') == '005930'          # 야후가 앞 0 을 떨어뜨리는 일이 있다
    assert LT.norm_sym(' aapl ') == 'AAPL'
    assert LT.norm_sym('BRK-B') == 'BRK-B'


def test_weighted_mean_uses_only_matched_weight():
    h = [dict(sym='A', name='가', w=60.0), dict(sym='Z', name='없는것', w=40.0)]
    lt = LT.lookthrough(h, _base())
    assert lt['받은비중'] == 100.0 and lt['맞춘비중'] == 60.0 and lt['맞춘종목'] == 1
    # Z 를 0 으로 치면 RS 가 54 로 내려간다 — 그러면 안 된다
    assert lt['지표']['RS']['값'] == 90.0


def test_missing_values_leave_the_denominator():
    """D 의 RS 는 빈값이다 — RS 평균에서 D 의 비중을 빼야 한다(0 으로 치면 안 된다)."""
    h = [dict(sym='A', name='가', w=50.0), dict(sym='D', name='라', w=50.0)]
    lt = LT.lookthrough(h, _base())
    assert lt['지표']['RS']['값'] == 90.0          # A 만
    assert lt['지표']['RS']['비중'] == 50.0        # 그 사실을 적는다
    assert lt['지표']['1개월(%)']['값'] == 5.5     # 둘 다 있다 → (10×50 + 1×50)/100
    assert lt['지표']['1개월(%)']['비중'] == 100.0


def test_portfolio_per_is_inverse_of_weighted_earnings_yield():
    """포트폴리오 PER 은 PER 의 평균이 아니다 — 이익수익률을 더해 뒤집는다."""
    h = [dict(sym='A', name='가', w=50.0), dict(sym='B', name='나', w=50.0)]
    lt = LT.lookthrough(h, _base())
    assert lt['PER'] == round(1 / (0.05 * 0.5 + 0.02 * 0.5), 1)     # = 28.6
    # PER 의 단순 평균((20+50)/2 = 35)과 다르다. 그게 핵심이다.
    assert lt['PER'] != 35.0


def test_loss_maker_pulls_portfolio_per_the_right_way():
    """적자(이익수익률 음수)가 섞이면 합계가 작아져 PER 이 커진다. 합계가 0 이하면 PER 은 '-'."""
    h = [dict(sym='A', name='가', w=50.0), dict(sym='C', name='다', w=50.0)]
    lt = LT.lookthrough(h, _base())
    assert lt['PER'] == round(1 / (0.05 * 0.5 - 0.01 * 0.5), 1)     # = 50.0
    h2 = [dict(sym='C', name='다', w=100.0)]
    assert LT.lookthrough(h2, _base())['PER'] is None               # 전체가 적자 → 숫자를 만들지 않는다


def test_near_high_share_is_a_weight_not_a_count():
    """'신고가 근처' 는 종목 수가 아니라 **비중**이다 — 1%짜리 신고가가 40%짜리와 같을 수 없다."""
    h = [dict(sym='A', name='가', w=70.0),     # -1% → 근처
         dict(sym='C', name='다', w=10.0),     # -3% → 근처
         dict(sym='B', name='나', w=20.0)]     # -20% → 아님
    lt = LT.lookthrough(h, _base())
    assert lt['신고가비중'] == 80.0
    assert lt['신고가종목'] == 2


def test_empty_and_degenerate_inputs_do_not_raise():
    assert LT.lookthrough([], _base())['n'] == 0
    assert LT.lookthrough([dict(sym='A', name='가', w=0.0)], _base())['n'] == 0
    out = LT.lookthrough([dict(sym='A', name='가', w=50.0)], pd.DataFrame())
    assert out['맞춘비중'] == 0.0 and out['지표'] == {}


def test_caption_says_what_was_dropped():
    h = [dict(sym='A', name='가', w=60.0), dict(sym='Z', name='없는것', w=40.0)]
    c = LT.caption(LT.lookthrough(h, _base()))
    assert '40.0%p' in c and '분모에서 뺐' in c
    assert '상위' in c                      # ETF 전체가 아니라는 사실을 반드시 적는다


def test_mean_cols_match_the_common_table():
    """공통 열 정의를 여기서 또 만들지 않는다(CLAUDE.md 표 표준)."""
    import common_metrics as CM
    for c in LT.MEAN_COLS:
        assert c in CM.COMMON, c


# ── 그리기 — 가짜 st 로 직접 본다 (dashboard.py 를 못 불러서 안 본다는 변명을 없앤다) ──
class _Col:
    def __init__(self, log):
        self.log = log

    def metric(self, label, value, help=None):
        self.log.append(('metric', label, value, help))


class _Cfg:
    def NumberColumn(self, label, format=None):
        return ('num', label, format)


class _FakeSt:
    def __init__(self):
        self.log = []
        self.column_config = _Cfg()

    def caption(self, t):
        self.log.append(('caption', t))

    def markdown(self, t):
        self.log.append(('markdown', t))

    def columns(self, n):
        return [_Col(self.log) for _ in range(n)]

    def dataframe(self, df, **kw):
        self.log.append(('dataframe', len(df), kw))


def _render(h, base=None):
    st = _FakeSt()
    LT.render(st, LT.lookthrough(h, _base() if base is None else base), 'XYZ',
              src='s', asof='2026-12-07', tsrc=lambda *a, **k: None)
    return st


def test_render_shows_six_cells_and_never_formats_none():
    """값이 빈 지표가 있어도 터지지 않고 '-' 로 나와야 한다."""
    st = _render([dict(sym='D', name='라', w=100.0)])     # D 는 RS·매출YoY 가 빈값
    mets = {m[1]: m[2] for m in st.log if m[0] == 'metric'}
    assert len(mets) == 6
    assert mets['RS'] == '-'
    assert mets['1개월'] == '+1.0%'
    assert mets['PER'] == '10.0배'                        # 1/0.10


def test_render_per_is_dash_when_the_basket_loses_money():
    st = _render([dict(sym='C', name='다', w=100.0)])
    assert {m[1]: m[2] for m in st.log if m[0] == 'metric'}['PER'] == '-'


def test_render_says_it_is_only_the_top_holdings():
    st = _render([dict(sym='A', name='가', w=60.0), dict(sym='Z', name='없는것', w=40.0)])
    caps = ' '.join(t for k, t in [(l[0], l[1]) for l in st.log if l[0] == 'caption'])
    assert '상위' in caps and '분모에서 뺐' in caps


def test_render_bails_out_cleanly_when_nothing_matched():
    st = _render([dict(sym='Z', name='없는것', w=100.0)])
    assert not [m for m in st.log if m[0] == 'metric']
    assert any('패널에 없어' in l[1] for l in st.log if l[0] == 'caption')


def test_render_near_high_line_is_weight_based():
    st = _render([dict(sym='A', name='가', w=70.0), dict(sym='B', name='나', w=30.0)])
    line = next(l[1] for l in st.log if l[0] == 'caption' and '신고가' in l[1])
    assert '70%' in line and '비중 기준' in line
