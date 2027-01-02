import re

import numpy as np
import pandas as pd
import pytest

import chat_data as D
import chatbot as C


@pytest.mark.parametrize('q,want', [
    ('엔비디아 어때?', ['NVDA']), ('애플 PER 얼마야', ['AAPL']), ('하이닉스 지금 비싸?', ['000660']), ('삼성전자랑 SK하이닉스 중 뭐가 더 싸?', ['005930', '000660']),
    ('SK 어때', ['034730']), ('nvda', ['NVDA']), ('분석 대상 종목 알려줘', []), ('PER 10배 이하 시총 10조 이상', []), ('IT 업종 중 RS 높은 것', []), ('그럼 now all on', [])])
def test_종목_이름을_알아듣는다(q, want):
    assert D.find(q) == want


@pytest.mark.parametrize('q,want', [
    ('PER 10배 이하 시총 10조 이상 보여줘', {('per', '<=', 10.0), ('capw', '>=', 1e13)}),
    ('영업이익 2배 이상 늘어난 미국 대형주', {('op', '>=', 100.0), ('capw', '>=', 1e13)}),
    ('매출 30% 이상 증가한 시총 5,000억 이하 종목', {('rev', '>=', 30.0), ('capw', '<=', 5e11)}),
    ('고점 대비 50% 이상 빠진 우량주', {('hi', '<=', -50.0), ('capw', '>=', 1e13)}), ('고점 대비 10% 이내 종목', {('hi', '>=', -10.0)}),
    ('RS 90 이상 한국 종목', {('RS', '>=', 90.0)}), ('흑자전환한 종목 알려줘', {('turn', '>=', 1.0)})])
def test_말을_조건으로_바꾼다(q, want):
    assert set(D.parse(q)['conds']) == want
    assert D.intent(q, []) == 'screen'


def test_개수와_시장과_기간():
    p = D.parse('1월 상승 예상되는 한국 종목 2개, 미국 종목 1개 골라주세요. 시총 모두 10조 이상')
    assert p['n'] == {'KR': 2, 'US': 1} and p['h'] == 1 and p['month'] == 1
    assert D.parse('흑자전환한 종목')['n']['KR'] == 5                 # '전환한 종목'을 '한 종목'으로 읽었다
    assert D.parse('3개월 들고 갈 미국 주식 추천')['h'] == 3 and D.parse('3개월 들고 갈 미국 주식 추천')['n'] == {'US': 5}
    assert '배당' in D.parse('배당 많이 주는 종목')['miss']


@pytest.mark.parametrize('q', ['RS가 뭐야?', '신고가 종목은 어디서 봐?', '비트코인 추천해줘', '저PER 전략 통했어?', '오늘 강한 테마는?', '환율 지금 얼마야?'])
def test_고르기가_아닌_질문(q):
    assert D.intent(q, []) == ''


def _rows(block):
    return re.findall(r'\]\(\?sym=([^)]+)\)', block['md'])


def test_선별_결과가_조건을_지킨다():
    T, _ = D.table()
    b = D.answer_screen('PER 10배 이하 시총 10조 이상 보여줘', 'screen')
    s = _rows(b)
    assert len(s) == 10 and (T.loc[s].per <= 10).all() and (T.loc[s].per > 0).all() and (T.loc[s].capw >= 1e13).all()
    b = D.answer_screen('1월 상승 예상되는 한국 종목 2개, 미국 종목 1개 골라주세요. 시총 모두 10조 이상', 'pick')
    s = _rows(b)
    assert list(T.loc[s].mk).count('KR') <= 2 and list(T.loc[s].mk).count('US') <= 1 and (T.loc[s].capw >= 1e13).all()
    assert '기본값으로 넣은 조건' in b['md'] and '[조건 통과 후보]' in b['ctx'] and '[과거 확률]' in b['ctx']


def _hist():
    """통과 종목은 60%, 나머지는 40% 오르는 가짜 이력 — 60개월 × 20종목."""
    r = []
    for i in range(24240, 24300):
        for k in range(20):
            hi = k < 10
            r.append(dict(mk='KR', sym=f'{k:06d}', i=i, cap=2e13 if k != 19 else 1e11, RS=90 if hi else 10, hi=-5.0, vol=20.0 + k, per=8.0, op=10.0, rev=1.0, roe=1.0,
                          sm=1.0, sw=70.0, sn=9.0, turn=0, f1=5.0 if (k % 10) < (6 if hi else 4) else -12.0, f3=np.nan, f6=np.nan, f12=np.nan))
    return D.prep(pd.DataFrame(r))


