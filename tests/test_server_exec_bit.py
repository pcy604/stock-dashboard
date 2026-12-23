# -*- coding: utf-8 -*-
"""2026-12-23 — 저장소의 run_bot.sh 가 644 라 서버의 첫 git reset 뒤 예약 실행이 전부 막혔다."""
import importlib.util
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_repo_mode_is_executable():
    out = subprocess.run(['git', 'ls-files', '-s', 'server/run_bot.sh'], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.startswith('100755'), out


def test_cron_does_not_need_exec_bit():
    lines = re.findall(r"echo '(.*run_bot\.sh)'", (ROOT / 'server/install.sh').read_text(encoding='utf-8'))
    assert len(lines) == 2 and all(' bash $HOME/' in x for x in lines), lines


def test_check_restores_exec_bit(tmp_path):
    spec = importlib.util.spec_from_file_location('server_check', ROOT / 'server/check.py')
    C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
    f = tmp_path / 'r.sh'; f.write_text('x'); f.chmod(0o644)
    assert C.ensure_exec(f) == '없어서 복구함' and os.access(f, os.X_OK)
    assert C.ensure_exec(f) == '정상'
