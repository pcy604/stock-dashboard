# -*- coding: utf-8 -*-
"""원장 저장소(Supabase) 연결 — **조용히 실패하지 않는지** (2026-12-07).

여기서 막는 사고
  11-30 에 원장을 Supabase 로 옮기면서 `state_store._sb()` 가 `from supabase import create_client`
  를 했는데, 그 패키지가 `requirements.txt` 에 **없었다.** 그래서 CI 는 그날 이후 한 번도 원장을
  읽지도 쓰지도 못했다(live-plan 로그 `ModuleNotFoundError: No module named 'supabase'`).
  pull 은 `continue-on-error: true`, push 는 `|| echo ::warning` 이라 워크플로는 **초록**이었고,
  그 사이 `live/public_perf.json` 은 일주일 내내 '보유 0종' 으로 커밋됐다. 사이트의 실전 성과가
  빈 채로 서 있었는데 아무도 몰랐다.

  → 지금은 requests 로 PostgREST 를 직접 부른다(같은 저장소 `user_store.py` 와 같은 방식).
    아래 ①이 '설치돼 있지 않은 것을 import 하는' 재발을 잡고, ②③이 그때 배운 URL·헤더
    함정을, ④가 '자격 없음'과 '진짜 실패'를 끝값으로 가르는 약속을 잡는다.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ENV = dict(os.environ, SUPABASE_URL='https://example.supabase.co',
           SUPABASE_KEY='sb_secret_dummy', PYTHONIOENCODING='utf-8')


def test_every_import_state_store_needs_is_actually_installed():
    """① 가짜 자격으로 끝까지 돌려 본다 — ModuleNotFoundError 가 나오면 requirements 구멍이다.

    네트워크는 못 나가므로 실패하는 게 정상이다. 보는 것은 **실패의 종류**다.
    """
    r = subprocess.run([sys.executable, 'tools/state_store.py', 'status'],
                       cwd=ROOT, env=ENV, capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    assert 'ModuleNotFoundError' not in out, (
        'state_store 가 설치되지 않은 패키지를 import 한다 — requirements.txt 를 볼 것:\n' + out)


def test_url_from_the_data_api_screen_does_not_become_rest_v1_twice():
    """② Data API 화면의 URL 은 '…/rest/v1' 까지 들어 있다(2026-10-21 user_store 사고)."""
    import tools.state_store as S
    for given in ('https://x.supabase.co', 'https://x.supabase.co/',
                  'https://x.supabase.co/rest/v1', 'https://x.supabase.co/rest/v1/'):
        os.environ['SUPABASE_URL'], os.environ['SUPABASE_KEY'] = given, 'sb_secret_dummy'
        url, _ = S._sb()
        assert url == 'https://x.supabase.co/rest/v1/state_files', (given, url)


def test_new_style_keys_do_not_get_a_bearer_header():
    """③ 새 `sb_secret_` 키는 Authorization 을 거절한다 — apikey 헤더만."""
    import tools.state_store as S
    os.environ['SUPABASE_URL'] = 'https://x.supabase.co'
    os.environ['SUPABASE_KEY'] = 'sb_secret_dummy'
    assert 'Authorization' not in S._sb()[1]
    os.environ['SUPABASE_KEY'] = 'eyJhbGciOiJ'          # 옛 JWT 키는 Bearer 를 받는다
    assert S._sb()[1].get('Authorization', '').startswith('Bearer ')


def test_missing_credentials_and_a_real_failure_do_not_look_alike():
    """④ 2 = 자격 없음(건너뛰어도 되는 것) · 1 = 진짜 실패(워크플로가 멈춰야 하는 것).

    둘이 똑같이 1 이었기 때문에 워크플로가 **둘 다 경고로 삼켰다.**
    """
    import tools.state_store as S
    for k in ('SUPABASE_URL', 'SUPABASE_KEY'):
        os.environ.pop(k, None)
    assert S.main(['status']) == 2
    os.environ['SUPABASE_URL'], os.environ['SUPABASE_KEY'] = 'https://x.invalid', 'sb_secret_dummy'
    assert S.main(['status']) == 1


def test_heartbeat_talks_to_supabase_the_same_way():
    """⑤ live_heartbeat 는 sparse-checkout 이라 state_store 를 import 할 수 없다 — 같은 규칙을 따로 들고 있다."""
    import tools.live_heartbeat as H
    assert H.endpoint('https://x.supabase.co/rest/v1') == 'https://x.supabase.co/rest/v1/state_files'
    assert 'Authorization' not in H.headers('sb_secret_dummy')
    assert H.headers('eyJhbGciOiJ').get('Authorization', '').startswith('Bearer ')


def _jwt(role: str) -> str:
    """옛 Supabase 키 모양(header.payload.sig) — 서명은 검사하지 않으므로 아무 값이나 둔다."""
    import base64
    import json as _j

    def b(d):
        return base64.urlsafe_b64encode(_j.dumps(d).encode()).decode().rstrip('=')
    return b({'alg': 'HS256', 'typ': 'JWT'}) + '.' + b({'iss': 'supabase', 'role': role}) + '.sig'


def test_a_public_key_is_caught_before_it_can_look_like_an_empty_ledger():
    """⑥ 공개 키를 넣으면 **멈춘다**(2026-12-13).

    이 프로젝트의 표는 RLS on·정책 없음 이라 service_role 로만 읽고 쓴다. 그런데 공개 키의
    SELECT 는 거부가 아니라 **200 + 빈 배열**이다 — `pull` 이 '0/7개' 를 찍고 초록불로 지나갔고
    그 상태로 3주(11-23~12-13)가 흘렀다. 드러난 건 push 의 42501 뿐이었다.
    그래서 요청을 보내기 전에 키의 역할부터 본다.
    """
    import tools.state_store as S
    assert S.key_role('sb_secret_abc') == 'service'
    assert S.key_role(_jwt('service_role')) == 'service'
    assert S.key_role('sb_publishable_abc') == 'anon'
    assert S.key_role(_jwt('anon')) == 'anon'
    assert S.key_role('') == 'unknown'
    assert S.key_role('nonsense') == 'unknown'

    os.environ['SUPABASE_URL'] = 'https://x.supabase.co'
    os.environ['SUPABASE_KEY'] = 'sb_publishable_abc'
    assert S.main(['status']) == 1, '공개 키인데 2(건너뜀)로 돌려주면 워크플로가 또 삼킨다'