def test_과거_확률을_손계산과_맞춘다():
    p = D.prob([('capw', '>=', 1e13), ('RS', '>=', 80.0)], 'KR', 1, H=_hist(), rate=1300)
    assert p['months'] == 60 and p['obs'] == 600 and p['ok']
    assert p['up'] == pytest.approx(60) and p['base'] == pytest.approx(10 / 19 * 100)      # 시총 조건은 비교 대상에도 건다
    assert p['dn'] == pytest.approx(40)
    assert D.prob([('RS', '>=', 99.0)], 'KR', 1, H=_hist(), rate=1300)['obs'] == 0
    assert not D.prob([('RS', '>=', 80.0)], 'KR', 1, H=_hist().query('i < 24250'), rate=1300)['ok']      # 10개월뿐이면 판단하지 않는다


def test_이력을_못_받으면_확률을_지어내지_않는다(monkeypatch):
    monkeypatch.setattr(D, 'hist', lambda: None)
    b = D.answer_screen('RS 90 이상 한국 종목', 'screen')
    assert '아직 받지 못함' in b['md'] and '과거 상승 비율' not in b['md']


def test_근거_없는_숫자는_지운다():
    src = 'PER 4.84배 · 시총 1,029.5조 원 · 코스피 5,177.80 (2026-12-30)'
    keep, cut = D.check_numbers('- PER은 4.8배입니다 (12월 30일)\n- 목표가는 250,000원입니다\n- 코스피 5,178', src)
    assert '4.8배' in keep and '5,178' in keep and cut == ['- 목표가는 250,000원입니다']


def test_AI가_지어낸_줄은_나가지_않고_표는_남는다(monkeypatch):
    monkeypatch.setattr(C, '_call', lambda *a: ('후보는 아래와 같습니다.\n내년 수익률은 777% 예상입니다.', 'x'))
    a, _ = C.ask('엔비디아 어때?')
    assert '777' not in a and '후보는 아래' in a
    a, m = C.ask('RS 90 이상 한국 종목')
    assert '777' not in a and '| 종목 |' in a and m == C.CALC


def test_AI가_막혀도_계산_결과는_답한다():
    a, m = C.ask('PER 10배 이하 시총 10조 이상 보여줘')
    assert '| 종목 |' in a and m == C.CALC


def test_이어서_묻기():
    h = [('user', '삼성전자랑 SK하이닉스 중 뭐가 더 싸?'), ('assistant', '..')]
    assert D.find(C.resolve('그럼 둘 중 뭐가 더 나아?', h)) == ['005930', '000660']
    assert C.resolve('엔비디아 어때?', h) == '엔비디아 어때?'
    h = [('user', 'PER 10배 이하 한국 종목 보여줘'), ('assistant', '..')]
    assert set(D.parse(C.resolve('거기서 시총 큰 것만 남겨줘', h))['conds']) == {('per', '<=', 10.0), ('capw', '>=', 1e13)}


def test_시황에_지수_이유_환율이_들어간다():
    t = D.market_text()
    for w in ('코스피 ', '원/달러', '외국인 순매수', '신용잔고', '이유(기사 종합)', '강한 업종'):
        assert w in t, w
    assert len(t) < 9000


def test_계산_모듈_판이_맞다():
    assert C.DATA_VERSION == D.VERSION


def test_빈_값은_통과가_아니다():
    d = pd.DataFrame(dict(per=[5.0, np.nan, -1.0]))
    assert list(D._mask(d, [('per', '<=', 10.0)], 'KR')) == [True, False, False]


def test_저PER_전략을_PER_전략으로_알아듣는다():
    """2027-01-02 실제 AI 답 — '저PER 전략 통했어?'에 'PER 가 포함된 전략은 찾아볼 수 없습니다'."""
    assert C._is_low('PER 0~5배') and C._is_low('PER 순위 10~20%') and not C._is_low('PER 20~25배') and not C._is_low('PER 순위 90~100%')


def test_권유_문장과_내부_이름을_지운다():
    assert C.tidy('상승 여력이 높은 후보를 안내합니다. 안랩은 RS 99입니다.') == '안랩은 RS 99입니다.'
    assert C.tidy('RS는 상대강도입니다.\n[탭 안내]\n🔍 종목 분석 탭입니다.') == 'RS는 상대강도입니다.\n🔍 종목 분석 탭입니다.'
    assert C.tidy('한국은 살 수 있지만 미국은 살 수 없습니다.\n코스피는 5주선 위입니다.') == '코스피는 5주선 위입니다.'
    assert C.tidy('대출 투자는 권하지 않습니다.') == '대출 투자는 권하지 않습니다.'
    assert '[🔍 지수/종목 분석]' in C.tidy('[🔍 지수/종목 분석] 탭을 보세요.')


