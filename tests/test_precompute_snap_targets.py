# -*- coding: utf-8 -*-
"""종목 스냅샷 대상 고르기 (2026-12-16)

왜 생겼나 — 2026-12-04~12-15, 스냅샷이 **열이틀 동안 한 번도 다시 만들어지지 않았다.**
  `targets()` 가 `live/ledger.json` · `live/plan_latest.json` 을 디스크에서 직접 `open()` 했는데,
  그 두 파일은 11-30 보안 커밋(`3c636d9`)으로 공개 저장소에서 빠졌다. CI 체크아웃에는 없다
  → `[targets] ledger 못 읽음: [Errno 2]` → 대상 0종 → 아무것도 안 만들고 **exit 0 = 성공**.
  정답 점검이 '보유 10종 전부 낡음'으로 잡을 때까지 워크플로는 열두 번 초록불이었다.

그래서 여기서 못 박는 것 두 가지
  ① 원장·계획표는 `live_data` 를 거친다(디스크 → Supabase → 공개본). 디스크에 없어도 대상이 찬다.
  ② 대상이 0종이면 **실패한다.** CLAUDE.md: "0건 저장을 '✅'로 찍지 말 것."
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import tools.precompute_snap as PS                                      # noqa: E402

LED = {'KR': {'positions': {'010170': {'qty': 10}, '228850': {'qty': 5}}},
       'US': {'positions': {'TSLA': {'qty': 1}}}}
PLAN = {'sleeves': {'KR': {'candidates_top': [{'sym': '005930'}, {'sym': '000660'}]}}}


@pytest.fixture
def live(monkeypatch):
    """live_data 를 가로챈다 — 디스크에 live/*.json 이 **없는** CI 를 흉내낸다."""
    def set_(led=LED, plan=PLAN):
        monkeypatch.setattr(PS.live_data, 'ledger', lambda: led)
        monkeypatch.setattr(PS.live_data, 'plan', lambda: plan)
    set_()
    return set_


def test_원장을_live_data_로_읽는다(live, monkeypatch, tmp_path):
    """디스크에 live/ledger.json 이 없어도 보유 종목이 대상에 든다."""
    monkeypatch.setattr(PS, 'ROOT', str(tmp_path))                      # data/snap_watch.txt 도 없는 상태
    got = PS.targets([])
    assert '010170' in got and '228850' in got and 'TSLA' in got, got


def test_계획표_후보도_대상이다(live, monkeypatch, tmp_path):
    monkeypatch.setattr(PS, 'ROOT', str(tmp_path))
    got = PS.targets([])
    assert '005930' in got and '000660' in got, got


def test_보유가_후보보다_먼저다(live, monkeypatch, tmp_path):
    """SNAP_MAX 로 잘릴 때 보유 종목이 살아남아야 한다 — 보유는 손절 판단에 쓴다."""
    monkeypatch.setattr(PS, 'ROOT', str(tmp_path))
    monkeypatch.setenv('SNAP_MAX', '3')
    got = PS.targets([])
    assert got == ['010170', '228850', 'TSLA'], got


def test_원장을_못_읽으면_경고를_찍는다(live, monkeypatch, tmp_path, capsys):
    """조용히 넘어가면 또 열이틀을 잃는다."""
    monkeypatch.setattr(PS, 'ROOT', str(tmp_path))
    live(led={})
    PS.targets([])
    out = capsys.readouterr().out
    assert '::warning::' in out and '원장' in out, out


def test_대상_0종이면_실패한다(live, monkeypatch, tmp_path, capsys):
    """2026-12-04~15 사고의 핵심 — 0건을 성공으로 찍지 않는다."""
    monkeypatch.setattr(PS, 'ROOT', str(tmp_path))
    monkeypatch.setattr(PS, 'SNAP_DIR', str(tmp_path / 'snap'))
    monkeypatch.setattr(sys, 'argv', ['precompute_snap.py'])             # pytest 인자가 코드로 섞인다
    live(led={}, plan={})
    monkeypatch.setattr(PS, 'run_one', lambda c, t: (False, '불려선 안 된다'))
    with pytest.raises(SystemExit) as e:
        PS.main()
    assert e.value.code != 0
    out = capsys.readouterr().out
    assert '::error::' in out and '대상 0종' in out, out                   # 0종을 0종이라고 말해야 한다


def test_대상이_있으면_성공으로_끝난다(live, monkeypatch, tmp_path):
    """가드가 멀쩡한 실행까지 막지는 않는다."""
    monkeypatch.setattr(PS, 'ROOT', str(tmp_path))
    monkeypatch.setattr(PS, 'SNAP_DIR', str(tmp_path / 'snap'))
    monkeypatch.setattr(sys, 'argv', ['precompute_snap.py'])
    monkeypatch.setattr(PS, 'run_one', lambda c, t: (True, 'ok'))
    PS.main()                                                            # SystemExit 가 나면 안 된다
    idx = json.load(open(tmp_path / 'snap' / '_index.json', encoding='utf-8'))
    assert idx['n_target'] == len(idx['ok']) == 5 and idx['fail'] == {}, idx


def test_snap_워크플로가_원장_자격을_준다():
    """CI 에서 원장은 Supabase 로만 온다 — 자격이 없으면 보유 종목이 통째로 빠진다."""
    y = open(os.path.join(ROOT, '.github', 'workflows', 'snap.yml'), encoding='utf-8').read()
    assert 'SUPABASE_URL' in y and 'SUPABASE_KEY' in y, 'snap.yml 에 원장 자격이 없다'
