"""운영자 화면(?diag=admin)은 소유자에게만 그린다."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.mark.parametrize('lab,shown', [(None, False), ('1', True)])
def test_admin_section(lab, shown, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.chdir(ROOT)
    monkeypatch.delenv('LAB_OPEN', raising=False)
    if lab:
        monkeypatch.setenv('LAB_OPEN', lab)
    at = AppTest.from_file(str(ROOT / 'dashboard.py'), default_timeout=900)
    at.query_params['diag'] = 'admin'
    at.run()
    assert not at.exception
    assert any(t.key == 'fh_key_input' for t in at.text_input) is shown
    assert any('전체 새로고침' in b.label for b in at.button) is shown
