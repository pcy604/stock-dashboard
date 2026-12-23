"""서버 봇 스크립트의 실행 권한 (2026-12-23).
서버는 실행할 때마다 git reset --hard 로 저장소와 같아진다 → 저장소에 실행 권한이 없으면
설치 때 준 chmod +x 가 첫 실행에서 지워지고, 두 번째 cron 부터 Permission denied 로 조용히 멈춘다."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_run_scripts_are_executable_in_git():
    out = subprocess.run(['git', 'ls-files', '-s', 'server/run_bot.sh', 'tools/server/run_bot.sh', 'tools/server/run_plan.sh'],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    assert len(out) == 3
    assert [x for x in out if not x.startswith('100755')] == []


def test_cron_calls_bash():
    cron = [x for x in (ROOT / 'server/install.sh').read_text(encoding='utf-8').splitlines() if 'run_bot.sh' in x and '1-5' in x]
    assert len(cron) == 3 and sum('run_bot.sh touch' in x for x in cron) == 1 and all('bash $HOME' in x for x in cron)
