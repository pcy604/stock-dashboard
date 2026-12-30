"""2026-12-22 — 네이버 일봉의 시간외 가격(2026-09-14~)을 정규장 가격으로 덮는다."""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import kr_price as K  # noqa: E402

D = pd.to_datetime(['2026-09-10', '2026-09-11', '2026-09-14', '2026-09-15', '2026-09-16'])


def _df(o, h, l, c, ix=D):
    return pd.DataFrame(dict(Open=o, High=h, Low=l, Close=c, Volume=1), index=ix).astype(float)


def test_개장일부터만_덮는다():
    nv = _df([100] * 5, [110] * 5, [90] * 5, [105] * 5)
    out = K.regular(nv, _df([100] * 5, [108] * 5, [95] * 5, [101] * 5))
    assert out.Close.tolist() == [105, 105, 101, 101, 101] and out.High.tolist() == [110, 110, 108, 108, 108]
    assert out.attrs['kr_unfixed'] == 0 and nv.Close.tolist() == [105] * 5, '입력은 그대로'


def test_분할_수정계수는_시가_비율():
    ix = pd.bdate_range('2026-09-14', periods=10)                        # 6번째 날 5:1 분할 — 네이버는 과거를 1/5 로, 원본은 원가격
    nv = _df([100] * 10, [120] * 10, [90] * 10, [110] * 10, ix)
    raw = _df([500] * 5 + [100] * 5, [525] * 5 + [105] * 5, [475] * 5 + [95] * 5, [510] * 5 + [102] * 5, ix)
    assert K.regular(nv, raw).Close.tolist() == [102.0] * 10


def test_없는_날은_남기고_센다():
    nv = _df([100] * 5, [110] * 5, [90] * 5, [105] * 5)
    out = K.regular(nv, _df([100] * 2, [108] * 2, [95] * 2, [101] * 2, D[2:4]))
    assert out.Close.iloc[-1] == 105 and out.attrs['kr_unfixed'] == 1
    assert K.regular(nv, None).attrs['kr_unfixed'] == 3


def test_거래정지일은_고칠_것이_없다():
    nv = _df([100] * 5, [100] * 5, [100] * 5, [100] * 5)
    z = _df([0] * 5, [0] * 5, [0] * 5, [100] * 5)
    out = K.regular(nv, z)
    assert out.Close.tolist() == [100] * 5 and out.attrs['kr_unfixed'] == 0


def test_한국_종목_일봉을_FDR_에서_직접_받지_않는다():
    """새 코드가 fdr.DataReader 로 한국 종목을 받으면 시간외 가격이 다시 섞인다 — 허용 목록은 지수·미국·환율 전용뿐."""
    allow = {'kr_price.py', 'leaders_kr6.py', 'market_report.py', 'marketcap_refresh.py', 'verdict.py', 'ui_gov.py'}
    bad = []
    for f in [*ROOT.glob('*.py'), *(ROOT / 'tools').glob('*.py'), *(ROOT / 'live').glob('*.py')]:
        if f.name in allow:
            continue
        for i, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            if re.search(r'\w*fdr\.DataReader\(', line) and not line.strip().startswith('#') and '지수·환율' not in line:
                bad.append(f'{f.name}:{i}')
    assert not bad, bad


def test_정답_점검이_시간외_가격을_잡는다(tmp_path, monkeypatch):
    import json
    import tools.known_answers as A
    fn = next(f for _, q, f in A.CHECKS if '정규장 종가와 같은가' in q)
    codes = [f'{i:06d}' for i in range(600)]
    (tmp_path / 'data').mkdir(); (tmp_path / 'results').mkdir()
    pd.DataFrame(dict(Code=codes, Close=10000)).to_csv(tmp_path / 'data/krx_listing_last.csv', index=False)
    monkeypatch.setattr(A, 'BASE', str(tmp_path))

    def run(px, ret):
        (tmp_path / 'results/perf_latest.json').write_text(json.dumps(dict(stocks=[dict(sym=c, market='KR', curr_price=px) for c in codes])))
        (tmp_path / 'results/returns.json').write_text(json.dumps(ret))
        return fn()[0]
    good = dict(date='2026-12-26', px=dict(KR=dict(regular_pct=99.0)))
    assert run(10000, good) and not run(10050, good)
    assert not run(10000, dict(date='2026-12-26', px=dict(KR=dict(regular_pct=40.0))))
    assert not run(10000, dict(date='2026-12-26', px={})), '비율이 사라지면 통과가 아니다'


def test_권리락_당일과_다음날도_원가격을_지킨다():
    for after in (1, 2, 3):                                              # 권리락 뒤 거래일 수
        ix = pd.bdate_range('2026-12-14', periods=8 + after)
        nv = _df([90] * 8 + [100] * after, [99] * 8 + [110] * after, [81] * 8 + [90] * after, [90] * 8 + [100] * after, ix)
        raw = _df([100] * len(ix), [110] * len(ix), [90] * len(ix), [100] * len(ix), ix)
        assert K.regular(nv, raw).Close.tolist() == [90.0] * 8 + [100.0] * after
