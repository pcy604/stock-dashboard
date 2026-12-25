"""연구실 첫 화면 = 결론 → 비교표 → 그래프 → 목록. 작업 기록(데이터 지문·회차)은 맨 아래 접는 상자(2026-12-25)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

import ui_exhaustive as U

SRC = (Path(__file__).resolve().parents[1] / 'ui_exhaustive.py').read_text(encoding='utf-8')
RENDER = SRC[SRC.index('\ndef render('):]


def test_작업_기록은_접는_상자_안에만():
    for m in re.finditer(r'\n( *)_conditions_banner\(\)', RENDER):
        head = '\n'.join(RENDER[:m.start()].rstrip().splitlines()[-3:])
        assert '측정 기록' in head and 'expander' in head and len(m.group(1)) > 4, head
    i = RENDER.index('_headline(')
    assert i < RENDER.index('_charts(DP') < RENDER.index('_tops(DP') < RENDER.index('_kpi(D')


def test_합본에_지수가_비어도_시장별_파일에서_채운다(monkeypatch, tmp_path):
    p = tmp_path / 's.json'
    p.write_text('{"검증": {"기준선": {"KR": {"BM_CAGR": 8.7}}}}', encoding='utf-8')
    monkeypatch.setattr(U, '_shard_sum', lambda m: str(p))
    monkeypatch.setattr(U, '_index_mdd', lambda *a: -50.0)
    D = {'summary': {'검증': {'기준선': {'KR': {'CAGR': 10.0, 'MDD': -40.0, 'BM_CAGR': None}}}}}
    b = U._baseline(D, 'KR')
    assert b['BM_CAGR'] == 8.7 and b['BM_MDD'] == -50.0
    D['summary']['기간'] = [2022, 2026]                 # 기간을 고르면 전체 기간 값을 섞지 않는다
    assert U._baseline(D, 'KR')['BM_CAGR'] is None


def test_우수_전략은_수익과_낙폭_둘_다_지수보다_나은_것(monkeypatch):
    monkeypatch.setattr(U, '_baseline', lambda D, m: {'BM_CAGR': 8.0, 'BM_MDD': -40.0})
    T = pd.DataFrame({'market': 'KR', 'stage': 1, '매도': 50, 'CAGR': [9.0, 9.0, 7.0, np.nan], 'MDD': [-30.0, -50.0, -10.0, -5.0]})
    x = U._market_facts({'tried': T}, ['KR'], 30)[0]
    assert (x['n'], x['over'], x['win']) == (3, 2, 1)
    monkeypatch.setattr(U, '_baseline', lambda D, m: {})
    assert U._market_facts({'tried': T}, ['KR'], 30)[0]['win'] is None      # 비교값이 없으면 0 이 아니라 확인 불가


def test_운용_규칙에_코드_이름이_보이지_않는다():
    t = U._rule_txt('p3|4c|KR|rsi:14:7~20주선 위~max_pos=3,max_w=0.5,rebalance=2,trail=35')
    assert t == '3종목 · 종목당 50% · 2주마다 교체 · 고점 -35% 매도'
    assert U._rule_txt('p3|2a|KR|rsi:14:7') == '기본'
    assert '안 씀' in U._rule_txt('p3|4a|KR|x:1:1~trail=0')
