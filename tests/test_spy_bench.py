"""SPY 벤치마크 원천 — 2026-12-21 미국 쪽 8일 정지의 원인.

`leaders_accel.build()` 가 `px_SPY.csv` 를 맨몸 `read_csv` 로 읽고 있었다.
2026-10-10 에 원천을 prices 로 옮기면서 `leaders_build.bench()` 만 고치고 호출부를 빠뜨렸고,
캐시가 축출되자 FileNotFoundError 로 신호 발행이 죽었다(weekly-accel run 48~55).
"""
import os
import sys
import types

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import leaders_accel as A  # noqa: E402

SRC = open(A.__file__, encoding='utf-8').read()


def test_px_SPY_를_맨몸으로_읽지_않는다():
    """캐시가 비어도 죽지 않아야 한다 — 그게 8일을 날린 실패다."""
    for ln in SRC.splitlines():
        if 'px_SPY.csv' in ln and 'read_csv' in ln:
            assert False, f'px_SPY.csv 를 그대로 읽는 줄이 남아 있다: {ln.strip()}'
    #   벤치마크 조회는 한 곳(_spy)으로 모은다
    assert 'def _spy(' in SRC
    #   코드에서 그 경로를 만드는 줄은 _spy 안의 한 줄뿐이어야 한다(주석·독스트링은 센다).
    code = [ln for ln in SRC.splitlines()
            if 'px_SPY.csv' in ln and 'os.path.join' in ln]
    assert len(code) == 1, f'px_SPY.csv 경로를 만드는 줄이 {len(code)}개다: {code}'


def test_spy_는_prices_를_1순위로_쓴다(monkeypatch):
    idx = pd.date_range('2024-01-05', periods=4, freq='W-FRI')
    want = pd.DataFrame({'Close': [100.0, 101.0, 102.0, 103.0]}, index=idx)
    ps = types.ModuleType('price_store')
    ps.get = lambda sym, market='US', **k: want if (sym, market) == ('SPY', 'US') else None
    monkeypatch.setitem(sys.modules, 'price_store', ps)
    got = A._spy(idx)
    assert list(got) == [100.0, 101.0, 102.0, 103.0]


def test_prices_가_비면_이유를_말하고_멈춘다(monkeypatch, tmp_path):
    """조용히 NaN 으로 넘기지 않는다 — 알파가 0 으로 보이면 그게 더 나쁘다."""
    idx = pd.date_range('2024-01-05', periods=3, freq='W-FRI')
    ps = types.ModuleType('price_store')
    ps.get = lambda sym, market='US', **k: None
    monkeypatch.setitem(sys.modules, 'price_store', ps)
    monkeypatch.setattr(A, 'BASE', str(tmp_path))           # 옛 CSV 도 없는 상태
    lb = types.ModuleType('leaders_build')

    def _boom():
        raise RuntimeError('SPY 주봉을 얻지 못했다')
    lb.bench = _boom
    monkeypatch.setitem(sys.modules, 'leaders_build', lb)
    try:
        A._spy(idx)
    except RuntimeError as e:
        assert 'SPY' in str(e) and 'leaders_build.py update' in str(e)
    else:
        assert False, '벤치마크가 없는데 조용히 넘어갔다'


def test_옛_CSV_가_있으면_쓴다(monkeypatch, tmp_path):
    idx = pd.date_range('2024-01-05', periods=2, freq='W-FRI')
    d = tmp_path / 'data' / 'leaders_cache'
    d.mkdir(parents=True)
    pd.DataFrame({'Close': [10.0, 11.0]}, index=idx).to_csv(d / 'px_SPY.csv')
    ps = types.ModuleType('price_store')
    ps.get = lambda sym, market='US', **k: None
    monkeypatch.setitem(sys.modules, 'price_store', ps)
    monkeypatch.setattr(A, 'BASE', str(tmp_path))
    assert list(A._spy(idx)) == [10.0, 11.0]


def test_캐시_저장이_발행_성공에_묶여_있지_않다():
    """🚨 되살아날 수 없는 교착을 막는다 (2026-12-21).

    `market.db 저장`·`캐시 저장`·`Release 백업` 이 `steps.publish.outcome == 'success'` 에
    걸려 있으면: 캐시 축출 → 발행 실패 → 저장 skip → 다음 회차도 캐시 없음 → 영원히 같은 자리.
    실제로 8일(run 48~55) 돌았고 backfill 84분치 재적재까지 버려졌다.
    DB 를 쓰는 단계는 **적재**다. 발행은 읽기만 한다.
    """
    import yaml
    wf = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      '.github', 'workflows', 'weekly-accel.yml')
    steps = yaml.safe_load(open(wf, encoding='utf-8'))['jobs']['accel']['steps']
    saves = [s for s in steps if '저장' in s.get('name', '') or '백업(Release' in s.get('name', '')]
    assert saves, '저장 단계를 못 찾았다'
    for s in saves:
        cond = str(s.get('if') or '')
        assert 'steps.publish' not in cond, \
            f"'{s['name']}' 가 발행 성공에 묶여 있다 — 캐시가 한 번 날아가면 영영 못 돌아온다"
        assert 'steps.load.outcome' in cond, f"'{s['name']}' 는 적재 성공에 걸어야 한다"
    assert any(s.get('id') == 'load' for s in steps), 'DB 를 쓰는 적재 단계에 id: load 가 없다'
