# -*- coding: utf-8 -*-
"""워크플로 표현식 — GitHub 이 거부하는 꼴을 로컬에서 잡는다.

🚨 2026-12-23 — `research-rollforward.yml` 의 **job 레벨 `if` 에 `matrix.market`** 을 썼다가
   GitHub 이 파일 전체를 거부했다(`Unrecognized named-value: 'matrix'` · HTTP 422).
   job 의 `if` 는 matrix 가 펼쳐지기 **전에** 평가되기 때문이다. YAML 로는 멀쩡해 보여서
   로컬 테스트가 하나도 안 잡았고, **예약 실행까지 같이 죽었다**(파일이 파싱이 안 되면
   그 워크플로는 아예 안 돈다). 그래서 이 검사를 둔다.
"""
import glob
import os
import re

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = sorted(glob.glob(os.path.join(ROOT, '.github', 'workflows', '*.yml')))


def test_워크플로가_전부_YAML_로_읽힌다():
    assert WF, '워크플로가 하나도 없다'
    for f in WF:
        with open(f, encoding='utf-8') as fh:
            d = yaml.safe_load(fh)
        assert isinstance(d, dict) and d.get('jobs'), f'{os.path.basename(f)} 에 jobs 가 없다'


def test_job_의_if_에는_matrix_를_쓰지_않는다():
    """job 의 if 는 matrix 가 펼쳐지기 전에 평가된다 — GitHub 이 파일 전체를 거부한다."""
    bad = []
    for f in WF:
        with open(f, encoding='utf-8') as fh:
            d = yaml.safe_load(fh)
        for name, job in (d.get('jobs') or {}).items():
            cond = str((job or {}).get('if') or '')
            if re.search(r'\bmatrix\s*\.', cond):
                bad.append(f'{os.path.basename(f)} · job {name}')
    assert not bad, ('job 레벨 if 에 matrix 를 썼다 — GitHub 이 거부한다'
                     '(단계 if 로 옮기거나 matrix 를 입력에서 만들 것): ' + ', '.join(bad))


def test_strategy_matrix_표현식은_fromJSON_을_쓴다():
    """matrix 값을 표현식으로 줄 때는 배열이어야 한다 — 문자열이면 한 글자씩 펼쳐진다."""
    for f in WF:
        with open(f, encoding='utf-8') as fh:
            d = yaml.safe_load(fh)
        for name, job in (d.get('jobs') or {}).items():
            mx = (((job or {}).get('strategy') or {}).get('matrix') or {})
            if not isinstance(mx, dict):
                continue
            for k, v in mx.items():
                if isinstance(v, str) and '${{' in v:
                    assert 'fromJSON' in v, (f'{os.path.basename(f)} · {name}.{k} 가 표현식인데 '
                                             'fromJSON 이 없다 — 배열이 아니면 안 된다')
