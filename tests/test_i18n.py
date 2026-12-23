"""영어 화면(i18n) — 사전 정합성, 금액 환산, 한국어 화면 무변경."""
import json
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
