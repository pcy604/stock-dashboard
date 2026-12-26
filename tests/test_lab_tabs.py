"""연구실 세 탭(팩터별 보기 · 직접 돌리기 · 종목 심층 분석) — 2026-12-25 정리."""
import ast
import re
from pathlib import Path

import ui_quant as Q

ROOT = Path(__file__).resolve().parents[1]


def test_매도가_적으면_이겼다고_하지_않는다():
    S = {'CAGR': 9.8, 'BM_CAGR': 8.7, 'MDD': -39.2, 'BM_MDD': -46.2}
    for n in (None, 0, 29):
        t = Q._verdict(dict(S, 매도건수=n), '코스피')
        assert '판단 보류' in t and '✅' not in t and '높고' not in t
    assert '✅' in Q._verdict(dict(S, 매도건수=30), '코스피')


def test_굵은_글씨_기호가_글자로_보이지_않는다():
    #   `**무엇을 — **` 처럼 닫는 별표 앞이 빈칸이면 굵게가 안 되고 별표가 그대로 보인다
    assert not re.search(r'\*\*[^*\n]*— \*\*', (ROOT / 'ui_winners.py').read_text(encoding='utf-8'))


def test_표가_제목보다_먼저_나오지_않는다():
    s = (ROOT / 'ui_winners.py').read_text(encoding='utf-8')
    assert 't1 = t2' not in s
    r = s[s.index('def render('):]
    pos = [r.index(x) for x in ('크게 오른 종목")', '산 시점', '오르기 전의 특징', '보유 중 하락 폭')]
    assert pos == sorted(pos)


def test_캐시_함수는_열쇠를_무시하지_않는다():
    """streamlit 캐시는 이름이 `_` 로 시작하는 인자를 무시한다 — 파일 시각을 그렇게 받으면 새 파일이 와도 옛 자료가 남는다."""
    bad = []
    for p in ROOT.glob('*.py'):
        for f in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
            if isinstance(f, ast.FunctionDef) and any('cache_' in ast.unparse(d) for d in f.decorator_list):
                bad += [f'{p.name}:{f.name}({a.arg})' for a in f.args.args if re.match(r'_(f?key|m?time|mt|ver|h_last)$', a.arg)]
    assert not bad, bad
