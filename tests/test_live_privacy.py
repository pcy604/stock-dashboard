# -*- coding: utf-8 -*-
"""실전 원장 분리 — 공개 저장소에 **계좌 규모**가 다시 새지 않는지 (2026-11-30).

배경
  이 저장소는 공개다. `live/ledger.json` 에는 성과와 함께 현금 잔고·입금액이, `trades.jsonl` 에는
  체결 수수료가, `plan_latest.json` 에는 주문 수량·금액이 들어 있었다. 화면은 소유자 로그인에만
  보여 줬지만 **파일은 누구나 읽었다** — 앱 레벨 접근제어만 있고 저장소 레벨이 없었다.

  2026-11-22 차니 결정("실전 원장 성과를 전부 공개")과 충돌하지 않는다. 공개하는 것은 성과(비율·종목),
  빼는 것은 계좌 규모(금액)다. 이 테스트가 그 경계를 지킨다.

여기서 막는 사고
  ① 비공개 파일이 다시 추적되는 것(`git add -A` 한 번이면 들어간다)
  ② 공개본 생성기가 금액 키를 흘리는 것(원장 스키마가 바뀌면 조용히 샌다)
  ③ 추적 파일에 개인 식별자(chat_id·개인 메일)가 되돌아오는 것
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))

import live_data                      # noqa: E402
import publish_live as PL             # noqa: E402
import state_store as SS              # noqa: E402

PRIVATE = ['live/ledger.json', 'live/trades.jsonl', 'live/plan_latest.json',
           'live/plan_latest.md', 'live/bot_last.txt', 'live/switch.json', 'live/rs_snap.jsonl']


def tracked(path: str) -> bool:
    r = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '--error-unmatch', path],
                       capture_output=True, text=True)
    return r.returncode == 0


# ── ① 비공개 파일이 저장소에 없어야 한다 ─────────────────────────────────────
@pytest.mark.parametrize('path', PRIVATE)
def test_private_files_not_tracked(path):
    assert not tracked(path), f'{path} 가 다시 추적되고 있다 — git rm --cached 하고 .gitignore 확인'


@pytest.mark.parametrize('path', PRIVATE)
def test_private_files_are_ignored(path):
    r = subprocess.run(['git', '-C', str(ROOT), 'check-ignore', '-q', path])
    assert r.returncode == 0, f'{path} 가 .gitignore 에 없다 — git add -A 한 번이면 올라간다'


def test_state_store_list_matches_gitignore():
    """state_store.PRIVATE 와 .gitignore 가 어긋나면 한쪽만 고친 것이다."""
    for n in SS.PRIVATE:
        assert subprocess.run(['git', '-C', str(ROOT), 'check-ignore', '-q', n]).returncode == 0, \
            f'state_store 는 {n} 을 비공개로 보는데 .gitignore 에 없다'


# ── ② 공개본에 금액이 없어야 한다 ───────────────────────────────────────────
def _led_with_money():
    return {'KR': {'cash_krw': 183967.0, 'deposits': [['2026-11-03', 300000]],
                   'positions': {'010170': {'name': '대한광통신', 'shares': 2, 'avg': 11120.0,
                                            'last_px': 13390.0, 'peak': 14450.0, 'stop': 11560.0,
                                            'opened': '2026-11-09', 'adds': 1, 'added': True}}},
            'US': {'cash_krw': 0, 'positions': {}, 'deposits': []},
            'toss': {'at': '2026-11-26 09:10 KST', 'cash_krw': 188314.0,
                     'holdings': [{'sym': '010170', 'qty': 2.0, 'avg_cost': 11120.0}]}}


def _plan_with_money():
    return {'made': '2026-11-28', 'price_basis': '2026-11-27',
            'index': {'KR': {'ok': False, 'last': 4915.7, 'ma200': 5173.3, 'lbl': '5주선',
                             'date': '2026-11-27', 'override': '차니 예외'}},
            'rule': {'slots': 10, 'stop': 0.2},
            'sleeves': {'KR': {'equity_krw': 281697, 'cash_krw': 183967, 'target_krw': 28170,
                               'buys': [{'sym': '129920', 'name': '대성하이텍', 'rs': 94, 'ref_px': 7950.0,
                                         'qty': 1, 'amount_local': 7950.0, 'krw': 7950, 'stop': 6360.0}],
                               'skipped': [{}, {}]}}}


def test_public_perf_has_ratios_not_money():
    out = PL.build_perf(_led_with_money())
    assert PL._check(out, 'perf') == []
    kr = out['sleeves']['KR']
    assert kr['n'] == 1 and kr['positions'][0]['name'] == '대한광통신'
    assert kr['positions'][0]['ret_pct'] == pytest.approx(20.41, abs=0.01)     # 13390/11120-1
    blob = json.dumps(out, ensure_ascii=False)
    for bad in ('183967', '300000', '188314', '11120', '13390'):
        assert bad not in blob, f'공개본에 금액 {bad} 이 남았다'


def test_public_plan_drops_quantities_and_override():
    out = PL.build_plan(_plan_with_money())
    assert PL._check(out, 'plan') == []
    kr = out['sleeves']['KR']
    assert kr['buys'][0]['name'] == '대성하이텍' and kr['buys'][0]['rs'] == 94
    assert 'qty' not in kr['buys'][0] and 'krw' not in kr['buys'][0]
    assert 'equity_krw' not in kr and 'cash_krw' not in kr
    assert kr['skipped_n'] == 2                      # 개수만, 내용은 안 나간다
    assert 'override' not in out['index']['KR']      # 운영자 예외는 공개 화면에서 뺀다
    assert out['index']['KR']['lbl'] == '5주선'       # 게이트 자체는 공개


def test_checker_actually_catches_money():
    """검사기가 비어 있으면 위 두 테스트가 장식이다 — 일부러 금액을 넣어 본다."""
    assert PL._check({'sleeves': {'KR': {'cash_krw': 1}}}, 'x')
    assert PL._check({'note': '현금 183,967원 보유'}, 'x')


def test_shipped_public_files_are_clean():
    """레포에 실제로 들어 있는 공개본도 검사한다."""
    for f in ('live/public_perf.json', 'live/plan_public.json'):
        p = ROOT / f
        if not p.exists():
            pytest.skip(f'{f} 아직 생성 전')
        assert PL._check(json.loads(p.read_text(encoding='utf-8')), f) == []


# ── ③ 읽기 경로가 공개본으로 떨어지는가 ──────────────────────────────────────
def test_plan_falls_back_to_public(tmp_path, monkeypatch):
    live = tmp_path / 'live'
    live.mkdir()
    (live / 'plan_public.json').write_text(json.dumps({'made': '2026-11-28', 'index': {}}), encoding='utf-8')
    monkeypatch.setattr(live_data, 'LIVE', live)
    monkeypatch.setattr(live_data, '_MEM', {})
    monkeypatch.setattr(live_data, '_remote', lambda n: None)     # 원격 없음
    assert live_data.plan()['made'] == '2026-11-28'
    assert live_data.ledger() == {}                                # 원장은 못 읽는다 → 빈 사전
    assert live_data.has_private() is False


def test_private_wins_when_present(tmp_path, monkeypatch):
    live = tmp_path / 'live'
    live.mkdir()
    (live / 'plan_public.json').write_text(json.dumps({'made': 'public'}), encoding='utf-8')
    (live / 'plan_latest.json').write_text(json.dumps({'made': 'private'}), encoding='utf-8')
    monkeypatch.setattr(live_data, 'LIVE', live)
    monkeypatch.setattr(live_data, '_MEM', {})
    assert live_data.plan()['made'] == 'private'


def test_state_store_does_nothing_without_credentials(monkeypatch):
    """자격이 없다고 원장을 지우거나 빈 값으로 덮지 않는다.

    끝값 2 = '자격이 없어 건너뛴다'. 2026-12-07 에 1 에서 2 로 **올렸다** — 전에는
    '자격 없음'과 '진짜 실패'가 똑같이 1 이라 워크플로가 둘을 가리지 못하고 둘 다 삼켰고,
    그래서 CI 가 일주일 내내 원장을 못 읽은 걸 아무도 몰랐다. 구분은
    `tests/test_state_store.py` 가 따로 지킨다.
    """
    monkeypatch.setattr(SS, '_creds', lambda: (None, None))
    assert SS.ready() is False
    assert SS.main(['pull']) == 2          # 경고 후 2 — 파일은 건드리지 않는다
    assert SS.main(['push']) == 2


# ── ④ 개인 식별자 ───────────────────────────────────────────────────────────
def test_no_personal_identifiers_in_tracked_files():
    files = subprocess.run(['git', '-C', str(ROOT), 'ls-files'], capture_output=True, text=True).stdout.split()
    pat = re.compile(r'\b50648317\d\d\b')          # 소유자 텔레그램 chat_id 모양
    bad = []
    for f in files:
        if not f.endswith(('.py', '.md', '.toml', '.yml', '.yaml', '.example', '.txt', '.js')):
            continue
        try:
            t = (ROOT / f).read_text(encoding='utf-8', errors='ignore')
        except Exception:
            continue
        if pat.search(t):
            bad.append(f)
    assert bad == [], f'추적 파일에 chat_id 가 돌아왔다: {bad}'


def test_no_real_key_in_docs():
    """DEPLOY.md 사고 재발 방지 — 문서의 키 예시는 플레이스홀더여야 한다."""
    bad = []
    for f in ROOT.rglob('*.md'):
        if '.git/' in str(f):
            continue
        for m in re.finditer(r'(?i)\b(\w*(?:KEY|TOKEN|SECRET))\s*=\s*"([^"]{16,})"', f.read_text(encoding='utf-8', errors='ignore')):
            if not re.search(r'[<>]|여기|발급|example|your|xxx', m.group(2), re.I):
                bad.append(f'{f.relative_to(ROOT)}: {m.group(1)}')
    assert bad == [], f'문서에 진짜 키로 보이는 값이 있다: {bad}'


# ── ⑤ 올리기 안전장치 — 쓰다 만 파일이 멀쩡한 원장을 덮는 사고 ────────────────
def _fake_store(monkeypatch, remote_text: str, sent: list):
    """원격을 **전송 계층 이음매**(`_remote`/`_upsert`)에서 가로챈다.

    2026-12-07 이전에는 supabase 클라이언트(`sb.table(...).upsert(...)`)를 흉내 냈다. 그래서
    전송 방식을 requests 로 바꾸자 안전장치 테스트가 통째로 깨졌다 — 지키려던 것(쓰다 만 파일이
    멀쩡한 원장을 덮지 않는다)은 하나도 안 바뀌었는데도. 이음매에서 막으면 전송이 또 바뀌어도
    이 네 건은 그대로 선다.
    """
    monkeypatch.setattr(SS, '_sb', lambda: ('https://x.invalid/rest/v1/state_files', {}))
    monkeypatch.setattr(SS, '_remote', lambda sb, names=None: {'live/ledger.json': remote_text})
    monkeypatch.setattr(SS, '_upsert', lambda sb, rows: sent.append([r['name'] for r in rows]))


@pytest.fixture
def store(tmp_path, monkeypatch):
    (tmp_path / 'live').mkdir()
    monkeypatch.setattr(SS, 'ROOT', tmp_path)
    monkeypatch.setattr(SS, 'BASE', tmp_path / '.state_base')
    monkeypatch.setattr(SS, 'PRIVATE', ['live/ledger.json'])
    monkeypatch.setattr(SS, '_creds', lambda: ('u', 'k'))
    return tmp_path


def test_push_blocks_truncated_file(store, monkeypatch):
    sent = []
    _fake_store(monkeypatch, 'X' * 10000, sent)
    (store / 'live/ledger.json').write_text('X' * 100, encoding='utf-8')   # 원격의 1%
    assert SS.push() == 1 and sent == [], '크게 줄어든 파일을 올려 버렸다'


def test_push_blocks_empty_file(store, monkeypatch):
    sent = []
    _fake_store(monkeypatch, 'X' * 100, sent)
    (store / 'live/ledger.json').write_text('   ', encoding='utf-8')
    assert SS.push() == 1 and sent == [], '빈 파일을 올려 버렸다'


def test_push_sends_normal_change(store, monkeypatch):
    sent = []
    _fake_store(monkeypatch, 'X' * 10000, sent)
    (store / 'live/ledger.json').write_text('Y' * 9500, encoding='utf-8')
    assert SS.push() == 0 and sent, '정상 변경이 안 올라갔다'


def test_push_force_overrides(store, monkeypatch):
    sent = []
    _fake_store(monkeypatch, 'X' * 10000, sent)
    (store / 'live/ledger.json').write_text('Y' * 100, encoding='utf-8')
    assert SS.push(force=True) == 0 and sent, '--force 가 안 먹는다'
