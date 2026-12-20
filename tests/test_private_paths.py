"""비공개 실전 파일(live/ledger.json · plan_latest.json · trades.jsonl)을 화면 코드가 디스크에서 직접 열지 않는다.

11-30 보안 커밋으로 그 파일들은 저장소(=CI·배포 앱)에 없다. 직접 열면 **오류 없이 빈 값**이 된다 —
12-04~15 종목 스냅샷 0건 갱신(H8)과 코스피·코스닥 매수 게이트 빈 줄이 그 결과였다.
읽기는 `live_data`(로컬 → Supabase → 공개본) 한 곳으로만.
"""
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), '..')
PAT = re.compile(r"""(Path\(\s*['"]live/(ledger\.json|plan_latest\.json|trades\.jsonl)|"""
                 r"""['"]live['"]\s*/\s*['"](ledger\.json|plan_latest\.json|trades\.jsonl)|"""
                 r"""open\(\s*['"]live/(ledger\.json|plan_latest\.json|trades\.jsonl))""")


def test_화면_코드는_비공개_실전_파일을_직접_열지_않는다():
    bad = []
    for fn in sorted(os.listdir(ROOT)):
        if not fn.endswith('.py') or fn == 'live_data.py':
            continue
        for i, ln in enumerate(open(os.path.join(ROOT, fn), encoding='utf-8'), 1):
            if PAT.search(ln) and not ln.lstrip().startswith('#'):
                bad.append(f'{fn}:{i}: {ln.strip()[:90]}')
    assert not bad, '비공개 경로 직접 읽기 — live_data 를 거칠 것:\n' + '\n'.join(bad)
