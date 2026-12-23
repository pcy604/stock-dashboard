"""영어 화면(i18n) — 사전 정합성, 금액 환산, 한국어 화면 무변경."""
import json
import os
import re
from pathlib import Path

import pytest

import i18n as I

D = json.loads((Path(I.__file__).parent / 'locales' / 'en.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('ko, en', [
    ('9,056억', '₩905.6bn'), ('25.4조', '₩25.4tn'), ('1,234억원', '₩123.4bn'),
])
def test_money(ko, en):
    out = I.tr(ko, 'en')
    assert out.lstrip('₩') == en.lstrip('₩'), out


def test_dictionary_shape():
    """숫자 자리·{} 자리·태그가 원문과 맞는지, 번역문에 한글이 남지 않았는지."""
    bad = []
    for k, v in D.items():
        ph = set(re.findall(r'\{[1-9]\}', v))
        idx = [int(x) for x in re.findall(r'#([1-9])', v)]
        if len(ph) != k.count('{}') or (idx and max(idx) > k.count('#')):
            bad.append(k)
        if any(t not in v for t in re.findall('<[A-Z]>', k)) or re.search('[가-힣]', v):
            bad.append(k)
    assert not bad, bad[:5]


def test_number_count():
    """번역문이 숫자를 빠뜨리거나 더하지 않는다(#차전지처럼 이름 속 숫자는 예외)."""
    bad = [k for k, v in D.items() if '차전지' not in k and not re.match('#차 ', k)
           and k.count('#') != len(re.findall('#[1-9]?', v))]
    assert not bad, bad[:5]


def test_no_advice_wording():
    """매수 권유로 읽히는 표현을 쓰지 않는다(부정문·면책 문구는 예외)."""
    bad = [v for v in D.values() if re.search(r'\b(buy now|top picks?|strong buy|must[- ]buy|buy zone|we recommend)\b', v, re.I)]
    assert not bad, bad[:5]


def test_disclaimers_keep_negation():
    for k, v in D.items():
        if '투자 권유가 아' in k:
            assert re.search(r'\bnot\b', v, re.I), k


def test_korean_is_untouched():
    s = '코스피 5,223.44 · 신용잔고 25.4조'
    assert I.tr(s, 'ko') == s


def test_unknown_stays_korean():
    assert I.tr('사전에 없는 문장입니다', 'en') == '사전에 없는 문장입니다'


def test_number_order():
    assert I.tr('지수 5주선 이탈 시 현금 50% (2번 연속 회복 시 복귀)', 'en') == \
        'cash 50% when the index breaks its 5-week MA (back after 2 consecutive recoveries)'


def test_month_and_percentile(monkeypatch):
    assert I.tr('12월', 'en') == 'Dec'
    monkeypatch.setattr(I, 'lang', lambda: 'en')
    assert I.pct('10분위') == '10th pct'


def test_dates_and_company_names():
    assert I.tr('2026년', 'en') == '2026' and I.tr('2026년 11월 3일', 'en') == 'Nov 3, 2026'
    assert I.tr('월 1.2%', 'en') == '1.2% a month' and I.tr('월 07:00', 'en') == 'Mon 07:00'
    assert I.tr('한솔케미칼', 'en') == 'Hansol Chemical'
    assert I.tr('대상', 'en') == 'Universe' and I.company('대상', 'en') == 'Daesang'      # 낱말과 회사 이름이 같은 경우


def test_company_names_file():
    n = json.load(open(os.path.join(I.ROOT, 'locales', 'names_en.json'), encoding='utf-8'))
    assert len(n) > 2500 and not [v for v in n.values() if I.HAN.search(v)]


def test_plus_sign_is_not_a_list():
    """'+10%·+20%에 25%씩' 을 쪼개 'add 25% each' 를 가운데 끼우던 오역(2026-12-23)."""
    assert I.tr('첫 매수 50% → +10%·+20%에 25%씩 불타기.', 'en') == 'First entry 50%, then add 25% each at +10% and +20%.'
    assert I.HAN.search(I.tr('모르는 말 +3%에 조금씩 사기', 'en'))


