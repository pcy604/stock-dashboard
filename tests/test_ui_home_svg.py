"""st.html 은 <svg> 태그를 걸러낸다 — 숫자·축·범례만 남고 그림이 사라진다.

2026-12-22 차니 "그래프가 없어졌어" — 12-21 에 상승 종목 비율을 인라인 <svg> 꺾은선으로 바꾼 뒤 배포 화면에서 선이 사라졌다.
수급 막대 띠·신용잔고 추이도 같은 방식이었다. 오류가 나지 않아 AppTest 로는 보이지 않는다.
그래서 st.html 로 나가는 그림은 전부 data URI 배경이어야 한다.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote
from xml.dom import minidom

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ui_home as U                                    # noqa: E402

DAYS = [f'2026-11-{d:02d}' for d in range(1, 29)]
BR = [{'date': d, 'up': 30 + i, 'down': 70 - i, 'flat': 0} for i, d in enumerate(DAYS)]
IV = {'KOSPI': [{'date': d, '외국인': -10 * i - 1, '기관': 5, '개인': i + 1} for i, d in enumerate(DAYS)]}
CARDS = {
    'spark': (lambda: U._spark(list(range(20)), '#15803D'), ['polyline']),
    'charts': (lambda: U.charts(True, 'd1', BR, {d: (i, 3) for i, d in enumerate(DAYS)}, DAYS[-1], IV,
                                [{'date': d, '신용잔고': 200000 + i} for i, d in enumerate(DAYS)], today='2026-11-28'),
               ['polyline', 'polyline', 'rect', 'polyline']),
}


@pytest.mark.parametrize('name', CARDS)
def test_charts_survive_st_html(name):
    make, marks = CARDS[name]
    h = make()
    assert '<svg' not in h, 'st.html 이 <svg> 를 지운다 — _svg_bg 로 넣을 것'
    svgs = [unquote(x) for x in re.findall(r"url\('data:image/svg\+xml,([^']+)'\)", h)]
    assert len(svgs) == len(marks)
    for s, mark in zip(svgs, marks):
        assert minidom.parseString(s).getElementsByTagName(mark), s[:200]
        assert 'var(' not in s, '배경 이미지 안에서는 페이지의 CSS 변수가 안 먹는다'


def test_chart_colors_match_the_theme():
    """그림 안에 박은 색이 dashboard.py 테마(마지막 :root)와 어긋나면 범례와 선 색이 달라진다."""
    src = Path(U.__file__).with_name('dashboard.py').read_text(encoding='utf-8')
    for var, col in (('pos', U.C_POS), ('neg', U.C_NEG), ('ink-3', U.C_INK3)):
        assert re.findall(rf'--{var}:\s*(#[0-9A-Fa-f]{{6}})', src)[-1].upper() == col.upper(), var


def test_trend_points_keep_their_hover_text():
    h = CARDS['charts'][0]()
    assert "title='2026-11-28 · 상승 57%'" in h and h.count("title='2026-11-") == 4 * len(DAYS)
