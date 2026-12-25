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


#   측정 스크립트 — 이걸 돌리는 잡은 **재기 전에 최신 장부를 받아야** 한다.
MEASURE = ('research/exhaustive_search.py', 'research/rollforward.py')


def test_재기_전에_최신_장부를_받는다():
    """🚨 2026-12-23/24 — 대기하다 뜬 회차가 **옛 장부에서 다시 시작해 같은 칸을 다시 쟀다.**

    `actions/checkout` 은 그 회차에 **박힌 sha**(만들어진 순간)를 받는다. concurrency 로
    줄을 서면 그 sha 가 몇 시간 전 것이라 앞 회차가 그 사이 커밋한 칸을 모른다. 그리고
    커밋 때 `-X theirs` 로 제 파일이 이겨 앞 회차 샤드를 덮어쓴다.
    실측: run 56 은 KR 을 4,446칸에서 다시 시작해 5.5시간 쓰고 11,629칸 — 직전 회차가
    이미 커밋한 12,980칸보다 적었다. 미국은 2a 31,859칸을 통째로 다시 쟀다.
    자료가 사라지진 않는다(merge 가 합집합에서 다시 쓴다). 사라지는 건 **시간**이다.
    """
    bad = []
    for f in WF:
        with open(f, encoding='utf-8') as fh:
            d = yaml.safe_load(fh)
        for name, job in (d.get('jobs') or {}).items():
            steps = (job or {}).get('steps') or []
            at = next((i for i, st in enumerate(steps)
                       if any(m in str((st or {}).get('run') or '') for m in MEASURE)), None)
            if at is None:
                continue
            before = ' '.join(str((st or {}).get('run') or '') for st in steps[:at])
            if 'git pull' not in before:
                bad.append(f'{os.path.basename(f)} · job {name}')
    assert not bad, ('측정 전에 `git pull` 이 없다 — 대기하다 뜬 회차가 옛 장부에서 '
                     '다시 시작해 같은 칸을 다시 잰다: ' + ', '.join(bad))
