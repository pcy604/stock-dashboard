"""공통 재무 스냅샷 — 52주 회계 회사를 빠뜨리지 않고, 정말 빠진 분기는 여전히 싣지 않는다 (2026-12-28)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import fund_snapshot as F  # noqa: E402


def _ends(gaps):
    d = [pd.Timestamp.today().normalize() - pd.Timedelta(days=30)]
    for g in gaps:
        d.append(d[-1] - pd.Timedelta(days=g))
    return d


REV = [75.77, 95.72, 70.53, 69.60, 67.31, 86.16]        # 코스트코 SEC 매출($10억), 최신 먼저


def test_한_분기가_16주인_회사도_싣는다():
    r = F._row(_ends([84, 112, 84, 84, 84]), REV, [1.0] * 6, [1.0] * 6)
    assert r['rev_yoy'] == 12.6 and round(r['ttm_rev'], 2) == 311.62 and r['rev_acc'] is not None


def test_분기가_빠지면_싣지_않는다():
    assert F._row(_ends([84, 168, 84, 84, 84]), REV, [1.0] * 6, [1.0] * 6) is None
    assert F._row(_ends([91, 183, 91, 91, 91]), REV, [1.0] * 6, [1.0] * 6) is None


def test_결산월을_바꾼_회사는_싣지_않는다():
    assert F._row(_ends([122, 92, 90, 61, 30]), REV, [1.0] * 6, [1.0] * 6) is None      # 페덱스(6월 공백·9월 겹침)
    assert F._row(_ends([119, 91, 91, 91, 91]), REV, [1.0] * 6, [1.0] * 6) is None      # 에어 테스트(6월 공백)


def test_직전_한_해가_이어지지_않으면_가속만_비운다():
    r = F._row(_ends([91, 91, 91, 92, 122]), REV, [1.0] * 6, [1.0] * 6)
    assert r['rev_yoy'] is not None and r['rev_acc'] is None
