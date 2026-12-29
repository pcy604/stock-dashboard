"""미국 묶음 시세 — 야후가 중간에 막으면 빠진 종목을 다시 받는다 (2026-12-29)."""
import marketcap_refresh as M

PX = (10.0, '2026-12-28')


def test_막혀서_빠진_종목을_다시_받는다(monkeypatch):
    monkeypatch.setattr(M.time, 'sleep', lambda s: None)
    calls = []

    def dl(x):
        calls.append(list(x))
        return {s: PX for s in x if s == 'AAPL' or len(calls) > 2}      # 첫 바퀴에는 AAPL 만 온다
    got = M.bulk_close(['AAPL', 'AES', 'DEADW'], {'AAPL', 'AES'}, dl, size=2)
    assert set(got) == {'AAPL', 'AES'}
    assert calls[2:] == [['AES']]                                        # 죽은 티커는 다시 묻지 않는다


def test_계속_막혀도_정해진_횟수에서_멈추고_받은_것은_지킨다(monkeypatch):
    monkeypatch.setattr(M.time, 'sleep', lambda s: None)
    calls = []

    def dl(x):
        calls.append(x)
        if 'BAD' in x:
            raise RuntimeError('Too Many Requests')
        return {s: PX for s in x}
    assert set(M.bulk_close(['OK', 'BAD'], {'OK', 'BAD'}, dl, size=1)) == {'OK'}
    assert len(calls) == 2 + 3


def test_시간_상한을_넘기면_멈춘다():
    assert M.bulk_close(['A'], {'A'}, lambda x: {s: PX for s in x}, budget=-1) == {}


def test_기준일은_시세가_나온_마지막_거래일():
    t = M.pd.Timestamp('2026-12-29')
    assert M.last_session(lambda x: {'SPY': (1.0, '2026-12-28'), 'AAPL': (1.0, '2026-12-29')}, t) == '2026-12-29'
    assert M.last_session(lambda x: {}, t) == '2026-12-28'               # 못 받으면 어제


def test_시세가_없는_소수는_한_번만_다시_묻는다(monkeypatch):
    monkeypatch.setattr(M.time, 'sleep', lambda s: None)
    calls = []

    def dl(x):
        calls.append(x)
        return {}
    M.bulk_close(['HALT'], {'HALT'}, dl)
    assert len(calls) == 2
