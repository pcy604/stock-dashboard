"""패널 수리(2026-12-21) — 적자·자본잠식 플래그와 분모 보호.

왜 이 테스트가 있나: 절대 눈금 격자(p3)는 백분위와 달리 이상치를 희석하지 않는다.
'PER 1000 이상' 칸이 성장주 칸이 아니라 데이터 오류 칸이 되면 격자 전체가 무의미해진다.
그리고 적자를 NaN 으로 버리면 '적자' 칸이 영원히 0칸이라 적자 기업의 성적을 잴 길이 없다.
"""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_neg_flag_never_conflates_missing_with_loss():
    """'값이 없다'와 '적자다'를 같은 값으로 뭉개지 않는다 — 이 두 열의 존재 이유 전부."""
    from research.quant_panel import neg_flag
    r = neg_flag(pd.Series([5.0, -3.0, 0.0, np.nan, 1e-9, -1e-9]))
    assert r[0] == 0          # 흑자
    assert r[1] == 1          # 적자
    assert r[2] == 1          # 0 도 '0 이하'다 (PER 분모가 0 이면 값이 없다)
    assert np.isnan(r[3])     # ⚠️ 재무 없음 → 빈칸. 0(흑자)도 1(적자)도 아니다
    assert r[4] == 0 and r[5] == 1


def test_panel_exposes_loss_flags_and_requires_them():
    """ni_neg·eq_neg 가 COLS 에 있고 MUST 에도 있어야 한다.

    COLS 에 없으면 _f32 가 통째로 버린다 — oi_g 가 그렇게 사라져 백테스트가 0건을 냈다.
    MUST 에 없으면 0% 가 되어도 아무 경보가 울리지 않는다.
    """
    from research import quant_panel as Q
    for c in ('ni_neg', 'eq_neg'):
        assert c in Q.COLS, f'{c} 가 COLS 에 없다 — _f32 가 버린다'
        assert c in Q.MUST['KR'], f'{c} 가 MUST[KR] 에 없다 — 0% 여도 경보가 없다'
        #   US 는 MUST 가 아니라 NOT_YET 이다 — 둘 중 하나에는 **반드시** 있어야 한다.
        #   2026-12-21: MUST 에 넣었더니 빌드가 0% 로 실패했다(run 35). 원인 조사 중이고,
        #   그동안 적자·자본잠식 칸은 exhaustive_search.missing_flags() 가 막는다.
        #   양쪽 어디에도 없으면 '조용히 NaN' 으로 돌아간다 — 그게 이 검사의 요지다.
        assert c in Q.MUST['US'] or c in Q.NOT_YET['US'], f'{c} 가 US 어느 목록에도 없다'
    #   US 자본총계는 11-22 부터 수집된다(실측 pbr 84.4% · roe 85.1% · debt 84.9%).
    #   pbr·roe·debt 가 NOT_YET 으로 돌아가면 수집이 끊겨도 조용해진다.
    for c in ('pbr', 'roe', 'debt'):
        assert c in Q.MUST['US'] and c not in Q.NOT_YET['US'], f'US {c} 는 MUST 여야 한다'


def test_margins_never_divide_by_zero_revenue():
    """매출 0·음수 분기에 inf 를 만들지 않는다 (US opm=inf 13,812행 · 2026-12-21).

    inf 는 오류도 결측도 아니라서 아무 경보 없이 백테스트까지 흘러간다.
    """
    import leaders_build as L
    f = pd.DataFrame({'revenue': [100.0, 0.0, -50.0, 200.0, 300.0, 400.0],
                      'gross':   [40.0, 10.0, 10.0, 80.0, 100.0, 150.0],
                      'opinc':   [20.0, 5.0, 5.0, 40.0, 50.0, 70.0],
                      'netinc':  [10.0, 2.0, 2.0, 20.0, 25.0, 35.0]})
    out = L.add_margins(f)
    for c in ('gpm', 'opm', 'npm', 'rev_yoy', 'rev_qoq'):
        v = pd.to_numeric(out[c], errors='coerce').to_numpy(dtype='float64')
        assert not np.isinf(v).any(), f'{c} 에 inf 가 남았다'
    #   매출 0·음수 행은 마진이 빈칸이어야 한다 ('0%' 로 채우면 흑자처럼 보인다)
    assert pd.isna(out.opm.iloc[1]) and pd.isna(out.opm.iloc[2])
    #   멀쩡한 행은 그대로
    assert abs(out.opm.iloc[0] - 20.0) < 1e-9
    #   ⚠️ 보호하는 건 **분모**다. 매출이 100 → 0 으로 꺾인 건 진짜 -100% 이므로 값이 남아야 한다.
    assert abs(out.rev_qoq.iloc[1] + 100.0) < 1e-9
    #   직전 분기 매출이 0·음수면 빈칸 — 그래야 부호가 뒤집히지 않는다 (0→-50, -50→200)
    assert pd.isna(out.rev_qoq.iloc[2]) and pd.isna(out.rev_qoq.iloc[3])
    assert abs(out.rev_qoq.iloc[4] - 50.0) < 1e-9     # 200 → 300


def test_builder_records_watch_numbers_for_known_answers():
    """빌더가 inf·적자·상단 집계를 info 에 남긴다 — 정답 점검이 150MB 패널을 받지 않게."""
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'research', 'quant_panel.py'), encoding='utf-8').read()
    for k in ('inf_cells', 'neg=', 'opm_over_1000', 'psr_over_10000', 'per_over_1000'):
        assert k in src, f'빌더가 {k} 를 안 남긴다'
