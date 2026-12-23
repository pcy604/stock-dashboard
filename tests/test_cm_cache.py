"""공통 표 캐시는 원천 파일이 바뀌면 버려진다 (2026-12-23 — 시총을 고쳐 배포해도 목록은 한 시간 옛 값이었다)."""
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), '..')


def _src(f):
    return open(os.path.join(ROOT, f), encoding='utf-8').read()


def test_캐시_열쇠에_원천_파일_시각이_들어간다():
    s = _src('dashboard.py')
    assert '_cm_base(_cm_stamp())' in s
    keys = set(re.findall(r"'(results/[\w.]+json)'", re.search(r"_CM_SRC = \((.*?)\)", s, re.S).group(1)))
    used = set(re.findall(r"_j\('(results/[\w.]+json)'\)", _src('common_metrics.py')))
    assert used and used <= keys, f'common_metrics 가 읽는데 감시하지 않는 파일: {used - keys}'
