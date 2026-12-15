# -*- coding: utf-8 -*-
"""경영실 PM 보드(2026-12-15) — docs/roadmap.json 형식과 렌더."""
import datetime as dt

import ui_office as U

RM = U.load()


def test_roadmap_schema():
    ph = {p['id'] for p in RM['phases']}
    assert ph and RM['wbs'] and RM['kpis']
    for w in RM['wbs']:
        assert w['phase'] in ph, w
        assert w['status'] in U.ST_COLOR, w
        assert w['owner'] in U.OWN_COLOR, w
        assert U._d(w['due']), w
    ids = [w['id'] for w in RM['wbs']]
    assert len(ids) == len(set(ids))


def test_phases_contiguous():
    ps = RM['phases']
    for a, b in zip(ps, ps[1:]):
        assert U._d(b['start']) == U._d(a['end']) + dt.timedelta(days=1), (a['id'], b['id'])


def test_board_renders_each_phase():
    for d in (dt.date(2026, 12, 15), dt.date(2027, 5, 1), dt.date(2028, 2, 1)):
        h = U.board_html(RM, d)
        assert 'pm-hero' in h and '대일정' in h and 'WBS' in h
