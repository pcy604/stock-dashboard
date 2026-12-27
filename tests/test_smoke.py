"""
전 화면 스모크 테스트 — "탭이 백지가 되는" 사고를 CI에서 잡는다.

배경(2026-08-11): dashboard.py 741행의 KeyError 한 줄 때문에 그 아래 모든 탭이
렌더되지 않아 6개 탭 중 5개가 백지가 됐고, 며칠간 아무도 몰랐다. Streamlit은
스크립트를 위→아래로 한 번에 실행하므로 **예외 하나가 그 아래 전부를 죽인다.**

그래서 이 테스트가 지키는 것은 딱 두 가지다.
  1) 스크립트가 끝까지 실행되는가 (= 마지막 줄까지 도달했는가)
  2) 예외·에러 박스가 하나도 없는가

실행:  pytest tests/ -q          (네트워크 필요 — 실제 데이터 소스를 그대로 탄다)
"""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# 기대하는 탭 구성 — 이름이 바뀌면 테스트도 같이 고쳐야 한다(의도한 변경인지 확인용)
# 💼 포트폴리오와 📒 성적표는 2026-08-22 제거했다(사유는 dashboard.py 상단 주석).
# 지운 탭이 되살아나면 그것도 회귀이므로, 있어야 할 목록과 **없어야 할 목록**을 같이 건다.
EXPECTED_TOP_TABS = ['🏠 종합', '🌍 매크로', '🧭 종목 발굴', '🔍 지수/종목 분석', '🔬 연구실']
LAB_MODULES = ('ui_exhaustive', 'ui_quant', 'ui_winners', 'ui_lab')   # 🔬 연구실을 열 때만 불러와야 하는 화면
EXPECTED_SUB = []   # 2026-11-08 공개 🧭 종목 발굴 = v1.9 후보 + 재료 목록(세그먼트, 서브탭 없음)
REMOVED_TABS = ['🛡️ 내 포트폴리오', '💼 포트폴리오', '📒 성적표 — 신호가 실제로 맞았나', '📰 시황 리포트',
                '🔥 모멘텀', '💎 펀더멘털', 'CANSLIM', '🔭 전수 탐색', '🏛️ 경영실']   # 운영 전용 탭이 새면 실패. 2026-12-21 🔬 연구실은 공개로 전환(전수 탐색과 통합) — 옛 이름이 되살아나면 실패   # 시황은 🏠 종합으로(2026-10-21)


@pytest.fixture(scope='module')
def app():
    from streamlit.testing.v1 import AppTest
    os.chdir(ROOT)                       # 대시보드가 상대경로로 results/를 읽는다
    at = AppTest.from_file(str(ROOT / 'dashboard.py'), default_timeout=900)
    for m in LAB_MODULES:
        sys.modules.pop(m, None)
    at.run()
    at.lab_loaded = [m for m in LAB_MODULES if m in sys.modules]
    return at


def test_연구실을_안_열면_계산하지_않는다(app):
    """2026-12-22 — 안쪽 탭만 보고 '열림'으로 판단해, 첫 화면을 여는 모든 방문자에게 전수 탐색 장부(16MB)를 계산했다."""
    assert not app.lab_loaded, f'첫 화면인데 연구실 화면을 계산했다: {app.lab_loaded}'


def test_연구실을_열면_그려진다(app):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / 'dashboard.py'), default_timeout=900)
    at.session_state['main_tab'] = '🔬 연구실'
    at.run()
    assert 'ui_exhaustive' in sys.modules, '연구실을 열었는데 백테스트 결과가 계산되지 않았다'
    assert not at.exception and not at.error, [e.value[:300] for e in at.error] + [c.value[:300] for c in at.caption if (c.value or '').startswith('`')]


def test_no_exception(app):
    """예외가 하나라도 있으면 그 아래 화면이 통째로 사라진다."""
    assert not app.exception, [e.value[:400] for e in app.exception]


def test_no_error_box(app):
    """st.error 는 사용자에게 '고장'으로 보인다. 스타일 용도로도 쓰지 않는다."""
    # guard() 가 삼킨 예외 본문은 백틱으로 시작하는 caption 으로 남는다 — 같이 보여야 원인이 보인다(2026-10-20)
    swallowed = [c.value[:600] for c in app.caption if (c.value or '').startswith('`')]
    assert not app.error, [e.value[:300] for e in app.error] + swallowed


def test_reached_last_line(app):
    """푸터(스크립트 마지막 블록)가 그려졌다 = 끝까지 실행됐다."""
    texts = [c.value for c in app.caption] + [m.value for m in app.markdown] \
        + [getattr(h, 'body', '') or '' for h in app.get('html')]     # 2026-11-27 빌드 줄 = 숨긴 st.html
    assert any('배포 빌드' in (t or '') for t in texts), '푸터 미도달 — 중간에서 죽었다'   # 2026-11-16 공통 출처 줄 삭제 → 마지막 줄 = 배포 빌드


def test_tab_structure(app):
    labels = [t.label for t in app.tabs]
    for want in EXPECTED_TOP_TABS + EXPECTED_SUB:
        assert want in labels, f'탭 없음: {want} (현재: {labels})'
    for gone in REMOVED_TABS:
        assert gone not in labels, f'제거한 탭이 되살아났다: {gone}'


