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
import json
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


def test_저장은_월간곡선을_지우지_않는다(tmp_path, monkeypatch):
    """PBO 는 월간 수익률 행렬이 있어야 돈다. 자리를 아끼려고 곡선을 지우면
    남는 건 '고른 것들' 뿐이라 PBO 가 거짓으로 낮아진다(12-10 p1 사고).

    p2 저장 = 얇은 줄(tried.jsonl, 전 칸 · uid + 숫자)과 두꺼운 줄(cand.jsonl, 후보 ·
    월간곡선). 명세(spec)는 **아예 저장하지 않고** uid 로 되만든다.
    """
    monkeypatch.setattr(E, 'TRIED', str(tmp_path / 'tried.jsonl'))
    #   ⚠️ 2026-12-24 — JOURNAL 도 막아야 한다. load() 는 TRIED·JOURNAL·CAND 를 **셋 다** 읽는데
    #      여기서 JOURNAL 을 안 막아 두 테스트가 진짜 장부를 읽고 있었다. p5 가 저널에
    #      8,782칸을 쓰기 전까지는 저널이 비어 있어 **우연히** 통과했다(장식 테스트).
    monkeypatch.setattr(E, 'JOURNAL', str(tmp_path / 'journal.jsonl'))
    monkeypatch.setattr(E, 'CAND', str(tmp_path / 'cand.jsonl'))
    monkeypatch.setattr(E, 'OUT', str(tmp_path))
    done = {}
    base = f'{E.plan_ver("KR")}|0|KR|base'
    done[base] = dict(uid=base, stage=0, market='KR', 매도=457, CAGR=18.0, MDD=-29.7,
                      m_from='2019-02', m=[1, 2, 3], mu='bp')
    for i in range(60):                      # 절반은 자리표를 지배하는 후보
        uid = f'{E.plan_ver("KR")}|1b|KR|per:{i % E.NB}+x{i}:0'
        done[uid] = dict(uid=uid, stage=1, market='KR', 매도=100, CAGR=20.0 + i,
                         MDD=(-20.0 if i % 2 == 0 else -40.0), m_from='2019-02',
                         m=[1, 2, 3], mu='bp', spec={'x': i})
    n = E.compact(done)
    assert n == 60, 'compact 는 메모리의 명세만 뗀다(파일에는 애초에 없다)'
    assert all(r.get('m') for r in done.values()), '월간곡선은 남긴다'

    E.save_all(done)
    back = E.load()
    assert len(back) == len(done), '얇은 줄은 **전 칸**이 남아야 한다'
    assert not any(r.get('spec') for r in back.values()), '명세는 저장하지 않는다 — uid 로 되만든다'
    curves = [u for u, r in back.items() if r.get('m')]
    assert base in curves, '자리표는 언제나 곡선을 들고 있어야 한다(지배 판정의 기준선)'
    dom = [u for u, r in done.items() if E.dominates(r, 18.0, -29.7)]
    assert dom and set(dom) <= set(curves), '자리표를 지배한 칸의 곡선을 지우면 PBO 가 거짓이 된다'
    # uid 만으로 분류가 되살아난다
    assert back[dom[0]]['stage'] == 1 and back[dom[0]]['market'] == 'KR'


def test_1단계_조건은_절대값이_아니라_분위다():
    """절대값으로 자르면 조건이 아니라 **시기**를 고른다.

    'PER 6.6~11.2' 는 2018년과 2026년에 다른 자리다(12-07: 고정값 PSR 23.65% → 분위 9.45%).
    p1 이 전 기간 풀의 절대값으로 잘라 이 함정에 빠졌다 — p2 는 엔진의 pct_* 만 쓴다.
    """
    assert E.PCT_BINS[0][0] == 0.0 and E.PCT_BINS[-1][1] == 1.0, '분위 띠가 0~1 을 다 덮어야 한다'
    assert all(E.PCT_BINS[i][1] == E.PCT_BINS[i + 1][0] for i in range(len(E.PCT_BINS) - 1)), '빈틈 = 안 돌린 종목'
    assert len(E.PCT_CUTS) >= 9 and min(E.PCT_CUTS) <= 0.1 and max(E.PCT_CUTS) >= 0.9
    base = dict(filters=[dict(field='marcap', op='>=', value=1e11)])
    sp = E._pct_spec(base, [('per', 'pct_between', [0.0, 0.2])])
    ops = {f['op'] for f in sp['filters'] if f['field'] != 'marcap'}
    assert ops and ops <= {'pct<=', 'pct>=', 'pct_between'}, f'절대값 조건이 섞였다: {ops}'
    assert [f for f in sp['filters'] if f['field'] == 'marcap'], '시총 하한(모수)은 절대 건드리지 않는다'


