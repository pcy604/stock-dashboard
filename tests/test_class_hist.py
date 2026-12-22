"""분류 변경 기록 — 수집 실패를 변경으로 적지 않고, 과거 날짜는 그날 분류를 쓴다 (2026-12-22)."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import class_hist as H
import market_panel as P


def _snap(d, **kr):
    return dict(asof=d, kr={s: dict(upjong=u, themes=t) for s, (u, t) in kr.items()}, us={})


def _run(*snaps):
    h = None
    for s in snaps:
        h = H.add(h, s)
    return h


def test_whole_theme_missing_once_is_not_a_change():
    a = {f's{i}': ('철강', ['철도', '원전']) for i in range(6)}
    b = {s: ('철강', ['원전']) for s in a}
    h = _run(_snap('2026-11-01', **a), _snap('2026-11-08', **b), _snap('2026-11-15', **a))
    assert all(len(v) == 1 for v in h['kr'].values()) and h['wait'] == {}
    h = _run(_snap('2026-11-01', **a), _snap('2026-11-08', **b), _snap('2026-11-15', **b))
    assert h['kr']['s0'][-1] == ['2026-11-15', '철강', ['원전']]      # 두 번 연속이면 폐지


def test_one_stock_leaving_is_a_change_and_missing_stock_is_carried():
    a = {f's{i}': ('철강', ['철도']) for i in range(6)}
    b = dict(a, s0=('화학', []))
    b.pop('s1')
    h = _run(_snap('2026-11-01', **a), _snap('2026-11-08', **b))
    assert h['kr']['s0'] == [['2026-11-01', '철강', ['철도']], ['2026-11-08', '화학', []]] and len(h['kr']['s1']) == 1


def test_same_day_is_not_added_twice():
    a = _snap('2026-11-01', s=('철강', ['철도']))
    h = _run(a)
    assert H.add(json.loads(json.dumps(h)), a) == h


def test_shipped_history_has_known_facts():
    h = json.load(open(os.path.join(ROOT, 'data', 'class_hist.json'), encoding='utf-8'))
    assert h['dates'][0] == '2026-10-27' and h['kr']['005930'][0][1] and len(h['kr']) > 3000 and len(h['us']) > 2000
    n = lambda t, d: sum(t in (H.at(v, d) or [0, 0, []])[2] for v in h['kr'].values())
    assert n('철도', '2026-11-24') >= 35                              # 그날 수집본에는 0종이었다(누락)
    assert n('데이터센터', '2026-11-10') == 0 < n('데이터센터', '2026-11-16')


def test_meta_uses_that_days_class_and_price():
    r = dict(mc=100., ind='A', hm='나', th=['b'], cls=[['2026-10-27', None, '가', ['a']], ['2026-12-01', None, '나', ['b']]])
    assert P._meta_at(r, '2026-11-30', .5) == dict(r, mc=50., hm='가', th=['a'])
    assert P._meta_at(r, '2026-12-01', 1.) == r
    assert P._meta_at(r, '2025-01-02', 1.)['th'] == ['a']            # 기록 전 = 첫 기록


def test_halted_stock_keeps_its_themes():
    """2026-12-22 대동 — 거래정지 첫날 네이버 테마 목록에서 빠졌을 뿐인데 '테마가 없어졌다'고 적혔다."""
    import sector_detail as D
    old = {'000490': dict(upjong='기계', themes=['로봇']), '000010': dict(upjong='은행', themes=['금리'])}
    kr = {'000490': dict(upjong='기계', themes=[]), '000010': dict(upjong='은행', themes=[])}
    assert D.keep_halted(kr, old, halted=lambda s: s == '000490') == ['000490']
    assert kr['000490']['themes'] == ['로봇'] and kr['000010']['themes'] == []
    many = {f'{i:06d}': dict(upjong='x', themes=['t']) for i in range(300)}
    assert D.keep_halted({}, many, halted=lambda s: True) == [], '대량 누락은 정지가 아니라 수집 실패다'
