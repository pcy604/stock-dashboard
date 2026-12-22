# -*- coding: utf-8 -*-
"""2026-12-22 외부 감사 — 추정 제출일(분기말+60일)이 표지 주식수를 밀어내 시총이 틀렸다."""
import pandas as pd

import marketcap_refresh as M


def _d(rows):
    return pd.DataFrame(rows, columns=['filed', 'end', 'shares'])


def test_cover_page_beats_estimated_quarter_end():
    d = _d([('2026-10-30', '2026-10-23', 31661890.0), ('2026-11-25', '2026-09-26', 32767524.0)])
    assert M.latest_shares(d) == 31661890.0


def test_newer_quarter_still_wins():
    d = _d([('2026-07-31', '2026-07-24', 100.0), ('2026-11-25', '2026-09-26', 120.0)])
    assert M.latest_shares(d) == 120.0


def test_single_class_cover_is_not_used():
    d = _d([('2026-10-29', '2026-10-21', 252403844.0), ('2026-11-25', '2026-09-26', 824000000.0)])
    assert M.latest_shares(d, 'MBLY') == 824000000.0
    e = _d([('2026-10-30', '2026-10-23', 37042996.0), ('2026-11-29', '2026-09-30', 74500000.0)])
    assert M.latest_shares(e, 'EG') == 37042996.0