def test_us_stock_page_phrases():
    """미국 종목 화면(2026-12-23 실사이트에서 확인) — 주식 수를 주(week)로, 달을 숫자로 읽지 않는다."""
    T = lambda s: I.tr(s, 'en')
    assert T('12 · 674,356주') == '12 · 674,356 shares' and T('52주') == '52 wk'
    assert T('유의한 달: 10월, 12월') == 'significant months: Oct, Dec' and T('유의한 달: 10월') == 'significant months: Oct'
    assert T('강함 ↗') == 'Strong ↗'
    r = I.tr_html('<b>▶ 상승 추세</b> (52주 고점 대비 −10% 이내 + 200일선 위) / 조정 (그 사이) / 하락 추세 (52주 고점 대비 −20% 이하 또는 200일선 아래)', 'en')
    assert not I.HAN.search(r) and 'within −10% of the 52-wk high' in r and '−20% or more from the 52-wk high' in r


def test_markdown_bold_links_and_escapes():
    """마크다운 원문 — 굵게(**)·링크·\\$ 이스케이프가 있어도 찾고, 기호는 그대로 남긴다."""
    M = lambda s: I.tr_md(s, 'en')
    assert M('**👥 주요 고객(매출처)**') == '**👥 Major customers**'
    assert M('**공식 공시·IR**: [🌐 홈페이지/IR](https://a.b/c)  ·  [👤 EDGAR Form4(내부자)](https://x.y)') == \
        '**Official filings & IR**: [🌐 Website/IR](https://a.b/c)  ·  [👤 EDGAR Form4 (insiders)](https://x.y)'
    assert M('✅ 검산: 부문 매출 합 = 연결 매출 \\$479B (차이 +0.0%)') == '✅ Check: sum of segments = consolidated revenue \\$479B (difference +0.0%)'
    r = M('**2021.12~2026.12 주가 +93%** = P/E +38% × 이익(TTM 순이익) +40% → 주된 동력 **이익 증가** · 월간 변화 상관 0.94')
    assert not I.HAN.search(r) and r.startswith('**2021.12~2026.12 price +93%** = P/E +38%') and '**earnings growth**' in r
    assert M('**없는말임** 그리고 [홈페이지/IR](u)') == '**없는말임** 그리고 [홈페이지/IR](u)'      # 반만 바꾸지 않는다


def test_dashboard_reloads_old_module():
    src = open(os.path.join(I.ROOT, 'dashboard.py'), encoding='utf-8').read()
    assert int(re.search(r'^_I18N_REQ = (\d+)', src, re.M).group(1)) == I.VERSION


def test_new_module_replaces_old_hooks():
    """배포로 새 모듈이 오면 옛 모듈이 걸어 둔 고리를 갈아 끼운다 — 겹겹이 쌓지도, 옛것을 남기지도 않는다."""
    import importlib.util
    import streamlit.delta_generator as DG
    keep = {n: getattr(DG.DeltaGenerator, n) for n in ('selectbox', 'radio')}, DG._enqueue_message
    mods = []
    for i in range(2):
        sp = importlib.util.spec_from_file_location(f'i18n_copy{i}', os.path.join(I.ROOT, 'i18n.py'))
        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); m.install(); mods.append(m)
        assert DG._enqueue_message.__globals__ is vars(m)
        assert DG.DeltaGenerator.selectbox.__closure__ and m._bare(DG.DeltaGenerator.selectbox, 'f')[1]
    I.install()
    base = I._bare(DG._enqueue_message, 'orig')
    assert base[1] and DG._enqueue_message.__globals__ is vars(I)
    raw = DG._enqueue_message.__closure__[DG._enqueue_message.__code__.co_freevars.index('orig')].cell_contents
    assert not getattr(raw, '_i18n', None), '고리가 겹겹이 쌓였다'
