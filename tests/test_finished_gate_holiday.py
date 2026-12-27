"""금요일 휴장 주말에 종합 탭이 한 주 전 주봉을 이번 주 신호로 보이던 것 (2026-12-27)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ui_home as H  # noqa: E402
import verdict as V  # noqa: E402

REP = dict(close=5150.48, ma=5048.4, week='2026-12-18', partial=True)      # 12-24(목) 15:46 리포트
FILE = dict(close=5246.43, ma=5123.69, week='2026-12-25', date='2026-12-24')
T = pd.Timestamp


def test_금요일_휴장이면_토요일부터_새로_끝난_주를_쓴다():
    for now in ('2026-12-26 09:00', '2026-12-27 09:00', '2026-12-28 08:00'):
        assert H.finished_gate(REP, FILE, T(now), '2026-12-24')['week'] == '2026-12-25'


def test_금요일에는_일봉_파일의_목요일_값을_확정으로_쓰지_않는다():
    assert H.finished_gate(REP, FILE, T('2026-12-25 15:40'), '2026-12-24') is REP


def test_일봉이_리포트보다_낡으면_쓰지_않는다():
    assert H.finished_gate(REP, dict(FILE, date='2026-12-22'), T('2026-12-26 09:00'), '2026-12-24') is REP


def test_평소_금요일_리포트가_있으면_리포트_그대로():
    r = dict(REP, week='2026-12-25', partial=False)
    assert H.finished_gate(r, FILE, T('2026-12-26 09:00'), '2026-12-25') is r


def test_리포트에_값이_없으면_파일():
    assert H.finished_gate({}, FILE, T('2026-12-25 16:00')) is FILE
    assert H.finished_gate(dict(week='2027-01-01'), FILE, T('2027-01-02')) == {}


def test_실제_일봉으로_계획표와_같은_값():
    px = pd.read_parquet(os.path.join(V.BASE, 'data/research/macro_long_px.parquet'))
    s = px.KOSPI.dropna().loc[:'2026-12-24']
    g = V.weekly_gate(V._clean(s), today=T('2026-12-27 09:00'))
    assert g['week'] == '2026-12-25' and abs(g['close'] - 5246.43) < 0.01 and abs(g['ma'] - 5123.69) < 0.01 and not g['partial']
