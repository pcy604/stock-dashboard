"""2026-12-22 — 평일에 계획표를 만들면 진행 중인 주(12-25 라벨 = 12-21 월 종가)를 확정 주봉으로 판정했다.
지수 게이트(index_ok)와 종목별 5주선(trend_ok) 둘 다 **끝난 주**만 본다. 경계는 site_check.allowed_weeks·verdict.weekly_gate 와 같다(금 15:30 KST)."""
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for p in ('live', 'tools', ''):
    sys.path.insert(0, os.path.join(ROOT, p))
import plan as P  # noqa: E402
import site_check as S  # noqa: E402
import verdict as V  # noqa: E402

TUE = pd.Timestamp('2026-12-22 11:46')          # 사고 시각(KST)


def _daily(end, tz=None, last=None):
    ix = pd.date_range('2026-01-01', end, freq='B', tz=tz)
    s = pd.Series(range(len(ix)), index=ix, dtype=float) + 100
    if last is not None:
        s.iloc[-1] = last
    return s


def _idx(monkeypatch, s):
    monkeypatch.setattr(P, '_index_px', lambda: pd.DataFrame({'SPX': s, 'KOSPI': s, 'KOSDAQ': s}))


def test_화요일엔_지난_금요일_주봉으로_판정(monkeypatch):
    s = _daily('2026-12-21', last=1.0)           # 월요일 폭락 — 끝난 주 기준이면 여전히 5주선 위
    _idx(monkeypatch, s)
    out = P.index_ok(TUE)
    for m in ('KR', 'KQ'):
        assert out[m]['date'] == '2026-12-18' and out[m]['ok'] is True
        assert out[m]['last'] == s['2026-12-18']
    assert P.index_stale(out, TUE) == []


@pytest.mark.parametrize('now', ['2026-12-18 10:00', '2026-12-18 15:29', '2026-12-18 15:30', '2026-12-19 18:23',
                                 '2026-12-20 23:59', '2026-12-21 08:40', '2026-12-22 11:46', '2026-12-24 20:00'])
def test_경계가_사이트_점검_시황판정과_같다(monkeypatch, now):
    now = pd.Timestamp(now)
    s = _daily(now.normalize())
    _idx(monkeypatch, s)
    got = P.index_ok(now)
    want = S.allowed_weeks(now)[0]               # 첫 값 = 끝난 주 중 가장 최근
    assert got['KR']['date'] == str(want.date())
    assert got['KR']['date'] == V.weekly_gate(s, 5, today=now)['week']
    assert P.index_stale(got, now) == [], '끝난 주를 제대로 골랐으면 낡은 것이 아니다(금요일 장중 포함)'


def test_한_주_밀린_지수는_여전히_경고(monkeypatch):
    _idx(monkeypatch, _daily('2026-12-11'))
    assert P.index_stale(P.index_ok(TUE), TUE) == ['KR', 'KQ']


def test_종목별_5주선도_끝난_주만(monkeypatch):
    s = _daily('2026-12-22', tz='Asia/Seoul', last=1.0)
    monkeypatch.setattr(P, '_hist', lambda sym, m: s)
    c = P.trend_ok([dict(sym='000001')], 'KR', TUE)[0]
    assert c['trend'] == 'OK' and not c.get('_excluded')
    w = [s[d] for d in ('2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11', '2026-12-18')]
    assert c['ma5w'] == round(sum(w) / 5, 2)


def test_미국_종목의_주는_뉴욕_마감에_끝난다(monkeypatch):
    s = _daily('2026-12-18', tz='America/New_York', last=1.0)
    monkeypatch.setattr(P, '_hist', lambda sym, m: s)
    f = lambda now: P.trend_ok([dict(sym='X')], 'US', pd.Timestamp(now))[0]['trend']   # noqa: E731
    assert f('2026-12-19 05:59') == 'OK', '뉴욕 금 15:59 — 아직 진행 중'
    assert f('2026-12-19 06:00') == '5주선 아래', '뉴욕 금 16:00 — 그 주 확정'


def test_코드_푸시로_계획표가_다시_만들어지지_않는다():
    """계획표는 토요일 정기 실행(과 사람이 누른 수동 실행)만 — main 푸시가 평일에 매수 목록을 바꾸지 않게(2026-12-22 차니)."""
    import yaml
    wf = yaml.safe_load(open(os.path.join(ROOT, '.github', 'workflows', 'live-plan.yml'), encoding='utf-8'))
    on = wf.get('on', wf.get(True))              # YAML 1.1 은 on 을 True 로 읽는다
    assert set(on) == {'workflow_dispatch', 'schedule'}
