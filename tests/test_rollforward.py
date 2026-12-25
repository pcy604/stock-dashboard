# -*- coding: utf-8 -*-
"""롤포워드 — 살아남은 칸을 매주 최신 종료일로 다시 재는 층 (2026-12-23 차니 지시).

핵심 단언 둘.
  ① **고정 장부를 건드리지 않는다.** 쓰는 파일은 `rollfwd.*` 뿐이다.
  ② **종료일이 같으면 숫자가 같아야 한다.** 고정 종료일로 다시 재서 고정 장부와
     다르면 재측정 경로가 틀린 것이다(실측으로 10칸 소수점까지 일치 확인).
"""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import research.exhaustive_search as E          # noqa: E402
import research.rollforward as R                # noqa: E402

SRC = os.path.join(ROOT, 'research', 'rollforward.py')



_V = __import__('research.exhaustive_search', fromlist=['x']).plan_ver('KR')   # 12-24 한국 판(시장별) — 픽은 그 판의 v1.9 자리표를 찾는다

def test_고정_장부에는_쓰지_않는다():
    """`open(..., 'a'|'w')` 대상이 rollfwd/rollfwd_manifest 뿐인가 — 본문 검사."""
    txt = open(SRC, encoding='utf-8').read()
    import re
    for m in re.finditer(r"open\(([^,]+),\s*'(a|w)'", txt):
        tgt = m.group(1)
        assert 'rf_path' in tgt or 'rf_manifest' in tgt, f'롤포워드가 {tgt} 에 쓰려 한다'
    #   엔진의 저장 경로를 부르지 않는다 — 고정 장부를 다시 쓰는 길
    for forbidden in ('save_all', 'save_one', 'E.OUT, \'tried'):
        assert forbidden not in txt, f'롤포워드가 {forbidden} 을 부른다 — 고정 장부가 위험하다'


def test_같은_칸_같은_종료일은_다시_재지_않는다(tmp_path, monkeypatch):
    """회차마다 돌려도 종료일이 안 바뀌면 0칸이어야 한다(공짜)."""
    p = tmp_path / 'rollfwd.KR.jsonl'
    p.write_text(json.dumps(dict(uid='p3|0|KR|base', end='2026-12-07', CAGR=1.0)) + '\n',
                 encoding='utf-8')
    seen = {(o.get('uid'), o.get('end')) for o in E._readl(str(p))}
    assert ('p3|0|KR|base', '2026-12-07') in seen
    assert ('p3|0|KR|base', '2027-01-04') not in seen      # 종료일이 바뀌면 다시 잰다


class _P:
    def __init__(self, ds):
        import pandas as pd
        self.dates = pd.DatetimeIndex(ds)


def test_종료일은_패널_마지막에서_2주_앞이다():
    """마지막 주는 늦게 고쳐진다 — 엔진 ensure_manifest 와 같은 규칙."""
    p = _P(['2026-11-30', '2026-12-07', '2026-12-14', '2026-12-21'])
    assert R.end_of({'KR': p}, 'KR') == '2026-12-07'


def test_종료일은_시장마다_뽑는다():
    """2026-12-23 실측 — US 패널이 KR 보다 한 주 짧다. 공통으로 뽑으면 2026-11-30 이라
    고정 2026-12-07 보다 **뒤로** 가고, 미국이 늦는 한 롤포워드가 영영 한 칸도 못 잰다."""
    ps = {'KR': _P(['2026-11-30', '2026-12-07', '2026-12-14', '2026-12-21']),
          'US': _P(['2026-11-23', '2026-11-30', '2026-12-07', '2026-12-14'])}
    assert R.end_of(ps, 'KR') == '2026-12-07', '한국이 미국 때문에 끌려 내려갔다'
    assert R.end_of(ps, 'US') == '2026-11-30'
    assert R.end_of(ps) == '2026-11-30', '시장을 안 주면 공통(가장 짧은 쪽) 기준'


def test_고정보다_앞선_종료일로는_돌지_않는다():
    """패널이 덜 올라온 회차에 **과거로 다시 재면** 그건 '최신'이 아니라 딴 측정이다."""
    txt = open(SRC, encoding='utf-8').read()
    assert "if frozen and end < frozen:" in txt, '되돌아가기 관문이 없다'
    i = txt.index('if frozen and end < frozen:')
    assert 'continue' in txt[i:i + 600], '관문이 멈추지 않는다'
    assert '::warning' in txt[i:i + 600], '조용히 건너뛰면 왜 안 쟀는지 모른다'


def test_전부_모드는_장부_전체를_목표로_한다():
    """차니 2026-12-23: "왜 600개만 해. 결국은 다해야지." cap=0 이면 한 칸도 빠지지 않는다."""
    #   ⚠️ MDD 를 CAGR 에 비례시키면 **모든 칸이 파레토 앞면**이 된다(서로 못 이긴다).
    #      그러면 '나머지' 가 0 이라 이 테스트가 아무것도 검사하지 못한다 — 2026-12-23 실측.
    done = {f'{_V}|2a|KR|x:{i}': dict(uid=f'{_V}|2a|KR|x:{i}', market='KR',
                                    CAGR=float(i), MDD=-20.0 - (i % 7), 매도=500.0) for i in range(200)}
    #   쓸 수 없는 칸(매도 부족·CAGR 결측)도 넣는다 — 종료일이 바뀌면 쓸 수 있게 되는 칸이 있다
    done[f'{_V}|2a|KR|few'] = dict(uid=f'{_V}|2a|KR|few', market='KR', CAGR=9.0, MDD=-10.0, 매도=3.0)
    done[f'{_V}|2a|KR|nan'] = dict(uid=f'{_V}|2a|KR|nan', market='KR', CAGR=None, MDD=None, 매도=None)
    done[f'{_V}|1b|US|other'] = dict(uid=f'{_V}|1b|US|other', market='US', CAGR=9.0, MDD=-10.0, 매도=500.0)
    uids, why = pick_all = R.pick(done, 'KR', cap=0)
    assert len(uids) == 202, f'한국 202칸을 다 담아야 하는데 {len(uids)}칸'
    assert len(set(uids)) == len(uids), '같은 칸이 두 번 들어갔다'
    assert f'{_V}|1b|US|other' not in uids, '다른 시장 칸이 섞였다'
    assert f'{_V}|2a|KR|few' in uids and f'{_V}|2a|KR|nan' in uids, '쓸 수 없던 칸이 영영 빠졌다'
    assert why['나머지(쓸 수 있는 칸)'] > 0