def test_지배는_한쪽만_좋은_칸을_통과시키지_않는다():
    """p1 의 치명적 실수 — 단일 점수(최소 레짐 Calmar) 1등만 보고했더니 저변동만 뽑혀
    '이기는 전략이 없다'는 거짓 결론이 나왔다. p2 는 CAGR·MDD 두 축을 같이 본다."""
    b = dict(CAGR=18.0, MDD=-29.7)
    assert E.dominates(dict(CAGR=20.0, MDD=-25.0, 매도=100), b['CAGR'], b['MDD']) is True
    assert E.dominates(dict(CAGR=40.0, MDD=-60.0, 매도=100), b['CAGR'], b['MDD']) is False, \
        '수익을 2배로 올리고 낙폭도 2배면 개선이 아니다'
    assert E.dominates(dict(CAGR=20.0, MDD=-25.0, 매도=5), b['CAGR'], b['MDD']) is False, '매도가 적으면 성적이 아니다'
    assert E.dominates(dict(CAGR=20.0, MDD=-25.0, 매도=100), None, None) is False


def test_파레토_앞면():
    rows = [dict(이름='a', CAGR=20.0, MDD=-20.0, 매도=100),
            dict(이름='b', CAGR=30.0, MDD=-40.0, 매도=100),
            dict(이름='c', CAGR=15.0, MDD=-25.0, 매도=100),   # a 에 지배당한다
            dict(이름='d', CAGR=99.0, MDD=-10.0, 매도=3)]      # 매도 부족 → 제외
    got = {r['이름'] for r in E.pareto(rows)}
    assert got == {'a', 'b'}, got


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
        assert all(isinstance(u, str) for u in u0), '계획표는 uid 문자열을 준다(명세는 저장하지 않는다)'
        done = {u0[0]: dict(E._uid_meta(u0[0]), 매도=400, 점수=0.18, CAGR=18.0, MDD=-29.7,
                            장세={'상승': -15.0, '횡보': 3.0, '하락': 43.0})}
        s1 = E.plan('KR', P(), done)
        # 1단계를 끝낸 장부를 두 가지 순서로 만든다 — 성적까지 똑같게(동점 포함)
        cell = lambda u: dict(E._uid_meta(u), 매도=100, 점수=0.4, CAGR=10.0, MDD=-30.0)
        a = dict(done, **{u: cell(u) for u in s1})
        b = dict(done, **{u: cell(u) for u in reversed(s1)})
        assert E.plan('KR', P(), a) == E.plan('KR', P(), b)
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


def test_uid_하나로_명세를_되만든다():
    """p2 는 명세를 저장하지 않는다 — uid 가 유일한 열쇠다. 어느 꼬리표든 되만들 수 있어야 하고,
    조건은 **전부 분위**여야 한다.

    12-10 실측: 1c(임계) 칸 396개가 전멸했다. `_uid_meta` 가 보고서 표시용으로 `구간=None` 을
    덮어쓰는데 `spec_of` 가 그 열쇠를 명세에 썼다 — 보고용 열과 계산용 열을 한 이름으로 쓰면 이렇게 된다.
    """
    base = dict(filters=[dict(field='marcap', op='>=', value=1e11)],
                start='2017-06-01', end='2026-12-05', logic='')
    uids = ['p2|0|KR|base',
            'p2|1b|KR|per:0',
            'p2|1c|KR|per:pct<=0.1',
            'p2|1c|KR|rs_chg:13:pct>=0.9',
            'p2|2a|KR|per:0+psr:3',
            'p2|2b|KR|per:0+psr:3+rs:4',
            'p2|3|KR|per:0+psr:3~흑자전환+이익가속',
            'p2|4a|KR|per:0+psr:3~흑자전환+이익가속~max_pos=15',
            'p2|4b|KR|per:0+psr:3~흑자전환+이익가속~cooldown=4,max_pos=15',
            # 4c — 핵심 4축을 **동시에** 건 전수 격자(2026-12-21). 키는 정렬해 적는다.
            'p2|4c|KR|per:0+psr:3~흑자전환+이익가속~max_pos=40,max_w=0.15,rebalance=4,trail=20']
    for u in uids:
        m = E._uid_meta(u)
        assert m and m['stage'] is not None, u
        s = E.spec_of(u, base)
        assert s, u
        pct = [f for f in s['filters'] if str(f.get('op')).startswith('pct')]
        if m['tag'] != '0':
            assert pct, f'{u}: 분위 조건이 하나도 없다'
            for f in pct:
                v = f['value']
                xs = v if isinstance(v, (list, tuple)) else [v]
                assert all(0.0 <= float(x) <= 1.0 for x in xs), f'{u}: 분위가 아니다 {f}'
        assert not any(f.get('op') in ('<=', '>=') and f.get('field') != 'marcap'
                       and not str(f.get('field', '')).startswith(('op_turn', 'acc', 'nh', 'ma_'))
                       for f in s['filters']), f'{u}: 절대값 조건이 섞였다'


