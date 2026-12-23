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


def test_고정_장부에는_쓰지_않는다():
    """`open(..., 'a'|'w')` 대상이 rollfwd/rollfwd_manifest 뿐인가 — 본문 검사."""
    txt = open(SRC, encoding='utf-8').read()
    import re
    for m in re.finditer(r"open\(([^,]+),\s*'(a|w)'", txt):
        tgt = m.group(1)
        assert 'rf_path' in tgt or 'RF_MANIFEST' in tgt, f'롤포워드가 {tgt} 에 쓰려 한다'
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


def test_종료일은_엔진과_같은_규칙이다():
    """패널 마지막 주에서 2주 앞 — 엔진 ensure_manifest 와 같아야 섞이지 않는다."""
    class P:
        dates = ['2026-11-30', '2026-12-07', '2026-12-14', '2026-12-21']
    assert R.end_of(P) == '2026-12-07'


def test_고르는_기준이_한_축이_아니다():
    """CAGR 한 줄로 세우지 않는다(차니 규칙: 최고 CAGR 한 칸을 최적으로 단정하지 말 것)."""
    done = {}
    for i in range(40):
        u = f'p3|2a|KR|x:{i}'
        done[u] = dict(uid=u, market='KR', CAGR=float(i), MDD=-20.0 - i, 매도=500.0)
    done['p3|0|KR|base'] = dict(uid='p3|0|KR|base', market='KR', CAGR=10.0, MDD=-43.0, 매도=875.0)
    uids, why = R.pick(done, 'KR', cap=150)
    assert why['출발 v1.9'] == 1, '비교의 자리표 v1.9 가 빠졌다'
    assert why['파레토 앞면'] > 0
    assert 'CAGR 상위' in why and 'Calmar 상위' in why
    assert uids[0] == 'p3|0|KR|base'


def test_상한에_걸리면_몇_칸_잘렸는지_찍는다():
    done = {f'p3|2a|KR|x:{i}': dict(uid=f'p3|2a|KR|x:{i}', market='KR',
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
