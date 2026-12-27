"""덧붙임 저널(2026-12-21) — 타임아웃에 그 회차 측정이 통째로 날아가지 않게.

왜: save_all() 은 tried.jsonl 을 **맨 끝에 통째로 다시 쓴다.** 예산을 1800 → 3600초로
올리면서 타임아웃 한 번의 손실이 1,900칸 → 3,800칸이 된다. 저널이 없으면 예산을
키우는 것 자체가 손해다. 이제 최악의 손실은 한 칸이다.
"""
import json, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _iso(monkeypatch=None):
    """장부 경로를 임시 폴더로 돌린다 — 진짜 results/exhaustive 를 건드리지 않는다."""
    import research.exhaustive_search as E
    tmp = tempfile.mkdtemp()
    old = (E.OUT, E.TRIED, E.CAND, E.JOURNAL)
    E.OUT = tmp
    E.TRIED = os.path.join(tmp, 'tried.jsonl')
    E.CAND = os.path.join(tmp, 'cand.jsonl')
    E.JOURNAL = os.path.join(tmp, 'tried.part.jsonl')
    return E, tmp, old


def _restore(E, old):
    E.OUT, E.TRIED, E.CAND, E.JOURNAL = old


def test_journal_survives_a_run_that_never_finished():
    E, tmp, old = _iso()
    try:
        V = E.plan_ver('KR')     # 12-24 시장별 판 — 한국 판은 PLAN_MARKET 에 있을 수 있다
        open(E.TRIED, 'w', encoding='utf-8').write(
            json.dumps({'uid': f'{V}|1b|KR|per:0', 'CAGR': 10.0, 'stage': 1}) + '\n')
        #   지난 실행이 저널에만 남기고 죽었다
        open(E.JOURNAL, 'w', encoding='utf-8').write(
            json.dumps({'uid': f'{V}|1b|KR|per:1', 'CAGR': 12.0, 'stage': 1}) + '\n')
        d = E.load()
        assert f'{V}|1b|KR|per:1' in d, '저널 칸이 사라졌다 — 타임아웃 손실이 그대로다'
        assert f'{V}|1b|KR|per:0' in d

        #   다른 판(PLAN_VER)의 줄은 절대 섞지 않는다 — 저널도 예외가 아니다
        open(E.JOURNAL, 'a', encoding='utf-8').write(
            json.dumps({'uid': 'p1|1b|KR|per:9', 'CAGR': 99.0}) + '\n')
        assert not any(u.startswith('p1|') for u in E.load())

        #   같은 칸이 양쪽에 있으면 **정본**이 이긴다(저널은 얇고 오래됐을 수 있다)
        open(E.JOURNAL, 'w', encoding='utf-8').write(
            json.dumps({'uid': f'{V}|1b|KR|per:0', 'CAGR': -1.0, 'stage': 1}) + '\n')
        assert E.load()[f'{V}|1b|KR|per:0']['CAGR'] == 10.0

        #   정본을 온전히 쓰면 저널은 할 일을 다 했다 → 지운다(저장소를 불리지 않는다)
        E.save_all(E.load())
        assert not os.path.exists(E.JOURNAL), '저널이 안 지워졌다 — 저장소가 계속 불어난다'
        assert os.path.exists(E.TRIED)
    finally:
        _restore(E, old)


def test_workflow_commits_the_journal_and_budget_fits_timeout():
    """저널을 커밋하지 않으면 타임아웃 회차의 저널은 러너와 함께 사라진다."""
    import yaml
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, '.github', 'workflows', 'research-exhaustive.yml')
    raw = open(p, encoding='utf-8').read()
    w = yaml.safe_load(raw)
    job = w['jobs']['search']

    #   2026-12-22 — 파일 나열을 **폴더째 -A** 로 바꿨다(run 37 에서 없는 경로 하나 때문에
    #   git add 가 통째로 실패해 1,312칸을 잃었다). 저널도 그 폴더에 있으므로 같이 담긴다.
    #   -A 라야 삭제도 스테이징된다(정상 종료하면 저널이 사라지므로).
    assert 'git add -A results/exhaustive' in raw, '저널을 담는 폴더째 add 가 없다'
    assert 'tried.part.jsonl' in raw, '저널 이름이 워크플로 주석에서 사라졌다'

    #   예산 + 준비시간이 타임아웃 안에 들어가야 한다. 실측 준비시간 ≈ 409초
    #   (총 36:49 − 예산 1800초, 2026-12-10~17 의 12회차).
    budget = float([s for s in raw.splitlines() if "inputs.budget ||" in s][0].split("'")[1])
    timeout_s = int(job['timeout-minutes']) * 60
    assert budget + 900 <= timeout_s, (
        f'예산 {budget:.0f}초 + 여유 900초 > 타임아웃 {timeout_s}초 — 타임아웃이 잦아진다')

    #   스케줄러가 이벤트를 떨어뜨리므로 cron 은 요청일 뿐이다 — 2026-12-22 실측으로 하루 7번 중
    #   2번만 떴다. 그래서 ① 요청은 2시간마다 ② **회차당 예산이 4시간 이상**이어야 한다.
    #   회차가 드물게 떠도 한 번에 많이 재게 하는 쪽이, 자주 떠 주길 비는 것보다 확실하다.
    assert {'cron': '17 */2 * * *'} in w[True]['schedule']
    assert budget >= 4 * 3600, (
        f'회차당 예산이 {budget / 3600:.1f}시간뿐이다 — cron 이 걸러지면 그만큼 논다')


def test_결과_커밋이_폴더째_스테이징한다():
    """`git add a b c` 는 **하나라도 없으면 전부 실패한다** (2026-12-22 — run 37 에서 1,312칸 소실).

    p2 폴더에는 alias.jsonl·fine*.json 이 있어 동작했지만 p3 는 빈 폴더로 시작한다.
    없는 경로가 섞이면 git 이 pathspec 오류로 **아무것도 스테이징하지 않고**,
    `git diff --cached --quiet` 가 참이 되어 "변화 없음"으로 성공 종료한다.
    `2>/dev/null || true` 가 그 실패를 가린다 — 그래서 파일 나열 자체를 금지한다.
    """
    import os
    import re
    y = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     '.github', 'workflows', 'research-exhaustive.yml')
    src = open(y, encoding='utf-8').read()
    adds = [ln.strip() for ln in src.splitlines() if re.match(r'^\s*git add\b', ln.strip())]
    assert adds, 'git add 단계가 사라졌다'
    for ln in adds:
        paths = [t for t in ln.split()[2:] if t.startswith('results/')]
        assert ln.split()[2] == '-A', f'폴더째 -A 가 아니다: {ln}'
        assert len(paths) == 1, f'경로를 나열하면 하나만 없어도 통째로 실패한다: {ln}'