def test_로그인하면_내_포트폴리오_탭이_열린다(monkeypatch):
    """2026-12-23 — 방문자에게는 탭이 없고, 로그인한 사람에게만 생긴다. 저장된 보유 종목이 그 안에만 있다."""
    import access
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(access, 'email', lambda: 'tester@example.com')
    monkeypatch.setattr(access, 'allowed', lambda em=None: True)
    monkeypatch.setattr(access, 'auth_ready', lambda: True)
    at = AppTest.from_file(str(ROOT / 'dashboard.py'), default_timeout=900)
    at.session_state['main_tab'] = '🛡️ 내 포트폴리오'
    at.run()
    labels = [t.label for t in at.tabs]
    assert '🛡️ 내 포트폴리오' in labels and '🔬 연구실' in labels
    assert not at.exception and not at.error, [e.value[:300] for e in at.error] + [c.value[:300] for c in at.caption if (c.value or '').startswith('`')]
    assert any('원칙 가드레일' in (m.value or '') for m in at.markdown), '탭은 있는데 내용이 안 그려졌다'
    keys = [b.key for b in at.button]
    assert 'acc_open_pf' in keys and 'acc_logout_top' in keys


def test_방문자에게는_로그인_단추(monkeypatch):
    import access
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(access, 'auth_ready', lambda: True)
    at = AppTest.from_file(str(ROOT / 'dashboard.py'), default_timeout=900)
    at.session_state['main_tab'] = '🛡️ 내 포트폴리오'            # 옛 세션이 없어진 탭을 가리켜도 죽지 않는다
    at.run()
    assert 'acc_login_top' in [b.key for b in at.button]
    assert '🛡️ 내 포트폴리오' not in [t.label for t in at.tabs] and not at.exception


def test_data_registry_matches_files():
    """레지스트리에 등록했는데 실제 파일이 없으면 감시가 헛돈다."""
    import data_freshness
    missing = [r['label'] for r in data_freshness.statuses() if r['state'] == 'missing']
    assert not missing, f'레지스트리에 있으나 파일 없음: {missing}'


def test_registry_paths_are_tracked():
    """레지스트리에 등록한 파일은 **저장소에 있어야** 한다.

    2026-08-22: data/_volwk.parquet(1.6M행, 미추적)을 감시 목록에 넣었더니
    로컬은 통과하고 **러너에서만** test_data_registry_matches_files 가 깨졌다.
    푸시마다 도는 smoke 가 연속 실패해 알림 메일이 쏟아졌다.
    로컬에서 바로 잡히도록 여기서 한 번 더 건다 — CI 에서만 터지는 검사는
    '조용한 실패'의 반대편, 즉 '시끄러운 뒷북'이다.
    """
    import shutil
    import subprocess
    import data_freshness
    git = shutil.which('git') or shutil.which('git.exe')
    if not git:
        pytest.skip('git 실행 파일을 찾을 수 없음')
    try:
        out = subprocess.run([git, 'ls-files'], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pytest.skip('git 실행 실패')
    if out.returncode != 0:
        pytest.skip('git 저장소가 아님')
    tracked = set(out.stdout.split())
    untracked = [s['path'] for s in data_freshness.SOURCES
                 if s['path'] not in tracked]
    assert not untracked, (
        f'저장소에 없는 파일이 감시 목록에 있다: {untracked} — '
        f'러너에서 스모크가 깨진다. 파일 대신 발행물 안의 날짜 키를 감시해라.')


def test_no_data_source_unwatched():
    """대시보드가 읽는 results/*.json 중 레지스트리에 없는 게 있으면 사각지대가 생긴다."""
    import re
    import data_freshness
    src = (ROOT / 'dashboard.py').read_text(encoding='utf-8')
    used = set(re.findall(r"results/[a-z_0-9]+\.jsonl?\b", src))
    watched = {s['path'] for s in data_freshness.SOURCES}
    # 화면이 쓰지만 감시 안 되는 것 (portfolio_latest 는 사용자 입력 산출물이라 제외)
    # site_check.json 은 main 이 아니라 app-health 브랜치에 있다(매시간 재배포 방지). 신선도는 화면 줄이 스스로 감시한다
    #   (2.5시간 넘게 기록 없으면 '⚪ 확인 안 됨'으로 바뀜 · dashboard._site_check_line) — 2026-12-21
    exempt = {'results/portfolio_latest.json', 'results/guru_chart_latest.png', 'results/site_check.json'}
    gap = used - watched - exempt
    assert not gap, f'감시 목록에 없는 데이터 소스: {sorted(gap)} → data_freshness.SOURCES 에 등록할 것'


def test_no_shadowed_names():
    """2026-10-23 사고: 종목 분석 함수 안에서 `_rsi = ...` 로 값을 넣자 같은 함수의 `_rsi()` 호출이 전부 UnboundLocalError →
    탭 전체가 멈췄다(guard 가 삼켜 화면엔 빈칸). `_V = dict(...)` 도 verdict 모듈을 가려 CANSLIM M 이 늘 '—' 였다.
    pyflakes 의 '정의 전 참조'·'정의 안 된 이름'을 막는다."""
    import pytest
    pyflakes = pytest.importorskip('pyflakes.api')
    from pyflakes import reporter as R
    import io
    import os
    out = io.StringIO()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in ('dashboard.py', 'trade_plan.py', 'stock_extras.py', 'analysis_checks.py', 'table_ui.py'):
        pyflakes.checkPath(os.path.join(root, f), R.Reporter(out, out))
    bad = [l for l in out.getvalue().splitlines() if 'referenced before assignment' in l or 'undefined name' in l]
    assert not bad, '\n'.join(bad)