def test_표가_있는데_자료가_없다고_하지_않는다(monkeypatch):
    monkeypatch.setattr(C, '_call', lambda *a: ('사이트 자료에 없습니다.', 'x'))
    a, _ = C.ask('3개월 들고 갈 미국 주식 추천해줘')
    assert '자료에 없습니다' not in a and '| 종목 |' in a


def test_AI가_막히면_종목_숫자라도_준다():
    a, m = C.ask('엔비디아 어때?')
    assert 'NVDA' in a and '고점 대비' in a and m.startswith('AI 없이')


def test_지수_기준선_이름은_원자료를_따른다():
    """2027-01-02 — 미국 200일선을 '5주선'이라고 적었다."""
    import live_data
    ix = live_data.plan()['index']
    t = D.gate_txt(['KR', 'US'])
    for k in ix:
        assert f"{ix[k]['lbl']}({ix[k]['ma200']:,.0f})" in t


def test_견주는_결론은_코드가_낸다():
    """2027-01-02 실제 AI 답 — 영업익 +632% 가 +783% 보다 앞선다고 적었다."""
    T, _ = D.table()
    a, m = C.ask('삼성전자랑 SK하이닉스 중 실적 어디가 좋아?')
    w = T.loc[['005930', '000660']].op.idxmax()
    assert m == C.CALC and f"영업이익 증가율이 높은 종목: **{T.loc[w, 'name']}**" in a
    a, _ = C.ask('네이버랑 카카오 중 덜 위험한 건?')
    v = T.loc[['035420', '035720']].vol.dropna()
    if len(v) < 2:                       # 이력 파일이 없는 환경 — 변동성은 이력에서 온다
        assert '| 종목 |' in a and '변동성이 낮은 종목' not in a
        return
    w = v.idxmin()
    assert f"변동성이 낮은 종목: **{T.loc[w, 'name']}**" in a or '차이 거의 없음' in a


def test_파는_규칙_비교와_전략_조건을_그대로_옮긴다(monkeypatch):
    t = """[연구실 전략] x
주의: 매년 초 고른 검사에서는 지수에 못 미쳤다. y
[파는 규칙 비교] 한국, 조건 1개 — 고점 대비 -20%: CAGR 3.6% · MDD -58.7% / 52주 보유: CAGR 4.4% · MDD -59.4%
[파는 규칙 비교] 미국, 조건 1개 — 고점 대비 -20%: CAGR 10.4% · MDD -28.3% / 52주 보유: CAGR 9.6% · MDD -36.9%
한국 수익률과 낙폭을 함께 본 순위(둘 다)
1위: 유가 40주 평균 상회 시 신규 매수 중단 | 시총 작은 순 · 20종목 · 26주 보유 | CAGR 22.8% · MDD -7.0% | 2016년부터, 같은 기간 지수 CAGR 11.5% · MDD -46.0%"""
    monkeypatch.setattr(C, '_lab_ctx', lambda q: t)
    b = C.lab_block('고점 대비 -20% 손절이 나아 52주 보유가 나아?')
    assert '한국: 연 수익률은 **52주 보유** 쪽이 높고' in b['lead'] and '미국: 연 수익률은 **고점 대비 -20%** 쪽이 높고' in b['lead']
    b = C.lab_block('수익률 좋고 낙폭 작은 전략 뭐야?')
    assert '유가 40주 평균 상회 시' in b['md'] and '못 미쳤습니다' in b['lead'] and '연 수익률 22.8%' in b['md']


def test_사도_되냐는_질문엔_사실만_답한다():
    a, m = C.ask('지금 주식 사도 되는 장이야?')
    assert m == C.CALC and '5주선' in a and '200일선' in a and '자료에 없습니다' not in a and '국면' in a
    assert D.answer_timing('오늘 코스피 왜 빠졌어?') == {} and D.answer_timing('대출받아서 투자해도 될까?') == {}


def test_이력이_없으면_통과_0종목이라고_하지_않는다(monkeypatch):
    T, meta = D.table()
    monkeypatch.setattr(D, 'table', lambda: (T.assign(vol=np.nan, volq=np.nan), meta))
    monkeypatch.setattr(D, 'hist', lambda: None)
    b = D.answer_screen('안정적인 대형주 하나만 골라줘', 'pick')
    assert '통과한 종목이 없습니다' not in b['lead'] and '적용 못 한 조건' in b['md'] and '변동성' in b['md']