# ─────────── 2026-12-20 p3 — 측정 조건 고정·중복 제거 (차니 "한 번 하고 진짜 안 한다") ───────────
class _FakePanel:
    def __init__(self, n=10, seed=0, bump=None):
        rng = np.random.default_rng(seed)
        self.dates = pd.date_range('2020-01-06', periods=n, freq='W-MON')
        self.syms = pd.Index(['000001', '000002', '000003'])
        a = rng.normal(size=(n, 3)).astype('float32')
        if bump is not None:
            a[bump, 0] += 1
        self._base = {'close': pd.DataFrame(a, index=self.dates, columns=self.syms)}


def test_종료일은_실행일이_아니다(tmp_path, monkeypatch):
    """p2 는 end = today 라 같은 칸이 8개 창에서 재졌다. 고정값이 없으면 **실행을 거부**해야 한다."""
    monkeypatch.setattr(E, 'MANIFEST', str(tmp_path / 'manifest.json'))
    monkeypatch.setattr(E, 'FROZEN', {})
    with pytest.raises(RuntimeError):
        E.base_spec('KR')


def test_지문은_끝에_붙는_주에는_안_바뀌고_과거가_바뀌면_바뀐다():
    P, end = _FakePanel(10), str(_FakePanel(10).dates[6].date())
    longer = _FakePanel(12)                       # 같은 시드 = 같은 과거 + 끝에 2주
    longer._base['close'].iloc[:10] = P._base['close'].to_numpy()
    assert E.data_fp(P, end) == E.data_fp(longer, end), '새 주가 붙는 것은 같은 측정 조건이다'
    assert E.data_fp(P, end) != E.data_fp(_FakePanel(10, bump=3), end), '종료일 전 값이 바뀌면 다른 조건이다'
    assert E.data_fp(P, end) == E.data_fp(_FakePanel(10, bump=8), end), '종료일 뒤 값은 측정에 안 쓰인다'


def test_지문이_다르면_돌지_않는다(tmp_path, monkeypatch):
    monkeypatch.setattr(E, 'MANIFEST', str(tmp_path / 'manifest.json'))
    monkeypatch.setattr(E, 'FROZEN', {})
    monkeypatch.setattr(E, '_index_series', lambda: {})
    monkeypatch.setattr(E, '_gate_or_exit', lambda: None)
    m = E.ensure_manifest({'KR': _FakePanel(10)}, 'r1')
    assert m['end'] == str(_FakePanel(10).dates[-3].date()), '종료일 = 마지막 주에서 2주 앞'
    E.ensure_manifest({'KR': _FakePanel(11)}, 'r2')            # 끝에 한 주 — 통과
    monkeypatch.setattr(E, 'FROZEN', {})
    with pytest.raises(SystemExit):
        E.ensure_manifest({'KR': _FakePanel(11, bump=2)}, 'r3')  # 과거가 바뀜 — 거부
    runs = json.load(open(tmp_path / 'manifest.json', encoding='utf-8'))['runs']
    assert [r['ok'] for r in runs] == [True, True, False], '거부한 실행도 기록에 남는다'


def test_같은_명세는_같은_지문():
    a = dict(filters=[dict(field='per', op='pct<=', value=0.1)], end='2026-12-04', logic='')
    b = json.loads(json.dumps(a))
    assert E.spec_sig(a) == E.spec_sig(b)
    b['filters'][0]['value'] = 0.2
    assert E.spec_sig(a) != E.spec_sig(b)


def test_3팩터_uid_는_순서가_정규화된다():
    b0 = f'{E.plan_ver("KR")}|0|KR|base'
    done = {b0: dict(uid=b0, stage=0, market='KR', CAGR=10.0, MDD=-30.0, 매도=100)}
    u = f'{E.plan_ver("KR")}|2a|KR|per:0+psr:3'
    done[u] = dict(E._uid_meta(u), uid=u, CAGR=20.0, MDD=-20.0, 매도=100)
    out = E._s2_triple_uids('KR', done)
    bodies = [x.split('|')[3] for x in out]
    for bd in bodies:
        fs = [p.split(':')[0] for p in bd.split('+')]
        assert fs == sorted(fs), f'팩터 순서가 정규화되지 않았다: {bd}'
    assert len(bodies) == len(set(bodies))