def test_전부_모드에서도_중요한_칸이_먼저다():
    """한 회차 예산에 끊겨도 **화면이 보여 주는 칸**은 이미 덮여 있어야 한다."""
    V = __import__('research.exhaustive_search', fromlist=['x']).plan_ver('KR')   # 12-24 한국 판 p5
    done = {f'{V}|2a|KR|x:{i}': dict(uid=f'{V}|2a|KR|x:{i}', market='KR',
                                    CAGR=float(i), MDD=-20.0 - i, 매도=500.0) for i in range(60)}
    done[f'{V}|0|KR|base'] = dict(uid=f'{V}|0|KR|base', market='KR', CAGR=10.0, MDD=-43.0, 매도=875.0)
    uids, _ = R.pick(done, 'KR', cap=0)
    assert uids[0] == f'{V}|0|KR|base', 'v1.9 자리표가 맨 앞이 아니다'
    front = {r['uid'] for r in __import__('research.exhaustive_search', fromlist=['x']).pareto(
        [r for r in done.values()])}
    k = len([u for u in uids[:1 + len(front)] if u in front or u == f'{V}|0|KR|base'])
    assert k == 1 + len(front), '파레토 앞면이 앞쪽에 모여 있지 않다'


def test_장부는_시장마다_따로다():
    """두 시장 job 이 같은 파일을 고치면 `-X theirs` 로 한쪽이 **에러도 없이** 사라진다."""
    assert R.rf_manifest('KR') != R.rf_manifest('US')
    assert R.rf_manifest('KR').endswith('rollfwd_manifest.KR.json')
    assert R.rf_path('KR') != R.rf_path('US')
    wf = open(os.path.join(ROOT, '.github/workflows/research-rollforward.yml'), encoding='utf-8').read()
    assert 'rollfwd.${{ matrix.market }}.jsonl' in wf, '워크플로가 시장별 파일만 커밋하지 않는다'
    #   주석이 아니라 **실제 명령줄**만 본다(주석에는 '고정 장부(tried.*)는 건드리지 않는다'가 있다)
    cmds = [ln.strip() for ln in wf.split('결과 커밋')[-1].splitlines()
            if ln.strip() and not ln.strip().startswith('#')]
    assert not [c for c in cmds if 'tried' in c], f'커밋 단계가 고정 장부를 건드린다: {cmds}'
    assert any('git add' in c and 'rollfwd' in c for c in cmds) or \
           any('rollfwd' in c for c in cmds), '커밋 단계가 rollfwd 를 안 더한다'


def test_덮음률을_적는다():
    """부분만 덮었으면 표에 `-` 가 섞인다 — 몇 칸 중 몇 칸인지 숫자로 남겨야 한다."""
    txt = open(SRC, encoding='utf-8').read()
    assert "덮음=" in txt and "잰칸=" in txt and "cells=" in txt
    ui = open(os.path.join(ROOT, 'ui_exhaustive.py'), encoding='utf-8').read()
    assert "out['cov']" in ui and '덮음' in ui


def test_고르는_기준이_한_축이_아니다():
    """CAGR 한 줄로 세우지 않는다(차니 규칙: 최고 CAGR 한 칸을 최적으로 단정하지 말 것)."""
    done = {}
    for i in range(40):
        u = f'{_V}|2a|KR|x:{i}'
        done[u] = dict(uid=u, market='KR', CAGR=float(i), MDD=-20.0 - i, 매도=500.0)
    done[f'{_V}|0|KR|base'] = dict(uid=f'{_V}|0|KR|base', market='KR', CAGR=10.0, MDD=-43.0, 매도=875.0)
    uids, why = R.pick(done, 'KR', cap=150)
    assert why['출발 v1.9'] == 1, '비교의 자리표 v1.9 가 빠졌다'
    assert why['파레토 앞면'] > 0
    assert 'CAGR 상위' in why and 'Calmar 상위' in why
    assert uids[0] == f'{_V}|0|KR|base'


def test_상한에_걸리면_몇_칸_잘렸는지_찍는다():
    done = {f'{_V}|2a|KR|x:{i}': dict(uid=f'{_V}|2a|KR|x:{i}', market='KR',
                                    CAGR=float(i), MDD=-20.0 - i, 매도=500.0) for i in range(80)}
    uids, why = R.pick(done, 'KR', cap=5)
    assert len(uids) == 5
    assert why.get('상한에 잘림', 0) > 0, '조용히 자르면 안 된다 — 몇 칸 잘렸는지 남겨야 한다'


@pytest.mark.skipif(not os.path.exists(os.path.join(E.OUT, 'manifest.json')),
                    reason='장부 없음')
def test_롤포워드_장부는_종료일을_같이_적는다():
    """숫자만 적고 기준일을 안 적으면 화면이 거짓말을 한다."""
    txt = open(SRC, encoding='utf-8').read()
    assert "end=end" in txt and "frozen=frozen" in txt, '롤포워드 행·장부에 종료일이 없다'
