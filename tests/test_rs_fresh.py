# -*- coding: utf-8 -*-
"""2026-12-22 — RS 가 토요일 계획 직전에 갱신되고, 옛 캐시로 계산한 파일을 새것으로 보지 않는가."""
import re
from datetime import date
from pathlib import Path

import screen_precompute as S
from tools import check_rs_fresh as C

ROOT = Path(__file__).resolve().parent.parent
SAT = date(2026, 12, 26)


def _d(kr, us, pct=99.0):
    return {'date': '2026-12-26', 'px': {'KR': {'date': kr, 'pct': pct}, 'US': {'date': us, 'pct': 99.0}}}


def test_holiday_week_passes_and_old_cache_fails():
    assert C.problems(_d('2026-12-24', '2026-12-24'), SAT) == []      # 12-25 휴장
    assert C.problems(_d('2026-12-18', '2026-12-24'), SAT)            # 실행일은 오늘인데 시세는 지난주
    assert C.problems(_d('2026-12-24', '2026-12-24', pct=40.0), SAT)
    assert C.problems({'date': '2026-12-26'}, SAT)


def test_px_basis_counts_and_strips():
    r = [{'market': 'KR', '_last': '2026-12-24'}] * 3 + [{'market': 'KR', '_last': '2026-11-01'}]
    r = [dict(x) for x in r]
    assert S._px_basis(r) == {'KR': {'date': '2026-12-24', 'pct': 75.0}}
    assert all('_last' not in x for x in r)


def _sat_minutes(name):
    y = (ROOT / '.github/workflows' / f'{name}.yml').read_text(encoding='utf-8')
    out = []
    for m, h, wd in re.findall(r"cron: '(\d+) (\d+) \* \* (\d)'", y):
        out.append(((int(wd) * 1440 + int(h) * 60 + int(m)) + 540) % 10080 - 6 * 1440)   # KST 토 00:00 부터 분
    return out


def test_rs_runs_before_plan_every_saturday():
    """GitHub 예약은 몇 시간씩 늦는다 — 첫 실행은 계획보다 6시간 이상 앞, 두 번 이상 예약."""
    plan, rs = _sat_minutes('live-plan')[0], sorted(_sat_minutes('rs-refresh'))
    assert len(rs) >= 2 and all(0 <= x < plan for x in rs)
    assert plan - rs[0] >= 360


def test_rs_refresh_never_touches_plan():
    y = (ROOT / '.github/workflows/rs-refresh.yml').read_text(encoding='utf-8')
    body = '\n'.join(l for l in y.splitlines() if not l.strip().startswith('#'))
    assert 'plan.py' not in body and 'live-plan' not in body and 'state_store' not in body
