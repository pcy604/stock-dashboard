# -*- coding: utf-8 -*-
"""시장별 샤드를 합쳐 **화면이 읽는 통짜 파일**을 만든다 (2026-12-22, KR/US 병렬).

왜 필요한가 — `save_all()` 은 tried.jsonl 을 통째로 다시 쓴다. KR job 과 US job 이
각자 다시 쓰면 나중 push 가 이기고, 워크플로의 `git pull --rebase -X theirs` 때문에
**에러도 없이 한쪽이 사라진다.** 그래서 두 job 은 자기 샤드(tried.KR.jsonl …)에만 쓰고,
이 스크립트가 **뒤에 한 번** 돌아 합친 tried.jsonl · cand.jsonl · summary.json · REPORT.md 를
만든다. 화면(ui_exhaustive)·정답 점검은 지금처럼 통짜 파일만 보면 된다 — 파생물이 됐을 뿐이다.

합치기는 **덮어쓰기가 아니라 합집합**이다(uid 가 열쇠). 샤드가 하나만 올라와도
다른 시장의 옛 결과를 지우지 않는다.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import research.exhaustive_search as E       # noqa: E402


def main() -> int:
    E.use_shard('')                      # 통짜 경로로 쓴다
    done = E.load()                      # 통짜 + 모든 샤드를 uid 로 합쳐 읽는다
    if not done:
        print('::warning title=합치기::샤드에도 통짜에도 p3 칸이 없다 — 아무것도 쓰지 않는다')
        return 0
    by = {}
    for r in done.values():
        by[r.get('market') or '?'] = by.get(r.get('market') or '?', 0) + 1
    print(f'🧩 합친 칸 {len(done):,} · ' + ' · '.join(f'{k} {v:,}' for k, v in sorted(by.items())), flush=True)

    prog, val = {}, E.validate(done, {})
    for r in done.values():
        k = f"{r.get('market')}|{r.get('stage') or 0}"
        prog.setdefault(k, dict(market=r.get('market'), stage=r.get('stage') or 0, done=0, left=0))
        prog[k]['done'] += 1
    runs = sorted({str(r.get('run')) for r in done.values() if r.get('run')})
    summary = dict(run=runs[-1] if runs else None, plan=E.PLAN_VER, 끝낸칸=len(done),
                   이번칸=0, elapsed_s=0, 진행=prog, 검증=val, 합침=True,
                   시장별=by, 샤드=[os.path.basename(p) for p in
                                 E.shard_paths(E.TRIED)])
    E.save_all(done)                     # 통짜 tried.jsonl · cand.jsonl 재생성
    E._write_if_changed(E.SUMMARY, json.dumps(summary, ensure_ascii=False, indent=1, default=float),
                        lambda ln: ln.strip().startswith('"asof"'))
    E._write_if_changed(E.REPORT, E.report(done, val, prog), lambda ln: False)
    print(f'→ {os.path.basename(E.TRIED)} · {os.path.basename(E.CAND)} · '
          f'{os.path.basename(E.SUMMARY)} · {os.path.basename(E.REPORT)}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
