# -*- coding: utf-8 -*-
"""research/exhaustive_search.py 단위 검사 — 패널·네트워크 없이 돈다.

여기서 지키는 것은 **방법**이다(숫자가 아니다).
  ① 장세 이름표가 연속 구간이 아니다 = 단순 시계열 반분할이 아니다(차니 금지 2026-12-10)
  ② 종목 반분할이 해시로 **항상 같게** 갈린다(실행마다 달라지면 비교가 안 된다)
  ③ 매도 적은 시도는 점수가 없다
  ④ 월간곡선이 bp 정수로 적히고 공통 달력에 되돌려진다
  ⑤ 압축이 월간곡선을 지우지 않는다(상위만 남기면 PBO 가 거짓으로 낮아진다)
"""
from __future__ import annotations

import importlib.util
import os

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ex():
    sp = importlib.util.spec_from_file_location('_ex_t', os.path.join(ROOT, 'research', 'exhaustive_search.py'))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


E = _ex()


def _bench(n=300):
    """오르다 급락하고 다시 오르는 벤치마크 — 세 장세가 다 나오게."""
    i = pd.date_range('2018-01-07', periods=n, freq='W')
    x = np.concatenate([np.linspace(100, 160, n // 3),
                        np.linspace(160, 95, n // 3),
                        np.linspace(95, 150, n - 2 * (n // 3))])
    return pd.Series(x, index=i)


def test_장세_이름표가_연속구간이_아니다():
    lab = E.regime_labels(_bench())
    for nm in ('상승', '횡보', '하락'):
        assert (lab == nm).sum() > 0, f'{nm} 장세가 한 주도 없다 — 분류가 망가졌다'
    # 같은 이름표가 떨어진 자리에서 다시 나타나야 한다(= 시간 토막이 아니다)
    up = np.flatnonzero((lab == '상승').to_numpy())
    assert up.size > 2
    assert (np.diff(up) > 1).any(), '상승 장세가 한 덩어리뿐 — 시계열 분할과 구별이 안 된다'


def test_장세별_초과수익_부호():
    bm = _bench()
    eq = pd.Series(np.linspace(100, 400, len(bm)), index=bm.index)   # 늘 오르는 전략
    g = E.regime_excess(eq, bm)
    assert set(g) >= {'상승', '횡보', '하락', '주수'}
    assert g['하락'] is not None and g['하락'] > 0, '하락장에서 벤치마크를 이겨야 한다(전략은 계속 오른다)'
    assert sum(g['주수'].values()) <= len(bm)


def test_반분할은_해시라_항상_같다():
    syms = [f'{i:06d}' for i in range(400)]
    a, b = E.half_mask(syms), E.half_mask(syms)
    assert (a == b).all(), '실행마다 분할이 바뀌면 A/B 비교가 무의미하다'
    assert 0.3 < a.mean() < 0.7, f'한쪽으로 쏠렸다({a.mean():.2f})'
    assert (E.half_mask(syms[::-1]) == a[::-1]).all(), '순서가 분할을 바꾸면 안 된다'


def test_매도가_적으면_점수가_없다():
    assert E.scored({'매도': E.MIN_SELL - 1, '점수': 9.9}) is None
    assert E.scored({'매도': E.MIN_SELL + 1, '점수': 0.5}) == 0.5
    assert E.scored({'매도': 500, '점수': None}) is None
    assert E.scored({'매도': 500, '점수': float('nan')}) is None


def test_월간곡선_bp정수_공통달력():
    eq = pd.Series(np.linspace(100, 200, 120), index=pd.date_range('2019-01-06', periods=120, freq='W'))
    f, m = E.monthly(eq)
    assert f and len(m) > 20
    assert all(isinstance(x, int) for x in m), 'bp 정수로 적어야 파일이 절반이 된다'
    rows = [dict(m_from='2019-02', m=m, mu='bp'), dict(m_from='2019-06', m=m[:10], mu='bp')]
    M, keep = E._matrix(rows + [dict(m_from='2019-02', m=m, mu='bp')] * 2)
    assert M.shape[1] == 4 and len(keep) == 4
    assert abs(M).max() < 1.0, 'bp 를 소수로 되돌리지 않았다'
    assert (M[:4, 1] == 0).all(), '시작이 늦은 시도는 그 전 달이 0(현금)이어야 한다'


def test_압축은_월간곡선을_지우지_않는다():
    done = {}
    for i in range(E.KEEP_SPEC + 20):
        done[str(i)] = dict(uid=str(i), stage=1, market='KR', 매도=100, 점수=i / 100,
                            m_from='2019-02', m=[1, 2, 3], mu='bp', spec={'x': i})
    n = E.compact(done)
    assert n == 20, f'상위 {E.KEEP_SPEC}개만 명세를 남겨야 한다(지운 것 {n})'
    assert all(r.get('m') for r in done.values()), 'PBO 가 거짓으로 낮아진다 — 월간곡선은 남긴다'
    assert sum(1 for r in done.values() if r.get('spec')) == E.KEEP_SPEC


def test_1단계_구간경계는_분위수다():
    class P:
        def get(self, _f):
            return np.concatenate([np.linspace(1, 10, 2000), np.linspace(10, 1e6, 100)])   # 꼬리가 긴 분포

    bb = E.bucket_bounds(P(), 'per', nb=5)
    assert len(bb) == 5
    assert all(bb[i][1] == bb[i + 1][0] for i in range(4)), '구간이 붙어 있어야 한다(빈틈=안 돌린 종목)'
    assert bb[0][1] < 10 and bb[-1][1] > 1e4, '값 균등 분할이면 구간 하나에 다 몰린다'
    # 구간마다 종목 수가 비슷해야 한다 = 분위수로 잘렸다는 뜻
    v = P().get('per')
    cnt = [((v >= lo) & (v <= hi)).sum() for lo, hi in bb]
    assert max(cnt) / min(cnt) < 3, f'구간별 종목 수가 너무 다르다 {cnt}'


def test_계획표는_유한하고_단계가_순서대로_열린다():
    """1단계가 안 끝나면 2단계 칸이 나오지 않는다 — 안 끝난 1단계로 2단계 격자를 좁히면 틀린다."""
    class P:
        syms = pd.Index([f'{i:06d}' for i in range(50)])

        def get(self, _f):
            return np.linspace(0, 100, 3000)

    spec_cache = {}

    def fake_base(market, preset='v19', start=None, end=None):
        return dict(filters=[dict(field='marcap', op='>=', value=1e11)], start='2017-06-01', end='2026-12-05')

    E.base_spec, old = fake_base, E.base_spec
    try:
        u0 = E.plan('KR', P(), {})
        assert len(u0) == 1 and u0[0]['stage'] == 0, '빈 장부에서는 자리표(출발 v1.9)가 먼저다'
        done0 = {u0[0]['uid']: dict(u0[0], 매도=400, 점수=0.18,
                                    장세={'상승': -15.0, '횡보': 3.0, '하락': 43.0})}
        u = E.plan('KR', P(), done0)
        assert u and all(x['stage'] == 1 for x in u), '자리표 뒤에는 1단계만 열려야 한다'
        assert len(u) == len(E.FIELDS) * E.NB
        assert len({x['uid'] for x in u}) == len(u), 'uid 가 겹치면 이어 돌리기가 깨진다'
        # 1단계를 전부 끝낸 척 → 2단계가 열린다
        done = dict(done0, **{x['uid']: dict(x, 매도=100, 점수=0.4 + i / 1000, CAGR=10.0, spec=x['spec'])
                              for i, x in enumerate(u)})
        u2 = E.plan('KR', P(), done)
        assert u2 and all(x['stage'] == 2 for x in u2)
        assert len({x['uid'] for x in u2}) == len(u2)
        assert len(u2) < 400, f'2단계 칸이 너무 많다({len(u2)}) — 한 번에 안 끝난다'
    finally:
        E.base_spec = old
    assert spec_cache == {}


def test_단순_시계열_반분할을_쓰지_않는다():
    """차니 금지(2026-12-10). 검증 설명에 금지 문구가 남아 있어야 한다 — 누가 되살리면 터진다."""
    src = open(os.path.join(ROOT, 'research', 'exhaustive_search.py'), encoding='utf-8').read()
    assert '단순 시계열 반분할' in src
    v = E.validate({}, {})
    assert '안 쓰는 것' in v['방법'] and '반분할' in v['방법']['안 쓰는 것']
    assert v['방법']['종목반분할'].startswith('종목 코드 해시')


@pytest.mark.parametrize('st', [1, 2, 3, 4])
def test_보고서가_빈_장부에서도_만들어진다(st):
    r = E.report({'a': dict(uid='a', stage=st, market='KR', 이름='t', 매도=100, 점수=0.3,
                            CAGR=1.0, MDD=-2.0, 승률=30.0, Sharpe=0.4, 필드='per', 구간=0,
                            구간수=5, 하한=1.0, 상한=2.0, 장세={'상승': 1.0, '횡보': None, '하락': -1.0})},
                 E.validate({}, {}), {})
    assert '무인 전수 백테스트' in r and '단순 시계열 반분할' in r


def test_장세_합격선은_0이_아니라_v19다():
    """0 을 선으로 쓰면 v1.9 자신도 떨어진다(12-10 실측 상승장 -15%p) — 아무도 못 넘는 선은 쓸모없다."""
    base = {'장세': {'상승': -15.0, '횡보': 3.0, '하락': 43.0}}
    better = {'장세': {'상승': -10.0, '횡보': 5.0, '하락': 45.0}}
    worse = {'장세': {'상승': -35.0, '횡보': 20.0, '하락': 49.0}}
    assert E.regime_pass(better, base) is True
    assert E.regime_pass(worse, base) is False, '한 장세라도 v1.9 보다 못하면 불합격'
    assert E.regime_pass(better, None) is None, "자리표가 없으면 '모른다'(❌ 가 아니다)"
    assert E.regime_pass({'장세': {'상승': None, '횡보': 5.0, '하락': 1.0}}, base) is None
    assert E._mark(None) == '-' and E._mark(False) == '❌' and E._mark(True) == '✅'


def test_계획표는_장부_순서에_좌우되지_않는다():
    """같은 PLAN_VER·같은 결과라면 **어느 기계에서 읽어도 같은 칸**이 나와야 한다.

    12-10 사고: CI 가 내 로컬에 없던 209칸을 새로 만들었다. 2·4단계의 난수 표본이
    `done.values()` 순서로 만든 목록에서 뽑혀, 장부를 읽은 순서가 다르면 다른 짝이 나왔다.
    계획표가 '유한'한 근거가 무너진다 — 돌릴수록 새 칸이 생기니 영원히 끝나지 않는다.
    """
    def fake_base(market, preset='v19', start=None, end=None):
        return dict(filters=[dict(field='marcap', op='>=', value=1e11)], start='2017-06-01', end='2026-12-05')

    class P:
        syms = pd.Index([f'{i:06d}' for i in range(50)])

        def get(self, _f):
            return np.linspace(0, 100, 3000)

    old, E.base_spec = E.base_spec, fake_base
    try:
        u0 = E.plan('KR', P(), {})
        done = {u0[0]['uid']: dict(u0[0], 매도=400, 점수=0.18,
                                   장세={'상승': -15.0, '횡보': 3.0, '하락': 43.0})}
        s1 = E.plan('KR', P(), done)
        # 1단계를 끝낸 장부를 두 가지 순서로 만든다 — 점수까지 똑같게(동점 포함)
        a = dict(done, **{x['uid']: dict(x, 매도=100, 점수=0.4, CAGR=10.0, spec=x['spec']) for x in s1})
        b = dict(done, **{x['uid']: dict(x, 매도=100, 점수=0.4, CAGR=10.0, spec=x['spec'])
                          for x in reversed(s1)})
        assert [x['uid'] for x in E.plan('KR', P(), a)] == [x['uid'] for x in E.plan('KR', P(), b)]
    finally:
        E.base_spec = old


def test_시각만_바뀌면_파일을_쓰지_않는다(tmp_path):
    """계획표를 다 끝낸 실행이 '마지막 갱신' 한 줄 때문에 6시간마다 커밋을 남겼다(12-10)."""
    p = tmp_path / 'r.md'
    drop = lambda ln: ln.startswith('마지막 갱신')
    assert E._write_if_changed(str(p), '마지막 갱신 1\n본문 A', drop) is True
    assert E._write_if_changed(str(p), '마지막 갱신 2\n본문 A', drop) is False, '시각만 달라졌다 — 쓰지 않는다'
    assert p.read_text(encoding='utf-8').startswith('마지막 갱신 1'), '쓰지 않았으니 옛 내용 그대로'
    assert E._write_if_changed(str(p), '마지막 갱신 2\n본문 B', drop) is True, '본문이 달라졌으면 쓴다'