def test_다른_판의_줄은_읽지_않는다(tmp_path, monkeypatch):
    monkeypatch.setattr(E, 'TRIED', str(tmp_path / 'tried.jsonl'))
    #   ⚠️ 2026-12-24 — JOURNAL 도 막아야 한다. load() 는 TRIED·JOURNAL·CAND 를 **셋 다** 읽는데
    #      여기서 JOURNAL 을 안 막아 두 테스트가 진짜 장부를 읽고 있었다. p5 가 저널에
    #      8,782칸을 쓰기 전까지는 저널이 비어 있어 **우연히** 통과했다(장식 테스트).
    monkeypatch.setattr(E, 'JOURNAL', str(tmp_path / 'journal.jsonl'))
    monkeypatch.setattr(E, 'CAND', str(tmp_path / 'cand.jsonl'))
    with open(E.TRIED, 'w', encoding='utf-8') as f:
        f.write(json.dumps({'uid': 'p2|0|KR|base', 'CAGR': 18.0}) + '\n')
        f.write(json.dumps({'uid': f'{E.plan_ver("KR")}|0|KR|base', 'CAGR': 17.0}) + '\n')
    assert list(E.load()) == [f'{E.plan_ver("KR")}|0|KR|base']


def test_엔진_동점_정렬은_안정적이다():
    """RS 는 0~99 백분위라 동점이 흔하다 — 기본 quicksort 는 동점 순서를 보장하지 않는다."""
    src = open(os.path.join(os.path.dirname(__file__), '..', 'quant_engine.py'), encoding='utf-8').read()
    assert "np.argsort(-rk[t, cand], kind='stable')" in src
    lp = open(os.path.join(os.path.dirname(__file__), '..', 'live', 'plan.py'), encoding='utf-8').read()
    assert "(-x['n'], -x['rs'], x['sym'])" in lp, '실전 계획표도 동점은 종목코드 순'


def test_데이터가_최종이_아니면_고정하지_않는다(tmp_path, monkeypatch):
    monkeypatch.setattr(E, 'MANIFEST', str(tmp_path / 'manifest.json'))
    monkeypatch.setattr(E, 'GATE', str(tmp_path / 'gate.json'))
    monkeypatch.setattr(E, 'FROZEN', {})
    monkeypatch.setattr(E, '_index_series', lambda: {})
    json.dump({'data_final': False}, open(tmp_path / 'gate.json', 'w'))
    with pytest.raises(SystemExit) as ei:
        E.ensure_manifest({'KR': _FakePanel(10)}, 'r1')
    assert ei.value.code == 0, '대기는 실패가 아니다(빨간불 금지)'
    assert not (tmp_path / 'manifest.json').exists()


def test_s4_grid_applies_every_axis_at_once():
    """4c 는 S4_GRID 축을 **전부 동시에** 건다 — 하나라도 빠지면 '그 조합을 돌렸다'가 거짓이 된다.

    ⚠️ 손절은 **고점 대비**다(CLAUDE.md) — `exit.trail` 에 들어가야 하고 `exit.stop` 이면 안 된다.
    """
    E = _ex()
    S = E._mod('sweep')
    assert E.S4_GRID == ['max_pos', 'max_w', 'rebalance', 'trail'], E.S4_GRID
    n = 1
    for k in E.S4_GRID:
        assert S.SENS.get(k), f'{k} 의 눈금이 sweep.SENS 에 없다'
        n *= len(S.SENS[k])
    assert n == 4928, n                      # 8×8×7×11 — 늘리면 측정 기간이 곱으로 뛴다
    base = E.base_spec('KR', preset='v19', start='2017-06-01', end='2026-12-05')
    u = 'p2|4c|KR|per:0+psr:3~흑자전환+이익가속~max_pos=40,max_w=0.15,rebalance=4,trail=20'
    m = E._uid_meta(u)
    assert m['stage'] == 4 and m['조합'] == {
        'max_pos': '40', 'max_w': '0.15', 'rebalance': '4', 'trail': '20'}, m
    s = E.spec_of(u, base)
    assert s['max_pos'] == 40 and s['max_w'] == 0.15 and s['rebalance'] == 4, s
    assert (s.get('exit') or {}).get('trail') == [[0, 20.0]], s.get('exit')
    assert not (s.get('exit') or {}).get('stop'), '손절은 고점 대비여야 한다(진입가 대비 금지)'
