# -*- coding: utf-8 -*-
"""3팩터로 넘길 쌍의 **천장과 컷 기준** (2026-12-24 차니 승인).

🚨 상한이 150 이던 때 **미국은 지배 쌍 233개 중 83개가 잘렸다**(한국은 111개라 전부 갔다).
   함수 설명은 "단일 점수가 아니라 지배로 거른다"고 해 놓고, 지배한 것들 사이의 컷은
   **CAGR 순 하나**였다 — MDD 가 얕아 Calmar 가 좋은 쌍이 CAGR 때문에 떨어졌다.
   차니가 줄곧 말한 "CAGR 최고를 최적으로 단정하지 마라"와 어긋난다.
   → 상한 400(천장) · 걸릴 때의 컷은 CAGR 순위 + Calmar 순위의 합.
   실측: 미국 목표 35,151 → 54,083(+18,932칸 ≈ 2.7시간) · 한국은 변화 없음(111 < 400) ·
         **이미 잰 2b 중 버려지는 칸 0**(새 목표가 옛 목표의 상위집합).
"""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import research.exhaustive_search as E


def _done(market, rows, base=(10.0, -40.0)):
    """{uid: 행} — `_uid_meta` 가 채우는 몸통·팩터를 그대로 쓴다(진짜 모양)."""
    out = {}
    for body, cagr, mdd in rows:
        uid = f'{E.plan_ver(market)}|2a|{market}|{body}'
        r = dict(E._uid_meta(uid))
        r.update(CAGR=cagr, MDD=mdd, 매도=300.0, Sharpe=0.5, 승률=45.0)
        out[uid] = r
    #   자리표(0칸) — baseline 이 이걸 본다
    b = f'{E.plan_ver(market)}|0|{market}|base'
    rb = dict(E._uid_meta(b))
    rb.update(CAGR=base[0], MDD=base[1], 매도=300.0, Sharpe=0.3, 승률=40.0)
    out[b] = rb
    return out


def test_천장은_150보다_높다():
    """두 시장 모두 지배 쌍을 전부 넘기게 — 미국 233개가 들어가야 한다."""
    assert E.S2_MAX_PAIRS_FOR_TRIPLE >= 233, (
        f'천장 {E.S2_MAX_PAIRS_FOR_TRIPLE} — 미국 지배 쌍 233개가 다 못 들어간다')


def test_자르는_곳은_한_군데다():
    """🚨 고치는 중에 실제로 저지른 실수 — 순위합으로 자른 뒤 **아래에서 CAGR 로 또 잘라**
    순위합이 통째로 덮였다. 자르기가 두 번 있으면 컷 기준이 조용히 CAGR 로 돌아간다."""
    src = inspect.getsource(E._s2_triple_uids)
    assert src.count('[:S2_MAX_PAIRS_FOR_TRIPLE]') == 1, (
        '자르는 곳이 한 군데가 아니다 — 뒤엣것이 앞 기준을 덮는다')


def test_천장에_걸리면_CAGR_하나로_자르지_않는다():
    """CAGR 은 낮지만 MDD 가 훨씬 얕은 쌍이 살아남아야 한다."""
    keep = E.S2_MAX_PAIRS_FOR_TRIPLE
    try:
        E.S2_MAX_PAIRS_FOR_TRIPLE = 3
        #   앞 셋은 CAGR 이 높지만 MDD 가 깊다(Calmar ≈ 0.5)
        #   뒤 둘은 CAGR 이 낮지만 MDD 가 아주 얕다(Calmar ≈ 0.95)
        rows = [('per:0+roe:0', 30.0, -60.0), ('per:1+roe:0', 29.0, -58.0),
                ('per:2+roe:0', 28.0, -56.0), ('per:3+roe:0', 20.0, -21.0),
                ('per:4+roe:0', 19.0, -20.0)]
        #   ⚠️ 자리표를 -40 으로 두었더니 **앞 세 쌍(MDD -60·-58·-56)이 지배하지 못해**
        #      생존이 2개뿐이었고, 천장 3 에 안 걸려 자르기 자체가 일어나지 않았다 —
        #      CAGR 컷으로 되돌려도 통과하는 장식이었다(2026-12-24). 다섯이 **모두**
        #      지배하도록 자리표를 더 낮춘다. Calmar: 앞 셋 ≈0.50 · 뒤 둘 ≈0.95.
        done = _done('KR', rows, base=(10.0, -70.0))
        assert len([r for r in done.values() if r.get('tag') == '2a'
                    and E.dominates(r, 10.0, -70.0)]) == 5, '다섯이 다 지배해야 천장에 걸린다'
        got = E._s2_triple_uids('KR', done)
        assert got, '2b 칸이 하나도 안 나왔다 — 표본이 자리표를 못 지배했다'
        #   ⚠️ 쌍을 `rsplit('+', 1)` 로 떼려다 틀렸다(2026-12-24) — 세 번째 팩터는 **필드
        #      이름순**으로 끼어들어 `opm:2+per:0+roe:0` 처럼 앞이나 가운데에 올 수 있다.
        #      그래서 그 방식은 CAGR 컷으로 되돌려도 통과하는 **장식**이었다.
        #      몸통에서 `per:` 토큰만 모으면 어느 쌍이 넘어갔는지 정확히 보인다.
        picked = {t for u in got for t in u.split('|')[3].split('+') if t.startswith('per:')}
        assert picked, f'per 토큰을 못 찾았다: {sorted(got)[:3]}'
        assert picked & {'per:3', 'per:4'}, (
            f'CAGR 상위 셋(per:0·1·2)만 넘어갔다 — Calmar 가 좋은 쌍이 잘렸다: {sorted(picked)}')
    finally:
        E.S2_MAX_PAIRS_FOR_TRIPLE = keep


def test_천장을_올리면_옛_목표를_전부_품는다():
    """이미 잰 칸이 버려지면 안 된다 — 새 목표는 옛 목표의 **상위집합**이어야 한다."""
    keep = E.S2_MAX_PAIRS_FOR_TRIPLE
    try:
        #   자리표(CAGR 10 · MDD -40)를 **지배**해야 2b 로 넘어간다 — CAGR 은 더 높고
        #   MDD 는 더 얕아야 한다. 처음엔 MDD 를 -40 보다 깊게 줘서 한 쌍도 안 넘어갔다.
        rows = [(f'per:{i % 5}+roe:{i // 5}', 30.0 - i * 0.1, -30.0 - (i % 7))
                for i in range(25)]
        done = _done('KR', rows)
        E.S2_MAX_PAIRS_FOR_TRIPLE = 5
        old = set(E._s2_triple_uids('KR', done))
        E.S2_MAX_PAIRS_FOR_TRIPLE = 25
        new = set(E._s2_triple_uids('KR', done))
        assert old, '표본이 아무 칸도 안 만들었다 — 테스트가 비어 있다'
        assert old <= new, '천장을 올렸더니 옛 목표의 일부가 사라졌다 — 잰 칸이 버려진다'
        assert len(new) > len(old), '천장을 올렸는데 목표가 안 늘었다'
    finally:
        E.S2_MAX_PAIRS_FOR_TRIPLE = keep
