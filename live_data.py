# -*- coding: utf-8 -*-
"""실전 원장·계획표를 읽는 **한 곳** (2026-11-30).

2026-11-30 이전에는 `live/ledger.json` · `live/plan_latest.json` 을 7곳에서 각자 `open()` 했다.
그 파일들이 공개 저장소에서 빠지면서(계좌 규모 비공개 — tools/state_store.py) 읽는 방법이 달라졌다:

    ① 디스크에 있으면 그것        — 차니 PC·로컬 실행. 예전과 완전히 같다.
    ② 없으면 Supabase 에서        — Streamlit Cloud. 자격(st.secrets[store])이 있을 때만.
    ③ 그래도 없으면 공개본        — live/plan_public.json · live/public_perf.json (레포에 있다)
    ④ 아무것도 없으면 빈 사전     — **화면을 죽이지 않는다.** 소유자 전용 칸만 비어 보인다.

왜 이렇게까지
  CLAUDE.md: "없는 데이터를 있는 척하지 않는다." 원장이 안 보이면 빈 값으로 두고 캡션에 적는다.
  그리고 **원장이 안 보인다고 화면 전체가 죽으면 안 된다** — 공개 탭은 원장과 무관하다.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIVE = ROOT / 'live'
_MEM = {}


def _read(name: str) -> str | None:
    p = LIVE / name
    if p.exists():
        try:
            return p.read_text(encoding='utf-8')
        except Exception:
            return None
    return None


def _remote(name: str) -> str | None:
    """Supabase 에서 한 파일. 자격이 없거나 실패하면 None — 조용히 넘어간다."""
    key = f'remote:{name}'
    if key in _MEM:
        return _MEM[key]
    txt = None
    try:
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        import state_store as SS
        if SS.ready():
            txt = SS._remote(SS._sb(), [f'live/{name}']).get(f'live/{name}')
    except Exception as e:
        if os.environ.get('LIVE_DATA_DEBUG'):
            print(f'[live_data] 원격 {name} 실패: {type(e).__name__}: {e}')
    _MEM[key] = txt
    return txt


def _json(name: str, public_fallback: str | None = None) -> dict:
    for txt in (_read(name), _remote(name)):
        if txt:
            try:
                return json.loads(txt)
            except Exception:
                pass
    if public_fallback:
        try:
            return json.loads(_read(public_fallback) or '{}')
        except Exception:
            pass
    return {}


def plan() -> dict:
    """이번 주 계획표. 비공개본이 없으면 **공개본**(수량·금액 없음)으로 떨어진다."""
    return _json('plan_latest.json', 'plan_public.json')


def ledger() -> dict:
    """실전 원장(금액 포함). 못 읽으면 {} — 소유자 화면만 비어 보인다."""
    return _json('ledger.json')


def public_perf() -> dict:
    """공개 성과(비율·종목명만). 레포에 항상 있다 — SNS 연재·공개 화면이 쓴다."""
    return _json('public_perf.json')


def has_private() -> bool:
    """금액이 든 원장을 실제로 읽을 수 있나 — 화면 캡션에서 '소유자 전용' 안내를 가를 때."""
    return bool(ledger())


def lines(name: str) -> list:
    """trades.jsonl 처럼 줄 단위 파일. 없으면 빈 목록."""
    txt = _read(name) or _remote(name) or ''
    return [ln for ln in txt.splitlines() if ln.strip()]


def text(name: str) -> str:
    """bot_last.txt 같은 평문. 없으면 ''."""
    return _read(name) or _remote(name) or ''
