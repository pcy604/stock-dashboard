"""dashboard.py 의 _UH_VER 와 ui_home.VERSION 이 같아야 클라우드 옛 모듈 재적재가 작동한다."""
import re
from pathlib import Path

import ui_home


def test_ui_home_version_matches_dashboard():
    src = Path(__file__).resolve().parents[1].joinpath('dashboard.py').read_text(encoding='utf-8')
    m = re.search(r"_UH_VER = '([^']+)'", src)
    assert m and m.group(1) == ui_home.VERSION


def test_ui_home_is_reread_when_file_changes():
    """판 번호를 깜빡해도 바뀐 파일을 다시 읽는다(2027-01-01 — 고친 '갱신 지연'이 실사이트에 그대로 남았다)."""
    src = Path(__file__).resolve().parents[1].joinpath('dashboard.py').read_text(encoding='utf-8')
    assert '_UH = _fresh_module(_UH)' in src


def test_chatbot_version_matches_dashboard():
    import chatbot
    src = Path(__file__).resolve().parents[1].joinpath('dashboard.py').read_text(encoding='utf-8')
    m = re.search(r"getattr\(_CB, 'VERSION', None\) != '([^']+)'", src)
    assert m and m.group(1) == chatbot.VERSION


def test_dashboard_section_tabs_come_from_current_ui_home():
    """탭을 바꾸고 VERSION 을 안 올리면 클라우드가 옛 탭을 계속 보여 준다(2026-12-25 실측)."""
    assert [s for s, _ in ui_home.SECTION_TABS] == ['data', 'bot']
