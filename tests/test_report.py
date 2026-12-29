"""리포트 만들기(report/build.py): 숫자가 바뀌면 글·표·그림이 같이 바뀌고, 결론이 깨지면 표시하고, 이름표 없는 숫자·문체 위반은 막는다."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = os.path.join(ROOT, 'report'); sys.path.insert(0, R)
import build as B

O = dict(org='o', title='t', subtitle='s', notice='n', chapters=[dict(file='a', title='가')])
N = lambda **k: dict({x: dict(v=v) for x, v in k.items()}, asof=dict(v='2026-12-11'))
go = lambda t, n: B.render(n, '2026-12-28', 1, '확정', O, object(), lambda f: t)


def test_number_flows_and_claim_guard():
    t = '전략은 {{a|.1f}}%임. {% a > b %}전략이 지수를 상회함.{% end %}\n\n{tab 표 | 출처: 가}\n| 가 | 나 |\n|---|---:|\n| 값 | {{a|.1f}} |'
    p, d = go(t, N(a=12.34, b=10)); assert p.count('12.3') == 2 and not d.warn and not d.err and '재검토 필요' not in p
    p, d = go(t, N(a=8.0, b=10)); assert p.count('8.0') == 2 and len(d.warn) == 1 and '재검토 필요' in p and '확정 전' in p


def test_blocks_untagged_numbers_and_style():
    n = N(a=1)
    assert go('수익률은 12%임.', n)[1].err
    assert go('수익률이 낮았다.', n)[1].err and go('수익률이 낮습니다.', n)[1].err and go('우리는 측정함.', n)[1].err and go('## 무엇을 했나?', n)[1].err
    assert go('없는 {{zz}} 값임.', n)[1].err and go('| 가 | 나 |\n|---|---|\n| 하나 |', n)[1].err
    assert not go('[[2026년]] 기준 {{a}}개를 측정함.', n)[1].err


def test_minus_and_versions():
    assert B.fmt(-0.04, '.1f') == '0.0' and B.fmt(-3.21, '.1f') == '−3.2' and B.fmt(1234.0, ',') == '1,234'
    assert B.diff(N(a=1, b=2), N(a=1, b=3, c=4)) == {'b': [2, 3], 'c': [None, 4]}


def test_real_report_is_clean():
    """실제 글: 이름표 없는 숫자·문체 위반·없는 이름표가 없고, 만들어 둔 숫자와 화면이 같다."""
    n = json.load(open(os.path.join(R, 'numbers.json'), encoding='utf-8')); p, d = B.render(n, 'x', 1, '확정'); assert not d.err, d.err[:5]
    import collect
    m = dict(collect.flat(json.load(open(os.path.join(R, 'data', 'ledger.json'), encoding='utf-8')), 'ledger')); assert all(abs(n[k]['v'] - v) < 1e-3 for k, v in m.items() if isinstance(v, (int, float)))


def test_규칙을_끈_시험은_켠_것보다_많이_투자한다():
    """2026-12-28 켬/끔 숫자를 거꾸로 넣은 적이 있다."""
    d = json.load(open(os.path.join(R, 'data', 'idle.json'), encoding='utf-8')); assert all(v['on']['inv'] < v['off']['inv'] for v in d.values())


def test_화면은_만들어_둔_문서를_그대로_보여_준다():
    import pytest; pytest.importorskip('streamlit'); import ui_lab_report as U
    h, css = U._doc.__wrapped__(0); assert h.count('<section') >= 8 and '재검토 필요</b>' not in h and 'body{' not in css and '@page' not in css and 'http' not in css
